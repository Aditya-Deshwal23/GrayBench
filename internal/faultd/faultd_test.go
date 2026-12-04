package faultd

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"graybench/internal/feedback"
)

type fakeClock struct{ n atomic.Int64 }

func (c *fakeClock) NowUs() feedback.PodMonoUs { return feedback.PodMonoUs(c.n.Add(1)) }

type fakeCgroup struct {
	quota, period, limit, current int64
	unlimited                     bool
}

func (c fakeCgroup) CPULimit() (int64, int64, bool, error) {
	return c.quota, c.period, c.unlimited, nil
}
func (c fakeCgroup) MemoryLimitBytes() (int64, error)   { return c.limit, nil }
func (c fakeCgroup) MemoryCurrentBytes() (int64, error) { return c.current, nil }

func TestCPUFaultCgroupK(t *testing.T) {
	for _, tc := range []struct {
		name          string
		quota, period int64
		unlimited     bool
		want          int64
		wantErr       bool
	}{
		{"0.4", 400000, 1000000, false, 1, false},
		{"1.0", 1000000, 1000000, false, 2, false},
		{"1.5", 1500000, 1000000, false, 3, false},
		{"unlimited", 0, 0, true, 0, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := t.TempDir()
			logger, err := NewFaultLogger(dir, "run-1", "pod-1", &fakeClock{})
			if err != nil {
				t.Fatal(err)
			}
			f := NewCPUFault("F-CPU", logger, fakeCgroup{quota: tc.quota, period: tc.period, unlimited: tc.unlimited})
			err = f.Start(map[string]any{}, 0, 100)
			if tc.wantErr {
				if err == nil {
					t.Fatal("want unlimited error")
				}
				return
			}
			if err != nil {
				t.Fatal(err)
			}
			if got := f.Status().Effective["k"].(int64); got != tc.want {
				t.Fatalf("k=%d want %d", got, tc.want)
			}
			if err := f.Stop(); err != nil {
				t.Fatal(err)
			}
		})
	}
}

type fakeTx struct {
	commits   atomic.Int64
	rollbacks atomic.Int64
}

func (tx *fakeTx) Commit(context.Context) error   { tx.commits.Add(1); return nil }
func (tx *fakeTx) Rollback(context.Context) error { tx.rollbacks.Add(1); return nil }

type fakePool struct {
	mu  sync.Mutex
	txs []*fakeTx
}

func (p *fakePool) Begin(context.Context) (Tx, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	tx := &fakeTx{}
	p.txs = append(p.txs, tx)
	return tx, nil
}

func TestPoolFaultNoLeakAndStop(t *testing.T) {
	logger, _ := NewFaultLogger(t.TempDir(), "run-1", "pod-1", &fakeClock{})
	pool := &fakePool{}
	f := NewPoolFault("F-POOL", logger, pool)
	if err := f.Start(map[string]any{}, 300, 1000); err != nil {
		t.Fatal(err)
	}
	if len(pool.txs) != 6 {
		t.Fatalf("acquired %d tx want 6", len(pool.txs))
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
	for _, tx := range pool.txs {
		if tx.rollbacks.Load() != 1 {
			t.Fatalf("tx rollback count %d want 1", tx.rollbacks.Load())
		}
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
}

type fakeCache struct {
	enabled bool
	flushes int
}

func (c *fakeCache) SetEnabled(v bool) { c.enabled = v }
func (c *fakeCache) Flush()            { c.flushes++ }

func TestCacheFaultHealthyAfterStop(t *testing.T) {
	logger, _ := NewFaultLogger(t.TempDir(), "run-1", "pod-1", &fakeClock{})
	cache := &fakeCache{enabled: true}
	f := NewCacheFault("F-CACHE", logger, cache)
	if err := f.Start(map[string]any{}, 300, 1000); err != nil {
		t.Fatal(err)
	}
	if cache.enabled {
		t.Fatal("cache remained enabled")
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
	if !cache.enabled {
		t.Fatal("cache not restored")
	}
	if cache.flushes < 2 {
		t.Fatalf("flush count %d want >=2", cache.flushes)
	}
}

type fakeLocker struct{ locked atomic.Bool }

func (l *fakeLocker) Lock()   { l.locked.Store(true) }
func (l *fakeLocker) Unlock() { l.locked.Store(false) }

func TestLockFaultStop(t *testing.T) {
	logger, _ := NewFaultLogger(t.TempDir(), "run-1", "pod-1", &fakeClock{})
	locker := &fakeLocker{}
	f := NewLockFault("F-LOCK", logger, locker)
	if err := f.Start(map[string]any{}, 300, 1000); err != nil {
		t.Fatal(err)
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
	if locker.locked.Load() {
		t.Fatal("lock remained held after stop")
	}
}

func TestMemFaultNeverExceedsTarget(t *testing.T) {
	logger, _ := NewFaultLogger(t.TempDir(), "run-1", "pod-1", &fakeClock{})
	f := NewMemFault("F-MEM", logger, fakeCgroup{limit: 10 << 20, current: 1 << 20})
	if err := f.Start(map[string]any{}, 300, 1000); err != nil {
		t.Fatal(err)
	}
	e := f.Status().Effective
	target := e["target_bytes"].(int64)
	allocated := e["allocated_bytes"].(int64)
	if allocated > target {
		t.Fatalf("allocated %d target %d", allocated, target)
	}
	if target != 9<<20 {
		t.Fatalf("target %d want %d", target, 9<<20)
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
}

type fakeHTTP struct {
	mu      sync.Mutex
	posts   int
	deletes int
}

func (h *fakeHTTP) Do(req *http.Request) (*http.Response, error) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if req.Method == http.MethodPost {
		h.posts++
	} else {
		h.deletes++
	}
	return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader("{}"))}, nil
}

func TestDepFaultToxicStartStop(t *testing.T) {
	logger, _ := NewFaultLogger(t.TempDir(), "run-1", "pod-1", &fakeClock{})
	httpFake := &fakeHTTP{}
	f := NewDepFault("F-DEP", logger, httpFake, "http://127.0.0.1:8474", "dep")
	if err := f.Start(map[string]any{"base_delay_ms": 257.0}, 300, 1000); err != nil {
		t.Fatal(err)
	}
	e := f.Status().Effective
	if e["latency_ms"].(int64) != 771 || e["jitter_ms"].(int64) != 0 || e["stream"] != "upstream" {
		t.Fatalf("effective=%v", e)
	}
	if err := f.Stop(); err != nil {
		t.Fatal(err)
	}
	if httpFake.posts != 1 || httpFake.deletes != 1 {
		t.Fatalf("toxic calls post=%d delete=%d", httpFake.posts, httpFake.deletes)
	}
}

type fakeFault struct{ running atomic.Bool }

func (f *fakeFault) Start(map[string]any, int64, int64) error {
	if f.running.Load() {
		return errRunning
	}
	f.running.Store(true)
	return nil
}
func (f *fakeFault) Stop() error    { f.running.Store(false); return nil }
func (f *fakeFault) Status() Status { return Status{Running: f.running.Load(), Fault: "fake"} }

func writeToken(t *testing.T) *string {
	t.Helper()
	p := filepath.Join(t.TempDir(), "token")
	if err := os.WriteFile(p, []byte("secret"), 0o600); err != nil {
		t.Fatal(err)
	}
	return &p
}

func TestAdminAuthAndStrictPaths(t *testing.T) {
	token := *writeToken(t)
	m, err := NewManager(token, t.TempDir(), "none", "pod-1", &fakeClock{}, nil)
	if err != nil {
		t.Fatal(err)
	}
	m.Register("F-CPU", &fakeFault{})
	h := m.Handler()
	req := httptest.NewRequest(http.MethodGet, "/v1/faults", nil)
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusUnauthorized {
		t.Fatalf("no token=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodGet, "/v1/faults", nil)
	req.Header.Set("Authorization", "Bearer wrong")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusUnauthorized {
		t.Fatalf("wrong token=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/faults/nope/start", strings.NewReader(`{"max_duration_ms":100}`))
	req.Header.Set("Authorization", "Bearer secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusNotFound {
		t.Fatalf("unknown=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/faults/F-CPU/start", strings.NewReader(`{}`))
	req.Header.Set("Authorization", "Bearer secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("missing duration=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/faults/F-CPU/start", strings.NewReader(`{"max_duration_ms":100,"unknown":1}`))
	req.Header.Set("Authorization", "Bearer secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("unknown key=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/faults/F-CPU/start", strings.NewReader(`{"max_duration_ms":100}`))
	req.Header.Set("Authorization", "Bearer secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("start=%d", rec.Code)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/faults/F-CPU/start", strings.NewReader(`{"max_duration_ms":100}`))
	req.Header.Set("Authorization", "Bearer secret")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusConflict {
		t.Fatalf("second start=%d", rec.Code)
	}
}

func TestListenLoopbackRefusesNonLoopback(t *testing.T) {
	if _, _, err := ListenLoopback("0.0.0.0:9091", http.HandlerFunc(func(http.ResponseWriter, *http.Request) {})); err == nil {
		t.Fatal("non-loopback listener accepted")
	}
	if _, l, err := ListenLoopback("127.0.0.1:0", http.HandlerFunc(func(http.ResponseWriter, *http.Request) {})); err != nil {
		t.Fatal(err)
	} else {
		_ = l.Close()
	}
}

func TestFaultLoggerSwitchAndAutoStop(t *testing.T) {
	dir := t.TempDir()
	logger, err := NewFaultLogger(dir, "none", "pod-1", &fakeClock{})
	if err != nil {
		t.Fatal(err)
	}
	if err := logger.SwitchRun("run-a"); err != nil {
		t.Fatal(err)
	}
	if err := logger.Log("F-MEM", "start", map[string]any{}, map[string]any{"target_bytes": 1}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(dir, "run-a", "faults-pod-1.jsonl")); err != nil {
		t.Fatal(err)
	}

	f := NewMemFault("F-MEM", logger, fakeCgroup{limit: 10 << 20, current: 1 << 20})
	if err := f.Start(map[string]any{}, 300, 5); err != nil {
		t.Fatal(err)
	}
	time.Sleep(20 * time.Millisecond)
	if f.Status().Running {
		t.Fatal("fault did not auto-stop")
	}
}

var _ = errors.New
