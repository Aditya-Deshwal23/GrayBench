package loadgen

import (
	"encoding/json"
	"math"
	"os"
	"testing"
)

// analyticPMF is P(k) = (k+1)^−s / H(n, s), with H summed in a different order (smallest terms first, compensated),
// so that it is an independent check of NewZipf's arithmetic.
func analyticPMF(n int64, s float64) []float64 {
	h, c := 0.0, 0.0
	for k := n; k >= 1; k-- {
		y := math.Pow(float64(k), -s) - c
		t := h + y
		c = (t - h) - y
		h = t
	}
	p := make([]float64, n)
	for k := range p {
		p[k] = math.Pow(float64(k+1), -s) / h
	}
	return p
}

func TestZipfPMFMatchesAnalytic(t *testing.T) {
	for _, tc := range []struct {
		n int64
		s float64
	}{{10_000, 1.0}, {10_000, 0.0}, {1_000, 0.5}, {1_000, 1.2}, {1, 1.0}, {2, 1.0}} {
		z, err := NewZipf(tc.n, tc.s)
		if err != nil {
			t.Fatal(err)
		}
		want := analyticPMF(tc.n, tc.s)
		worst := 0.0
		for k := range tc.n {
			rel := math.Abs(z.PMF(k)-want[k]) / want[k]
			worst = math.Max(worst, rel)
		}
		if worst > 1e-9 || z.CDF(tc.n-1) != 1 {
			t.Errorf("n %d s %v: worst relative pmf error %g, cdf end %v", tc.n, tc.s, worst, z.CDF(tc.n-1))
		}
	}
}

func TestZipfRejects(t *testing.T) {
	for _, tc := range []struct {
		n int64
		s float64
	}{{0, 1}, {-1, 1}, {10, -0.1}, {10, math.NaN()}, {10, math.Inf(1)}, {maxZipfKeys + 1, 1}} {
		if _, err := NewZipf(tc.n, tc.s); err == nil {
			t.Errorf("NewZipf(%d, %v) accepted", tc.n, tc.s)
		}
	}
}

func TestZipfIndexBoundaries(t *testing.T) {
	z, err := NewZipf(4, 1)
	if err != nil {
		t.Fatal(err)
	}
	if z.Index(0) != 0 || z.Index(math.Nextafter(1, 0)) != 3 {
		t.Fatal("end points")
	}
	for k := range int64(3) {
		c := z.CDF(k)
		if z.Index(math.Nextafter(c, 0)) != k || z.Index(c) != k+1 {
			t.Fatalf("boundary of key %d", k)
		}
	}
}

// wilsonHilfertyZ is the normal score of a chi-square statistic with df degrees of freedom.
func wilsonHilfertyZ(chi2 float64, df int) float64 {
	d := float64(df)
	return (math.Cbrt(chi2/d) - (1 - 2/(9*d))) / math.Sqrt(2/(9*d))
}

// TestZipfChiSquare: 1 000 000 draws on the key stream (seed 69000) against the analytic pmf of the class-table read
// keys (10 000 keys, s = 1.0). Bins with an expected count below 5 are merged into the next bin. Pass: the upper-tail
// p-value is above 0.001 (Wilson–Hilferty z < 3.09).
func TestZipfChiSquare(t *testing.T) {
	const draws = 1_000_000
	const keys, s = 10_000, 1.0
	z, err := NewZipf(keys, s)
	if err != nil {
		t.Fatal(err)
	}
	r := NewStream(seedUnit, "zipf-chi2", StreamKey)
	obs := make([]float64, keys)
	for range draws {
		obs[z.Index(r.Float64())]++
	}
	pmf := analyticPMF(keys, s)
	chi2, bins := 0.0, 0
	accO, accE := 0.0, 0.0
	for k := range int64(keys) {
		accO += obs[k]
		accE += pmf[k] * draws
		if accE >= 5 || k == keys-1 {
			chi2 += (accO - accE) * (accO - accE) / accE
			bins++
			accO, accE = 0, 0
		}
	}
	df := bins - 1
	zs := wilsonHilfertyZ(chi2, df)
	t.Logf("chi2 %.1f, df %d, Wilson-Hilferty z %.3f; key 0: observed %.0f, expected %.0f", chi2, df, zs, obs[0], pmf[0]*draws)
	if zs >= 3.09 {
		t.Fatalf("Zipf frequencies do not fit the pmf: chi2 %.1f df %d z %.3f", chi2, df, zs)
	}
}

// TestZipfXLangDump writes NewZipf's CDF and the indices of 20 000 key-stream draws for the cross-language reference
// test (runner/tests/test_loadgen_zipf_xlang.py). It does nothing unless GRAYBENCH_ZIPF_XLANG_OUT is set.
func TestZipfXLangDump(t *testing.T) {
	out := os.Getenv("GRAYBENCH_ZIPF_XLANG_OUT")
	if out == "" {
		t.Skip("GRAYBENCH_ZIPF_XLANG_OUT not set (run by runner/tests/test_loadgen_zipf_xlang.py)")
	}
	type zcase struct {
		Keys    int64     `json:"keys"`
		S       float64   `json:"s"`
		CDF     []float64 `json:"cdf"`
		U       []float64 `json:"u"`
		Indices []int64   `json:"indices"`
	}
	var cases []zcase
	for _, c := range []struct {
		n int64
		s float64
	}{{10_000, 1.0}, {1_000, 0.0}, {1_000, 0.5}, {1_000, 1.2}} {
		z, err := NewZipf(c.n, c.s)
		if err != nil {
			t.Fatal(err)
		}
		zc := zcase{Keys: c.n, S: c.s, CDF: make([]float64, c.n)}
		for k := range c.n {
			zc.CDF[k] = z.CDF(k)
		}
		r := NewStream(seedXLang, "zipf-xlang", StreamKey)
		for range 20_000 {
			u := r.Float64()
			zc.U = append(zc.U, u)
			zc.Indices = append(zc.Indices, z.Index(u))
		}
		cases = append(cases, zc)
	}
	b, err := json.Marshal(cases)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(out, b, 0o600); err != nil {
		t.Fatal(err)
	}
}
