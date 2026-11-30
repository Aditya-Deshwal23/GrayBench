package feedback

import (
	"net/http"
	"sync/atomic"
	"time"
)

// Middleware measures per-request service time on the pod's monotonic clock and counts
// admissions for the current epoch. One Middleware belongs to one pod epoch: a new process
// creates a new Middleware, so acnt starts again at zero.
//
// Service time here is the time from admission (entry into this middleware) to the return of
// the wrapped handler, measured with one Clock. Each completed request produces a Receipt that
// is passed to sink. Attaching the receipt as a header is not implemented (encoding unspecified).
type Middleware struct {
	pod   string
	epoch string
	clock *Clock
	acnt  atomic.Uint64
	sink  func(Receipt)
}

// NewMiddleware returns a Middleware for one pod epoch. pod and epoch are carried into the
// receipt as given; their formats are not specified in the workspace.
func NewMiddleware(pod, epoch string, clock *Clock, sink func(Receipt)) *Middleware {
	if clock == nil {
		clock = NewClock()
	}
	if sink == nil {
		sink = func(Receipt) {}
	}
	return &Middleware{pod: pod, epoch: epoch, clock: clock, sink: sink}
}

// Acnt returns the number of admissions so far in this epoch.
func (m *Middleware) Acnt() uint64 {
	return m.acnt.Load()
}

// Wrap returns next wrapped with service-time measurement and admission counting.
func (m *Middleware) Wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		n := m.acnt.Add(1)
		start := m.clock.Now()
		next.ServeHTTP(w, r)
		end := m.clock.Now()

		d, err := Elapsed(start, end)
		if err != nil {
			// Same Clock for both readings, so this cannot happen; drop the receipt rather than
			// report a wrong duration.
			return
		}
		m.sink(Receipt{
			Pod:   m.pod,
			Epoch: m.epoch,
			SvcUs: uint64(d / time.Microsecond),
			Acnt:  n,
		})
	})
}
