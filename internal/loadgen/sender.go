package loadgen

import (
	"context"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

// timeoutSlackMs is added to the class route timeout to get the loadgen per-request timeout (library P-M1.6 step 3:
// timeout_ms_by_class[class] + 500 ms; the class route timeout comes from the class table, D-034).
const timeoutSlackMs = 500

// Result is what one run produced.
type Result struct {
	// T0Us is the run start on the loadgen clock: arrival i is due at T0Us + Arrivals[i].OffsetUs.
	T0Us MonoUs
	// Records has one entry per dispatched arrival, in schedule order (Records[i] is arrival i).
	Records []Record
	// LagUs[i] = t_send_us − (T0Us + OffsetUs) of arrival i: how late the dispatcher started it.
	LagUs []int64
	// Complete is false when the context was cancelled before every arrival was dispatched.
	Complete bool
	// MaxInflightObserved is the largest number of requests in flight at once.
	MaxInflightObserved int64
}

// Sender runs a schedule open loop against the spec's targets.
type Sender struct {
	spec    *Spec
	sched   *Schedule
	clock   Clock
	clients []*hostClient
}

// NewSender prepares one keep-alive client per target. Idle connections per target are bounded by max_inflight.
func NewSender(spec *Spec, sched *Schedule, clock Clock) *Sender {
	clients := make([]*hostClient, len(spec.Targets))
	for i, t := range spec.Targets {
		clients[i] = newHostClient(t.Addr, spec.HostHeader, spec.MaxInflight)
	}
	return &Sender{spec: spec, sched: sched, clock: clock, clients: clients}
}

// RequestTarget is the request target of arrival a: "<path>?size=<x>" plus "&key=<k>" for keyed classes.
func (s *Schedule) RequestTarget(a Arrival) string {
	t := s.Classes[a.Class].Path + "?size=" + strconv.FormatFloat(a.Size, 'f', -1, 64)
	if a.Key >= 0 {
		t += "&key=" + strconv.FormatInt(a.Key, 10)
	}
	return t
}

// LID is the x-loadgen-id value of arrival seq: "<seed>-<seq>" (W14).
func LID(seed uint64, seq int) string {
	return strconv.FormatUint(seed, 10) + "-" + strconv.Itoa(seq)
}

// Run dispatches every arrival at its time and waits for the in-flight requests. One dispatcher goroutine sleeps until
// each arrival and starts it in its own goroutine; it never waits for a response. An arrival that finds max_inflight
// requests in flight is recorded with err "client_overload" and not sent. Cancelling ctx stops the dispatcher; requests
// already in flight still finish (each is bounded by its own deadline).
func (snd *Sender) Run(ctx context.Context) *Result {
	arr := snd.sched.Arrivals
	res := &Result{Records: make([]Record, len(arr)), LagUs: make([]int64, len(arr)), Complete: true}
	var inflight, maxSeen atomic.Int64
	var wg sync.WaitGroup
	limit := int64(snd.spec.MaxInflight)

	res.T0Us = snd.clock.NowUs()
	dispatched := len(arr)
	for i, a := range arr {
		due := res.T0Us + MonoUs(a.OffsetUs)
		if err := snd.clock.SleepUntil(ctx, due); err != nil {
			res.Complete = false
			dispatched = i
			break
		}
		rec := Record{
			LID:     LID(snd.spec.Seed, i),
			Class:   snd.sched.Classes[a.Class].Name,
			Size:    a.Size,
			Gateway: snd.sched.Gateways[a.Gateway],
		}
		if inflight.Load() >= limit {
			now := snd.clock.NowUs()
			rec.TSendUs, rec.TDoneUs, rec.Err = now, now, ErrClientOverload
			res.Records[i] = rec
			res.LagUs[i] = int64(now - due)
			continue
		}
		raiseTo(&maxSeen, inflight.Add(1))
		wg.Add(1)
		go func(i int, a Arrival, rec Record, due MonoUs) {
			defer wg.Done()
			defer inflight.Add(-1)
			snd.send(i, a, rec, due, res)
		}(i, a, rec, due)
	}
	wg.Wait()
	for _, c := range snd.clients {
		c.closeIdle()
	}
	res.Records = res.Records[:dispatched]
	res.LagUs = res.LagUs[:dispatched]
	res.MaxInflightObserved = maxSeen.Load()
	return res
}

// send issues arrival i and stores its record. Each goroutine writes only index i.
func (snd *Sender) send(i int, a Arrival, rec Record, due MonoUs, res *Result) {
	timeout := time.Duration(snd.sched.Classes[a.Class].RouteTimeoutMs+timeoutSlackMs) * time.Millisecond
	target := snd.sched.RequestTarget(a)
	// t_send is read BEFORE the deadline is armed, so the deadline is at least t_send + timeout and a request that
	// times out records t_done − t_send ≥ timeout even if this goroutine is paused between the two lines (CI
	// 47826159987 recorded 795 131 µs for an 800 000 µs timeout with the old order).
	rec.TSendUs = snd.clock.NowUs()
	// The request context is not derived from the run context: a request already sent always runs to its deadline.
	reqCtx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	deadline, _ := reqCtx.Deadline()

	resp, err := snd.clients[a.Gateway].do(reqCtx, deadline, target, rec.LID)
	rec.TDoneUs = snd.clock.NowUs()

	rec.Status = resp.status
	rec.RID = resp.requestID
	rec.Pod = resp.pod
	rec.FeedbackHeader = resp.feedbackHeader
	if err != nil {
		rec.Err = classifyErr(err)
	}
	res.Records[i] = rec
	res.LagUs[i] = int64(rec.TSendUs - due)
}

// raiseTo sets v to max(v, n).
func raiseTo(v *atomic.Int64, n int64) {
	for m := v.Load(); n > m; m = v.Load() {
		if v.CompareAndSwap(m, n) {
			return
		}
	}
}
