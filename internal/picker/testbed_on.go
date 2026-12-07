//go:build graybench_testbed

package picker

import (
	"errors"
	"time"

	corev3 "github.com/envoyproxy/go-control-plane/envoy/config/core/v3"
)

// TestbedBuild reports whether this binary carries the testbed-only hooks (build tag graybench_testbed).
const TestbedBuild = true

// ReceivedHeadersRecord is one line of the testbed received-header log (AT-I09): the names of the headers in one
// ext_proc request_headers message and the HMAC of each value under the run key — never a raw value.
type ReceivedHeadersRecord struct {
	PickerMonoNs int64               `json:"picker_mono_ns"`
	RIDHash      string              `json:"rid_hash"`
	Gateway      string              `json:"gateway"`
	Headers      map[string][]string `json:"headers"` // name → HMACs of its values, in message order
}

type testbedHooks struct {
	delay time.Duration // slept before every reply (AT-I03, P-M5.3)
	recv  *JSONLWriter  // received-header log (AT-I09)
}

func (h testbedHooks) beforeReply() {
	if h.delay > 0 {
		time.Sleep(h.delay)
	}
}

func (h testbedHooks) received(s *Server, gw, ridHash string, hdrs []*corev3.HeaderValue) {
	if h.recv == nil {
		return
	}
	m := make(map[string][]string, len(hdrs))
	for _, x := range hdrs {
		m[x.GetKey()] = append(m[x.GetKey()], s.cfg.Hasher.Sum([]byte(headerValue(x))))
	}
	h.recv.Write(ReceivedHeadersRecord{PickerMonoNs: time.Since(s.cfg.Start).Nanoseconds(), RIDHash: ridHash,
		Gateway: gw, Headers: m})
}

// EnableTestbed installs the testbed hooks before serving: delay is slept before every reply (outside the budget
// wrapper, so Envoy sees a stalled picker); recv, if not nil, receives the received-header log and needs the Hasher.
func (s *Server) EnableTestbed(delay time.Duration, recv *JSONLWriter) error {
	if delay < 0 {
		return errors.New("picker: injected delay must be ≥ 0")
	}
	if recv != nil && s.cfg.Hasher == nil {
		return errors.New("picker: the received-header log needs an HMAC key")
	}
	s.tb = testbedHooks{delay: delay, recv: recv}
	return nil
}
