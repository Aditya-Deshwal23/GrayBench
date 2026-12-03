package svc

import (
	"errors"
	"math"
	"net/http"
	"strconv"
	"time"
)

// DepStub is the dependency stub role (svc --role=depstub): GET /dep?bytes=N waits base delay × N / ExportUnitBytes
// on a timer (no CPU) and returns N bytes. The size-dependent part comes from N, which the export handler sizes as
// ExportUnitBytes × size^0.7 / exp(0.5·σ²·0.7²), so the mean wait ≈ the base delay (D-027 export exponent 0.7).
type DepStub struct {
	baseDelayMs float64
	payload     []byte
	mux         *http.ServeMux
	// after is time.After in production; tests replace it to observe the delay without waiting.
	after func(time.Duration) <-chan time.Time
}

// NewDepStub returns the stub with the given base delay (ms, > 0).
func NewDepStub(baseDelayMs float64) (*DepStub, error) {
	if math.IsNaN(baseDelayMs) || math.IsInf(baseDelayMs, 0) || baseDelayMs <= 0 {
		return nil, errors.New("depstub: base delay must be > 0 ms")
	}
	d := &DepStub{baseDelayMs: baseDelayMs, payload: make([]byte, MaxDepBytes), mux: http.NewServeMux(),
		after: time.After}
	for i := range d.payload {
		d.payload[i] = byte('a' + i%26)
	}
	d.mux.HandleFunc("GET /dep", d.dep)
	d.mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { writeText(w, http.StatusOK, "ok") })
	d.mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) { writeText(w, http.StatusOK, "ready") })
	return d, nil
}

// Handler returns the stub's HTTP handler.
func (d *DepStub) Handler() http.Handler { return d.mux }

func (d *DepStub) dep(w http.ResponseWriter, r *http.Request) {
	n, err := strconv.ParseInt(r.URL.Query().Get("bytes"), 10, 64)
	if err != nil || n < 1 || n > MaxDepBytes {
		writeText(w, http.StatusBadRequest, "bytes must be an integer in [1, "+strconv.Itoa(MaxDepBytes)+"]")
		return
	}
	select {
	case <-d.after(DepDelay(d.baseDelayMs, n)):
	case <-r.Context().Done():
		return
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Length", strconv.FormatInt(n, 10))
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(d.payload[:n])
}
