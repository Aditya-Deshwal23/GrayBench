package loadgen

import (
	"encoding/json"
	"path/filepath"
	"testing"

	"graybench/internal/classes"
)

// Test seeds come from the unit-test block 69000–69099 (experiments/SEED_REGISTRY.md, 07 §4 "unit tests").
const (
	seedUnit   = 69000
	seedXLang  = 69001
	seedSender = 69002
)

func classTable(t testing.TB) *classes.Table {
	t.Helper()
	p, err := filepath.Abs("../../deploy/classes.yaml")
	if err != nil {
		t.Fatal(err)
	}
	tab, err := classes.Load(p)
	if err != nil {
		t.Fatal(err)
	}
	return tab
}

func classPlans(t testing.TB) []ClassPlan {
	t.Helper()
	plans, err := PlanClasses(classTable(t))
	if err != nil {
		t.Fatal(err)
	}
	return plans
}

// baseSpec is a valid spec: 1 000 req/s for 10 s over two gateways 0.5/0.5.
func baseSpec() *Spec {
	return &Spec{
		RunID:       "unit-1",
		Scenario:    "unit",
		Seed:        seedUnit,
		ClassesPath: "/etc/graybench/classes.yaml",
		Phases:      []Phase{{StartS: 0, RatePerS: 1000}},
		DurationS:   10,
		WarmupS:     0,
		Targets: []Target{
			{GatewayID: "gw-a", Addr: "127.0.0.1:10080", Share: 0.5},
			{GatewayID: "gw-b", Addr: "127.0.0.1:10081", Share: 0.5},
		},
		HostHeader:  "graybench.test",
		MaxInflight: 4096,
		OutDir:      "/tmp/out",
	}
}

func specJSON(t testing.TB, s *Spec) []byte {
	t.Helper()
	b, err := json.Marshal(s)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func mustSchedule(t testing.TB, s *Spec, plans []ClassPlan) *Schedule {
	t.Helper()
	sched, err := BuildSchedule(s, plans)
	if err != nil {
		t.Fatal(err)
	}
	return sched
}
