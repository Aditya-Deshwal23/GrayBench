// Decision-cost microbenchmark for the C3-CG2 picker core (stdlib only; mirrors 04_FINAL_ALGORITHM_DESIGN.md).
// Not the product implementation: it measures the arithmetic of one routing decision and one 500 ms control tick
// as a function of pods R and classes K, to bound picker CPU at scale. Run: go test -bench . -benchtime 2s
package gbbench

import (
	"fmt"
	"math"
	"math/rand"
	"sort"
	"testing"
)

type core struct {
	R, K                  int
	W, M                  []float64 // decayed weight and residual sum per cell (pod*K + class)
	mh, v                 []float64 // posterior mean and variance per cell
	state                 []uint8   // 0 FULL, 1 EXCLUDED, 2 STAGE
	bad                   []uint8
	fresh                 []bool
	shr, inf, qbar, wbar  []float64 // per pod: share estimate, local outstanding, queue EWMA, admission-wait EWMA
	a, b, s2, alpha0      []float64 // calibration
	rng                   *rand.Rand
	expo                  float64
}

func newCore(R, K int, seed int64) *core {
	c := &core{R: R, K: K, rng: rand.New(rand.NewSource(seed)), expo: 1}
	n := R * K
	c.W, c.M, c.mh, c.v = make([]float64, n), make([]float64, n), make([]float64, n), make([]float64, n)
	c.state, c.bad, c.fresh = make([]uint8, n), make([]uint8, n), make([]bool, n)
	c.shr, c.inf, c.qbar, c.wbar = make([]float64, R), make([]float64, R), make([]float64, R), make([]float64, R)
	c.a, c.b, c.s2, c.alpha0 = make([]float64, K), make([]float64, K), make([]float64, K), make([]float64, R)
	for k := 0; k < K; k++ {
		c.a[k], c.b[k], c.s2[k] = 2+c.rng.Float64()*3, 0.3, 0.1
	}
	for i := 0; i < R; i++ {
		c.shr[i], c.inf[i], c.qbar[i], c.wbar[i] = 0.25, float64(c.rng.Intn(4)), c.rng.Float64(), c.rng.Float64()
		for k := 0; k < K; k++ {
			j := i*K + k
			c.W[j], c.M[j], c.fresh[j] = 5+c.rng.Float64()*10, c.rng.NormFloat64(), true
		}
	}
	return c
}

// route: one decision over all non-excluded pods (d = 0) or d sampled candidates.
func (c *core) route(k int, logSize float64, d int, cand []int) int {
	cand = cand[:0]
	for i := 0; i < c.R; i++ {
		if c.state[i*c.K+k] != 1 {
			cand = append(cand, i)
		}
	}
	if d > 0 && len(cand) > d {
		for x := 0; x < d; x++ {
			y := x + c.rng.Intn(len(cand)-x)
			cand[x], cand[y] = cand[y], cand[x]
		}
		cand = cand[:d]
	}
	best, bs := -1, math.Inf(1)
	for _, i := range cand {
		j := i*c.K + k
		s := math.Exp(c.a[k] + c.b[k]*logSize + c.alpha0[i] + c.mh[j] + 0.5*c.s2[k])
		q := 1 + c.inf[i]/math.Max(c.shr[i], 0.02) + c.qbar[i]
		psi := c.wbar[i] + math.Pow(q, c.expo)*s
		if psi < bs {
			bs, best = psi, i
		}
	}
	return best
}

type wv struct{ v, w float64 }

func wmedian(x []wv) float64 {
	sort.Slice(x, func(i, j int) bool { return x[i].v < x[j].v })
	tot := 0.0
	for _, e := range x {
		tot += e.w
	}
	acc := 0.0
	for _, e := range x {
		acc += e.w
		if acc >= 0.5*tot {
			return e.v
		}
	}
	return x[len(x)-1].v
}

// tick: two-way robust backbone, shrinkage, peer-relative bounds and the FULL/EXCLUDED/STAGE transitions.
func (c *core) tick(buf []wv) {
	R, K := c.R, c.K
	beta, alpha := make([]float64, K), make([]float64, R)
	for k := 0; k < K; k++ {
		buf = buf[:0]
		for i := 0; i < R; i++ {
			j := i*K + k
			if c.W[j] >= 3 {
				buf = append(buf, wv{c.M[j] / c.W[j], math.Min(c.W[j], 10)})
			}
		}
		if len(buf) >= 3 {
			beta[k] = wmedian(buf)
		}
	}
	for i := 0; i < R; i++ {
		buf = buf[:0]
		for k := 0; k < K; k++ {
			j := i*K + k
			if c.W[j] >= 3 {
				buf = append(buf, wv{c.M[j]/c.W[j] - beta[k], math.Min(c.W[j], 10)})
			}
		}
		if len(buf) >= 3 {
			alpha[i] = wmedian(buf)
		}
	}
	const tg2, lth = 0.36, 0.4054651
	col := make([]float64, R)
	for k := 0; k < K; k++ {
		for i := 0; i < R; i++ {
			j := i*K + k
			base := beta[k] + alpha[i]
			v := c.s2[k] / c.W[j]
			sh := tg2 / (tg2 + v)
			c.mh[j] = base + sh*(c.M[j]/c.W[j]-base)
			c.v[j] = tg2 * v / (tg2 + v)
			col[i] = c.mh[j]
		}
		cp := append([]float64(nil), col...)
		sort.Float64s(cp)
		peer := cp[R/2]
		nbad, nex := 0, 0
		for i := 0; i < R; i++ {
			j := i*K + k
			if col[i]-peer-1.645*math.Sqrt(c.v[j]) > lth {
				nbad++
			}
			if c.state[j] == 1 {
				nex++
			}
		}
		for i := 0; i < R; i++ {
			j := i*K + k
			lb := col[i] - peer - 1.645*math.Sqrt(c.v[j])
			if c.state[j] == 0 && lb > lth && c.fresh[j] {
				c.bad[j]++
				if c.bad[j] >= 2 && nex < R/2 && nbad < (R+1)/2 {
					c.state[j], nex = 1, nex+1
				}
			} else if lb <= lth {
				c.bad[j] = 0
			}
		}
	}
}

func BenchmarkRoute(b *testing.B) {
	for _, R := range []int{5, 30, 100, 300, 1000} {
		for _, d := range []int{0, 4} {
			if R == 5 && d == 4 {
				continue
			}
			b.Run(fmt.Sprintf("R=%d/d=%d", R, d), func(b *testing.B) {
				c := newCore(R, 20, 1)
				cand := make([]int, 0, R)
				b.ResetTimer()
				for n := 0; n < b.N; n++ {
					c.route(n%20, 0.1, d, cand)
				}
			})
		}
	}
}

func BenchmarkTick(b *testing.B) {
	for _, rk := range [][2]int{{5, 6}, {30, 20}, {100, 20}, {300, 50}, {1000, 50}} {
		b.Run(fmt.Sprintf("R=%d/K=%d", rk[0], rk[1]), func(b *testing.B) {
			c := newCore(rk[0], rk[1], 2)
			buf := make([]wv, 0, rk[0]+rk[1])
			b.ResetTimer()
			for n := 0; n < b.N; n++ {
				c.tick(buf)
			}
		})
	}
}

func TestRouteNeverPicksExcluded(t *testing.T) {
	c := newCore(30, 4, 3)
	for i := 0; i < 15; i++ {
		c.state[i*c.K+1] = 1
	}
	cand := make([]int, 0, 30)
	for n := 0; n < 10000; n++ {
		if p := c.route(1, 0, 4, cand); c.state[p*c.K+1] == 1 {
			t.Fatalf("picked excluded pod %d", p)
		}
	}
}
