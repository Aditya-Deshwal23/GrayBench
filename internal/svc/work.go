package svc

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"math"
	"time"
)

// Work sizing (P-M1.3; user decision 2026-12-04, "Testbed calibration v1" D-row). The work of one request of a class
// with size exponent e and size distribution lognormal(0, σ) is
//
//	work = base × size^e / exp(0.5·σ²·e²)
//
// so that the class mean of work ≈ base (E[size^e] = exp(0.5·σ²·e²) for an unclipped lognormal(0, σ)). The bases
// (list base_rows, search base_iters, depstub base delay) are testbed calibration constants: Helm testbed values and
// deploy/TESTBED.md, never classes.yaml (class-table hash unchanged, R-022).

// ExportUnitBytes is the dependency response size of one work unit: an export of size x asks the dependency stub for
// round(ExportUnitBytes × units(x)) bytes, and the stub waits base delay × bytes / ExportUnitBytes. A code constant
// shared by both roles of the one binary, so the two sides cannot disagree.
const ExportUnitBytes = 16384

// MaxDepBytes bounds one dependency response (size ≤ 20 with exponent 0.7 needs ≈ 7.7 units ≈ 126 KiB).
const MaxDepBytes = 1 << 20

// ErrBadSize is returned for a size that is not finite and positive.
var ErrBadSize = errors.New("size must be finite and > 0")

// SizeNorm returns exp(0.5·σ²·e²), the mean of size^e for size ~ lognormal(0, σ).
func SizeNorm(sigma, exponent float64) float64 {
	return math.Exp(0.5 * sigma * sigma * exponent * exponent)
}

// WorkUnits returns size^e / SizeNorm(σ, e): the work of one request in units of the class base (mean ≈ 1).
func WorkUnits(size, sigma, exponent float64) (float64, error) {
	if math.IsNaN(size) || math.IsInf(size, 0) || size <= 0 {
		return 0, ErrBadSize
	}
	return math.Pow(size, exponent) / SizeNorm(sigma, exponent), nil
}

// ScaleCount returns max(1, round(base × units)).
func ScaleCount(base int64, units float64) int64 {
	n := int64(math.Round(float64(base) * units))
	if n < 1 {
		return 1
	}
	return n
}

// DepDelay returns the dependency stub's wait for a response of n bytes: base × n / ExportUnitBytes, to the
// microsecond.
func DepDelay(baseDelayMs float64, n int64) time.Duration {
	us := math.Round(baseDelayMs * 1000 * float64(n) / ExportUnitBytes)
	return time.Duration(us) * time.Microsecond
}

// searchSeed is the fixed input buffer of the search scoring loop.
var searchSeed = func() [sha256.Size]byte {
	return sha256.Sum256([]byte("graybench search scoring seed v1"))
}()

// Score runs the deterministic CPU scoring loop: iters chained SHA-256 rounds over a fixed 32-byte seed buffer. It
// never sleeps; the result depends only on iters.
func Score(iters int64) uint64 {
	h := searchSeed
	for i := int64(0); i < iters; i++ {
		h = sha256.Sum256(h[:])
	}
	return binary.BigEndian.Uint64(h[:8])
}

// Checksum is FNV-1a (64-bit) over b, continued from sum (start with ChecksumInit).
func Checksum(sum uint64, b []byte) uint64 {
	for _, c := range b {
		sum ^= uint64(c)
		sum *= 1099511628211
	}
	return sum
}

// ChecksumInit is the FNV-1a 64-bit offset basis.
const ChecksumInit uint64 = 14695981039346656037
