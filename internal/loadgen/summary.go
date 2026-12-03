package loadgen

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strconv"
)

// SummaryFormat names the loadgen_summary.json layout.
const SummaryFormat = "graybench-loadgen-summary v1"

// Output file names in out_dir.
const (
	RequestsFile = "requests.jsonl.gz"
	SummaryFile  = "loadgen_summary.json"
)

// Summary is loadgen_summary.json. Rates count sent requests (not client_overload) by t_send_us − t0_us.
type Summary struct {
	Format                string           `json:"format"`
	Version               string           `json:"version"`
	RunID                 string           `json:"run_id"`
	Scenario              string           `json:"scenario"`
	Seed                  uint64           `json:"seed"`
	SpecSHA256            string           `json:"spec_sha256"`
	ClassesHash           string           `json:"classes_hash"`
	ClassesSchemaVersion  int              `json:"classes_schema_version"`
	ScheduleHash          string           `json:"schedule_hash"`
	T0Us                  LoadgenMonoUs    `json:"t0_us"`
	Complete              bool             `json:"complete"`
	Scheduled             int              `json:"scheduled"`
	Dispatched            int              `json:"dispatched"`
	Sent                  int              `json:"sent"`
	DroppedClientOverload int              `json:"dropped_client_overload"`
	CountsByStatus        map[string]int   `json:"counts_by_status"`
	CountsByErr           map[string]int   `json:"counts_by_err"`
	Phases                []WindowSummary  `json:"phases"`
	MeasuredWindow        WindowSummary    `json:"measured_window"`
	Gateways              []GatewaySummary `json:"gateways"`
	// Send lag = t_send_us − (t0_us + scheduled offset) over dispatched arrivals (LoadgenMonoUs; how late the
	// dispatcher started each request). Reported only: no run-validity threshold yet (set later from pilot data).
	SendLagP50Us        int64 `json:"send_lag_p50_us"`
	SendLagP99Us        int64 `json:"send_lag_p99_us"`
	SendLagMaxUs        int64 `json:"send_lag_max_us"`
	MaxInflight         int   `json:"max_inflight"`
	MaxInflightObserved int64 `json:"max_inflight_observed"`
}

// WindowSummary is the achieved rate over [start_s, end_s) of the run.
type WindowSummary struct {
	StartS           float64 `json:"start_s"`
	EndS             float64 `json:"end_s"`
	TargetRatePerS   float64 `json:"target_rate_per_s"`
	Scheduled        int     `json:"scheduled"`
	Sent             int     `json:"sent"`
	AchievedRatePerS float64 `json:"achieved_rate_per_s"`
}

// GatewaySummary is the achieved rate of one target over the whole run.
type GatewaySummary struct {
	GatewayID        string  `json:"gateway_id"`
	Share            float64 `json:"share"`
	Scheduled        int     `json:"scheduled"`
	Sent             int     `json:"sent"`
	AchievedRatePerS float64 `json:"achieved_rate_per_s"`
}

// SummaryInput is everything Summarize needs besides the run result.
type SummaryInput struct {
	Version              string
	Spec                 *Spec
	SpecBytes            []byte
	ClassesHash          string
	ClassesSchemaVersion int
	Schedule             *Schedule
}

func inWindow(offUs int64, startS, endS float64) bool {
	return offUs >= int64(math.Floor(startS*1e6)) && offUs < int64(math.Floor(endS*1e6))
}

// Summarize computes loadgen_summary.json from a run.
func Summarize(in SummaryInput, res *Result) *Summary {
	spec, sched := in.Spec, in.Schedule
	sum := sha256.Sum256(in.SpecBytes)
	s := &Summary{
		Format: SummaryFormat, Version: in.Version, RunID: spec.RunID, Scenario: spec.Scenario, Seed: spec.Seed,
		SpecSHA256: hex.EncodeToString(sum[:]), ClassesHash: in.ClassesHash, ClassesSchemaVersion: in.ClassesSchemaVersion,
		ScheduleHash: sched.Hash, T0Us: res.T0Us, Complete: res.Complete, Scheduled: len(sched.Arrivals),
		Dispatched: len(res.Records), CountsByStatus: map[string]int{}, CountsByErr: map[string]int{},
		MaxInflight: spec.MaxInflight, MaxInflightObserved: res.MaxInflightObserved,
	}
	windows := make([]WindowSummary, len(spec.Phases))
	for j, p := range spec.Phases {
		windows[j] = WindowSummary{StartS: p.StartS, EndS: spec.phaseEndS(j), TargetRatePerS: p.RatePerS}
	}
	measured := WindowSummary{StartS: spec.WarmupS, EndS: spec.DurationS}
	gws := make([]GatewaySummary, len(spec.Targets))
	for g, t := range spec.Targets {
		gws[g] = GatewaySummary{GatewayID: t.GatewayID, Share: t.Share}
	}
	countIn := func(w *WindowSummary, offUs int64, sent bool) {
		if inWindow(offUs, w.StartS, w.EndS) {
			if sent {
				w.Sent++
			} else {
				w.Scheduled++
			}
		}
	}
	for _, a := range sched.Arrivals {
		for j := range windows {
			countIn(&windows[j], a.OffsetUs, false)
		}
		countIn(&measured, a.OffsetUs, false)
		gws[a.Gateway].Scheduled++
	}
	gwIndex := map[string]int{}
	for g, t := range spec.Targets {
		gwIndex[t.GatewayID] = g
	}
	for _, r := range res.Records {
		if r.Err == ErrClientOverload {
			s.DroppedClientOverload++
			s.CountsByErr[r.Err]++
			continue
		}
		s.Sent++
		s.CountsByStatus[strconv.Itoa(r.Status)]++
		if r.Err != "" {
			s.CountsByErr[r.Err]++
		}
		off := int64(r.TSendUs - res.T0Us)
		for j := range windows {
			countIn(&windows[j], off, true)
		}
		countIn(&measured, off, true)
		gws[gwIndex[r.Gateway]].Sent++
	}
	for j := range windows {
		windows[j].AchievedRatePerS = rate(windows[j].Sent, windows[j].EndS-windows[j].StartS)
	}
	measured.AchievedRatePerS = rate(measured.Sent, measured.EndS-measured.StartS)
	measured.TargetRatePerS = expectedCount(spec, measured.StartS, measured.EndS) / (measured.EndS - measured.StartS)
	for g := range gws {
		gws[g].AchievedRatePerS = rate(gws[g].Sent, spec.DurationS)
	}
	s.Phases, s.MeasuredWindow, s.Gateways = windows, measured, gws
	s.SendLagP50Us, s.SendLagP99Us, s.SendLagMaxUs = lagQuantiles(res.LagUs)
	return s
}

func rate(n int, lengthS float64) float64 {
	if lengthS <= 0 {
		return 0
	}
	return float64(n) / lengthS
}

// expectedCount is ∫ rate(t) dt over [a, b).
func expectedCount(spec *Spec, a, b float64) float64 {
	total := 0.0
	for j, p := range spec.Phases {
		lo, hi := math.Max(a, p.StartS), math.Min(b, spec.phaseEndS(j))
		if hi > lo {
			total += p.RatePerS * (hi - lo)
		}
	}
	return total
}

// lagQuantiles returns the p50, p99 (nearest rank) and maximum of lag; zeros for no arrivals.
func lagQuantiles(lag []int64) (p50, p99, maxLag int64) {
	if len(lag) == 0 {
		return 0, 0, 0
	}
	s := slices.Clone(lag)
	slices.Sort(s)
	q := func(p float64) int64 { return s[int(math.Ceil(p*float64(len(s))))-1] }
	return q(0.50), q(0.99), s[len(s)-1]
}

// OutputFiles are the two result files of a run, opened before the run starts so that an unwritable out_dir fails
// early. They are written as "<name>.tmp" and renamed into place by Commit.
type OutputFiles struct {
	dir      string
	requests *os.File
	summary  *os.File
}

// CreateOutputFiles creates out_dir if needed and refuses to overwrite existing result files.
func CreateOutputFiles(dir string) (*OutputFiles, error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, fmt.Errorf("out_dir: %w", err)
	}
	for _, name := range []string{RequestsFile, SummaryFile} {
		if _, err := os.Lstat(filepath.Join(dir, name)); err == nil {
			return nil, fmt.Errorf("out_dir: %s already exists; refusing to overwrite", name)
		} else if !errors.Is(err, os.ErrNotExist) {
			return nil, fmt.Errorf("out_dir: %w", err)
		}
	}
	create := func(name string) (*os.File, error) {
		return os.OpenFile(filepath.Join(dir, name+".tmp"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	}
	req, err := create(RequestsFile)
	if err != nil {
		return nil, fmt.Errorf("out_dir: %w", err)
	}
	sum, err := create(SummaryFile)
	if err != nil {
		_ = req.Close()
		_ = os.Remove(req.Name())
		return nil, fmt.Errorf("out_dir: %w", err)
	}
	return &OutputFiles{dir: dir, requests: req, summary: sum}, nil
}

// Commit writes the records and the summary, syncs both files and renames them into place (requests first, so a
// summary never exists without its requests file).
func (o *OutputFiles) Commit(records []Record, summary *Summary) error {
	if err := WriteJSONL(o.requests, records); err != nil {
		return err
	}
	b, err := json.MarshalIndent(summary, "", "  ")
	if err != nil {
		return fmt.Errorf("summary: %w", err)
	}
	if _, err := o.summary.Write(append(b, '\n')); err != nil {
		return fmt.Errorf("summary: %w", err)
	}
	for _, f := range []*os.File{o.requests, o.summary} {
		if err := f.Sync(); err != nil {
			return fmt.Errorf("out_dir: %w", err)
		}
		if err := f.Close(); err != nil {
			return fmt.Errorf("out_dir: %w", err)
		}
	}
	if err := os.Rename(o.requests.Name(), filepath.Join(o.dir, RequestsFile)); err != nil {
		return fmt.Errorf("out_dir: %w", err)
	}
	if err := os.Rename(o.summary.Name(), filepath.Join(o.dir, SummaryFile)); err != nil {
		return fmt.Errorf("out_dir: %w", err)
	}
	return nil
}

// Abort closes and removes the temporary files.
func (o *OutputFiles) Abort() {
	for _, f := range []*os.File{o.requests, o.summary} {
		_ = f.Close()
		_ = os.Remove(f.Name())
	}
}
