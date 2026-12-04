// Package loadgen is the GrayBench open-loop load generator (task P-M1.6, tracker M1.6): run spec, schedule, sender
// and output files. cmd/loadgen only parses flags and wires these together.
//
//   - spec.go: the run spec written by the runner (unknown keys rejected, shares sum to 1).
//   - stream.go, zipf.go, schedule.go: the schedule, a pure function of (seed, scenario, spec, class table). Every
//     dimension (arrivals, class, size, key, gateway) draws from its own ChaCha8 stream seeded by
//     SHA-256(seed ‖ scenario ‖ stream name), so changing one dimension never shifts another (common random numbers,
//     07 §4; code-standards §4 rule 9; invariant I10). The whole schedule is precomputed before the run.
//   - clock.go: MonoClock, the loadgen-owned source for feedback.LoadgenMonoUs (aliased as MonoUs to avoid a duplicate
//     clock type; code-standards §4 rule 3).
//   - sender.go, httpclient.go: one dispatcher sleeps until each arrival and starts the request in its own goroutine;
//     it never waits for responses. The HTTP/1.1 client is GrayBench's own (keep-alive pool per target, explicit
//     deadline on every call) because net/http's Transport retries idempotent requests on reused connections; loadgen
//     never retries.
//   - record.go, summary.go: requests.jsonl.gz (brief §E9) and loadgen_summary.json.
//
// Purity: schedule construction has no I/O, no time.Now and no globals; randomness comes only from the seeded streams.
package loadgen
