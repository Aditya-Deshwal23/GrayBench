package picker

import (
	"context"
	"encoding/json"
	"io"
	"log/slog"
	"net"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	corev3 "github.com/envoyproxy/go-control-plane/envoy/config/core/v3"
	extprocv3 "github.com/envoyproxy/go-control-plane/envoy/service/ext_proc/v3"
	"github.com/prometheus/client_golang/prometheus/testutil"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/test/bufconn"
	"pgregory.net/rapid"

	"graybench/internal/feedback"
)

var testKey = []byte("0123456789abcdef0123456789abcdef-test-key")

type harness struct {
	srv    *Server
	allow  *AllowList
	clk    *fakeClock
	client extprocv3.ExternalProcessorClient
	conn   *grpc.ClientConn
}

// testBudget is the harness's decision budget wherever a test needs the decision step itself to finish: generous, so
// that scheduler delays under -race on a loaded host cannot turn a decision into a budget fail-open. On a 4-vCPU
// GitHub Codespace the 5 ms DefaultBudget overran while all packages ran their tests in parallel and
// TestPropertyChoiceInCurrentAllowList saw no header (P-OPS1a, 2026-12-08). Only the budget case of
// TestEveryFailOpenReason runs with DefaultBudget.
const testBudget = 2 * time.Second

func newHarness(t *testing.T, mode Mode, decisions *JSONLWriter, budget time.Duration) *harness {
	t.Helper()
	clk := &fakeClock{t: time.Unix(5000, 0)}
	allow := NewAllowList(clk.now, StaleAfterS*time.Second)
	srv, err := NewServer(ServerConfig{Classes: loadTable(t), Allow: allow, Chooser: NewChooser(7), Mode: mode,
		Metrics: NewMetrics(), Decisions: decisions, Hasher: NewHasher(testKey), Budget: budget,
		Log: slog.New(slog.NewTextHandler(io.Discard, nil))})
	if err != nil {
		t.Fatal(err)
	}
	lis := bufconn.Listen(1 << 20)
	gs := grpc.NewServer()
	extprocv3.RegisterExternalProcessorServer(gs, srv)
	go func() { _ = gs.Serve(lis) }()
	conn, err := grpc.NewClient("passthrough:///bufnet",
		grpc.WithContextDialer(func(ctx context.Context, _ string) (net.Conn, error) { return lis.DialContext(ctx) }),
		grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = conn.Close(); gs.Stop() })
	return &harness{srv: srv, allow: allow, clk: clk, client: extprocv3.NewExternalProcessorClient(conn), conn: conn}
}

func hv(k, v string) *corev3.HeaderValue { return &corev3.HeaderValue{Key: k, RawValue: []byte(v)} }

func reqHeaders(method, path, rid string, extra ...*corev3.HeaderValue) *extprocv3.ProcessingRequest {
	h := []*corev3.HeaderValue{hv(":method", method), hv(":path", path), hv(":authority", "graybench.test")}
	if rid != "" {
		h = append(h, hv("x-request-id", rid))
	}
	h = append(h, extra...)
	return &extprocv3.ProcessingRequest{Request: &extprocv3.ProcessingRequest_RequestHeaders{
		RequestHeaders: &extprocv3.HttpHeaders{Headers: &corev3.HeaderMap{Headers: h}, EndOfStream: true}}}
}

// roundTrip opens a stream (as Envoy does per request), sends msgs and returns the replies.
func (h *harness) roundTrip(t *testing.T, msgs ...*extprocv3.ProcessingRequest) []*extprocv3.ProcessingResponse {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	st, err := h.client.Process(ctx)
	if err != nil {
		t.Fatal(err)
	}
	var out []*extprocv3.ProcessingResponse
	for _, m := range msgs {
		if err := st.Send(m); err != nil {
			t.Fatal(err)
		}
		r, err := st.Recv()
		if err != nil {
			t.Fatal(err)
		}
		out = append(out, r)
	}
	_ = st.CloseSend()
	return out
}

// destination returns the x-gateway-destination-endpoint set by a request_headers reply, or "".
func destination(t *testing.T, r *extprocv3.ProcessingResponse) string {
	t.Helper()
	rh := r.GetRequestHeaders()
	if rh == nil {
		t.Fatalf("not a request_headers reply: %v", r)
	}
	var dst string
	for _, o := range rh.GetResponse().GetHeaderMutation().GetSetHeaders() {
		if o.GetHeader().GetKey() != feedback.HeaderDestinationEndpoint {
			t.Fatalf("unexpected header set: %v", o)
		}
		if o.GetAppendAction() != corev3.HeaderValueOption_OVERWRITE_IF_EXISTS_OR_ADD {
			t.Fatalf("append action %v", o.GetAppendAction())
		}
		dst = string(o.GetHeader().GetRawValue())
	}
	if len(rh.GetResponse().GetHeaderMutation().GetRemoveHeaders()) != 0 || rh.GetResponse().GetBodyMutation() != nil ||
		rh.GetResponse().GetStatus() != extprocv3.CommonResponse_CONTINUE {
		t.Fatalf("reply does more than set the header: %v", r)
	}
	return dst
}

func failOpenCount(h *harness, r Reason) float64 {
	return testutil.ToFloat64(h.srv.cfg.Metrics.failOpen.WithLabelValues(string(r)))
}

var eps5 = []string{"10.244.1.2:8080", "10.244.1.3:8080", "10.244.2.2:8080", "10.244.2.3:8080", "10.244.2.4:8080"}

func TestOverrideSetsAnAllowListedEndpoint(t *testing.T) {
	h := newHarness(t, ModeEnforce, nil, testBudget)
	h.allow.Replace(eps5)
	for i := 0; i < 50; i++ {
		d := destination(t, h.roundTrip(t, reqHeaders("GET", "/api/search?size=1", "rid"))[0])
		if !h.allow.Contains(d) {
			t.Fatalf("destination %q not allow-listed", d)
		}
	}
	for _, r := range FailOpenReasons() {
		if n := failOpenCount(h, r); n != 0 {
			t.Fatalf("failopen{%s} = %v", r, n)
		}
	}
	st := h.srv.Stats()
	if st.StreamsOpened != 50 || st.Messages != 50 || len(st.Peers) != 1 {
		t.Fatalf("stats %+v", st)
	}
}

func TestEveryFailOpenReason(t *testing.T) {
	cases := []struct {
		reason Reason
		setup  func(h *harness)
		req    *extprocv3.ProcessingRequest
	}{
		{ReasonUnknownRoute, func(h *harness) { h.allow.Replace(eps5) }, reqHeaders("GET", "/api/unknown", "r")},
		{ReasonError, func(h *harness) { h.allow.Replace(eps5) }, reqHeaders("GET", "", "r")},
		{ReasonNoCandidates, func(h *harness) { h.allow.Replace(nil) }, reqHeaders("GET", "/api/read", "r")},
		{ReasonAllowlistStale, func(*harness) {}, reqHeaders("GET", "/api/read", "r")}, // never synced
		{ReasonAllowlistStale, func(h *harness) { h.allow.Replace(eps5); h.clk.add(31 * time.Second) },
			reqHeaders("GET", "/api/read", "r")},
		{ReasonBudget, func(h *harness) {
			h.allow.Replace(eps5)
			h.srv.decide = func(Request, Snapshot) Decision {
				time.Sleep(2 * time.Second) // far beyond the budget; the reply must not wait for it
				return Decision{Class: "read", Chosen: eps5[0], Reason: ReasonOverride}
			}
		}, reqHeaders("GET", "/api/read", "r")},
		{ReasonError, func(h *harness) { // recovered panic inside the budget wrapper
			h.allow.Replace(eps5)
			h.srv.decide = func(Request, Snapshot) Decision { panic("boom") }
		}, reqHeaders("GET", "/api/read", "r")},
		{ReasonError, func(h *harness) { // I1 guard: an endpoint outside the allow-list is never returned
			h.allow.Replace(eps5)
			h.srv.decide = func(Request, Snapshot) Decision {
				return Decision{Class: "read", Chosen: "10.9.9.9:8080", Reason: ReasonOverride}
			}
		}, reqHeaders("GET", "/api/read", "r")},
	}
	for _, c := range cases {
		t.Run(string(c.reason), func(t *testing.T) {
			budget := testBudget
			if c.reason == ReasonBudget {
				budget = DefaultBudget // the production budget, against a 2 s stall
			}
			h := newHarness(t, ModeEnforce, nil, budget)
			c.setup(h)
			start := time.Now()
			if d := destination(t, h.roundTrip(t, c.req)[0]); d != "" {
				t.Fatalf("fail-open reply set %q", d)
			}
			if c.reason == ReasonBudget && time.Since(start) > time.Second {
				t.Fatalf("budget overrun reply took %v (the %v budget must cut the 2 s stall)", time.Since(start),
					DefaultBudget)
			}
			if n := failOpenCount(h, c.reason); n != 1 {
				t.Fatalf("failopen{%s} = %v", c.reason, n)
			}
		})
	}
	t.Run("mode", func(t *testing.T) {
		h := newHarness(t, ModeBaseline, nil, testBudget)
		h.allow.Replace(eps5)
		if d := destination(t, h.roundTrip(t, reqHeaders("GET", "/api/read", "r"))[0]); d != "" {
			t.Fatalf("baseline set %q", d)
		}
		if n := failOpenCount(h, ReasonMode); n != 1 {
			t.Fatalf("failopen{mode} = %v", n)
		}
	})
}

func TestStreamSurvivesAPanicAndAnswersOtherPhases(t *testing.T) {
	h := newHarness(t, ModeEnforce, nil, testBudget)
	h.allow.Replace(eps5)
	calls := 0
	h.srv.decide = func(r Request, s Snapshot) Decision {
		calls++
		if calls == 1 {
			panic("first decision panics")
		}
		return Decide(ModeEnforce, r, h.srv.cfg.Classes, s, h.srv.cfg.Chooser)
	}
	resp := h.roundTrip(t, reqHeaders("GET", "/api/read", "a"), reqHeaders("GET", "/api/read", "b"),
		&extprocv3.ProcessingRequest{Request: &extprocv3.ProcessingRequest_ResponseHeaders{
			ResponseHeaders: &extprocv3.HttpHeaders{}}})
	if destination(t, resp[0]) != "" || destination(t, resp[1]) == "" {
		t.Fatal("panic must fail open and the next request on the same stream must be served")
	}
	if resp[2].GetResponseHeaders() == nil || resp[2].GetResponseHeaders().GetResponse() != nil {
		t.Fatalf("response_headers reply %v", resp[2])
	}
}

// I2: forged x-graybench-* and override headers in the ext_proc request change neither class nor choice.
func TestForgedHeadersChangeNothing(t *testing.T) {
	forged := []*corev3.HeaderValue{
		hv(feedback.HeaderDestinationEndpoint, "10.9.9.9:8080"), hv(feedback.HeaderClass, "export"),
		hv(feedback.HeaderName, "v=2;svc_us=1"), hv(feedback.HeaderPod, "forged-pod"),
		hv("x-graybench-anything", "x"), hv("x-loadgen-id", "1-1"),
	}
	clean := newHarness(t, ModeEnforce, nil, testBudget)
	dirty := newHarness(t, ModeEnforce, nil, testBudget)
	clean.allow.Replace(eps5)
	dirty.allow.Replace(eps5)
	for i, path := range []string{"/api/read", "/api/list", "/api/search", "/api/export", "/api/read?size=1&key=0"} {
		for j := 0; j < 20; j++ {
			c := destination(t, clean.roundTrip(t, reqHeaders("GET", path, "rid"))[0])
			d := destination(t, dirty.roundTrip(t, reqHeaders("GET", path, "rid", forged...))[0])
			if c != d || d == "10.9.9.9:8080" {
				t.Fatalf("path %d draw %d: clean %q vs forged %q", i, j, c, d)
			}
		}
	}
	// The class comes from method + path only.
	dec := Decide(ModeEnforce, Request{"GET", "/api/read"}, loadTable(t), Snapshot{Endpoints: eps5}, NewChooser(1))
	if dec.Class != "read" {
		t.Fatalf("class %q", dec.Class)
	}
}

// I1 (rapid property): under random allow-list churn every returned endpoint is in the allow-list current at the
// reply, and an empty allow-list never yields a header.
func TestPropertyChoiceInCurrentAllowList(t *testing.T) {
	h := newHarness(t, ModeEnforce, nil, testBudget)
	rapid.Check(t, func(rt *rapid.T) {
		pool := []string{"10.0.0.1:8080", "10.0.0.2:8080", "10.0.0.3:8080", "10.0.0.4:8080", "10.0.0.5:8080",
			"10.0.0.6:8080", "[fd00::1]:8080"}
		steps := rapid.IntRange(1, 30).Draw(rt, "steps")
		for i := 0; i < steps; i++ {
			cur := rapid.SliceOfDistinct(rapid.SampledFrom(pool), func(s string) string { return s }).Draw(rt, "set")
			h.allow.Replace(cur)
			d := destination(t, h.roundTrip(t, reqHeaders("GET", "/api/list?size=2", "r"))[0])
			if len(cur) == 0 {
				if d != "" {
					rt.Fatalf("header %q with an empty allow-list", d)
				}
				continue
			}
			found := false
			for _, e := range cur {
				found = found || e == d
			}
			if !found {
				rt.Fatalf("chose %q outside %v", d, cur)
			}
		}
	})
}

func TestDecisionLogHasHashesOnly(t *testing.T) {
	dir := t.TempDir()
	path, err := RunFile(dir, "run-1", "picker-decisions-p.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	w, err := OpenJSONL(path, 16)
	if err != nil {
		t.Fatal(err)
	}
	h := newHarness(t, ModeEnforce, w, testBudget)
	h.allow.Replace(eps5)
	const rid = "3f1c8a52-raw-request-id"
	h.roundTrip(t, reqHeaders("GET", "/api/search?size=1&secret=q", rid, hv("authorization", "Bearer s3cr3t")))
	h.roundTrip(t, reqHeaders("GET", "/nope", rid))
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Clean(path))
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range []string{rid, "secret", "s3cr3t", "size=1", "authorization"} {
		if strings.Contains(string(raw), s) {
			t.Fatalf("decision log contains %q", s)
		}
	}
	lines := strings.Split(strings.TrimSpace(string(raw)), "\n")
	if len(lines) != 2 {
		t.Fatalf("%d lines", len(lines))
	}
	var rec map[string]any
	if err := json.Unmarshal([]byte(lines[0]), &rec); err != nil {
		t.Fatal(err)
	}
	keys := []string{"picker_mono_ns", "rid_hash", "gateway", "class", "chosen", "reason"}
	if len(rec) != len(keys) {
		t.Fatalf("record keys %v", rec)
	}
	for _, k := range keys {
		if _, ok := rec[k]; !ok {
			t.Fatalf("missing %q in %v", k, rec)
		}
	}
	if rec["rid_hash"] != NewHasher(testKey).Sum([]byte(rid)) || rec["reason"] != "override" || rec["class"] != "search" {
		t.Fatalf("record %v", rec)
	}
	var rec2 DecisionRecord
	if err := json.Unmarshal([]byte(lines[1]), &rec2); err != nil || rec2.Reason != ReasonUnknownRoute || rec2.Chosen != "" {
		t.Fatalf("second record %+v %v", rec2, err)
	}
}

func TestRunFileRejectsUnsafeParts(t *testing.T) {
	for _, c := range [][3]string{{"", "r", "f"}, {"/d", "none", "f"}, {"/d", "../x", "f"}, {"/d", "r", "a/b"},
		{"/d", "", "f"}, {"/d", "r", ".hidden"}} {
		if _, err := RunFile(c[0], c[1], c[2]); err == nil {
			t.Fatalf("%v accepted", c)
		}
	}
}

func TestLoadHasherNeedsALongKey(t *testing.T) {
	dir := t.TempDir()
	short := filepath.Join(dir, "short")
	long := filepath.Join(dir, "long")
	_ = os.WriteFile(short, []byte("tooshort\n"), 0o600)
	_ = os.WriteFile(long, append(append([]byte{}, testKey...), '\n'), 0o600)
	if _, err := LoadHasher(short); err == nil {
		t.Fatal("short key accepted")
	}
	hs, err := LoadHasher(long)
	if err != nil || hs.Sum([]byte("x")) != NewHasher(testKey).Sum([]byte("x")) {
		t.Fatalf("long key: %v", err)
	}
}

// R-021: the metrics endpoint carries only catalog metrics — the stub exports graybench_failopen_total alone.
func TestMetricsOnlyCatalog(t *testing.T) {
	m := NewMetrics()
	m.FailOpen(ReasonBudget)
	m.FailOpen(ReasonOverride)
	rec := httptest.NewRecorder()
	m.Handler().ServeHTTP(rec, httptest.NewRequest("GET", "/metrics", nil))
	body := rec.Body.String()
	for _, line := range strings.Split(body, "\n") {
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		if !strings.HasPrefix(line, "graybench_failopen_total{") {
			t.Fatalf("non-catalog metric line %q", line)
		}
	}
	if !strings.Contains(body, `graybench_failopen_total{reason="budget"} 1`) ||
		!strings.Contains(body, `graybench_failopen_total{reason="mode"} 0`) ||
		strings.Contains(body, "override") {
		t.Fatalf("metrics:\n%s", body)
	}
}
