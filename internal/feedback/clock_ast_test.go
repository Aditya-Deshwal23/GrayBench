package feedback

import (
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

// AT-U09 scans exactly cmd/** and internal/**, excluding every _test.go file.
func TestATU09ClockDomains(t *testing.T) {
	root, err := filepath.Abs(filepath.Join("..", ".."))
	if err != nil {
		t.Fatal(err)
	}
	if violations := clockASTViolations(root); len(violations) > 0 {
		t.Fatalf("clock-domain violations:\n%s", strings.Join(violations, "\n"))
	}
}

func TestATU09FindsForbiddenConversionFixture(t *testing.T) {
	root := t.TempDir()
	path := filepath.Join(root, "cmd", "fixture", "bad.go")
	if err := os.MkdirAll(filepath.Dir(path), 0o750); err != nil {
		t.Fatal(err)
	}
	const source = `package fixture
import "graybench/internal/feedback"
func bad(p feedback.PodDurUs, l feedback.PickerDurUs) feedback.PodDurUs {
	return feedback.PodDurUs(l) + p
}
`
	if err := os.WriteFile(path, []byte(source), 0o600); err != nil {
		t.Fatal(err)
	}
	violations := clockASTViolations(root)
	if len(violations) == 0 || !strings.Contains(strings.Join(violations, "\n"), "conversion") {
		t.Fatalf("forbidden fixture not reported: %v", violations)
	}
}

func clockASTViolations(root string) []string {
	var violations []string
	for _, top := range []string{"cmd", "internal"} {
		base := filepath.Join(root, top)
		err := filepath.WalkDir(base, func(path string, entry os.DirEntry, walkErr error) error {
			if walkErr != nil {
				if os.IsNotExist(walkErr) {
					return nil
				}
				return walkErr
			}
			if entry.IsDir() || filepath.Ext(path) != ".go" || strings.HasSuffix(path, "_test.go") {
				return nil
			}
			fset := token.NewFileSet()
			file, err := parser.ParseFile(fset, path, nil, 0)
			if err != nil {
				return err
			}
			violations = append(violations, checkClockFile(fset, file)...)
			return nil
		})
		if err != nil {
			violations = append(violations, fmt.Sprintf("%s: %v", base, err))
		}
	}
	return violations
}

func checkClockFile(fset *token.FileSet, file *ast.File) []string {
	var violations []string
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		vars := make(map[string]map[string]bool)
		addFieldDomains(vars, fn.Type.Params)
		addFieldDomains(vars, fn.Type.Results)
		ast.Inspect(fn.Body, func(node ast.Node) bool {
			switch stmt := node.(type) {
			case *ast.ValueSpec:
				for i, name := range stmt.Names {
					domains := make(map[string]bool)
					if stmt.Type != nil {
						addDomain(domains, typeDomain(stmt.Type))
					}
					if i < len(stmt.Values) {
						mergeDomains(domains, expressionDomains(stmt.Values[i], vars))
					}
					if len(domains) > 0 {
						vars[name.Name] = domains
					}
				}
			case *ast.AssignStmt:
				for i, lhs := range stmt.Lhs {
					name, ok := lhs.(*ast.Ident)
					if !ok || (stmt.Tok != token.DEFINE && stmt.Tok != token.ASSIGN) || len(stmt.Rhs) == 0 {
						continue
					}
					rhs := stmt.Rhs[min(i, len(stmt.Rhs)-1)]
					domains := expressionDomains(rhs, vars)
					if len(domains) > 0 {
						vars[name.Name] = domains
					}
				}
			}
			return true
		})
		exempt := file.Name.Name == "feedback" && fn.Name.Name == "PlausibleService"
		ast.Inspect(fn.Body, func(node ast.Node) bool {
			if exempt {
				return false
			}
			switch expr := node.(type) {
			case *ast.CallExpr:
				target := typeDomain(expr.Fun)
				if target != "" && len(expr.Args) > 0 {
					for source := range expressionDomains(expr.Args[0], vars) {
						if source != target {
							violations = append(violations, fmt.Sprintf("%s: clock-domain conversion %s → %s",
								fset.Position(expr.Pos()), source, target))
						}
					}
				}
			case *ast.BinaryExpr:
				if !arithmeticOperator(expr.Op) {
					return true
				}
				domains := expressionDomains(expr, vars)
				if len(domains) > 1 {
					violations = append(violations, fmt.Sprintf("%s: mixed clock-domain arithmetic %s",
						fset.Position(expr.Pos()), strings.Join(sortedDomains(domains), ", ")))
				}
			}
			return true
		})
	}
	return violations
}

func addFieldDomains(vars map[string]map[string]bool, fields *ast.FieldList) {
	if fields == nil {
		return
	}
	for _, field := range fields.List {
		domain := typeDomain(field.Type)
		if domain == "" {
			continue
		}
		for _, name := range field.Names {
			vars[name.Name] = map[string]bool{domain: true}
		}
	}
}

func typeDomain(expr ast.Expr) string {
	switch typ := expr.(type) {
	case *ast.Ident:
		return clockDomain(typ.Name)
	case *ast.SelectorExpr:
		return clockDomain(typ.Sel.Name)
	}
	return ""
}

func clockDomain(name string) string {
	switch name {
	case "PodDurUs", "PodMonoUs":
		return "pod"
	case "PickerDurUs", "PickerMonoMs":
		return "picker"
	case "LoadgenMonoUs":
		return "loadgen"
	default:
		return ""
	}
}

func expressionDomains(expr ast.Expr, vars map[string]map[string]bool) map[string]bool {
	domains := make(map[string]bool)
	ast.Inspect(expr, func(node ast.Node) bool {
		switch n := node.(type) {
		case *ast.Ident:
			mergeDomains(domains, vars[n.Name])
			addDomain(domains, clockDomain(n.Name))
		case *ast.SelectorExpr:
			addDomain(domains, clockDomain(n.Sel.Name))
		}
		return true
	})
	return domains
}

func addDomain(domains map[string]bool, domain string) {
	if domain != "" {
		domains[domain] = true
	}
}

func mergeDomains(dst, src map[string]bool) {
	for domain := range src {
		dst[domain] = true
	}
}

func sortedDomains(domains map[string]bool) []string {
	out := make([]string, 0, len(domains))
	for domain := range domains {
		out = append(out, domain)
	}
	slices.Sort(out)
	return out
}

func arithmeticOperator(op token.Token) bool {
	switch op {
	case token.ADD, token.SUB, token.MUL, token.QUO, token.REM, token.AND, token.OR, token.XOR,
		token.SHL, token.SHR, token.AND_NOT:
		return true
	default:
		return false
	}
}
