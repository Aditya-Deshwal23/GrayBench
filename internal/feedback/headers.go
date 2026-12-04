package feedback

// Header names that GrayBench components exchange with Envoy (brief §S4, §S7; architecture amendment A7).

// HeaderPod is the testbed-only svc response header that echoes the serving pod's UID (AT-I01; off in the product
// profile).
const HeaderPod = "x-graybench-pod"

// HeaderClass is a GrayBench-internal class header name; clients must never be able to set it (spoof suite, P17).
const HeaderClass = "x-graybench-class"

// HeaderDestinationEndpoint is the Endpoint Override header the picker sets (P2, architecture amendment A6).
const HeaderDestinationEndpoint = "x-gateway-destination-endpoint"

// EarlyRemovedRequestHeaders returns the canonical list removed by the Gateway before routing.
// The Python mirror is runner/graybench_runner/headers.py and the xlang test keeps them equal.
func EarlyRemovedRequestHeaders() []string {
	return []string{
		HeaderDestinationEndpoint,
		HeaderClass,
		HeaderName,
		HeaderPod,
	}
}
