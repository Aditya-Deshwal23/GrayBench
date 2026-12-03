package gbbench

// Refinement audit (29 Nov 2026): per-call latency DISTRIBUTION of the decision arithmetic (p50/p95/p99/p99.9/max) and the
// state footprint, complementing the ns/op means of core_test.go. Still arithmetic only: no gRPC, no ext_proc, no locks.
// Each sample includes one time.Now() pair (tens of ns), reported as the "clock" row. Run: go test -run Latency -v

import (
	"fmt"
	"runtime"
	"sort"
	"testing"
	"time"
)

func pct(ns []int64, q float64) int64 {
	i := int(q * float64(len(ns)-1))
	return ns[i]
}

func report(t *testing.T, name string, ns []int64) {
	sort.Slice(ns, func(i, j int) bool { return ns[i] < ns[j] })
	t.Logf("%-28s n=%7d p50=%8dns p95=%8dns p99=%8dns p99.9=%8dns max=%9dns", name, len(ns), pct(ns, .50), pct(ns, .95), pct(ns, .99), pct(ns, .999), ns[len(ns)-1])
}

func TestLatencyDistribution(t *testing.T) {
	if testing.Short() {
		t.Skip("long")
	}
	clk := make([]int64, 200000)
	for n := range clk {
		a := time.Now()
		clk[n] = time.Since(a).Nanoseconds()
	}
	report(t, "clock (time.Now pair)", clk)
	for _, rd := range [][3]int{{5, 6, 0}, {30, 20, 0}, {100, 20, 0}, {1000, 20, 0}, {1000, 20, 4}} {
		R, K, d := rd[0], rd[1], rd[2]
		c := newCore(R, K, 7)
		for i := 0; i < R/3; i++ { // a third of the pods excluded for class 3, as during a fault
			c.state[i*K+3] = 1
		}
		cand := make([]int, 0, R)
		ns := make([]int64, 200000)
		for n := range ns {
			k := n % K
			a := time.Now()
			p := c.route(k, 0.1, d, cand)
			ns[n] = time.Since(a).Nanoseconds()
			if p < 0 || c.state[p*K+k] == 1 {
				t.Fatalf("invalid pick %d", p)
			}
		}
		report(t, fmt.Sprintf("route R=%d K=%d d=%d", R, K, d), ns)
	}
	for _, rk := range [][2]int{{5, 6}, {30, 20}, {100, 20}, {300, 50}, {1000, 50}} {
		c := newCore(rk[0], rk[1], 8)
		buf := make([]wv, 0, rk[0]+rk[1])
		n := 2000
		if rk[0] >= 300 {
			n = 300
		}
		ns := make([]int64, n)
		for i := range ns {
			a := time.Now()
			c.tick(buf)
			ns[i] = time.Since(a).Nanoseconds()
		}
		report(t, fmt.Sprintf("tick R=%d K=%d", rk[0], rk[1]), ns)
	}
	for _, rk := range [][2]int{{30, 20}, {1000, 50}} {
		runtime.GC()
		var m0, m1 runtime.MemStats
		runtime.ReadMemStats(&m0)
		c := newCore(rk[0], rk[1], 9)
		runtime.ReadMemStats(&m1)
		t.Logf("state R=%d K=%d: %d bytes allocated for one state scope (cells, states, per-pod vectors)", rk[0], rk[1], m1.TotalAlloc-m0.TotalAlloc)
		runtime.KeepAlive(c)
	}
}
