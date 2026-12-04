package faultd

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"strconv"
	"strings"
	"sync"
	"time"

	"graybench/internal/feedback"
)

// MaxDurationMs is the safety cap for every fault.
const MaxDurationMs int64 = 30 * 60 * 1000

// Status describes a fault instance.
type Status struct {
	Running   bool           `json:"running"`
	Fault     string         `json:"fault"`
	Effective map[string]any `json:"effective,omitempty"`
	StartedAt time.Time      `json:"started_at,omitempty"`
}

// Fault is the lifecycle interface implemented by every fault.
type Fault interface {
	Start(params map[string]any, rampMs, maxDurationMs int64) error
	Stop() error
	Status() Status
}

// CgroupReader reads live CPU and memory cgroup limits.
type CgroupReader interface {
	CPULimit() (quotaUs, periodUs int64, unlimited bool, err error)
	MemoryLimitBytes() (int64, error)
	MemoryCurrentBytes() (int64, error)
}

// LinuxCgroup reads cgroup v2 files.
type LinuxCgroup struct {
	Root string
}

// CPULimit reads cpu.max.
func (c LinuxCgroup) CPULimit() (int64, int64, bool, error) {
	root := c.Root
	if root == "" {
		root = "/sys/fs/cgroup"
	}
	b, err := os.ReadFile(filepath.Join(root, "cpu.max"))
	if err != nil {
		return 0, 0, false, err
	}
	fields := strings.Fields(string(b))
	if len(fields) != 2 {
		return 0, 0, false, fmt.Errorf("cgroup cpu.max: malformed %q", strings.TrimSpace(string(b)))
	}
	if fields[0] == "max" {
		return 0, 0, true, nil
	}
	quota, err := strconv.ParseInt(fields[0], 10, 64)
	if err != nil {
		return 0, 0, false, err
	}
	period, err := strconv.ParseInt(fields[1], 10, 64)
	if err != nil {
		return 0, 0, false, err
	}
	return quota, period, false, nil
}

// MemoryLimitBytes reads memory.max.
func (c LinuxCgroup) MemoryLimitBytes() (int64, error) {
	return readCgroupInt(c.Root, "memory.max")
}

// MemoryCurrentBytes reads memory.current.
func (c LinuxCgroup) MemoryCurrentBytes() (int64, error) {
	return readCgroupInt(c.Root, "memory.current")
}

func readCgroupInt(root, name string) (int64, error) {
	if root == "" {
		root = "/sys/fs/cgroup"
	}
	b, err := os.ReadFile(filepath.Join(root, name))
	if err != nil {
		return 0, err
	}
	s := strings.TrimSpace(string(b))
	if s == "max" {
		return 0, errors.New("cgroup memory.max is unlimited")
	}
	return strconv.ParseInt(s, 10, 64)
}

// Tx is a held database transaction.
type Tx interface {
	Commit(context.Context) error
	Rollback(context.Context) error
}

// Pool acquires database transactions.
type Pool interface {
	Begin(context.Context) (Tx, error)
}

// Cache is the pod-local cache narrow interface used by F-CACHE.
type Cache interface {
	SetEnabled(bool)
	Flush()
}

// ExportLocker exposes the existing export mutex.
type ExportLocker interface {
	Lock()
	Unlock()
}

// Clock supplies the pod monotonic timestamp for fault records.
type Clock interface {
	NowUs() feedback.PodMonoUs
}

// RealClock is a wall-independent adapter placeholder for tests only.
type RealClock struct{}

// NowUs supplies a PodMonoUs-compatible timestamp.
func (RealClock) NowUs() feedback.PodMonoUs {
	return feedback.PodMonoUs(time.Now().UnixNano() / 1000)
}

// FaultLogger writes JSONL fault events.
type FaultLogger struct {
	mu      sync.Mutex
	file    *os.File
	encoder *json.Encoder
	dataDir string
	runID   string
	podUID  string
	clock   Clock
}

// FaultLogRecord is one JSONL fault event.
type FaultLogRecord struct {
	Fault     string             `json:"fault"`
	Phase     string             `json:"phase"`
	Params    map[string]any     `json:"params"`
	Effective map[string]any     `json:"effective,omitempty"`
	TPodUs    feedback.PodMonoUs `json:"t_pod_us"`
	Wall      string             `json:"wall"`
}

// NewFaultLogger creates a fault logger for the initial run.
func NewFaultLogger(dataDir, runID, podUID string, clock Clock) (*FaultLogger, error) {
	l := &FaultLogger{dataDir: dataDir, runID: runID, podUID: podUID, clock: clock}
	if runID == "none" {
		return l, nil
	}
	if err := l.open(runID); err != nil {
		return nil, err
	}
	return l, nil
}

func safePart(v string) bool {
	return v != "" && v != "." && v != ".." && !filepath.IsAbs(v) && filepath.Base(v) == v &&
		!strings.ContainsAny(v, "/\\\x00")
}

func (l *FaultLogger) open(runID string) error {
	if l.dataDir == "" || !safePart(runID) || runID == "none" || !safePart(l.podUID) {
		return errors.New("fault log: invalid data-dir, run_id or pod uid")
	}
	runDir := filepath.Join(l.dataDir, runID)
	if err := os.MkdirAll(runDir, 0o750); err != nil {
		return err
	}
	path := filepath.Join(runDir, "faults-"+l.podUID+".jsonl")
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600)
	if err != nil {
		return err
	}
	l.file = file
	l.encoder = json.NewEncoder(file)
	l.encoder.SetEscapeHTML(false)
	l.runID = runID
	return nil
}

// Log appends one fault event.
func (l *FaultLogger) Log(fault, phase string, params, effective map[string]any) error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.encoder == nil {
		return nil
	}
	return l.encoder.Encode(FaultLogRecord{
		Fault: fault, Phase: phase, Params: params, Effective: effective,
		TPodUs: l.clock.NowUs(), Wall: time.Now().UTC().Format(time.RFC3339Nano),
	})
}

// SwitchRun closes and reopens the fault log at a new run directory.
func (l *FaultLogger) SwitchRun(runID string) error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.file != nil {
		if err := l.file.Sync(); err != nil {
			return err
		}
		if err := l.file.Close(); err != nil {
			return err
		}
	}
	l.file = nil
	l.encoder = nil
	return l.open(runID)
}

// Close flushes and closes the fault log.
func (l *FaultLogger) Close() error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.file == nil {
		return nil
	}
	err := l.file.Sync()
	closeErr := l.file.Close()
	l.file = nil
	l.encoder = nil
	if err != nil {
		return err
	}
	return closeErr
}

type baseFault struct {
	id        string
	mu        sync.Mutex
	running   bool
	effective map[string]any
	started   time.Time
	cancel    context.CancelFunc
	done      chan struct{}
	logger    *FaultLogger
	restore   func() error
}

func (b *baseFault) Status() Status {
	b.mu.Lock()
	defer b.mu.Unlock()
	return Status{Running: b.running, Fault: b.id, Effective: b.effective, StartedAt: b.started}
}

func (b *baseFault) Stop() error {
	b.mu.Lock()
	if !b.running {
		b.mu.Unlock()
		return nil
	}
	b.running = false
	cancel := b.cancel
	done := b.done
	b.cancel = nil
	restore := b.restore
	b.mu.Unlock()
	if cancel != nil {
		cancel()
	}
	if done != nil {
		<-done
	}
	if restore != nil {
		if err := restore(); err != nil {
			return err
		}
	}
	return b.logger.Log(b.id, "stop", map[string]any{}, b.effectiveSnapshot())
}

func (b *baseFault) effectiveSnapshot() map[string]any {
	b.mu.Lock()
	defer b.mu.Unlock()
	out := make(map[string]any, len(b.effective))
	for k, v := range b.effective {
		out[k] = v
	}
	return out
}

func validateDuration(rampMs, maxDurationMs int64) error {
	if rampMs < 0 {
		return errors.New("ramp_ms must be >= 0")
	}
	if maxDurationMs <= 0 {
		return errors.New("max_duration_ms is required")
	}
	if maxDurationMs > MaxDurationMs {
		return errors.New("max_duration_ms exceeds 30 minutes")
	}
	return nil
}

func logRamp(logger *FaultLogger, id string, params, effective map[string]any, rampMs int64) {
	if rampMs < 1 {
		rampMs = 300
	}
	go func() {
		for step := int64(1); step <= 3; step++ {
			time.Sleep(time.Duration(rampMs/3) * time.Millisecond)
			_ = logger.Log(id, "ramp_step", params, map[string]any{
				"step": step, "effective": effective,
			})
		}
	}()
}

// CPUFault burns CPU goroutines according to the cgroup limit.
type CPUFault struct {
	*baseFault
	cgroup CgroupReader
}

// Start starts F-CPU with a bounded ramp.
func (f *CPUFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	quota, period, unlimited, err := f.cgroup.CPULimit()
	if err != nil {
		f.mu.Unlock()
		return err
	}
	if unlimited {
		f.mu.Unlock()
		return errors.New("F-CPU refuses unlimited CPU cgroup")
	}
	limit := (quota + period - 1) / period
	if limit < 1 {
		limit = 1
	}
	k := (2*quota + period - 1) / period
	if k < 1 {
		k = 1
	}
	effective := map[string]any{"k": k, "cpu_limit": limit}
	f.effective = effective
	f.running = true
	ctx, cancel := context.WithCancel(context.Background())
	f.cancel = cancel
	done := make(chan struct{})
	f.done = done
	previous := runtime.GOMAXPROCS(int(limit))
	f.started = time.Now()
	f.mu.Unlock()

	if err := f.logger.Log(f.id, "start", params, effective); err != nil {
		return err
	}
	go func() {
		defer close(done)
		var wg sync.WaitGroup
		if rampMs == 0 {
			for i := int64(0); i < k; i++ {
				wg.Add(1)
				go func() {
					defer wg.Done()
					for ctx.Err() == nil {
						runtime.Gosched()
					}
				}()
			}
		} else {
			steps := k
			if steps > 100 {
				steps = 100
			}
			interval := time.Duration(rampMs) * time.Millisecond / time.Duration(steps)
			started := int64(0)
			for step := int64(1); step <= steps && ctx.Err() == nil; step++ {
				time.Sleep(interval)
				target := k * step / steps
				for started < target {
					wg.Add(1)
					go func() {
						defer wg.Done()
						for ctx.Err() == nil {
							runtime.Gosched()
						}
					}()
					started++
				}
				_ = f.logger.Log(f.id, "ramp_step", params, map[string]any{"k": started})
			}
		}
		<-ctx.Done()
		wg.Wait()
	}()
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	f.restore = func() error { runtime.GOMAXPROCS(previous); return nil }
	return nil
}

// Stop restores CPU settings.
func (f *CPUFault) Stop() error { return f.stop(false) }

func (f *CPUFault) stop(auto bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	cancel := f.cancel
	done := f.done
	restore := f.restore
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if cancel != nil {
		cancel()
	}
	if done != nil {
		<-done
	}
	if restore != nil {
		_ = restore()
	}
	phase := "stop"
	if auto {
		phase = "auto_stop"
	}
	return f.logger.Log(f.id, phase, map[string]any{}, effective)
}

func (b *baseFault) effectiveSnapshotLocked() map[string]any {
	out := make(map[string]any, len(b.effective))
	for k, v := range b.effective {
		out[k] = v
	}
	return out
}

var errRunning = errors.New("fault is already running")

func newBase(id string, logger *FaultLogger) *baseFault {
	return &baseFault{id: id, logger: logger, effective: map[string]any{}}
}

// NewCPUFault creates F-CPU.
func NewCPUFault(id string, logger *FaultLogger, cgroup CgroupReader) Fault {
	return &CPUFault{baseFault: newBase(id, logger), cgroup: cgroup}
}

// NewPoolFault creates F-POOL.
func NewPoolFault(id string, logger *FaultLogger, pool Pool) Fault {
	return &PoolFault{baseFault: newBase(id, logger), pool: pool}
}

// NewLockFault creates F-LOCK.
func NewLockFault(id string, logger *FaultLogger, locker ExportLocker) Fault {
	return &LockFault{baseFault: newBase(id, logger), locker: locker}
}

// NewDepFault creates F-DEP.
func NewDepFault(id string, logger *FaultLogger, client HTTPDoer, apiURL, proxy string) Fault {
	return &DepFault{baseFault: newBase(id, logger), client: client, apiURL: apiURL, proxy: proxy}
}

// NewCacheFault creates F-CACHE.
func NewCacheFault(id string, logger *FaultLogger, cache Cache) Fault {
	return &CacheFault{baseFault: newBase(id, logger), cache: cache}
}

// NewMemFault creates F-MEM.
func NewMemFault(id string, logger *FaultLogger, cgroup CgroupReader) Fault {
	return &MemFault{baseFault: newBase(id, logger), cgroup: cgroup}
}

// PoolFault holds database transactions.
type PoolFault struct {
	*baseFault
	pool Pool
}

// Start starts F-POOL.
func (f *PoolFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	n := int64(6)
	txs := make([]Tx, 0, n)
	ctx, cancel := context.WithCancel(context.Background())
	acquireInterval := time.Duration(rampMs) * time.Millisecond / time.Duration(n)
	if rampMs < 1 {
		acquireInterval = 300 * time.Millisecond / time.Duration(n)
	}
	for i := int64(0); i < n; i++ {
		if i > 0 {
			time.Sleep(acquireInterval)
		}
		tx, err := f.pool.Begin(ctx)
		if err != nil {
			cancel()
			for _, held := range txs {
				_ = held.Rollback(context.Background())
			}
			f.mu.Unlock()
			return err
		}
		txs = append(txs, tx)
	}
	f.running = true
	f.cancel = cancel
	f.done = make(chan struct{})
	close(f.done)
	f.effective = map[string]any{"N": n}
	f.started = time.Now()
	f.restore = func() error {
		for _, tx := range txs {
			if err := tx.Rollback(context.Background()); err != nil {
				return err
			}
		}
		return nil
	}
	f.mu.Unlock()
	if err := f.logger.Log(f.id, "start", params, f.effectiveSnapshot()); err != nil {
		return err
	}
	logRamp(f.logger, f.id, params, f.effectiveSnapshot(), rampMs)
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	return nil
}

// Stop releases every held transaction.
func (f *PoolFault) Stop() error { return f.stop(false) }
func (f *PoolFault) stop(auto bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	restore := f.restore
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if restore != nil {
		if err := restore(); err != nil {
			return err
		}
	}
	phase := "stop"
	if auto {
		phase = "auto_stop"
	}
	return f.logger.Log(f.id, phase, map[string]any{}, effective)
}

// LockFault holds the export mutex on a duty cycle.
type LockFault struct {
	*baseFault
	locker ExportLocker
}

// Start starts F-LOCK.
func (f *LockFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	ctx, cancel := context.WithCancel(context.Background())
	f.running = true
	f.cancel = cancel
	done := make(chan struct{})
	f.done = done
	f.effective = map[string]any{"period_ms": 100, "hold_ms": 75}
	f.started = time.Now()
	f.restore = func() error { return nil }
	f.mu.Unlock()
	if err := f.logger.Log(f.id, "start", params, f.effectiveSnapshot()); err != nil {
		return err
	}
	logRamp(f.logger, f.id, params, f.effectiveSnapshot(), rampMs)
	go func() {
		defer close(done)
		ticker := time.NewTicker(100 * time.Millisecond)
		defer ticker.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				f.locker.Lock()
				timer := time.NewTimer(75 * time.Millisecond)
				select {
				case <-ctx.Done():
					timer.Stop()
					f.locker.Unlock()
					return
				case <-timer.C:
					f.locker.Unlock()
				}
			}
		}
	}()
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	return nil
}

// Stop releases F-LOCK.
func (f *LockFault) Stop() error { return f.stop(false) }
func (f *LockFault) stop(auto bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	cancel := f.cancel
	done := f.done
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if cancel != nil {
		cancel()
	}
	if done != nil {
		<-done
	}
	phase := "stop"
	if auto {
		phase = "auto_stop"
	}
	return f.logger.Log(f.id, phase, map[string]any{}, effective)
}

// HTTPDoer performs Toxiproxy API calls.
type HTTPDoer interface {
	Do(*http.Request) (*http.Response, error)
}

// DepFault adds a Toxiproxy latency toxic.
type DepFault struct {
	*baseFault
	client HTTPDoer
	apiURL string
	proxy  string
}

// Start starts F-DEP.
func (f *DepFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	base, ok := params["base_delay_ms"].(float64)
	if !ok {
		f.mu.Unlock()
		return errors.New("F-DEP requires params.base_delay_ms")
	}
	latency := int64(base * 3)
	body, _ := json.Marshal(map[string]any{
		"name": "latency_upstream", "type": "latency", "stream": "upstream",
		"toxicity": 1.0, "attributes": map[string]any{"latency": latency, "jitter": 0},
	})
	ctx, cancel := context.WithCancel(context.Background())
	req, err := http.NewRequestWithContext(ctx, http.MethodPost,
		f.apiURL+"/proxies/"+f.proxy+"/toxics", strings.NewReader(string(body)))
	if err != nil {
		cancel()
		f.mu.Unlock()
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := f.client.Do(req)
	if err != nil {
		cancel()
		f.mu.Unlock()
		return err
	}
	_, _ = io.Copy(io.Discard, resp.Body)
	_ = resp.Body.Close()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		cancel()
		f.mu.Unlock()
		return fmt.Errorf("toxiproxy add toxic: HTTP %d", resp.StatusCode)
	}
	f.running = true
	f.cancel = cancel
	done := make(chan struct{})
	f.done = done
	close(done)
	f.effective = map[string]any{"latency_ms": latency, "jitter_ms": int64(0), "stream": "upstream"}
	f.started = time.Now()
	f.restore = func() error {
		req, err := http.NewRequestWithContext(context.Background(), http.MethodDelete,
			f.apiURL+"/proxies/"+f.proxy+"/toxics/latency_upstream", nil)
		if err != nil {
			return err
		}
		resp, err := f.client.Do(req)
		if err != nil {
			return err
		}
		_, _ = io.Copy(io.Discard, resp.Body)
		_ = resp.Body.Close()
		if resp.StatusCode != http.StatusOK && resp.StatusCode != http.StatusNotFound {
			statusReq, statusErr := http.NewRequestWithContext(context.Background(), http.MethodGet,
				f.apiURL+"/proxies/"+f.proxy+"/toxics", nil)
			if statusErr != nil {
				return fmt.Errorf("toxiproxy remove toxic: HTTP %d", resp.StatusCode)
			}
			statusResp, statusErr := f.client.Do(statusReq)
			if statusErr != nil {
				return statusErr
			}
			body, readErr := io.ReadAll(statusResp.Body)
			_ = statusResp.Body.Close()
			if readErr != nil {
				return readErr
			}
			if statusResp.StatusCode == http.StatusOK && !strings.Contains(string(body), "latency_upstream") {
				return nil
			}
			return fmt.Errorf("toxiproxy remove toxic: HTTP %d", resp.StatusCode)
		}
		return nil
	}
	f.mu.Unlock()
	if err := f.logger.Log(f.id, "start", params, f.effectiveSnapshot()); err != nil {
		return err
	}
	logRamp(f.logger, f.id, params, f.effectiveSnapshot(), rampMs)
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	return nil
}

// Stop removes F-DEP's toxic.
func (f *DepFault) Stop() error { return f.stop(false) }
func (f *DepFault) stop(auto bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	restore := f.restore
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if restore != nil {
		if err := restore(); err != nil {
			return err
		}
	}
	phase := "stop"
	if auto {
		phase = "auto_stop"
	}
	return f.logger.Log(f.id, phase, map[string]any{}, effective)
}

// CacheFault disables and flushes the read cache.
type CacheFault struct {
	*baseFault
	cache Cache
}

// Start starts F-CACHE.
func (f *CacheFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	f.cache.SetEnabled(false)
	f.cache.Flush()
	f.running = true
	f.effective = map[string]any{"cache_on": false}
	f.started = time.Now()
	f.restore = func() error { f.cache.SetEnabled(true); f.cache.Flush(); return nil }
	f.mu.Unlock()
	if err := f.logger.Log(f.id, "start", params, f.effectiveSnapshot()); err != nil {
		return err
	}
	logRamp(f.logger, f.id, params, f.effectiveSnapshot(), rampMs)
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	return nil
}

// Stop restores F-CACHE.
func (f *CacheFault) Stop() error { return f.stop(false) }
func (f *CacheFault) stop(_ bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	restore := f.restore
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if restore != nil {
		_ = restore()
	}
	return f.logger.Log(f.id, mapPhase(false), map[string]any{}, effective)
}

func mapPhase(auto bool) string {
	if auto {
		return "auto_stop"
	}
	return "stop"
}

// MemFault allocates memory up to 90 percent of the cgroup limit.
type MemFault struct {
	*baseFault
	cgroup   CgroupReader
	muChunks sync.Mutex
	chunks   [][]byte
}

// Start starts F-MEM.
func (f *MemFault) Start(params map[string]any, rampMs, maxDurationMs int64) error {
	f.mu.Lock()
	if f.running {
		f.mu.Unlock()
		return errRunning
	}
	if err := validateDuration(rampMs, maxDurationMs); err != nil {
		f.mu.Unlock()
		return err
	}
	limit, err := f.cgroup.MemoryLimitBytes()
	if err != nil {
		f.mu.Unlock()
		return err
	}
	current, err := f.cgroup.MemoryCurrentBytes()
	if err != nil {
		f.mu.Unlock()
		return err
	}
	target := limit * 90 / 100
	const chunkSize = 1 << 20
	f.muChunks.Lock()
	f.chunks = nil
	for current+chunkSize <= target {
		chunk := make([]byte, chunkSize)
		for i := 0; i < len(chunk); i += 4096 {
			chunk[i] = 1
		}
		f.chunks = append(f.chunks, chunk)
		current += chunkSize
	}
	f.muChunks.Unlock()
	f.running = true
	f.effective = map[string]any{"memory_limit_bytes": limit, "target_bytes": target,
		"allocated_bytes": int64(len(f.chunks) * chunkSize)}
	f.started = time.Now()
	f.restore = func() error {
		f.muChunks.Lock()
		f.chunks = nil
		f.muChunks.Unlock()
		debug.FreeOSMemory()
		return nil
	}
	f.mu.Unlock()
	if err := f.logger.Log(f.id, "start", params, f.effectiveSnapshot()); err != nil {
		return err
	}
	logRamp(f.logger, f.id, params, f.effectiveSnapshot(), rampMs)
	go func() {
		time.Sleep(time.Duration(maxDurationMs) * time.Millisecond)
		if f.Status().Running {
			_ = f.stop(true)
		}
	}()
	return nil
}

// Stop frees F-MEM allocations.
func (f *MemFault) Stop() error { return f.stop(false) }
func (f *MemFault) stop(auto bool) error {
	f.mu.Lock()
	if !f.running {
		f.mu.Unlock()
		return nil
	}
	f.running = false
	restore := f.restore
	effective := f.effectiveSnapshotLocked()
	f.mu.Unlock()
	if restore != nil {
		_ = restore()
	}
	phase := "stop"
	if auto {
		phase = "auto_stop"
	}
	return f.logger.Log(f.id, phase, map[string]any{}, effective)
}
