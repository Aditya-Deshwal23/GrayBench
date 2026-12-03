package loadgen

import (
	"fmt"
	"math"
	"slices"
	"testing"

	"pgregory.net/rapid"
)

// goldenScheduleHash is the schedule hash of baseSpec() with deploy/classes.yaml v1. It must be the same on every
// platform (darwin/arm64 locally, linux/amd64 in CI, linux/arm64 in kind): the schedule is a pure function of
// (seed, scenario, spec, class table).
const goldenScheduleHash = "76cffe475bef17efee96605701de50408803d8e0b68871f087e381e1d1784aba"

func TestScheduleSameInputsSameHash(t *testing.T) {
	plans := classPlans(t)
	a := mustSchedule(t, baseSpec(), plans)
	b := mustSchedule(t, baseSpec(), classPlans(t))
	if a.Hash != b.Hash || !slices.Equal(a.Arrivals, b.Arrivals) {
		t.Fatalf("same inputs, different schedules: %s vs %s", a.Hash, b.Hash)
	}
	t.Logf("arrivals %d, hash %s", len(a.Arrivals), a.Hash)
	if a.Hash != goldenScheduleHash {
		t.Fatalf("schedule hash %s, golden %s", a.Hash, goldenScheduleHash)
	}
	other := baseSpec()
	other.Seed++
	if c := mustSchedule(t, other, plans); c.Hash == a.Hash {
		t.Fatal("a different seed gave the same schedule")
	}
	other = baseSpec()
	other.Scenario = "unit2"
	if c := mustSchedule(t, other, plans); c.Hash == a.Hash {
		t.Fatal("a different scenario gave the same schedule")
	}
}

// TestShareAndMixFrequencies: over 100 000 arrivals the gateway shares and the class mix are each within 1 percentage
// point of the configured value.
func TestShareAndMixFrequencies(t *testing.T) {
	s := baseSpec()
	s.Phases = []Phase{{StartS: 0, RatePerS: 10_000}}
	s.DurationS = 11
	s.Targets = []Target{
		{GatewayID: "gw-a", Addr: "127.0.0.1:1", Share: 0.55},
		{GatewayID: "gw-b", Addr: "127.0.0.1:2", Share: 0.25},
		{GatewayID: "gw-c", Addr: "127.0.0.1:3", Share: 0.15},
		{GatewayID: "gw-d", Addr: "127.0.0.1:4", Share: 0.05},
	}
	plans := classPlans(t)
	sched := mustSchedule(t, s, plans)
	n := len(sched.Arrivals)
	if n < 100_000 {
		t.Fatalf("only %d arrivals", n)
	}
	gw := make([]int, len(s.Targets))
	cls := make([]int, len(plans))
	for _, a := range sched.Arrivals {
		gw[a.Gateway]++
		cls[a.Class]++
	}
	for i, tg := range s.Targets {
		got := float64(gw[i]) / float64(n)
		t.Logf("gateway %s share %.4f, got %.4f", tg.GatewayID, tg.Share, got)
		if math.Abs(got-tg.Share) > 0.01 {
			t.Errorf("gateway %s: share %.4f, want %.4f ± 0.01", tg.GatewayID, got, tg.Share)
		}
	}
	for i, p := range plans {
		got := float64(cls[i]) / float64(n)
		t.Logf("class %s mix %.4f, got %.4f", p.Name, p.Mix, got)
		if math.Abs(got-p.Mix) > 0.01 {
			t.Errorf("class %s: mix %.4f, want %.4f ± 0.01", p.Name, got, p.Mix)
		}
	}
}

func TestScheduleRateAndSizes(t *testing.T) {
	s := baseSpec()
	s.DurationS = 20
	s.Phases = []Phase{{StartS: 0, RatePerS: 500}, {StartS: 5, RatePerS: 0}, {StartS: 10, RatePerS: 2000}}
	plans := classPlans(t)
	sched := mustSchedule(t, s, plans)
	counts := [3]int{}
	for i, a := range sched.Arrivals {
		if i > 0 && a.OffsetUs < sched.Arrivals[i-1].OffsetUs {
			t.Fatalf("arrival %d out of order", i)
		}
		switch {
		case a.OffsetUs < 5e6:
			counts[0]++
		case a.OffsetUs < 10e6:
			counts[1]++
		default:
			counts[2]++
		}
		p := plans[a.Class]
		if a.Size < p.Size.Min || a.Size > p.Size.Max {
			t.Fatalf("arrival %d: size %v outside [%v, %v]", i, a.Size, p.Size.Min, p.Size.Max)
		}
		if q := a.Size * sizeQuantum; math.Abs(q-math.Round(q)) > 1e-6 {
			t.Fatalf("arrival %d: size %v not on the 1e-6 grid", i, a.Size)
		}
		if (p.Zipf != nil) != (a.Key >= 0) || (p.Zipf != nil && a.Key >= p.Zipf.Keys()) {
			t.Fatalf("arrival %d: class %s key %d", i, p.Name, a.Key)
		}
	}
	t.Logf("phase counts %v (expected 2500, 0, 20000)", counts)
	if counts[1] != 0 {
		t.Fatalf("arrivals in the zero-rate phase: %d", counts[1])
	}
	// 5 standard deviations of a Poisson count.
	for i, want := range []float64{2500, 0, 20000} {
		if math.Abs(float64(counts[i])-want) > 5*math.Sqrt(want)+1 {
			t.Errorf("phase %d: %d arrivals, want %v ± 5σ", i, counts[i], want)
		}
	}
	// Median size of lognormal(0, 0.5) is exp(0) = 1.
	sizes := make([]float64, len(sched.Arrivals))
	for i, a := range sched.Arrivals {
		sizes[i] = a.Size
	}
	slices.Sort(sizes)
	if med := sizes[len(sizes)/2]; math.Abs(med-1) > 0.02 {
		t.Errorf("median size %v, want 1 ± 0.02", med)
	}
}

// genSpec draws a random valid spec.
func genSpec(t *rapid.T) *Spec {
	s := baseSpec()
	s.Seed = rapid.Uint64().Draw(t, "seed")
	s.Scenario = rapid.StringMatching(`[a-z][a-z0-9_-]{0,15}`).Draw(t, "scenario")
	nph := rapid.IntRange(1, 4).Draw(t, "phases")
	s.DurationS = float64(rapid.IntRange(nph, 8).Draw(t, "duration_s"))
	s.Phases = make([]Phase, nph)
	for i := range s.Phases {
		s.Phases[i] = Phase{StartS: float64(i), RatePerS: float64(rapid.IntRange(0, 400).Draw(t, fmt.Sprintf("rate%d", i)))}
	}
	s.Targets = genTargets(t, "shares")
	return s
}

func genTargets(t *rapid.T, label string) []Target {
	ng := rapid.IntRange(1, 5).Draw(t, label+"_n")
	w := make([]float64, ng)
	total := 0.0
	for i := range w {
		w[i] = float64(rapid.IntRange(1, 100).Draw(t, fmt.Sprintf("%s%d", label, i)))
		total += w[i]
	}
	out := make([]Target, ng)
	acc := 0.0
	for i := range out {
		share := w[i] / total
		if i == ng-1 {
			share = 1 - acc
		}
		acc += share
		out[i] = Target{GatewayID: fmt.Sprintf("gw-%d", i), Addr: fmt.Sprintf("127.0.0.1:%d", 10000+i), Share: share}
	}
	return out
}

func TestPropScheduleDeterministic(t *testing.T) {
	plans := classPlans(t)
	rapid.Check(t, func(t *rapid.T) {
		s := genSpec(t)
		if err := s.validate(); err != nil {
			t.Fatalf("generated spec invalid: %v", err)
		}
		a, err := BuildSchedule(s, plans)
		if err != nil {
			t.Fatal(err)
		}
		b, err := BuildSchedule(s, plans)
		if err != nil {
			t.Fatal(err)
		}
		if a.Hash != b.Hash || !slices.Equal(a.Arrivals, b.Arrivals) {
			t.Fatal("same inputs, different schedules")
		}
		durUs := int64(s.DurationS * 1e6)
		for i, x := range a.Arrivals {
			if x.OffsetUs < 0 || x.OffsetUs >= durUs || (i > 0 && x.OffsetUs < a.Arrivals[i-1].OffsetUs) {
				t.Fatalf("arrival %d offset %d outside [0, %d) or out of order", i, x.OffsetUs, durUs)
			}
		}
	})
}

// TestPropCRNShares: changing the gateway shares (even their number) changes no arrival time, class, size or key.
func TestPropCRNShares(t *testing.T) {
	plans := classPlans(t)
	rapid.Check(t, func(t *rapid.T) {
		s := genSpec(t)
		a, err := BuildSchedule(s, plans)
		if err != nil {
			t.Fatal(err)
		}
		s2 := *s
		s2.Targets = genTargets(t, "shares2")
		b, err := BuildSchedule(&s2, plans)
		if err != nil {
			t.Fatal(err)
		}
		if len(a.Arrivals) != len(b.Arrivals) {
			t.Fatalf("arrival count %d vs %d", len(a.Arrivals), len(b.Arrivals))
		}
		for i := range a.Arrivals {
			x, y := a.Arrivals[i], b.Arrivals[i]
			if x.OffsetUs != y.OffsetUs || x.Class != y.Class || x.Size != y.Size || x.Key != y.Key {
				t.Fatalf("arrival %d changed: %+v vs %+v", i, x, y)
			}
		}
	})
}

// TestPropCRNRateSuffix: changing the rate of a later phase changes nothing before that phase, and the i-th arrival
// keeps its class, size, key and gateway whatever the rates.
func TestPropCRNRateSuffix(t *testing.T) {
	plans := classPlans(t)
	rapid.Check(t, func(t *rapid.T) {
		s := genSpec(t)
		if len(s.Phases) < 2 {
			s.DurationS = math.Max(s.DurationS, 2)
			s.Phases = append(s.Phases, Phase{StartS: 1, RatePerS: 100})
		}
		a, err := BuildSchedule(s, plans)
		if err != nil {
			t.Fatal(err)
		}
		s2 := *s
		s2.Phases = slices.Clone(s.Phases)
		last := len(s2.Phases) - 1
		s2.Phases[last].RatePerS = float64(rapid.IntRange(0, 400).Draw(t, "new_rate"))
		b, err := BuildSchedule(&s2, plans)
		if err != nil {
			t.Fatal(err)
		}
		cutUs := int64(s.Phases[last].StartS * 1e6)
		for i := 0; i < min(len(a.Arrivals), len(b.Arrivals)); i++ {
			x, y := a.Arrivals[i], b.Arrivals[i]
			if x.Class != y.Class || x.Size != y.Size || x.Key != y.Key || x.Gateway != y.Gateway {
				t.Fatalf("arrival %d: per-arrival draws changed: %+v vs %+v", i, x, y)
			}
			if x.OffsetUs < cutUs && x.OffsetUs != y.OffsetUs {
				t.Fatalf("arrival %d before the changed phase moved: %d vs %d", i, x.OffsetUs, y.OffsetUs)
			}
		}
	})
}

// TestPropCRNMix: changing the class mix changes no arrival time or gateway.
func TestPropCRNMix(t *testing.T) {
	base := classPlans(t)
	rapid.Check(t, func(t *rapid.T) {
		s := genSpec(t)
		a, err := BuildSchedule(s, base)
		if err != nil {
			t.Fatal(err)
		}
		plans := slices.Clone(base)
		for i := range plans {
			plans[i].Mix = float64(rapid.IntRange(1, 100).Draw(t, fmt.Sprintf("mix%d", i)))
		}
		b, err := BuildSchedule(s, plans)
		if err != nil {
			t.Fatal(err)
		}
		if len(a.Arrivals) != len(b.Arrivals) {
			t.Fatalf("arrival count %d vs %d", len(a.Arrivals), len(b.Arrivals))
		}
		for i := range a.Arrivals {
			if a.Arrivals[i].OffsetUs != b.Arrivals[i].OffsetUs || a.Arrivals[i].Gateway != b.Arrivals[i].Gateway {
				t.Fatalf("arrival %d changed: %+v vs %+v", i, a.Arrivals[i], b.Arrivals[i])
			}
		}
	})
}

func TestStreamSeedEncoding(t *testing.T) {
	// The zero-byte separator keeps ("ab", "c") and ("a", "bc") apart.
	if StreamSeed(1, "ab", "c") == StreamSeed(1, "a", "bc") {
		t.Fatal("ambiguous stream seed encoding")
	}
	seen := map[[32]byte]string{}
	for _, n := range []string{StreamArrivals, StreamClass, StreamSize, StreamKey, StreamGateway} {
		k := StreamSeed(seedUnit, "unit", n)
		if prev, ok := seen[k]; ok {
			t.Fatalf("streams %s and %s share a seed", prev, n)
		}
		seen[k] = n
	}
}
