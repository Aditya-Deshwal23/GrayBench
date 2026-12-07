package picker

import (
	"testing"

	"graybench/internal/classes"
)

func loadTable(t *testing.T) *classes.Table {
	t.Helper()
	tab, err := classes.Load("../../deploy/classes.yaml")
	if err != nil {
		t.Fatal(err)
	}
	return tab
}

func TestFailOpenReasonsAreTheCatalogs(t *testing.T) {
	// Refinement report §8: graybench_failopen_total{reason=budget|error|no_candidates|unknown_route|allowlist_stale|mode}.
	want := []Reason{"budget", "error", "no_candidates", "unknown_route", "allowlist_stale", "mode"}
	got := FailOpenReasons()
	if len(got) != len(want) {
		t.Fatalf("got %v", got)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("reason %d = %q, want %q", i, got[i], want[i])
		}
	}
}

func TestDecideEachOutcome(t *testing.T) {
	tab := loadTable(t)
	eps := []string{"10.0.0.1:8080", "10.0.0.2:8080"}
	fresh := Snapshot{Endpoints: eps}
	cases := []struct {
		name  string
		mode  Mode
		req   Request
		snap  Snapshot
		want  Reason
		class string
	}{
		{"override", ModeEnforce, Request{"GET", "/api/search?size=1"}, fresh, ReasonOverride, "search"},
		{"mode", ModeBaseline, Request{"GET", "/api/search"}, fresh, ReasonMode, ""},
		{"error no method", ModeEnforce, Request{"", "/api/search"}, fresh, ReasonError, ""},
		{"error no path", ModeEnforce, Request{"GET", ""}, fresh, ReasonError, ""},
		{"unknown route", ModeEnforce, Request{"GET", "/api/other"}, fresh, ReasonUnknownRoute, ""},
		{"unknown method", ModeEnforce, Request{"POST", "/api/search"}, fresh, ReasonUnknownRoute, ""},
		{"stale", ModeEnforce, Request{"GET", "/api/read"}, Snapshot{Endpoints: eps, Stale: true}, ReasonAllowlistStale, "read"},
		{"no candidates", ModeEnforce, Request{"GET", "/api/list"}, Snapshot{}, ReasonNoCandidates, "list"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			d := Decide(c.mode, c.req, tab, c.snap, NewChooser(1))
			if d.Reason != c.want || d.Class != c.class {
				t.Fatalf("got %+v, want reason %q class %q", d, c.want, c.class)
			}
			if (d.Chosen != "") != (c.want == ReasonOverride) {
				t.Fatalf("chosen %q with reason %q", d.Chosen, d.Reason)
			}
		})
	}
}

func TestChooserIsSeededAndDeterministic(t *testing.T) {
	eps := []string{"a:1", "b:1", "c:1", "d:1", "e:1"}
	a, b, c := NewChooser(42), NewChooser(42), NewChooser(43)
	same, diff := 0, 0
	counts := map[string]int{}
	for i := 0; i < 5000; i++ {
		x, y, z := a.Pick(eps), b.Pick(eps), c.Pick(eps)
		if x != y {
			t.Fatalf("draw %d: same seed gave %q and %q", i, x, y)
		}
		if x == z {
			same++
		} else {
			diff++
		}
		counts[x]++
	}
	if diff == 0 {
		t.Fatal("different seeds gave identical sequences")
	}
	for _, e := range eps { // uniform: 1000 expected each; 5 sd ≈ 4 × 28
		if counts[e] < 850 || counts[e] > 1150 {
			t.Fatalf("draws not uniform: %v", counts)
		}
	}
}

func TestParseMode(t *testing.T) {
	for _, s := range []string{"enforce", "baseline"} {
		if _, ok := ParseMode(s); !ok {
			t.Fatalf("%q rejected", s)
		}
	}
	for _, s := range []string{"", "shadow", "canary", "Enforce"} {
		if _, ok := ParseMode(s); ok {
			t.Fatalf("%q accepted", s)
		}
	}
}
