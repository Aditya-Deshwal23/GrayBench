package svc

import (
	"math"
	"testing"
	"time"
)

func TestWorkUnitsMeanIsOne(t *testing.T) {
	// For size ~ lognormal(0, σ) the mean of WorkUnits is 1 (unclipped): E[u] = ∫ u(e^{σz}) φ(z) dz, evaluated with
	// the trapezoid rule on z ∈ [−10, 10] (no random numbers, so no seed).
	const sigma, steps = 0.5, 20_000
	for _, e := range []float64{0, 0.3, 0.5, 0.7} {
		h := 20.0 / steps
		mean := 0.0
		for i := 0; i <= steps; i++ {
			z := -10 + float64(i)*h
			u, err := WorkUnits(math.Exp(sigma*z), sigma, e)
			if err != nil {
				t.Fatal(err)
			}
			w := h
			if i == 0 || i == steps {
				w = h / 2
			}
			mean += w * u * math.Exp(-z*z/2) / math.Sqrt(2*math.Pi)
		}
		if math.Abs(mean-1) > 1e-9 {
			t.Errorf("exponent %g: mean units %.12f, want 1", e, mean)
		}
	}
}

func TestWorkUnitsValues(t *testing.T) {
	cases := []struct {
		size, sigma, e, want float64
	}{
		{1, 0.5, 0.5, 1 / math.Exp(0.5*0.25*0.25)},
		{4, 0.5, 0.5, 2 / math.Exp(0.5*0.25*0.25)},
		{20, 0.5, 0.7, math.Pow(20, 0.7) / math.Exp(0.5*0.25*0.49)},
		{7, 0.5, 0, 1},
	}
	for _, c := range cases {
		got, err := WorkUnits(c.size, c.sigma, c.e)
		if err != nil || math.Abs(got-c.want) > 1e-12 {
			t.Errorf("WorkUnits(%g, %g, %g) = %g, %v; want %g", c.size, c.sigma, c.e, got, err, c.want)
		}
	}
	for _, bad := range []float64{0, -1, math.NaN(), math.Inf(1)} {
		if _, err := WorkUnits(bad, 0.5, 0.5); err == nil {
			t.Errorf("WorkUnits(%g) accepted", bad)
		}
	}
}

func TestScaleCount(t *testing.T) {
	cases := []struct {
		base  int64
		units float64
		want  int64
	}{{1000, 1, 1000}, {1000, 0.0004, 1}, {1000, 0.0006, 1}, {3, 0.5, 2}, {1000, 2.5, 2500}, {5, 0, 1}}
	for _, c := range cases {
		if got := ScaleCount(c.base, c.units); got != c.want {
			t.Errorf("ScaleCount(%d, %g) = %d, want %d", c.base, c.units, got, c.want)
		}
	}
}

func TestDepDelay(t *testing.T) {
	if got := DepDelay(250, ExportUnitBytes); got != 250*time.Millisecond {
		t.Errorf("one unit: %v", got)
	}
	if got := DepDelay(250, ExportUnitBytes/2); got != 125*time.Millisecond {
		t.Errorf("half unit: %v", got)
	}
	if got := DepDelay(100, 1); got != 6*time.Microsecond {
		t.Errorf("one byte: %v", got)
	}
}

func TestScoreDeterministic(t *testing.T) {
	a, b := Score(1000), Score(1000)
	if a != b {
		t.Fatal("Score not deterministic")
	}
	if Score(1000) == Score(1001) {
		t.Fatal("Score ignores iters")
	}
	if Score(0) == Score(1) {
		t.Fatal("Score(0) == Score(1)")
	}
}

func TestChecksum(t *testing.T) {
	// FNV-1a 64 of "a" is af63dc4c8601ec8c.
	if got := Checksum(ChecksumInit, []byte("a")); got != 0xaf63dc4c8601ec8c {
		t.Fatalf("Checksum(a) = %x", got)
	}
	if Checksum(Checksum(ChecksumInit, []byte("ab")), []byte("c")) != Checksum(ChecksumInit, []byte("abc")) {
		t.Fatal("Checksum not continuable")
	}
}
