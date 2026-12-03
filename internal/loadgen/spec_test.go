package loadgen

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"
)

func TestParseSpecValid(t *testing.T) {
	want := baseSpec()
	got, err := ParseSpec(specJSON(t, want))
	if err != nil {
		t.Fatal(err)
	}
	if got.RunID != want.RunID || got.Seed != want.Seed || len(got.Targets) != 2 || got.Targets[1].Share != 0.5 {
		t.Fatalf("round trip: %+v", got)
	}
}

func TestParseSpecRejects(t *testing.T) {
	cases := []struct {
		name   string
		mutate func(m map[string]any)
		want   string
	}{
		{"unknown key", func(m map[string]any) { m["timeout_ms_by_class"] = map[string]any{"read": 300} }, "unknown field"},
		{"unknown nested key", func(m map[string]any) { m["targets"].([]any)[0].(map[string]any)["weight"] = 1 }, "unknown field"},
		{"shares sum", func(m map[string]any) { m["targets"].([]any)[0].(map[string]any)["share"] = 0.6 }, "shares sum"},
		{"zero share", func(m map[string]any) { m["targets"].([]any)[0].(map[string]any)["share"] = 0 }, "share"},
		{"dup gateway", func(m map[string]any) { m["targets"].([]any)[1].(map[string]any)["gateway_id"] = "gw-a" }, "duplicate"},
		{"bad addr", func(m map[string]any) { m["targets"].([]any)[0].(map[string]any)["addr"] = "10.0.0.1" }, "addr"},
		{"bad port", func(m map[string]any) { m["targets"].([]any)[0].(map[string]any)["addr"] = "10.0.0.1:0" }, "port"},
		{"no targets", func(m map[string]any) { m["targets"] = []any{} }, "targets: empty"},
		{"no phases", func(m map[string]any) { m["phases"] = []any{} }, "phases: empty"},
		{"first phase", func(m map[string]any) { m["phases"] = []any{map[string]any{"start_s": 1, "rate_per_s": 1}} }, "start at 0"},
		{"phase order", func(m map[string]any) {
			m["phases"] = []any{map[string]any{"start_s": 0, "rate_per_s": 1}, map[string]any{"start_s": 0, "rate_per_s": 2}}
		}, "increasing"},
		{"phase past end", func(m map[string]any) {
			m["phases"] = []any{map[string]any{"start_s": 0, "rate_per_s": 1}, map[string]any{"start_s": 10, "rate_per_s": 2}}
		}, "duration_s"},
		{"negative rate", func(m map[string]any) { m["phases"] = []any{map[string]any{"start_s": 0, "rate_per_s": -1}} }, "rate_per_s"},
		{"too many arrivals", func(m map[string]any) { m["phases"] = []any{map[string]any{"start_s": 0, "rate_per_s": 1e7}} }, "limit"},
		{"duration", func(m map[string]any) { m["duration_s"] = 0 }, "duration_s"},
		{"warmup", func(m map[string]any) { m["warmup_s"] = 10 }, "warmup_s"},
		{"seed float", func(m map[string]any) { m["seed"] = 1.5 }, "seed"},
		{"seed negative", func(m map[string]any) { m["seed"] = -1 }, "seed"},
		{"run id", func(m map[string]any) { m["run_id"] = "a/b" }, "run_id"},
		{"scenario", func(m map[string]any) { m["scenario"] = "" }, "scenario"},
		{"host header", func(m map[string]any) { m["host_header"] = "a b" }, "host_header"},
		{"max inflight", func(m map[string]any) { m["max_inflight"] = 0 }, "max_inflight"},
		{"out dir", func(m map[string]any) { m["out_dir"] = "rel/out" }, "out_dir"},
		{"classes path", func(m map[string]any) { m["classes_path"] = "" }, "classes_path"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var m map[string]any
			if err := json.Unmarshal(specJSON(t, baseSpec()), &m); err != nil {
				t.Fatal(err)
			}
			tc.mutate(m)
			b, err := json.Marshal(m)
			if err != nil {
				t.Fatal(err)
			}
			_, err = ParseSpec(b)
			if err == nil || !strings.Contains(err.Error(), tc.want) {
				t.Fatalf("got %v, want an error containing %q", err, tc.want)
			}
		})
	}
}

func TestParseSpecTrailingData(t *testing.T) {
	b := append(specJSON(t, baseSpec()), []byte(` {}`)...)
	if _, err := ParseSpec(b); err == nil || !strings.Contains(err.Error(), "trailing") {
		t.Fatalf("got %v", err)
	}
	if _, err := ParseSpec(bytes.TrimSpace(specJSON(t, baseSpec()))); err != nil {
		t.Fatal(err)
	}
}
