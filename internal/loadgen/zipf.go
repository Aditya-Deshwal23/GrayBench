package loadgen

import (
	"errors"
	"fmt"
	"math"
	"sort"
)

// Zipf is the exact inverse-CDF Zipf distribution over the keys [0, n): P(k) ∝ 1/(k+1)^s, any s >= 0 (D-027 fixes
// s = 1.0, which math/rand's Zipf does not support: it needs s > 1). The CDF is precomputed once.
//
// Arithmetic, kept simple so that other languages can reproduce it bit for bit: w_k = 1 / Pow(k+1, s); c_k = w_0 + …
// + w_k summed left to right; cdf_k = c_k / c_{n−1}, and cdf_{n−1} = 1 exactly. Index(u) is the smallest k with
// u < cdf_k.
type Zipf struct {
	cdf []float64
}

// maxZipfKeys bounds the table size (8 bytes per key).
const maxZipfKeys = 1 << 26

// NewZipf precomputes the CDF for n keys and exponent s.
func NewZipf(n int64, s float64) (*Zipf, error) {
	if n < 1 || n > maxZipfKeys {
		return nil, fmt.Errorf("zipf: keys %d: want 1..%d", n, maxZipfKeys)
	}
	if math.IsNaN(s) || math.IsInf(s, 0) || s < 0 {
		return nil, fmt.Errorf("zipf: exponent %v: want a finite s >= 0", s)
	}
	cdf := make([]float64, n)
	c := 0.0
	for k := range cdf {
		c += 1 / math.Pow(float64(k+1), s)
		cdf[k] = c
	}
	total := cdf[n-1]
	if !(total > 0) || math.IsInf(total, 0) {
		return nil, errors.New("zipf: degenerate normalisation")
	}
	for k := range cdf {
		cdf[k] /= total
	}
	cdf[n-1] = 1
	return &Zipf{cdf: cdf}, nil
}

// Keys returns n.
func (z *Zipf) Keys() int64 { return int64(len(z.cdf)) }

// Index maps u in [0, 1) to a key: the smallest k with u < cdf_k.
func (z *Zipf) Index(u float64) int64 {
	k := sort.Search(len(z.cdf), func(i int) bool { return u < z.cdf[i] })
	if k == len(z.cdf) { // only for u >= 1, outside the contract
		k--
	}
	return int64(k)
}

// PMF returns P(k) as cdf_k − cdf_{k−1}.
func (z *Zipf) PMF(k int64) float64 {
	if k == 0 {
		return z.cdf[0]
	}
	return z.cdf[k] - z.cdf[k-1]
}

// CDF returns cdf_k.
func (z *Zipf) CDF(k int64) float64 { return z.cdf[k] }
