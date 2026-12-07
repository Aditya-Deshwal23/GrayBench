//go:build !graybench_testbed

package picker

import corev3 "github.com/envoyproxy/go-control-plane/envoy/config/core/v3"

// TestbedBuild reports whether this binary carries the testbed-only hooks (build tag graybench_testbed). It is false
// in the default build: no delay injection and no received-header log exist here (D-037).
const TestbedBuild = false

type testbedHooks struct{}

func (testbedHooks) beforeReply()                                            {}
func (testbedHooks) received(*Server, string, string, []*corev3.HeaderValue) {}
