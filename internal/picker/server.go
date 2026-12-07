package picker

import (
	"errors"
	"fmt"
	"io"
	"log/slog"
	"sort"
	"sync"
	"sync/atomic"
	"time"

	corev3 "github.com/envoyproxy/go-control-plane/envoy/config/core/v3"
	extprocv3 "github.com/envoyproxy/go-control-plane/envoy/service/ext_proc/v3"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/peer"
	"google.golang.org/grpc/status"

	"graybench/internal/feedback"
)

// DefaultBudget is the picker's processing budget per request (brief §S5, invariant I9; code-standards §4 rule 5).
const DefaultBudget = 5 * time.Millisecond

// Header names the picker reads from the ext_proc request (pseudo-headers and the Envoy-generated request id). No other
// request header is read (I2).
const (
	headerMethod    = ":method"
	headerPath      = ":path"
	headerRequestID = "x-request-id"
)

// ServerConfig configures the ext_proc server.
type ServerConfig struct {
	Classes   Classifier
	Allow     *AllowList
	Chooser   *Chooser
	Mode      Mode
	Budget    time.Duration // 0 = DefaultBudget
	Metrics   *Metrics
	Decisions *JSONLWriter // optional decision log (testbed); needs Hasher
	Hasher    *Hasher
	Log       *slog.Logger
	Start     time.Time // origin of picker_mono_ns (monotonic)
}

// Server is the Envoy ext_proc ExternalProcessor service of the stub.
type Server struct {
	extprocv3.UnimplementedExternalProcessorServer
	cfg ServerConfig

	// decide is the decision step inside the budget wrapper; tests replace it to inject panics, errors and stalls.
	decide func(Request, Snapshot) Decision
	tb     testbedHooks // zero (no-op) unless a graybench_testbed binary enables it

	streamsOpened atomic.Uint64
	streamsOpen   atomic.Int64
	messages      atomic.Uint64
	peersMu       sync.Mutex
	peers         map[string]uint64 // gateway (peer address) → streams opened
	errLogs       atomic.Uint64
}

// NewServer validates cfg and returns the server.
func NewServer(cfg ServerConfig) (*Server, error) {
	if cfg.Classes == nil || cfg.Allow == nil || cfg.Chooser == nil || cfg.Metrics == nil || cfg.Log == nil {
		return nil, errors.New("picker: classes, allow-list, chooser, metrics and logger are required")
	}
	if _, ok := ParseMode(string(cfg.Mode)); !ok {
		return nil, fmt.Errorf("picker: unknown mode %q", cfg.Mode)
	}
	if cfg.Budget == 0 {
		cfg.Budget = DefaultBudget
	}
	if cfg.Budget < 0 {
		return nil, errors.New("picker: budget must be > 0")
	}
	if cfg.Decisions != nil && cfg.Hasher == nil {
		return nil, errors.New("picker: the decision log needs an HMAC key")
	}
	if cfg.Start.IsZero() {
		cfg.Start = time.Now()
	}
	s := &Server{cfg: cfg, peers: map[string]uint64{}}
	s.decide = func(r Request, snap Snapshot) Decision { return Decide(cfg.Mode, r, cfg.Classes, snap, cfg.Chooser) }
	return s, nil
}

// StreamStats is what the server observed about ext_proc streams and connections.
type StreamStats struct {
	StreamsOpened uint64            `json:"streams_opened"`
	StreamsOpen   int64             `json:"streams_open"`
	Messages      uint64            `json:"messages"`
	Peers         map[string]uint64 `json:"peers"` // peer address (one per connection) → streams opened
}

// Stats returns a copy of the stream counters.
func (s *Server) Stats() StreamStats {
	s.peersMu.Lock()
	p := make(map[string]uint64, len(s.peers))
	for k, v := range s.peers {
		p[k] = v
	}
	s.peersMu.Unlock()
	return StreamStats{StreamsOpened: s.streamsOpened.Load(), StreamsOpen: s.streamsOpen.Load(),
		Messages: s.messages.Load(), Peers: p}
}

// PeerList returns the peer addresses seen, sorted (logs).
func (st StreamStats) PeerList() []string {
	out := make([]string, 0, len(st.Peers))
	for k := range st.Peers {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

// Process serves one ext_proc stream. The gateway id is the stream's peer address (brief §S5). A panic outside the
// decision step is recovered here; the stream then ends with an error and Envoy proceeds per failOpen (I9).
func (s *Server) Process(stream extprocv3.ExternalProcessor_ProcessServer) (err error) {
	gw := "unknown"
	if p, ok := peer.FromContext(stream.Context()); ok && p.Addr != nil {
		gw = p.Addr.String()
	}
	s.streamsOpened.Add(1)
	s.streamsOpen.Add(1)
	s.peersMu.Lock()
	s.peers[gw]++
	s.peersMu.Unlock()
	defer s.streamsOpen.Add(-1)
	defer func() {
		if r := recover(); r != nil {
			s.cfg.Metrics.FailOpen(ReasonError)
			s.logError("ext_proc stream: panic recovered", "gateway", gw, "panic", fmt.Sprint(r))
			err = status.Error(codes.Internal, "picker: internal error")
		}
	}()
	for {
		req, rerr := stream.Recv()
		if errors.Is(rerr, io.EOF) || status.Code(rerr) == codes.Canceled {
			return nil
		}
		if rerr != nil {
			return rerr
		}
		s.messages.Add(1)
		resp := s.handle(gw, req)
		if resp == nil {
			return status.Error(codes.InvalidArgument, "picker: unsupported ext_proc message")
		}
		s.tb.beforeReply()
		if serr := stream.Send(resp); serr != nil {
			return serr
		}
	}
}

func (s *Server) handle(gw string, req *extprocv3.ProcessingRequest) *extprocv3.ProcessingResponse {
	switch v := req.GetRequest().(type) {
	case *extprocv3.ProcessingRequest_RequestHeaders:
		d := s.onRequestHeaders(gw, v.RequestHeaders)
		return RequestHeadersResponse(d)
	case *extprocv3.ProcessingRequest_ResponseHeaders:
		return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_ResponseHeaders{
			ResponseHeaders: &extprocv3.HeadersResponse{}}}
	case *extprocv3.ProcessingRequest_RequestBody:
		return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_RequestBody{
			RequestBody: &extprocv3.BodyResponse{}}}
	case *extprocv3.ProcessingRequest_ResponseBody:
		return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_ResponseBody{
			ResponseBody: &extprocv3.BodyResponse{}}}
	case *extprocv3.ProcessingRequest_RequestTrailers:
		return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_RequestTrailers{
			RequestTrailers: &extprocv3.TrailersResponse{}}}
	case *extprocv3.ProcessingRequest_ResponseTrailers:
		return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_ResponseTrailers{
			ResponseTrailers: &extprocv3.TrailersResponse{}}}
	}
	return nil
}

// RequestHeadersResponse is the reply to a request_headers message: the destination header for an override, an
// empty mutation (fail-open) otherwise.
func RequestHeadersResponse(d Decision) *extprocv3.ProcessingResponse {
	hr := &extprocv3.HeadersResponse{}
	if d.Reason == ReasonOverride && d.Chosen != "" {
		hr.Response = &extprocv3.CommonResponse{HeaderMutation: &extprocv3.HeaderMutation{
			SetHeaders: []*corev3.HeaderValueOption{{
				Header:       &corev3.HeaderValue{Key: feedback.HeaderDestinationEndpoint, RawValue: []byte(d.Chosen)},
				AppendAction: corev3.HeaderValueOption_OVERWRITE_IF_EXISTS_OR_ADD,
			}},
		}}
	}
	return &extprocv3.ProcessingResponse{Response: &extprocv3.ProcessingResponse_RequestHeaders{RequestHeaders: hr}}
}

func headerValue(h *corev3.HeaderValue) string {
	if len(h.GetRawValue()) > 0 {
		return string(h.GetRawValue())
	}
	return h.GetValue()
}

func (s *Server) onRequestHeaders(gw string, hh *extprocv3.HttpHeaders) Decision {
	var req Request
	var rid string
	hdrs := hh.GetHeaders().GetHeaders()
	for _, h := range hdrs {
		switch h.GetKey() {
		case headerMethod:
			req.Method = headerValue(h)
		case headerPath:
			req.Path = headerValue(h)
		case headerRequestID:
			rid = headerValue(h)
		}
	}
	ridHash := ""
	if s.cfg.Hasher != nil && rid != "" {
		ridHash = s.cfg.Hasher.Sum([]byte(rid))
	}
	s.tb.received(s, gw, ridHash, hdrs)

	d := s.withBudget(req)
	if d.Reason == ReasonOverride && !s.cfg.Allow.Contains(d.Chosen) {
		// I1 guard: the endpoint left the allow-list between the snapshot and the reply.
		s.logError("decision dropped: endpoint left the allow-list", "chosen", d.Chosen)
		d = Decision{Class: d.Class, Reason: ReasonError}
	}
	s.cfg.Metrics.FailOpen(d.Reason)
	if s.cfg.Decisions != nil {
		s.cfg.Decisions.Write(DecisionRecord{PickerMonoNs: time.Since(s.cfg.Start).Nanoseconds(), RIDHash: ridHash,
			Gateway: gw, Class: d.Class, Chosen: d.Chosen, Reason: d.Reason})
	}
	return d
}

// withBudget runs the decision step in its own goroutine and waits at most the budget. A panic in the step is
// recovered at this handler boundary (reason error); an overrun gives reason budget. Either way: no header (I9).
func (s *Server) withBudget(req Request) Decision {
	ch := make(chan Decision, 1)
	go func() {
		defer func() {
			if r := recover(); r != nil {
				s.logError("decision: panic recovered", "panic", fmt.Sprint(r))
				ch <- Decision{Reason: ReasonError}
			}
		}()
		ch <- s.decide(req, s.cfg.Allow.Snapshot())
	}()
	t := time.NewTimer(s.cfg.Budget)
	defer t.Stop()
	select {
	case d := <-ch:
		return d
	case <-t.C:
		return Decision{Reason: ReasonBudget}
	}
}

// logError logs the first 20 errors, then every 1000th (code-standards §6: logs are rate-limited; counts are in
// graybench_failopen_total).
func (s *Server) logError(msg string, args ...any) {
	n := s.errLogs.Add(1)
	if n <= 20 || n%1000 == 0 {
		s.cfg.Log.Error(msg, append(args, "error_count", n)...)
	}
}
