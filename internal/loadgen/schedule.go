package loadgen

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"math"
	"strings"

	"graybench/internal/classes"
)

// Arrival is one scheduled request. OffsetUs is the arrival time after the run start t0 (µs); Class and Gateway index
// Schedule.Classes and Schedule.Gateways; Key is the read key for classes with a key space, else −1.
type Arrival struct {
	OffsetUs int64
	Class    uint8
	Size     float64
	Key      int64
	Gateway  uint16
}

// ClassPlan is what the schedule and the sender need from one class-table row.
type ClassPlan struct {
	Name           string
	Path           string
	RouteTimeoutMs int64
	Mix            float64
	Size           classes.Size
	// Zipf is the key distribution of a class with a key space (resource cache), else nil.
	Zipf *Zipf
}

// Schedule is the precomputed workload of one run.
type Schedule struct {
	Classes  []ClassPlan
	Gateways []string
	Arrivals []Arrival
	// Hash is the lowercase hex SHA-256 of HashInput (see WriteHashInput).
	Hash string
}

// sizeQuantum: sizes are rounded to 1e-6 so that the query string and the JSONL carry the exact scheduled value.
const sizeQuantum = 1e6

// PlanClasses turns the class table into class plans, in table order.
func PlanClasses(t *classes.Table) ([]ClassPlan, error) {
	cs := t.Classes()
	if len(cs) == 0 || len(cs) > math.MaxUint8 {
		return nil, fmt.Errorf("class table: %d classes, want 1..%d", len(cs), math.MaxUint8)
	}
	plans := make([]ClassPlan, len(cs))
	for i, c := range cs {
		if c.Method != "GET" {
			return nil, fmt.Errorf("class %s: method %s, loadgen sends GET only", c.Name, c.Method)
		}
		if c.Size.Dist != "lognormal" {
			return nil, fmt.Errorf("class %s: size dist %q, loadgen supports lognormal only", c.Name, c.Size.Dist)
		}
		p := ClassPlan{Name: c.Name, Path: c.Path, RouteTimeoutMs: c.RouteTimeoutMs, Mix: c.Mix, Size: c.Size}
		if c.Resource == classes.ResourceCache {
			z, err := NewZipf(c.Params.Keys, c.Params.ZipfS)
			if err != nil {
				return nil, fmt.Errorf("class %s: %w", c.Name, err)
			}
			p.Zipf = z
		}
		plans[i] = p
	}
	return plans, nil
}

// cumulative returns the left-to-right cumulative sums of w divided by their total, with the last entry exactly 1.
func cumulative(w []float64) ([]float64, error) {
	out := make([]float64, len(w))
	c := 0.0
	for i, x := range w {
		if !(x >= 0) || math.IsInf(x, 0) {
			return nil, fmt.Errorf("weight %d: %v", i, x)
		}
		c += x
		out[i] = c
	}
	if !(c > 0) {
		return nil, errors.New("weights sum to 0")
	}
	for i := range out {
		out[i] /= c
	}
	out[len(out)-1] = 1
	return out, nil
}

// pick returns the smallest i with u < cum[i].
func pick(cum []float64, u float64) int {
	for i, c := range cum {
		if u < c {
			return i
		}
	}
	return len(cum) - 1
}

// arrivalOffsets draws the Poisson arrival times of the piecewise-constant rate in spec: unit-rate exponential gaps
// E_i, cumulated to S_i, mapped through the inverse of the cumulative rate Λ(t). The i-th arrival therefore depends only
// on the first i draws of the arrivals stream and on the rates.
func arrivalOffsets(spec *Spec) []int64 {
	type seg struct{ startS, lamStart, lamEnd, rate float64 }
	segs := make([]seg, len(spec.Phases))
	lam := 0.0
	expected := 0.0
	for j, p := range spec.Phases {
		// Explicit conversions round each product, so no platform fuses it into a multiply-add (Go spec,
		// "Arithmetic operators"): the schedule must not depend on the CPU.
		width := float64(p.RatePerS * float64(spec.phaseEndS(j)-p.StartS))
		segs[j] = seg{startS: p.StartS, lamStart: lam, lamEnd: lam + width, rate: p.RatePerS}
		lam += width
		expected += width
	}
	r := NewStream(spec.Seed, spec.Scenario, StreamArrivals)
	out := make([]int64, 0, int(expected+6*math.Sqrt(expected)+16))
	durUs := int64(math.Floor(spec.DurationS * 1e6))
	var prev int64
	s := 0.0
	j := 0
	for {
		s += r.ExpFloat64()
		for j < len(segs) && s >= segs[j].lamEnd {
			j++
		}
		if j == len(segs) {
			return out
		}
		t := segs[j].startS + (s-segs[j].lamStart)/segs[j].rate
		off := int64(math.Floor(t * 1e6))
		if off < prev { // rounding at a phase boundary; keep the schedule ordered
			off = prev
		}
		if off >= durUs {
			return out
		}
		out = append(out, off)
		prev = off
	}
}

// BuildSchedule computes the whole schedule: a pure function of (spec.Seed, spec.Scenario, the spec's phases and
// targets, the class plans).
func BuildSchedule(spec *Spec, plans []ClassPlan) (*Schedule, error) {
	if len(plans) == 0 || len(plans) > math.MaxUint8 {
		return nil, fmt.Errorf("schedule: %d classes", len(plans))
	}
	mix := make([]float64, len(plans))
	for i, p := range plans {
		mix[i] = p.Mix
	}
	classCum, err := cumulative(mix)
	if err != nil {
		return nil, fmt.Errorf("schedule: class mix: %w", err)
	}
	shares := make([]float64, len(spec.Targets))
	gateways := make([]string, len(spec.Targets))
	for i, t := range spec.Targets {
		shares[i] = t.Share
		gateways[i] = t.GatewayID
	}
	gwCum, err := cumulative(shares)
	if err != nil {
		return nil, fmt.Errorf("schedule: gateway shares: %w", err)
	}

	offsets := arrivalOffsets(spec)
	classR := NewStream(spec.Seed, spec.Scenario, StreamClass)
	sizeR := NewStream(spec.Seed, spec.Scenario, StreamSize)
	keyR := NewStream(spec.Seed, spec.Scenario, StreamKey)
	gwR := NewStream(spec.Seed, spec.Scenario, StreamGateway)

	arr := make([]Arrival, len(offsets))
	for i, off := range offsets {
		// One draw per arrival from every stream, whatever the outcome, so that the streams stay aligned.
		uc := classR.Float64()
		z := sizeR.NormFloat64()
		uk := keyR.Float64()
		ug := gwR.Float64()

		ci := pick(classCum, uc)
		p := &plans[ci]
		size := math.Exp(p.Size.Mu + float64(p.Size.Sigma*z))
		size = math.Round(float64(size*sizeQuantum)) / sizeQuantum
		size = math.Min(math.Max(size, p.Size.Min), p.Size.Max)
		key := int64(-1)
		if p.Zipf != nil {
			key = p.Zipf.Index(uk)
		}
		arr[i] = Arrival{OffsetUs: off, Class: uint8(ci), Size: size, Key: key, Gateway: uint16(pick(gwCum, ug))}
	}
	s := &Schedule{Classes: plans, Gateways: gateways, Arrivals: arr}
	h := sha256.New()
	s.WriteHashInput(h)
	s.Hash = hex.EncodeToString(h.Sum(nil))
	return s, nil
}

// WriteHashInput writes the bytes the schedule hash covers: the header line "graybench-loadgen-schedule v1", a line
// "classes=<names, comma-separated>", a line "gateways=<ids, comma-separated>", then per arrival 27 bytes big-endian:
// offset_us int64, class uint8, size IEEE-754 float64 bits, key int64, gateway uint16.
func (s *Schedule) WriteHashInput(w io.Writer) {
	names := make([]string, len(s.Classes))
	for i, c := range s.Classes {
		names[i] = c.Name
	}
	head := "graybench-loadgen-schedule v1\nclasses=" + strings.Join(names, ",") + "\ngateways=" +
		strings.Join(s.Gateways, ",") + "\n"
	_, _ = w.Write([]byte(head))
	buf := make([]byte, 0, 27*1024)
	for i, a := range s.Arrivals {
		buf = binary.BigEndian.AppendUint64(buf, uint64(a.OffsetUs))
		buf = append(buf, a.Class)
		buf = binary.BigEndian.AppendUint64(buf, math.Float64bits(a.Size))
		buf = binary.BigEndian.AppendUint64(buf, uint64(a.Key))
		buf = binary.BigEndian.AppendUint16(buf, a.Gateway)
		if len(buf) >= 27*1023 || i == len(s.Arrivals)-1 {
			_, _ = w.Write(buf)
			buf = buf[:0]
		}
	}
}
