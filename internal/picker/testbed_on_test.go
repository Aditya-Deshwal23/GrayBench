//go:build graybench_testbed

package picker

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestTestbedDelayIsOutsideTheBudget(t *testing.T) {
	if !TestbedBuild {
		t.Fatal("TestbedBuild is false with the graybench_testbed tag")
	}
	// The injected delay (1.5 s) is three times the budget (500 ms): if it were slept inside the budget, the budget
	// would cut the reply and no header would be set; the decision step alone fits 500 ms even under -race on a
	// loaded host (the 5 ms DefaultBudget did not, P-OPS1a 2026-12-08).
	const budget, delay = 500 * time.Millisecond, 1500 * time.Millisecond
	h := newHarness(t, ModeEnforce, nil, budget)
	h.allow.Replace(eps5)
	if err := h.srv.EnableTestbed(delay, nil); err != nil {
		t.Fatal(err)
	}
	start := time.Now()
	d := destination(t, h.roundTrip(t, reqHeaders("GET", "/api/read", "r"))[0])
	if el := time.Since(start); el < delay {
		t.Fatalf("reply after %v, want ≥ %v", el, delay)
	}
	// The decision itself was within budget: the header is set and no fail-open was counted (Envoy's messageTimeout,
	// not the picker, decides what happens to a late reply).
	if d == "" || failOpenCount(h, ReasonBudget) != 0 {
		t.Fatalf("destination %q, budget fail-opens %v", d, failOpenCount(h, ReasonBudget))
	}
	if err := h.srv.EnableTestbed(-1, nil); err == nil {
		t.Fatal("negative delay accepted")
	}
}

func TestReceivedHeaderLogHasNamesAndHashesOnly(t *testing.T) {
	path := filepath.Join(t.TempDir(), "run", "picker-received-headers-p.jsonl")
	w, err := OpenJSONL(path, 16)
	if err != nil {
		t.Fatal(err)
	}
	h := newHarness(t, ModeEnforce, nil, testBudget)
	h.allow.Replace(eps5)
	if err := h.srv.EnableTestbed(0, w); err != nil {
		t.Fatal(err)
	}
	h.roundTrip(t, reqHeaders("GET", "/api/read?size=1&key=0", "rid-raw", hv("x-forged", "forged-value")))
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Clean(path))
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range []string{"rid-raw", "forged-value", "size=1", "graybench.test"} {
		if strings.Contains(string(raw), s) {
			t.Fatalf("received-header log contains raw value %q", s)
		}
	}
	var rec ReceivedHeadersRecord
	if err := json.Unmarshal(raw, &rec); err != nil {
		t.Fatal(err)
	}
	hs := NewHasher(testKey)
	if got := rec.Headers["x-forged"]; len(got) != 1 || got[0] != hs.Sum([]byte("forged-value")) {
		t.Fatalf("x-forged %v", got)
	}
	if rec.RIDHash != hs.Sum([]byte("rid-raw")) || len(rec.Headers[":path"]) != 1 || rec.Gateway == "" {
		t.Fatalf("record %+v", rec)
	}
}
