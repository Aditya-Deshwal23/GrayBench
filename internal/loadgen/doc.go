// Package loadgen will hold the open-loop scheduler, the class mix, request sizes, per-gateway targeting and the
// JSONL writer used by cmd/loadgen (brief §R1). Latency is measured at the client on the loadgen monotonic clock.
//
// Purity: the scheduler and the mix are pure (injected RNG and clock); I/O stays in the writer and the HTTP client.
//
// Placeholder: no code yet (task P-M1.6).
package loadgen
