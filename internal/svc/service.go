package svc

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"strconv"
	"sync"
	"time"

	"graybench/internal/classes"
	"graybench/internal/feedback"
)

// Config configures the service role.
type Config struct {
	Table         *classes.Table
	Store         Store
	PodUID        string // downward API POD_UID; echoed in x-graybench-pod when EchoPod
	EchoPod       bool   // testbed only (brief §U/§S1: off in the product profile)
	Concurrency   int    // admission semaphore size C
	CacheCapacity int    // 0 = the class table's params.lru_capacity
	DepURL        string // base URL of the dependency link (the pod's Toxiproxy proxy "dep")
	// ToxiproxyAPI is the pod-local Toxiproxy API (readiness checks that proxy ToxiproxyProxy exists).
	ToxiproxyAPI   string
	ToxiproxyProxy string
	ListBaseRows   int64 // calibration constant: list rows at mean work
	SearchBaseIter int64 // calibration constant: search SHA-256 rounds at mean work
	// HTTPClient is used for the dependency call and the readiness check. It must not re-send requests on reused
	// connections (no retries in the data path, code-standards §4 rule 6); NewDepClient gives such a client.
	HTTPClient *http.Client
}

// Service is the svc service role: the four class handlers on distinct resources behind one admission semaphore.
type Service struct {
	cfg       Config
	admission *Admission
	caches    map[string]*Cache // class name → cache (resource cache)
	mux       *http.ServeMux

	exportMu  sync.Mutex // the export handler's mutex (held by F-LOCK, P-M1.5) — only around the copy step
	exportBuf [4096]byte
}

// NewDepClient returns the HTTP client for the dependency link: keep-alives off, so net/http never re-sends a request
// on a reused connection (no retries), and every call has the deadline of its context.
func NewDepClient() *http.Client {
	return &http.Client{Transport: &http.Transport{
		DisableKeepAlives:      true,
		MaxResponseHeaderBytes: 16 << 10,
		ResponseHeaderTimeout:  0, // the request context carries the deadline
	}}
}

// New validates cfg and builds the service.
func New(cfg Config) (*Service, error) {
	if cfg.Table == nil || cfg.Store == nil || cfg.HTTPClient == nil {
		return nil, errors.New("svc: table, store and http client are required")
	}
	if cfg.PodUID == "" {
		return nil, errors.New("svc: pod UID is required in the service role")
	}
	if cfg.Concurrency < 1 {
		return nil, fmt.Errorf("svc: concurrency %d < 1", cfg.Concurrency)
	}
	if cfg.CacheCapacity < 0 {
		return nil, fmt.Errorf("svc: cache capacity %d < 0", cfg.CacheCapacity)
	}
	if cfg.ListBaseRows < 1 || cfg.SearchBaseIter < 1 {
		return nil, errors.New("svc: list base rows and search base iterations must be ≥ 1")
	}
	if u, err := url.Parse(cfg.DepURL); err != nil || u.Scheme != "http" || u.Host == "" {
		return nil, fmt.Errorf("svc: dependency URL %q is not an http URL", cfg.DepURL)
	}
	s := &Service{cfg: cfg, admission: NewAdmission(cfg.Concurrency), caches: map[string]*Cache{},
		mux: http.NewServeMux()}
	for _, c := range cfg.Table.Classes() {
		h, err := s.classHandler(c)
		if err != nil {
			return nil, err
		}
		s.mux.Handle(c.Method+" "+c.Path, s.admit(c, h))
	}
	s.mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { writeText(w, http.StatusOK, "ok") })
	s.mux.HandleFunc("GET /readyz", s.readyz)
	return s, nil
}

// Handler returns the HTTP handler (class routes, /healthz, /readyz) with the testbed pod echo when enabled.
func (s *Service) Handler() http.Handler {
	if !s.cfg.EchoPod {
		return s.mux
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set(feedback.HeaderPod, s.cfg.PodUID)
		s.mux.ServeHTTP(w, r)
	})
}

// Cache returns the cache of a class with resource cache (nil if none): the switch F-CACHE will use.
func (s *Service) Cache(class string) *Cache { return s.caches[class] }

// Admission returns the admission semaphore.
func (s *Service) Admission() *Admission { return s.admission }

// classHandler returns the handler for the class's resource.
func (s *Service) classHandler(c classes.Class) (func(ctx context.Context, q url.Values) (any, error), error) {
	switch c.Resource {
	case classes.ResourceCache:
		capacity := s.cfg.CacheCapacity
		if capacity == 0 {
			capacity = int(c.Params.LRUCapacity)
		}
		if capacity < 1 || c.Params.Keys < 1 {
			return nil, fmt.Errorf("svc: class %s: cache capacity %d and keys %d must be ≥ 1", c.Name, capacity,
				c.Params.Keys)
		}
		cache := NewCache(capacity)
		s.caches[c.Name] = cache
		return func(ctx context.Context, q url.Values) (any, error) { return s.read(ctx, c, cache, q) }, nil
	case classes.ResourceDBPool:
		return func(ctx context.Context, q url.Values) (any, error) { return s.list(ctx, c, q) }, nil
	case classes.ResourceCPU:
		return func(_ context.Context, q url.Values) (any, error) { return s.search(c, q) }, nil
	case classes.ResourceDependency:
		return func(ctx context.Context, q url.Values) (any, error) { return s.export(ctx, c, q) }, nil
	}
	return nil, fmt.Errorf("svc: class %s: unknown resource %q", c.Name, c.Resource)
}

// errBadRequest marks a client error (400).
type errBadRequest struct{ msg string }

func (e errBadRequest) Error() string { return e.msg }

// admit wraps a class handler: deadline = the class's route timeout, then the admission semaphore, then the handler.
func (s *Service) admit(c classes.Class, h func(context.Context, url.Values) (any, error)) http.Handler {
	timeout := time.Duration(c.RouteTimeoutMs) * time.Millisecond
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), timeout)
		defer cancel()
		if err := s.admission.Acquire(ctx); err != nil {
			writeText(w, http.StatusServiceUnavailable, "admission: "+err.Error())
			return
		}
		defer s.admission.Release()
		body, err := h(ctx, r.URL.Query())
		var bad errBadRequest
		switch {
		case errors.As(err, &bad):
			writeText(w, http.StatusBadRequest, bad.msg)
		case err != nil && ctx.Err() != nil:
			writeText(w, http.StatusServiceUnavailable, c.Name+": "+ctx.Err().Error())
		case err != nil:
			writeText(w, http.StatusInternalServerError, c.Name+": internal error")
		default:
			writeJSON(w, body)
		}
	})
}

// units parses size from q (required; within the class's [min, max]) and returns its work units.
func units(c classes.Class, q url.Values) (float64, error) {
	raw := q.Get("size")
	size, err := strconv.ParseFloat(raw, 64)
	if err != nil || math.IsNaN(size) || size < c.Size.Min || size > c.Size.Max {
		return 0, errBadRequest{fmt.Sprintf("size must be a number in [%g, %g]", c.Size.Min, c.Size.Max)}
	}
	u, err := WorkUnits(size, c.Size.Sigma, c.SizeExponent)
	if err != nil {
		return 0, errBadRequest{err.Error()}
	}
	return u, nil
}

type readResult struct {
	Class string `json:"class"`
	Key   int64  `json:"key"`
	Bytes int    `json:"bytes"`
	Hit   bool   `json:"hit"`
}

// read: pod-local LRU cache keyed by key; on a miss, SELECT by primary key, then cache.
func (s *Service) read(ctx context.Context, c classes.Class, cache *Cache, q url.Values) (any, error) {
	if _, err := units(c, q); err != nil {
		return nil, err
	}
	key, err := strconv.ParseInt(q.Get("key"), 10, 64)
	if err != nil || key < 0 || key >= c.Params.Keys {
		return nil, errBadRequest{fmt.Sprintf("key must be an integer in [0, %d)", c.Params.Keys)}
	}
	if v, ok := cache.Get(key); ok {
		return readResult{Class: c.Name, Key: key, Bytes: len(v), Hit: true}, nil
	}
	v, err := s.cfg.Store.GetItem(ctx, key)
	if err != nil {
		return nil, err
	}
	cache.Put(key, v)
	return readResult{Class: c.Name, Key: key, Bytes: len(v), Hit: false}, nil
}

type listResult struct {
	Class string `json:"class"`
	Limit int64  `json:"limit"`
	Rows  int64  `json:"rows"`
	Sum   string `json:"sum"`
}

// list: SELECT … ORDER BY id LIMIT n, n = max(1, round(base_rows × units)), through the pod's pool.
func (s *Service) list(ctx context.Context, c classes.Class, q url.Values) (any, error) {
	u, err := units(c, q)
	if err != nil {
		return nil, err
	}
	n := ScaleCount(s.cfg.ListBaseRows, u)
	res, err := s.cfg.Store.ListItems(ctx, n)
	if err != nil {
		return nil, err
	}
	return listResult{Class: c.Name, Limit: n, Rows: res.Rows, Sum: strconv.FormatUint(res.Sum, 16)}, nil
}

type searchResult struct {
	Class string `json:"class"`
	Iters int64  `json:"iters"`
	Score string `json:"score"`
}

// search: deterministic CPU scoring loop of max(1, round(base_iters × units)) SHA-256 rounds; no sleeping.
func (s *Service) search(c classes.Class, q url.Values) (any, error) {
	u, err := units(c, q)
	if err != nil {
		return nil, err
	}
	n := ScaleCount(s.cfg.SearchBaseIter, u)
	return searchResult{Class: c.Name, Iters: n, Score: strconv.FormatUint(Score(n), 16)}, nil
}

type exportResult struct {
	Class string `json:"class"`
	Bytes int64  `json:"bytes"`
	Sum   string `json:"sum"`
}

// export: GET <dep-url>/dep?bytes=n through the pod's Toxiproxy link; exportMu is held only around a small in-memory
// copy step (the mutex F-LOCK will hold).
func (s *Service) export(ctx context.Context, c classes.Class, q url.Values) (any, error) {
	u, err := units(c, q)
	if err != nil {
		return nil, err
	}
	n := ScaleCount(ExportUnitBytes, u)
	if n > MaxDepBytes {
		n = MaxDepBytes
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		s.cfg.DepURL+"/dep?bytes="+strconv.FormatInt(n, 10), nil)
	if err != nil {
		return nil, err
	}
	resp, err := s.cfg.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("dependency status %d", resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, MaxDepBytes+1))
	if err != nil {
		return nil, err
	}
	if int64(len(body)) != n {
		return nil, fmt.Errorf("dependency returned %d bytes, want %d", len(body), n)
	}
	s.exportMu.Lock()
	k := copy(s.exportBuf[:], body)
	sum := Checksum(ChecksumInit, s.exportBuf[:k])
	s.exportMu.Unlock()
	return exportResult{Class: c.Name, Bytes: n, Sum: strconv.FormatUint(sum, 16)}, nil
}

// readyz: classes loaded (by construction), the DB pool answers a ping, and the pod's Toxiproxy proxy exists.
func (s *Service) readyz(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), time.Second)
	defer cancel()
	if err := s.cfg.Store.Ping(ctx); err != nil {
		writeText(w, http.StatusServiceUnavailable, "db: not reachable")
		return
	}
	if err := s.checkProxy(ctx); err != nil {
		writeText(w, http.StatusServiceUnavailable, "toxiproxy: "+err.Error())
		return
	}
	writeText(w, http.StatusOK, "ready")
}

func (s *Service) checkProxy(ctx context.Context) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		s.cfg.ToxiproxyAPI+"/proxies/"+url.PathEscape(s.cfg.ToxiproxyProxy), nil)
	if err != nil {
		return err
	}
	resp, err := s.cfg.HTTPClient.Do(req)
	if err != nil {
		return errors.New("api not reachable")
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("proxy %q: status %d", s.cfg.ToxiproxyProxy, resp.StatusCode)
	}
	var p struct {
		Name    string `json:"name"`
		Enabled bool   `json:"enabled"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 64<<10)).Decode(&p); err != nil {
		return fmt.Errorf("proxy %q: bad answer", s.cfg.ToxiproxyProxy)
	}
	if p.Name != s.cfg.ToxiproxyProxy || !p.Enabled {
		return fmt.Errorf("proxy %q missing or disabled", s.cfg.ToxiproxyProxy)
	}
	return nil
}

func writeText(w http.ResponseWriter, status int, msg string) {
	w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	w.WriteHeader(status)
	_, _ = io.WriteString(w, msg+"\n")
}

func writeJSON(w http.ResponseWriter, v any) {
	b, err := json.Marshal(v)
	if err != nil {
		writeText(w, http.StatusInternalServerError, "encode error")
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(append(b, '\n'))
}
