package feedback

import (
	"fmt"
	"go/ast"
	"go/token"
	"go/types"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"golang.org/x/tools/go/packages"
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
	if err := os.WriteFile(filepath.Join(root, "go.mod"), []byte("module example.com/f\n\ngo 1.27.3\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	feedbackDir := filepath.Join(root, "internal", "feedback")
	if err := os.MkdirAll(feedbackDir, 0o750); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(feedbackDir, "feedback.go"), []byte(`package feedback
type PodDurUs int64
type PickerDurUs int64
`), 0o600); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(root, "cmd", "fixture", "bad.go")
	if err := os.MkdirAll(filepath.Dir(path), 0o750); err != nil {
		t.Fatal(err)
	}
	const source = `package fixture
import "example.com/f/internal/feedback"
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

func TestATU09TypedFixtures(t *testing.T) {
	root := t.TempDir()
	write := func(rel, source string) {
		t.Helper()
		path := filepath.Join(root, rel)
		if err := os.MkdirAll(filepath.Dir(path), 0o750); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(path, []byte(source), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	write("go.mod", "module example.com/f\n\ngo 1.27.3\n")
	write("internal/loadgen/loadgen.go", "package loadgen\n type MonoUs int64\n")
	write("internal/feedback/feedback.go", `package feedback
type PodMonoUs int64
type PodDurUs int64
type PickerMonoMs int64
type PickerDurUs int64
type LoadgenMonoUs int64
func PlausibleService(l PickerDurUs, w PodDurUs) PodDurUs { return feedbackBridge(w) }
func feedbackBridge(v PodDurUs) PodDurUs { return v }
`)
	write("cmd/bad/bad.go", `package bad
import (
 f "example.com/f/internal/feedback"
 "example.com/f/internal/loadgen"
)
type rec struct { SvcUs f.PodDurUs; SendUs f.PickerDurUs }
func call() f.PodDurUs { return 1 }
func bad(r rec, req rec, now f.PodMonoUs, other f.PodMonoUs) f.PodDurUs {
 _ = r.SvcUs + req.SendUs
 _ = now + call()
 _ = r.SvcUs > req.SendUs
 _ = int64(r.SvcUs) + int64(req.SendUs)
 _ = r.SvcUs + f.PodDurUs(int64(req.SendUs))
 var alias loadgen.MonoUs
 _ = alias + loadgen.MonoUs(now)
 return r.SvcUs
}
`)
	write("cmd/good/good.go", `package good
import f "example.com/f/internal/feedback"
func good(a, b f.PodDurUs, now f.PodMonoUs) f.PodDurUs {
 _ = a + b
 _ = now == now
 _ = f.PickerDurUs(3) * f.PickerDurUs(4)
 return f.PlausibleService(f.PickerDurUs(1), a)
}
`)
	violations := clockASTViolations(root)
	text := strings.Join(violations, "\n")
	for _, want := range []string{"mixed clock-domain", "clock-domain conversion", "int bridge"} {
		if !strings.Contains(text, want) {
			t.Errorf("missing %q violation; got:\n%s", want, text)
		}
	}
	if strings.Contains(text, "PlausibleService") {
		t.Errorf("PlausibleService should be exempt:\n%s", text)
	}
	if strings.Contains(text, "cmd/good") {
		t.Errorf("same-domain fixture reported:\n%s", text)
	}
}

func clockASTViolations(root string) []string {
	var violations []string
	cfg := &packages.Config{
		Dir: root,
		Mode: packages.NeedName | packages.NeedFiles | packages.NeedCompiledGoFiles | packages.NeedImports |
			packages.NeedDeps | packages.NeedTypes | packages.NeedTypesSizes | packages.NeedSyntax | packages.NeedTypesInfo,
	}
	pkgs, err := packages.Load(cfg, "./cmd/...", "./internal/...")
	if err != nil {
		return append(violations, fmt.Sprintf("%s: packages.Load: %v", root, err))
	}
	for _, pkg := range pkgs {
		for _, err := range pkg.Errors {
			violations = append(violations, fmt.Sprintf("%s: %s", pkg.PkgPath, err))
		}
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			filename := pkg.Fset.Position(file.Pos()).Filename
			if strings.HasSuffix(filename, "_test.go") {
				continue
			}
			violations = append(violations, checkClockFileTypes(pkg.Fset, pkg.TypesInfo, file)...)
		}
	}
	return violations
}

func clockDomainOf(t types.Type) string {
	if t == nil {
		return ""
	}
	t = types.Unalias(t)
	switch t := t.(type) {
	case *types.Named:
		if obj := t.Obj(); obj != nil {
			return clockDomainAliasName(obj.Name())
		}
	case *types.Alias:
		if obj := t.Obj(); obj != nil {
			return clockDomainAliasName(obj.Name())
		}
	}
	if named, ok := t.(*types.Named); ok {
		if obj := named.Obj(); obj != nil {
			return clockDomainAliasName(obj.Name())
		}
	}
	return ""
}

func bridgeClockDomain(info *types.Info, expr ast.Expr) string {
	call, ok := expr.(*ast.CallExpr)
	if !ok || len(call.Args) != 1 {
		return ""
	}
	source := clockDomainOf(info.TypeOf(call.Args[0]))
	target := info.TypeOf(call.Fun)
	if source != "" && target != nil {
		t := types.Unalias(target)
		if _, named := t.(*types.Named); !named {
			if basic, ok := t.Underlying().(*types.Basic); ok &&
				(basic.Info()&types.IsInteger != 0 || basic.Info()&types.IsFloat != 0) {
				return source
			}
		}
	}
	return ""
}

func clockDomainAliasName(name string) string {
	switch name {
	case "MonoUs":
		return "loadgen"
	default:
		return clockDomain(name)
	}
}

func checkClockFileTypes(fset *token.FileSet, info *types.Info, file *ast.File) []string {
	var violations []string
	for _, decl := range file.Decls {
		fn, ok := decl.(*ast.FuncDecl)
		if !ok || fn.Body == nil {
			continue
		}
		exempt := file.Name.Name == "feedback" && fn.Name.Name == "PlausibleService"
		ast.Inspect(fn.Body, func(node ast.Node) bool {
			if exempt {
				return false
			}
			switch expr := node.(type) {
			case *ast.CallExpr:
				if len(expr.Args) != 1 {
					return true
				}
				source := clockDomainOf(info.TypeOf(expr.Args[0]))
				target := clockDomainOf(info.TypeOf(expr.Fun))
				if source != "" && target != "" && source != target {
					violations = append(violations, fmt.Sprintf("%s: clock-domain conversion %s → %s",
						fset.Position(expr.Pos()), source, target))
				}
			case *ast.BinaryExpr:
				if expr.Op != token.ADD && expr.Op != token.SUB && expr.Op != token.MUL &&
					expr.Op != token.QUO && expr.Op != token.REM && expr.Op != token.EQL &&
					expr.Op != token.NEQ && expr.Op != token.LSS && expr.Op != token.LEQ &&
					expr.Op != token.GTR && expr.Op != token.GEQ {
					return true
				}
				left := clockDomainOf(info.TypeOf(expr.X))
				right := clockDomainOf(info.TypeOf(expr.Y))
				if left != "" && right != "" && left != right {
					violations = append(violations, fmt.Sprintf("%s: mixed clock-domain arithmetic %s",
						fset.Position(expr.Pos()), left+", "+right))
				}
				leftBridge := bridgeClockDomain(info, expr.X)
				rightBridge := bridgeClockDomain(info, expr.Y)
				if leftBridge != "" && rightBridge != "" && leftBridge != rightBridge {
					violations = append(violations, fmt.Sprintf("%s: int bridge crosses clock domains",
						fset.Position(expr.Pos())))
				}
				if leftBridge != "" && right != "" && leftBridge != right {
					violations = append(violations, fmt.Sprintf("%s: int bridge crosses clock domains",
						fset.Position(expr.Pos())))
				}
				if rightBridge != "" && left != "" && rightBridge != left {
					violations = append(violations, fmt.Sprintf("%s: int bridge crosses clock domains",
						fset.Position(expr.Pos())))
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
	case "MonoUs":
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
