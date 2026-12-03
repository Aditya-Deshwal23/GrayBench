package feedback

// Header names that GrayBench components exchange with Envoy (brief §S4, §S7; architecture amendment A7).

// HeaderPod is the testbed-only svc response header that echoes the serving pod's UID (AT-I01; off in the product
// profile).
const HeaderPod = "x-graybench-pod"

// HeaderClass is a GrayBench-internal class header name; clients must never be able to set it (spoof suite, P17).
const HeaderClass = "x-graybench-class"

// HeaderDestinationEndpoint is the Endpoint Override header the picker sets (P2, architecture amendment A6).
const HeaderDestinationEndpoint = "x-gateway-destination-endpoint"

// EarlyRemovedRequestHeaders is the canonical list of request headers that the Gateway's ClientTrafficPolicy removes
// with spec.headers.earlyRequestHeaders.remove, before routing (amendment A7; threats T1–T2): the override header and
// every x-graybench-* header name. The EG v1.9 API documents exact names only, no prefix match
// (deploy/EG_V1_9_4_DOC_CHECK.md row P2-4), so every name is listed. The Python mirror is
// runner/graybench_runner/headers.py; runner/tests/test_headers_xlang.py checks that both lists agree. Add a new
// x-graybench-* header here and in the mirror in the same change.
var EarlyRemovedRequestHeaders = []string{
	HeaderDestinationEndpoint,
	HeaderClass,
	HeaderName, // x-graybench-feedback
	HeaderPod,
}
