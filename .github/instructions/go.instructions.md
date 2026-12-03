---
applyTo: "**/*.go"
---
# GrayBench Go rules (condensed from code-standards.md §4–§7 and its amendments; the source wins on any difference)
- Never edit sim/frozen, sim/gb5, sim/audit6, sim/gobench or docs/{final-package,refinement,research,history}.
- Purity: internal/c3cg, internal/prequal and internal/feedback are pure — inputs in, outputs out; no I/O, no time.Now, no globals, no logging (return reasons). Time comes in as an argument from the caller's monotonic clock; randomness from an injected seeded source.
- Units in names: durations end in Ms, Us or S; rates in PerS; log-space values start with log.
- Clocks: subtract timestamps only from the same clock on the same host. Typed clocks PodMonoUs, PickerMonoMs, LoadgenMonoUs; no conversions. Pod and picker durations meet only in feedback.PlausibleService (tolerance max(1 ms, 0.1 %·l)).
- Errors: return error; never panic outside main. Any picker error ⇒ no destination header (fail-open) plus a counter; GrayBench never originates a 5xx.
- Timeouts: every network call has an explicit deadline. Picker budget 5 ms; Envoy ext_proc messageTimeout ≥ budget + 1 ms, set explicitly with failOpen: true and processingMode. faultd admin calls 2 s.
- No retries in the data path. Guards read the current allow-listed Ready pod count; cap release keeps excluded ≤ ⌊R_now/2⌋ after every allow-list event. acnt counters are uint64 with modular deltas; re-base snapshots on a pod epoch change.
- Config: YAML validated against a schema at load; unknown keys are errors. Determinism: loadgen arrivals, class draws, sizes and fault schedules are a pure function of (seed, scenario).
- Compatibility: feedback header carries v=1 (a new field ⇒ v=2, parser accepts both for one release); state and console APIs under /v1; classes.yaml schema version checked at start-up (mismatch ⇒ refuse to start).
- Observability: log/slog JSON with component, experiment_id, run_id, rid; ≤ 100 lines/s; metrics prefixed graybench_ and exactly the refinement report §8 catalog; every picker action writes an audit record; traces hash request IDs and never hold query strings, auth, cookies or client IPs.
- Security: no secrets in repo, logs or fixtures; picker RBAC read-only; strip client override and x-graybench-* headers before routing (ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove), route filter only as a second layer; never trust client headers.
- Tests: behaviour or invariant assertions only; go test -race; property and fuzz tests per code-standards §8. Run make check and paste real output.
