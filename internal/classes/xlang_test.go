package classes

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func readFile(p string) ([]byte, error) { return os.ReadFile(p) }

// xlangEnv names the output file of the cross-language dump. runner/tests/test_classes_xlang.py sets it, runs this
// test with `go test`, and compares every value with the Python loader's.
const xlangEnv = "GRAYBENCH_CLASSES_XLANG_OUT"

type xlangDump struct {
	Pairs    [][3]string       `json:"pairs"`    // method, path, class or "-"
	Hash     map[string]string `json:"hash"`     // fixture → table hash, or "ERROR"
	JCS      map[string]string `json:"jcs"`      // case → canonical JSON, or "ERROR"
	Language string            `json:"language"` // "go"
}

// TestXLangDump writes the Go results for the cross-language test. Without the environment variable it only checks
// that the dump can be built; the comparison itself runs from pytest.
func TestXLangDump(t *testing.T) {
	tab, err := Load(deployTable)
	if err != nil {
		t.Fatal(err)
	}
	d := xlangDump{Hash: map[string]string{}, JCS: map[string]string{}, Language: "go"}
	for _, p := range readPairs(t) {
		name, ok := tab.Classify(p[0], p[1])
		if !ok {
			name = "-"
		}
		d.Pairs = append(d.Pairs, [3]string{p[0], p[1], name})
	}
	files, _ := filepath.Glob("testdata/*.yaml")
	files = append(files, deployTable)
	for _, f := range files {
		if filepath.Base(f) == "jcs_cases.yaml" {
			continue
		}
		h := "ERROR"
		if tt, err := Load(f); err == nil {
			h = tt.Hash()
		}
		d.Hash[filepath.ToSlash(f)] = h
	}
	cases, _ := readJCSCases(t)
	for _, c := range cases {
		d.JCS[c.name] = canonicalCase(c.yaml)
	}
	out, err := json.Marshal(d)
	if err != nil {
		t.Fatal(err)
	}
	path := os.Getenv(xlangEnv)
	if path == "" {
		t.Logf("%s not set: dump built (%d pairs, %d tables, %d JCS cases), not written", xlangEnv,
			len(d.Pairs), len(d.Hash), len(d.JCS))
		return
	}
	if err := os.WriteFile(path, out, 0o600); err != nil {
		t.Fatal(err)
	}
}
