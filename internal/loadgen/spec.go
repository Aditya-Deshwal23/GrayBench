package loadgen

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net"
	"path"
	"regexp"
	"strconv"
)

// Spec is the run spec the runner writes for one loadgen run (library P-M1.6 step 1). Class mix, sizes, read keys and
// per-class timeouts are not in the spec: they come only from the class table at ClassesPath (D-034).
type Spec struct {
	RunID       string   `json:"run_id"`
	Scenario    string   `json:"scenario"`
	Seed        uint64   `json:"seed"`
	ClassesPath string   `json:"classes_path"`
	Phases      []Phase  `json:"phases"`
	DurationS   float64  `json:"duration_s"`
	WarmupS     float64  `json:"warmup_s"`
	Targets     []Target `json:"targets"`
	HostHeader  string   `json:"host_header"`
	MaxInflight int      `json:"max_inflight"`
	OutDir      string   `json:"out_dir"`
}

// Phase is one piece of the piecewise-constant arrival rate: RatePerS from StartS until the next phase (or the end).
type Phase struct {
	StartS   float64 `json:"start_s"`
	RatePerS float64 `json:"rate_per_s"`
}

// Target is one gateway (an Envoy pod address) and its share of the arrivals.
type Target struct {
	GatewayID string  `json:"gateway_id"`
	Addr      string  `json:"addr"`
	Share     float64 `json:"share"`
}

const (
	// shareSumTolerance bounds |Σ share − 1|.
	shareSumTolerance = 1e-9
	// maxExpectedArrivals bounds Σ rate × phase length, so that a mistyped spec cannot exhaust memory.
	maxExpectedArrivals = 50_000_000
	// maxDurationS bounds a run to 24 h.
	maxDurationS = 86_400
)

var (
	idPattern   = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`)
	hostPattern = regexp.MustCompile(`^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$`)
)

// ParseSpec decodes and validates a run spec. Unknown keys, trailing data and invalid values are errors that name the
// field.
func ParseSpec(data []byte) (*Spec, error) {
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.DisallowUnknownFields()
	var s Spec
	if err := dec.Decode(&s); err != nil {
		return nil, fmt.Errorf("run spec: %w", err)
	}
	if _, err := dec.Token(); !errors.Is(err, io.EOF) {
		return nil, errors.New("run spec: trailing data after the JSON object")
	}
	if err := s.validate(); err != nil {
		return nil, fmt.Errorf("run spec: %w", err)
	}
	return &s, nil
}

func finite(x float64) bool { return !math.IsNaN(x) && !math.IsInf(x, 0) }

func (s *Spec) validate() error {
	if !idPattern.MatchString(s.RunID) {
		return fmt.Errorf("run_id %q: want %s", s.RunID, idPattern)
	}
	if !idPattern.MatchString(s.Scenario) {
		return fmt.Errorf("scenario %q: want %s", s.Scenario, idPattern)
	}
	if s.ClassesPath == "" {
		return errors.New("classes_path: empty")
	}
	if !finite(s.DurationS) || s.DurationS <= 0 || s.DurationS > maxDurationS {
		return fmt.Errorf("duration_s %v: want 0 < duration_s <= %d", s.DurationS, maxDurationS)
	}
	if !finite(s.WarmupS) || s.WarmupS < 0 || s.WarmupS >= s.DurationS {
		return fmt.Errorf("warmup_s %v: want 0 <= warmup_s < duration_s", s.WarmupS)
	}
	if len(s.Phases) == 0 {
		return errors.New("phases: empty")
	}
	expected := 0.0
	for i, p := range s.Phases {
		at := "phases[" + strconv.Itoa(i) + "]"
		if !finite(p.StartS) || !finite(p.RatePerS) {
			return fmt.Errorf("%s: start_s and rate_per_s must be finite", at)
		}
		if i == 0 && p.StartS != 0 {
			return fmt.Errorf("%s.start_s %v: the first phase must start at 0", at, p.StartS)
		}
		if i > 0 && p.StartS <= s.Phases[i-1].StartS {
			return fmt.Errorf("%s.start_s %v: phases must start in increasing order", at, p.StartS)
		}
		if p.StartS >= s.DurationS {
			return fmt.Errorf("%s.start_s %v: must be < duration_s %v", at, p.StartS, s.DurationS)
		}
		if p.RatePerS < 0 {
			return fmt.Errorf("%s.rate_per_s %v: must be >= 0", at, p.RatePerS)
		}
		expected += p.RatePerS * (s.phaseEndS(i) - p.StartS)
	}
	if expected > maxExpectedArrivals {
		return fmt.Errorf("phases: %.0f expected arrivals exceed the limit %d", expected, maxExpectedArrivals)
	}
	if len(s.Targets) == 0 {
		return errors.New("targets: empty")
	}
	if len(s.Targets) > math.MaxUint16 {
		return fmt.Errorf("targets: %d targets exceed %d", len(s.Targets), math.MaxUint16)
	}
	seen := map[string]bool{}
	sum := 0.0
	for i, t := range s.Targets {
		at := "targets[" + strconv.Itoa(i) + "]"
		if !idPattern.MatchString(t.GatewayID) {
			return fmt.Errorf("%s.gateway_id %q: want %s", at, t.GatewayID, idPattern)
		}
		if seen[t.GatewayID] {
			return fmt.Errorf("%s.gateway_id %q: duplicate", at, t.GatewayID)
		}
		seen[t.GatewayID] = true
		host, port, err := net.SplitHostPort(t.Addr)
		if err != nil || host == "" {
			return fmt.Errorf("%s.addr %q: want ip:port", at, t.Addr)
		}
		if n, err := strconv.Atoi(port); err != nil || n < 1 || n > 65535 {
			return fmt.Errorf("%s.addr %q: invalid port", at, t.Addr)
		}
		if !finite(t.Share) || t.Share <= 0 || t.Share > 1 {
			return fmt.Errorf("%s.share %v: want 0 < share <= 1", at, t.Share)
		}
		sum += t.Share
	}
	if math.Abs(sum-1) > shareSumTolerance {
		return fmt.Errorf("targets: shares sum to %v, want 1 (tolerance %g)", sum, shareSumTolerance)
	}
	if !hostPattern.MatchString(s.HostHeader) {
		return fmt.Errorf("host_header %q: want a host name (optionally :port)", s.HostHeader)
	}
	if s.MaxInflight < 1 {
		return fmt.Errorf("max_inflight %d: must be >= 1", s.MaxInflight)
	}
	if !path.IsAbs(s.OutDir) {
		return fmt.Errorf("out_dir %q: must be an absolute path", s.OutDir)
	}
	return nil
}

// phaseEndS is the end of phase i: the next phase's start, or duration_s for the last phase.
func (s *Spec) phaseEndS(i int) float64 {
	if i+1 < len(s.Phases) {
		return s.Phases[i+1].StartS
	}
	return s.DurationS
}
