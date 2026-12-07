package loadgen

import (
	"bufio"
	"context"
	"math"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"graybench/internal/feedback"
)

func serverAddr(t testing.TB, srv *httptest.Server) string {
	t.Helper()
	u, err := url.Parse(srv.URL)
	if err != nil {
		t.Fatal(err)
	}
	return u.Host
}

// twoServers starts two fake gateways running h and returns a spec that targets them 0.5/0.5.
func twoServers(t testing.TB, h http.Handler) *Spec {
	t.Helper()
	s := baseSpec()
	s.Seed = seedSender
	for i := range s.Targets {
		srv := httptest.NewServer(h)
		t.Cleanup(srv.Close)
		s.Targets[i].Addr = serverAddr(t, srv)
	}
	return s
}

func runSpec(t testing.TB, s *Spec) (*Schedule, *Result, *Summary) {
	t.Helper()
	sched := mustSchedule(t, s, classPlans(t))
	res := NewSender(s, sched, NewMonoClock()).Run(context.Background())
	sum := Summarize(SummaryInput{Version: "test", Spec: s, SpecBytes: specJSON(t, s), Schedule: sched}, res)
	return sched, res, sum
}

// TestAchievedRate1000: an in-process fake server; 1 000 req/s for 10 s; the achieved rate is within 2 % of 1 000.
func TestAchievedRate1000(t *testing.T) {
	if testing.Short() {
		t.Skip("10 s run")
	}
	var served atomic.Int64
	s := twoServers(t, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		served.Add(1)
		w.WriteHeader(http.StatusNoContent)
	}))
	sched, res, sum := runSpec(t, s)
	t.Logf("scheduled %d, sent %d, served %d, achieved %.1f req/s, lag p50/p99/max %d/%d/%d µs, max in flight %d",
		len(sched.Arrivals), sum.Sent, served.Load(), sum.MeasuredWindow.AchievedRatePerS,
		sum.SendLagP50Us, sum.SendLagP99Us, sum.SendLagMaxUs, res.MaxInflightObserved)
	for _, g := range sum.Gateways {
		t.Logf("gateway %s: share %.2f, sent %d, %.1f req/s", g.GatewayID, g.Share, g.Sent, g.AchievedRatePerS)
	}
	if !res.Complete || sum.DroppedClientOverload != 0 || sum.Sent != len(sched.Arrivals) {
		t.Fatalf("complete %v, dropped %d, sent %d of %d", res.Complete, sum.DroppedClientOverload, sum.Sent, len(sched.Arrivals))
	}
	if rate := sum.MeasuredWindow.AchievedRatePerS; math.Abs(rate-1000)/1000 > 0.02 {
		t.Fatalf("achieved %.1f req/s, want 1000 ± 2 %%", rate)
	}
	if served.Load() != int64(sum.Sent) || sum.CountsByStatus["204"] != sum.Sent {
		t.Fatalf("served %d, sent %d, statuses %v", served.Load(), sum.Sent, sum.CountsByStatus)
	}
}

// TestOpenLoopSlowServer: a server that answers after 500 ms does not slow the sender down: the achieved send rate
// equals the scheduled rate (within 2 %), requests start on schedule and about rate × 0.5 s requests are in flight at
// once. A sender that waited for responses would fall ≥ 500 ms behind per request, so the lag bound (p99 < 100 ms) is
// set well below the server delay. 20 ms (the first bound) was not a specified requirement: under parallel -race runs
// (`make test`) timer wake-ups lag, and a p99 of 40.5 ms was observed on 2026-12-04 (about 1 ms on an idle machine).
// The rate, sent-count and in-flight assertions are unchanged.
func TestOpenLoopSlowServer(t *testing.T) {
	if testing.Short() {
		t.Skip("4.5 s run")
	}
	s := twoServers(t, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		time.Sleep(500 * time.Millisecond)
		w.WriteHeader(http.StatusOK)
	}))
	s.Phases = []Phase{{StartS: 0, RatePerS: 200}}
	s.DurationS = 4
	sched, res, sum := runSpec(t, s)
	expected := float64(len(sched.Arrivals)) / s.DurationS
	t.Logf("scheduled %d (%.1f req/s), sent %d, achieved %.1f req/s, lag p50/p99/max %d/%d/%d µs, max in flight %d",
		len(sched.Arrivals), expected, sum.Sent, sum.MeasuredWindow.AchievedRatePerS,
		sum.SendLagP50Us, sum.SendLagP99Us, sum.SendLagMaxUs, res.MaxInflightObserved)
	if sum.Sent != len(sched.Arrivals) || sum.CountsByStatus["200"] != sum.Sent {
		t.Fatalf("sent %d of %d, statuses %v, errs %v", sum.Sent, len(sched.Arrivals), sum.CountsByStatus, sum.CountsByErr)
	}
	if math.Abs(sum.MeasuredWindow.AchievedRatePerS-expected)/expected > 0.02 {
		t.Fatalf("achieved %.1f req/s, scheduled %.1f", sum.MeasuredWindow.AchievedRatePerS, expected)
	}
	if sum.SendLagP99Us > 100_000 {
		t.Fatalf("send lag p99 %d µs: the sender waited", sum.SendLagP99Us)
	}
	if res.MaxInflightObserved < 60 {
		t.Fatalf("max in flight %d: requests did not overlap", res.MaxInflightObserved)
	}
	for _, r := range res.Records {
		if lat := r.TDoneUs - r.TSendUs; lat < 500_000 {
			t.Fatalf("latency %d µs < the server's 500 ms", lat)
		}
	}
}

func TestClientOverload(t *testing.T) {
	var served atomic.Int64
	s := twoServers(t, http.HandlerFunc(func(_ http.ResponseWriter, _ *http.Request) {
		served.Add(1)
		time.Sleep(200 * time.Millisecond)
	}))
	s.Phases = []Phase{{StartS: 0, RatePerS: 200}}
	s.DurationS = 1
	s.MaxInflight = 5
	sched, res, sum := runSpec(t, s)
	t.Logf("scheduled %d, sent %d, dropped %d, max in flight %d", len(sched.Arrivals), sum.Sent,
		sum.DroppedClientOverload, res.MaxInflightObserved)
	if sum.DroppedClientOverload == 0 || res.MaxInflightObserved > 5 {
		t.Fatalf("dropped %d, max in flight %d", sum.DroppedClientOverload, res.MaxInflightObserved)
	}
	if sum.Sent+sum.DroppedClientOverload != len(sched.Arrivals) || served.Load() != int64(sum.Sent) {
		t.Fatalf("sent %d + dropped %d != %d, served %d", sum.Sent, sum.DroppedClientOverload, len(sched.Arrivals), served.Load())
	}
	for _, r := range res.Records {
		if r.Err == ErrClientOverload && (r.Status != 0 || r.TSendUs != r.TDoneUs || r.Pod != "" || r.RID != "") {
			t.Fatalf("overload record %+v", r)
		}
	}
}

// TestRequestShape: path, query, Host, x-loadgen-id, no x-graybench-* request header; rid and pod read back.
func TestRequestShape(t *testing.T) {
	type seen struct {
		path, query, host, lid string
		graybench              []string
	}
	var mu sync.Mutex
	got := map[string]seen{}
	s := twoServers(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var gb []string
		for k := range r.Header {
			if strings.HasPrefix(strings.ToLower(k), "x-graybench-") {
				gb = append(gb, k)
			}
		}
		lid := r.Header.Get("x-loadgen-id")
		mu.Lock()
		got[lid] = seen{r.URL.Path, r.URL.RawQuery, r.Host, lid, gb}
		mu.Unlock()
		w.Header().Set("x-request-id", "rid-"+lid)
		w.Header().Set("x-graybench-pod", "pod-a")
		w.Header().Set(feedback.HeaderName, "v=2")
		_, _ = w.Write([]byte("body"))
	}))
	s.Phases = []Phase{{StartS: 0, RatePerS: 300}}
	s.DurationS = 1
	sched, res, _ := runSpec(t, s)
	if len(res.Records) != len(sched.Arrivals) || len(got) != len(sched.Arrivals) {
		t.Fatalf("records %d, served %d, scheduled %d", len(res.Records), len(got), len(sched.Arrivals))
	}
	for i, r := range res.Records {
		a := sched.Arrivals[i]
		c := sched.Classes[a.Class]
		wantLID := strconv.FormatUint(s.Seed, 10) + "-" + strconv.Itoa(i)
		g, ok := got[wantLID]
		if r.LID != wantLID || !ok {
			t.Fatalf("arrival %d: lid %q, server saw %v", i, r.LID, ok)
		}
		wantQuery := "size=" + strconv.FormatFloat(a.Size, 'f', -1, 64)
		if c.Zipf != nil {
			wantQuery += "&key=" + strconv.FormatInt(a.Key, 10)
		}
		if g.path != c.Path || g.query != wantQuery || g.host != s.HostHeader || len(g.graybench) != 0 {
			t.Fatalf("arrival %d: server saw %+v; want path %s query %s host %s", i, g, c.Path, wantQuery, s.HostHeader)
		}
		if r.Status != 200 || r.Err != "" || r.RID != "rid-"+wantLID || r.Pod != "pod-a" || !r.FeedbackHeader || r.Class != c.Name ||
			r.Size != a.Size || r.Gateway != sched.Gateways[a.Gateway] || r.TDoneUs < r.TSendUs {
			t.Fatalf("arrival %d: record %+v", i, r)
		}
	}
}

// rawServer accepts TCP connections and calls handle for each; it counts request lines.
type rawServer struct {
	ln       net.Listener
	requests atomic.Int64
	wg       sync.WaitGroup
}

func newRawServer(t *testing.T, handle func(rs *rawServer, c net.Conn)) *rawServer {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	rs := &rawServer{ln: ln}
	rs.wg.Add(1)
	go func() {
		defer rs.wg.Done()
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			rs.wg.Add(1)
			go func() { defer rs.wg.Done(); handle(rs, c) }()
		}
	}()
	t.Cleanup(func() { _ = ln.Close(); rs.wg.Wait() })
	return rs
}

// readRequest reads one request head (up to the empty line) and counts it.
func (rs *rawServer) readRequest(br *bufio.Reader) bool {
	line, err := br.ReadString('\n')
	if err != nil || !strings.HasPrefix(line, "GET ") {
		return false
	}
	rs.requests.Add(1)
	for {
		l, err := br.ReadString('\n')
		if err != nil {
			return false
		}
		if l == "\r\n" {
			return true
		}
	}
}

func oneTargetSpec(addr string, ratePerS, durationS float64) *Spec {
	s := baseSpec()
	s.Seed = seedSender
	s.Targets = []Target{{GatewayID: "gw-a", Addr: addr, Share: 1}}
	s.Phases = []Phase{{StartS: 0, RatePerS: ratePerS}}
	s.DurationS = durationS
	return s
}

// TestNoRetryOnReusedConnection: the server answers the first request of each connection and then closes the
// connection when the second request arrives, without answering. net/http's Transport would re-send that second
// request on a new connection; loadgen records it as "reset" and the server sees exactly one request per arrival.
func TestNoRetryOnReusedConnection(t *testing.T) {
	rs := newRawServer(t, func(rs *rawServer, c net.Conn) {
		defer func() { _ = c.Close() }()
		br := bufio.NewReader(c)
		if !rs.readRequest(br) {
			return
		}
		_, _ = c.Write([]byte("HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"))
		rs.readRequest(br) // second request: close without a response
	})
	s := oneTargetSpec(rs.ln.Addr().String(), 50, 2)
	sched, res, sum := runSpec(t, s)
	t.Logf("arrivals %d, server request lines %d, statuses %v, errs %v", len(sched.Arrivals), rs.requests.Load(),
		sum.CountsByStatus, sum.CountsByErr)
	if rs.requests.Load() != int64(len(sched.Arrivals)) {
		t.Fatalf("server saw %d requests for %d arrivals: a request was re-sent", rs.requests.Load(), len(sched.Arrivals))
	}
	if sum.CountsByErr[ErrReset] == 0 || sum.CountsByStatus["200"] == 0 {
		t.Fatalf("expected both answered and reset requests: %v %v", sum.CountsByStatus, sum.CountsByErr)
	}
	for _, r := range res.Records {
		if (r.Err == "") != (r.Status == 200) {
			t.Fatalf("record %+v", r)
		}
	}
}

func TestErrorClasses(t *testing.T) {
	t.Run("refused", func(t *testing.T) {
		ln, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		addr := ln.Addr().String()
		_ = ln.Close()
		_, res, _ := runSpec(t, oneTargetSpec(addr, 20, 0.5))
		for _, r := range res.Records {
			if r.Err != ErrRefused || r.Status != 0 {
				t.Fatalf("record %+v, want refused", r)
			}
		}
	})
	t.Run("timeout", func(t *testing.T) {
		release := make(chan struct{})
		srv := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
			select {
			case <-release:
			case <-r.Context().Done():
			}
		}))
		t.Cleanup(srv.Close)
		t.Cleanup(func() { close(release) })
		s := oneTargetSpec(serverAddr(t, srv), 1, 1)
		plans := classPlans(t)[:1] // read only: timeout 300 + 500 ms
		plans[0].Mix = 1
		sched := &Schedule{Classes: plans, Gateways: []string{"gw-a"},
			Arrivals: []Arrival{{OffsetUs: 0, Class: 0, Size: 1, Key: 0, Gateway: 0}}}
		res := NewSender(s, sched, NewMonoClock()).Run(context.Background())
		r := res.Records[0]
		lat := r.TDoneUs - r.TSendUs
		if r.Err != ErrTimeout || lat < 800_000 || lat > 1_500_000 {
			t.Fatalf("record %+v (latency %d µs), want timeout after about 800 ms", r, lat)
		}
	})
	t.Run("reset", func(t *testing.T) {
		rs := newRawServer(t, func(rs *rawServer, c net.Conn) {
			if rs.readRequest(bufio.NewReader(c)) {
				if tc, ok := c.(*net.TCPConn); ok {
					_ = tc.SetLinger(0) // RST instead of FIN
				}
			}
			_ = c.Close()
		})
		_, res, _ := runSpec(t, oneTargetSpec(rs.ln.Addr().String(), 20, 0.5))
		for _, r := range res.Records {
			if r.Err != ErrReset {
				t.Fatalf("record %+v, want reset", r)
			}
		}
	})
}

// pausingClock is the real clock with a pause before its pauseOn-th reading (1-based): it models a goroutine that is
// descheduled just before it reads a time stamp.
type pausingClock struct {
	inner   *MonoClock
	pause   time.Duration
	pauseOn int64
	calls   atomic.Int64
}

func (c *pausingClock) NowUs() MonoUs {
	if c.calls.Add(1) == c.pauseOn {
		time.Sleep(c.pause)
	}
	return c.inner.NowUs()
}

func (c *pausingClock) SleepUntil(ctx context.Context, t MonoUs) error {
	return c.inner.SleepUntil(ctx, t)
}

// TestTimeoutLatencyNotBelowTimeout: a request that times out records t_done − t_send ≥ its timeout by construction,
// because t_send is read before the deadline is armed. With one arrival the readings are T0 (Run), t_send, t_done
// (send); the clock pauses 100 ms before the second one, i.e. between the goroutine's start and its t_send reading.
// With the deadline armed before t_send (the order before P-M1.7c; CI 47826159987 measured 795 131 µs for an
// 800 000 µs timeout) this records about 700 ms.
func TestTimeoutLatencyNotBelowTimeout(t *testing.T) {
	release := make(chan struct{})
	srv := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		select {
		case <-release:
		case <-r.Context().Done():
		}
	}))
	t.Cleanup(srv.Close)
	t.Cleanup(func() { close(release) })
	s := oneTargetSpec(serverAddr(t, srv), 1, 1)
	plans := classPlans(t)[:1] // read only: timeout 300 + 500 ms
	plans[0].Mix = 1
	sched := &Schedule{Classes: plans, Gateways: []string{"gw-a"},
		Arrivals: []Arrival{{OffsetUs: 0, Class: 0, Size: 1, Key: 0, Gateway: 0}}}
	timeoutUs := MonoUs((plans[0].RouteTimeoutMs + timeoutSlackMs) * 1000)
	clock := &pausingClock{inner: NewMonoClock(), pause: 100 * time.Millisecond, pauseOn: 2}
	res := NewSender(s, sched, clock).Run(context.Background())
	r := res.Records[0]
	lat := r.TDoneUs - r.TSendUs
	if clock.calls.Load() != 3 {
		t.Fatalf("clock read %d times, want 3 (T0, t_send, t_done)", clock.calls.Load())
	}
	if r.Err != ErrTimeout || lat < timeoutUs {
		t.Fatalf("record %+v: latency %d µs, want a timeout with latency ≥ %d µs", r, lat, timeoutUs)
	}
}

func TestRunCancelled(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	t.Cleanup(srv.Close)
	s := oneTargetSpec(serverAddr(t, srv), 100, 10)
	sched := mustSchedule(t, s, classPlans(t))
	ctx, cancel := context.WithTimeout(context.Background(), 300*time.Millisecond)
	defer cancel()
	res := NewSender(s, sched, NewMonoClock()).Run(ctx)
	if res.Complete || len(res.Records) == 0 || len(res.Records) >= len(sched.Arrivals) {
		t.Fatalf("complete %v, %d of %d records", res.Complete, len(res.Records), len(sched.Arrivals))
	}
	for i, r := range res.Records {
		if r.LID != LID(s.Seed, i) || r.Status != 200 {
			t.Fatalf("record %d: %+v", i, r)
		}
	}
}
