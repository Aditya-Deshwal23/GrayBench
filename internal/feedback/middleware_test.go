package feedback

import (
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

func TestMiddlewareMeasuresServiceTimeOnItsClock(t *testing.T) {
	src := &fakeSource{now: 42 * time.Second}
	var got []Receipt
	m := NewMiddleware("pod-a", "epoch-1", newClockWithSource(src.read), func(r Receipt) { got = append(got, r) })

	h := m.Wrap(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		src.now += 2500 * time.Microsecond // the handler "takes" 2.5 ms on the pod clock
		w.WriteHeader(http.StatusOK)
	}))
	h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))

	if len(got) != 1 {
		t.Fatalf("got %d receipts, want 1", len(got))
	}
	r := got[0]
	if r.SvcUs != 2500 {
		t.Errorf("svc_us = %d, want 2500", r.SvcUs)
	}
	if r.Pod != "pod-a" || r.Epoch != "epoch-1" {
		t.Errorf("pod/epoch = %q/%q", r.Pod, r.Epoch)
	}
	if r.Acnt != 1 {
		t.Errorf("acnt = %d, want 1", r.Acnt)
	}
	if r.WaitUs != nil || r.Inf != nil {
		t.Errorf("wait_us and inf must stay unset (not specified): %v %v", r.WaitUs, r.Inf)
	}
}

func TestMiddlewareSvcUsTruncatesToMicroseconds(t *testing.T) {
	src := &fakeSource{}
	var got Receipt
	m := NewMiddleware("p", "e", newClockWithSource(src.read), func(r Receipt) { got = r })
	h := m.Wrap(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { src.now += 1999 * time.Nanosecond }))
	h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))
	if got.SvcUs != 1 {
		t.Fatalf("svc_us = %d, want 1 (1.999 µs truncated)", got.SvcUs)
	}
}

// acnt counts admissions since the epoch started: it starts at 1 for the first request of an
// epoch, increases by one per admission, and a new epoch (new Middleware) starts again.
func TestAcntCountsAdmissionsPerEpoch(t *testing.T) {
	var got []uint64
	sink := func(r Receipt) { got = append(got, r.Acnt) }
	noop := http.HandlerFunc(func(http.ResponseWriter, *http.Request) {})

	epoch1 := NewMiddleware("p", "e1", nil, sink).Wrap(noop)
	for i := 0; i < 3; i++ {
		epoch1.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))
	}
	epoch2 := NewMiddleware("p", "e2", nil, sink).Wrap(noop)
	epoch2.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))

	want := []uint64{1, 2, 3, 1}
	if len(got) != len(want) {
		t.Fatalf("got %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("got %v, want %v", got, want)
		}
	}
}

// acnt is counted at admission, so a request admitted while another is in service sees a
// higher count even if it finishes first.
func TestAcntIsAssignedAtAdmission(t *testing.T) {
	var mu sync.Mutex
	var completed []uint64 // acnt values in completion order
	m := NewMiddleware("p", "e", nil, func(r Receipt) {
		mu.Lock()
		completed = append(completed, r.Acnt)
		mu.Unlock()
	})
	release := make(chan struct{})
	admitted := make(chan struct{})
	h := m.Wrap(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/slow" {
			close(admitted)
			<-release
		}
	}))

	done := make(chan struct{})
	go func() {
		h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/slow", nil))
		close(done)
	}()
	<-admitted
	h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/fast", nil))
	close(release)
	<-done

	// First receipt to finish is /fast (admitted second), then /slow (admitted first).
	if len(completed) != 2 || completed[0] != 2 || completed[1] != 1 {
		t.Fatalf("acnt in completion order = %v, want [2 1]", completed)
	}
}

func TestAcntConcurrentAdmissionsAreAllCounted(t *testing.T) {
	m := NewMiddleware("p", "e", nil, nil)
	h := m.Wrap(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	const n = 1000
	var wg sync.WaitGroup
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			h.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest(http.MethodGet, "/", nil))
		}()
	}
	wg.Wait()
	if m.Acnt() != n {
		t.Fatalf("acnt = %d, want %d", m.Acnt(), n)
	}
}

func TestMiddlewareDoesNotAttachHeaderYet(t *testing.T) {
	m := NewMiddleware("p", "e", nil, nil)
	rec := httptest.NewRecorder()
	m.Wrap(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {})).
		ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	if v := rec.Header().Get(HeaderName); v != "" {
		t.Fatalf("header %s = %q; encoding is unspecified, so nothing may be attached", HeaderName, v)
	}
}
