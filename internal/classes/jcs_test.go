package classes

import (
	"math"
	"strconv"
	"strings"
	"testing"
)

type jcsCase struct{ name, yaml string }

func readJCSCases(t testing.TB) ([]jcsCase, map[string]string) {
	t.Helper()
	data, err := readFile("testdata/jcs_cases.yaml")
	if err != nil {
		t.Fatal(err)
	}
	tree, err := parseTree(data)
	if err != nil {
		t.Fatal(err)
	}
	var cases []jcsCase
	for _, item := range tree.([]any) {
		m := item.(map[string]any)
		cases = append(cases, jcsCase{m["name"].(string), m["yaml"].(string)})
	}
	exp, err := readFile("testdata/jcs_expected.tsv")
	if err != nil {
		t.Fatal(err)
	}
	want := map[string]string{}
	for _, line := range strings.Split(strings.TrimRight(string(exp), "\n"), "\n") {
		if strings.HasPrefix(line, "#") {
			continue
		}
		name, canon, ok := strings.Cut(line, "\t")
		if !ok {
			t.Fatalf("bad expected line %q", line)
		}
		want[name] = canon
	}
	if len(want) != len(cases) {
		t.Fatalf("%d cases, %d expectations", len(cases), len(want))
	}
	return cases, want
}

// canonicalCase is the result the cross-language test compares: canonical JSON, or "ERROR".
func canonicalCase(src string) string {
	tree, err := parseTree([]byte(src))
	if err != nil {
		return "ERROR"
	}
	b, err := canonicalJSON(tree)
	if err != nil {
		return "ERROR"
	}
	return string(b)
}

func TestJCSCases(t *testing.T) {
	cases, want := readJCSCases(t)
	for _, c := range cases {
		if got := canonicalCase(c.yaml); got != want[c.name] {
			t.Errorf("%s: got %s, want %s", c.name, got, want[c.name])
		}
	}
}

func TestFormatNumberRejectsNonFinite(t *testing.T) {
	for _, f := range []float64{math.Inf(1), math.Inf(-1), math.NaN()} {
		if _, err := formatNumber(f); err == nil {
			t.Errorf("%v accepted", f)
		}
	}
	if _, err := canonicalJSON(int64(maxExactInt + 1)); err == nil {
		t.Error("integer 2^53+1 accepted")
	}
}

// FuzzFormatNumber: every finite double round-trips through its canonical form.
func FuzzFormatNumber(f *testing.F) {
	for _, s := range []float64{0, 1e-5, 1e21, 5e-324, math.MaxFloat64, 0.38, -333333333.3333333} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, x float64) {
		if math.IsNaN(x) || math.IsInf(x, 0) {
			return
		}
		s, err := formatNumber(x)
		if err != nil {
			t.Fatal(err)
		}
		back, err := strconv.ParseFloat(s, 64)
		if err != nil || back != x {
			t.Fatalf("%v → %q → %v (%v)", x, s, back, err)
		}
	})
}

// FuzzParse: arbitrary input never panics; accepted input has a stable hash.
func FuzzParse(f *testing.F) {
	for _, p := range []string{"testdata/valid.yaml", "testdata/invalid_mix_sum.yaml", "testdata/jcs_cases.yaml"} {
		b, err := readFile(p)
		if err != nil {
			f.Fatal(err)
		}
		f.Add(b)
	}
	f.Add([]byte("{a: &x 1, b: *x}"))
	f.Fuzz(func(t *testing.T, data []byte) {
		tab, err := Parse(data)
		if err != nil {
			return
		}
		again, err := Parse(data)
		if err != nil || again.Hash() != tab.Hash() {
			t.Fatalf("unstable: %v", err)
		}
	})
}
