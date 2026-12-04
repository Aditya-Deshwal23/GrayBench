package svc

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"graybench/internal/classes"
	"graybench/internal/feedback"
)

// fakeStore is the DB fake: payload of id = "item-<id>"; ids ≥ maxID are not found. block, when set, is waited on
// inside every call (concurrency tests).
type fakeStore struct {
	mu       sync.Mutex
	gets     []int64
	lists    []int64
	pingErr  error
	block    chan struct{}
	cur, max atomic.Int64
	maxID    int64
}

func (f *fakeStore) enter(ctx context.Context) error {
	v := f.cur.Add(1)
	defer f.cur.Add(-1)
	for {
		m := f.max.Load()
		if v <= m || f.max.CompareAndSwap(m, v) {
			break
		}
	}
	if f.block != nil {
		select {
		case <-f.block:
		case <-ctx.Done():
			return ctx.Err()
		}
	}
	return nil
}

func (f *fakeStore) GetItem(ctx context.Context, id int64) ([]byte, error) {
	f.mu.Lock()
	f.gets = append(f.gets, id)
	f.mu.Unlock()
	if err := f.enter(ctx); err != nil {
		return nil, err
	}
	if f.maxID > 0 && id >= f.maxID {
		return nil, ErrNotFound
	}
	return []byte("item-" + strconv.FormatInt(id, 10)), nil
}

func (f *fakeStore) ListItems(ctx context.Context, n int64) (ListResult, error) {
	f.mu.Lock()
	f.lists = append(f.lists, n)
	f.mu.Unlock()
	if err := f.enter(ctx); err != nil {
		return ListResult{}, err
	}
	return ListResult{Rows: n, Sum: 42}, nil
}

func (f *fakeStore) Ping(context.Context) error { return f.pingErr }

func loadTable(t *testing.T) *classes.Table {
	t.Helper()
	tab, err := classes.Load("../../deploy/classes.yaml")
	if err != nil {
		t.Fatal(err)
	}
	return tab
}

// fakeDeps serves the dependency (/dep) and the Toxiproxy API (/proxies/dep) on one httptest server.
type fakeDeps struct {
	srv       *httptest.Server
	depBytes  atomic.Int64
	proxyCode atomic.Int64
	proxyJSON atomic.Value
}

func newFakeDeps(t *testing.T) *fakeDeps {
	f := &fakeDeps{}
	f.proxyCode.Store(http.StatusOK)
	f.proxyJSON.Store(`{"name":"dep","listen":"127.0.0.1:20001","upstream":"depstub.graybench.svc:8080","enabled":true}`)
	mux := http.NewServeMux()
	mux.HandleFunc("GET /dep", func(w http.ResponseWriter, r *http.Request) {
		n, _ := strconv.ParseInt(r.URL.Query().Get("bytes"), 10, 64)
		f.depBytes.Store(n)
		_, _ = w.Write([]byte(strings.Repeat("z", int(n))))
	})
	mux.HandleFunc("GET /proxies/dep", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(int(f.proxyCode.Load()))
		_, _ = io.WriteString(w, f.proxyJSON.Load().(string))
	})
	f.srv = httptest.NewServer(mux)
	t.Cleanup(f.srv.Close)
	return f
}

func newTestService(t *testing.T, store *fakeStore, deps *fakeDeps, mod func(*Config)) *Service {
	t.Helper()
	cfg := Config{
		Table: loadTable(t), Store: store, PodUID: "pod-uid-1", EchoPod: true, Concurrency: 8,
		DepURL: deps.srv.URL, ToxiproxyAPI: deps.srv.URL, ToxiproxyProxy: "dep", ListBaseRows: 1000,
		SearchBaseIter: 500, HTTPClient: NewDepClient(),
	}
	if mod != nil {
		mod(&cfg)
	}
	s, err := New(cfg)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func get(t *testing.T, h http.Handler, method, target string) (*httptest.ResponseRecorder, map[string]any) {
	t.Helper()
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(method, target, nil))
	var body map[string]any
	if strings.HasPrefix(rec.Header().Get("Content-Type"), "application/json") {
		if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
			t.Fatalf("%s %s: bad JSON %q", method, target, rec.Body.String())
		}
	}
	return rec, body
}

func TestReadCacheMissThenHit(t *testing.T) {
	store := &fakeStore{}
	s := newTestService(t, store, newFakeDeps(t), nil)
	h := s.Handler()
	for i, wantHit := range []bool{false, true, true} {
		rec, body := get(t, h, http.MethodGet, "/api/read?size=1&key=7")
		if rec.Code != http.StatusOK || body["hit"] != wantHit || body["bytes"] != float64(len("item-7")) {
			t.Fatalf("request %d: %d %v", i, rec.Code, body)
		}
	}
	if len(store.gets) != 1 || store.gets[0] != 7 {
		t.Fatalf("DB reads %v, want [7]", store.gets)
	}
}

func TestReadCacheOff(t *testing.T) {
	store := &fakeStore{}
	s := newTestService(t, store, newFakeDeps(t), nil)
	s.Cache("read").SetEnabled(false)
	for i := 0; i < 3; i++ {
		rec, body := get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key=3")
		if rec.Code != http.StatusOK || body["hit"] != false {
			t.Fatalf("request %d: %d %v", i, rec.Code, body)
		}
	}
	if len(store.gets) != 3 {
		t.Fatalf("cache off: %d DB reads, want 3", len(store.gets))
	}
	s.Cache("read").SetEnabled(true)
	get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key=3")
	if _, body := get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key=3"); body["hit"] != true {
		t.Fatalf("cache on again: %v", body)
	}
}

func TestReadCapacityFromTableOrFlag(t *testing.T) {
	deps := newFakeDeps(t)
	s := newTestService(t, &fakeStore{}, deps, nil)
	for k := 0; k < 2100; k++ {
		get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key="+strconv.Itoa(k))
	}
	if n := s.Cache("read").Len(); n != 2000 {
		t.Fatalf("default capacity: %d entries, want classes.yaml lru_capacity 2000", n)
	}
	s2 := newTestService(t, &fakeStore{}, deps, func(c *Config) { c.CacheCapacity = 5 })
	for k := 0; k < 10; k++ {
		get(t, s2.Handler(), http.MethodGet, "/api/read?size=1&key="+strconv.Itoa(k))
	}
	if n := s2.Cache("read").Len(); n != 5 {
		t.Fatalf("flag capacity: %d entries, want 5", n)
	}
}

func TestReadBadInput(t *testing.T) {
	s := newTestService(t, &fakeStore{maxID: 100}, newFakeDeps(t), nil)
	for _, target := range []string{
		"/api/read?size=1", "/api/read?size=1&key=-1", "/api/read?size=1&key=10000", "/api/read?size=1&key=x",
		"/api/read?key=1", "/api/read?size=0.01&key=1", "/api/read?size=21&key=1", "/api/read?size=NaN&key=1",
	} {
		if rec, _ := get(t, s.Handler(), http.MethodGet, target); rec.Code != http.StatusBadRequest {
			t.Errorf("%s: %d, want 400", target, rec.Code)
		}
	}
	// A key inside the table's range but missing from the DB is a server error, not a client error.
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key=500"); rec.Code != http.StatusInternalServerError {
		t.Errorf("missing row: %d, want 500", rec.Code)
	}
}

func TestListRowsFromSize(t *testing.T) {
	store := &fakeStore{}
	s := newTestService(t, store, newFakeDeps(t), nil)
	tab := loadTable(t)
	var list classes.Class
	for _, c := range tab.Classes() {
		if c.Name == "list" {
			list = c
		}
	}
	for _, size := range []float64{0.05, 1, 4, 20} {
		rec, body := get(t, s.Handler(), http.MethodGet, "/api/list?size="+strconv.FormatFloat(size, 'f', -1, 64))
		u, _ := WorkUnits(size, list.Size.Sigma, list.SizeExponent)
		want := ScaleCount(1000, u)
		if rec.Code != http.StatusOK || body["limit"] != float64(want) || body["rows"] != float64(want) {
			t.Fatalf("size %g: %d %v, want limit %d", size, rec.Code, body, want)
		}
	}
	if store.lists[1] != 969 { // round(1000 / exp(0.5·0.25·0.25)) = round(969.23)
		t.Fatalf("size 1: limit %d, want 969", store.lists[1])
	}
}

func TestSearchDeterministic(t *testing.T) {
	s := newTestService(t, &fakeStore{}, newFakeDeps(t), nil)
	_, a := get(t, s.Handler(), http.MethodGet, "/api/search?size=2")
	_, b := get(t, s.Handler(), http.MethodGet, "/api/search?size=2")
	u, _ := WorkUnits(2, 0.5, 0.3)
	want := ScaleCount(500, u)
	if a["iters"] != float64(want) || a["score"] != strconv.FormatUint(Score(want), 16) || a["score"] != b["score"] {
		t.Fatalf("search: %v / %v, want iters %d", a, b, want)
	}
}

func TestExportThroughDependency(t *testing.T) {
	deps := newFakeDeps(t)
	s := newTestService(t, &fakeStore{}, deps, nil)
	rec, body := get(t, s.Handler(), http.MethodGet, "/api/export?size=3")
	u, _ := WorkUnits(3, 0.5, 0.7)
	want := ScaleCount(ExportUnitBytes, u)
	if rec.Code != http.StatusOK || body["bytes"] != float64(want) || deps.depBytes.Load() != want {
		t.Fatalf("export: %d %v; dependency asked for %d, want %d", rec.Code, body, deps.depBytes.Load(), want)
	}
	// Export holds exportMu only around the copy step: with the mutex held, the request waits.
	s.exportMu.Lock()
	done := make(chan int, 1)
	go func() {
		rec := httptest.NewRecorder()
		s.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/export?size=1", nil))
		done <- rec.Code
	}()
	select {
	case code := <-done:
		t.Fatalf("export finished (%d) while exportMu was held", code)
	case <-time.After(100 * time.Millisecond):
	}
	s.exportMu.Unlock()
	if code := <-done; code != http.StatusOK {
		t.Fatalf("export after unlock: %d", code)
	}
}

func TestExportDependencyFailure(t *testing.T) {
	deps := newFakeDeps(t)
	s := newTestService(t, &fakeStore{}, deps, func(c *Config) { c.DepURL = "http://127.0.0.1:1" })
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/api/export?size=1"); rec.Code != http.StatusInternalServerError {
		t.Fatalf("unreachable dependency: %d, want 500", rec.Code)
	}
}

func TestEchoPodHeader(t *testing.T) {
	deps := newFakeDeps(t)
	for _, echo := range []bool{true, false} {
		s := newTestService(t, &fakeStore{}, deps, func(c *Config) { c.EchoPod = echo })
		for _, target := range []string{"/api/read?size=1&key=1", "/api/list?size=1", "/api/search?size=1",
			"/api/export?size=1", "/api/read?size=1"} {
			rec, _ := get(t, s.Handler(), http.MethodGet, target)
			got := rec.Header().Get(feedback.HeaderPod)
			if echo && got != "pod-uid-1" || !echo && got != "" {
				t.Errorf("echo=%v %s: header %q", echo, target, got)
			}
			if _, ok := rec.Header()[http.CanonicalHeaderKey(feedback.HeaderName)]; ok {
				t.Errorf("%s: a feedback header is set before P-M1.4", target)
			}
		}
	}
}

func TestReceiptDropCounterIsExposedOnlyWhenLogging(t *testing.T) {
	deps := newFakeDeps(t)
	logging := newTestService(t, &fakeStore{}, deps, func(c *Config) {
		c.FeedbackMode = FeedbackLog
		c.DataDir = t.TempDir()
		c.RunID = "counter-test"
	})
	if rec, body := get(t, logging.Handler(), http.MethodGet, "/_graybench/receipt-log"); rec.Code != http.StatusOK ||
		body["dropped"] != float64(0) {
		t.Fatalf("receipt log status: %d %v", rec.Code, body)
	}
	if err := logging.Close(); err != nil {
		t.Fatal(err)
	}
	off := newTestService(t, &fakeStore{}, deps, nil)
	if rec, _ := get(t, off.Handler(), http.MethodGet, "/_graybench/receipt-log"); rec.Code != http.StatusNotFound {
		t.Fatalf("receipt log endpoint with feedback off: %d, want 404", rec.Code)
	}
}

func TestRoutesFromClassTable(t *testing.T) {
	s := newTestService(t, &fakeStore{}, newFakeDeps(t), nil)
	if rec, _ := get(t, s.Handler(), http.MethodPost, "/api/read?size=1&key=1"); rec.Code != http.StatusMethodNotAllowed {
		t.Errorf("POST /api/read: %d, want 405", rec.Code)
	}
	for _, p := range []string{"/api/read/x?size=1&key=1", "/api/unknown", "/api"} {
		if rec, _ := get(t, s.Handler(), http.MethodGet, p); rec.Code != http.StatusNotFound {
			t.Errorf("GET %s: %d, want 404", p, rec.Code)
		}
	}
}

// TestSemaphoreBoundsHandlers: with C = 2, at most 2 class handlers run at once across classes.
func TestSemaphoreBoundsHandlers(t *testing.T) {
	store := &fakeStore{block: make(chan struct{})}
	s := newTestService(t, store, newFakeDeps(t), func(c *Config) { c.Concurrency = 2 })
	var wg sync.WaitGroup
	codes := make(chan int, 6)
	for i := 0; i < 6; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			target := "/api/list?size=1"
			if i%2 == 0 {
				target = "/api/read?size=1&key=" + strconv.Itoa(i)
			}
			rec := httptest.NewRecorder()
			s.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, target, nil))
			codes <- rec.Code
		}(i)
	}
	deadline := time.Now().Add(2 * time.Second)
	for s.Admission().Waiting() != 4 && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if w := s.Admission().Waiting(); w != 4 || store.cur.Load() != 2 {
		t.Fatalf("waiting %d, in handlers %d; want 4 and 2", w, store.cur.Load())
	}
	close(store.block)
	wg.Wait()
	close(codes)
	for c := range codes {
		if c != http.StatusOK {
			t.Fatalf("status %d", c)
		}
	}
	if store.max.Load() != 2 {
		t.Fatalf("peak concurrent handlers %d, want 2", store.max.Load())
	}
}

func TestAdmissionTimeoutIs503(t *testing.T) {
	store := &fakeStore{block: make(chan struct{})}
	s := newTestService(t, store, newFakeDeps(t), func(c *Config) { c.Concurrency = 1 })
	defer close(store.block)
	go func() {
		s.Handler().ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/api/list?size=1", nil))
	}()
	for store.cur.Load() != 1 {
		time.Sleep(time.Millisecond)
	}
	// read's route timeout is 300 ms: the waiting request gives up then.
	start := time.Now()
	rec, _ := get(t, s.Handler(), http.MethodGet, "/api/read?size=1&key=1")
	if rec.Code != http.StatusServiceUnavailable || time.Since(start) < 290*time.Millisecond {
		t.Fatalf("status %d after %v", rec.Code, time.Since(start))
	}
}

func TestReadyz(t *testing.T) {
	deps := newFakeDeps(t)
	store := &fakeStore{}
	s := newTestService(t, store, deps, nil)
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/readyz"); rec.Code != http.StatusOK {
		t.Fatalf("ready: %d %s", rec.Code, rec.Body)
	}
	store.pingErr = errors.New("down")
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/readyz"); rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("db down: %d", rec.Code)
	}
	store.pingErr = nil
	deps.proxyCode.Store(http.StatusNotFound)
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/readyz"); rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("proxy missing: %d", rec.Code)
	}
	deps.proxyCode.Store(http.StatusOK)
	deps.proxyJSON.Store(`{"name":"dep","enabled":false}`)
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/readyz"); rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("proxy disabled: %d", rec.Code)
	}
	if rec, _ := get(t, s.Handler(), http.MethodGet, "/healthz"); rec.Code != http.StatusOK {
		t.Fatalf("healthz: %d", rec.Code)
	}
}

func TestNewRejectsBadConfig(t *testing.T) {
	deps := newFakeDeps(t)
	base := Config{Table: loadTable(t), Store: &fakeStore{}, PodUID: "p", Concurrency: 8, DepURL: deps.srv.URL,
		ToxiproxyAPI: deps.srv.URL, ToxiproxyProxy: "dep", ListBaseRows: 1, SearchBaseIter: 1, HTTPClient: NewDepClient()}
	for name, mod := range map[string]func(*Config){
		"no pod":        func(c *Config) { c.PodUID = "" },
		"no store":      func(c *Config) { c.Store = nil },
		"concurrency":   func(c *Config) { c.Concurrency = 0 },
		"capacity":      func(c *Config) { c.CacheCapacity = -1 },
		"rows":          func(c *Config) { c.ListBaseRows = 0 },
		"iters":         func(c *Config) { c.SearchBaseIter = 0 },
		"dep url":       func(c *Config) { c.DepURL = "ftp://x" },
		"feedback mode": func(c *Config) { c.FeedbackMode = "invalid" },
	} {
		c := base
		mod(&c)
		if _, err := New(c); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
	if _, err := New(base); err != nil {
		t.Fatalf("valid config rejected: %v", err)
	}
}
