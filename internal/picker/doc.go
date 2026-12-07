// Package picker is the GrayBench picker service behind Envoy Gateway ext_proc (brief §S5; architecture.md §7 and
// amendments A6–A8). I/O lives here, not in the pure core (internal/c3cg).
//
// Status (P-M5.1, integration spike): a stub. On every request_headers message it derives the class from method +
// path (internal/classes; client headers are never read for class or endpoint, I2), chooses a uniformly random
// endpoint from the allow-list with an injected seeded source (I10) and sets x-gateway-destination-endpoint to
// "ip:port" (I1: only Ready endpoints of the target Service's EndpointSlices). A 5 ms budget wrapper turns any error,
// recovered panic, budget overrun, empty or stale allow-list, unknown route or non-enforcing mode into an empty
// mutation — fail-open (I9) — and increments graybench_failopen_total{reason}. The C3-CG2.1 logic (M6), receipts and
// response processing (M5.2), modes beyond baseline/enforce (M7.2) and HA (M7.5) are not part of the stub.
//
// Testbed-only behaviour (an injected delay before the reply, a log of received header names with HMAC'd values)
// exists only in binaries built with the build tag graybench_testbed (testbed_on.go); the default build has neither
// (D-037; tests in testbed_off_test.go here and in cmd/picker).
package picker
