# GrayBench — acceptance test matrix

Date: 29 Nov 2026. Every test has an ID, the requirement it protects, the level it runs at, a pass criterion and the gate
that needs it.

**Status values:**
- **PASSED** — executed here; the level is named.
- **DONE** — exploratory measurement executed; no pass/fail.
- **NOT RUN** — not executed.
- **NOT VERIFIED** — depends on an unverified external behaviour.

Nothing was run on Envoy, Envoy Gateway or Kubernetes. "Reference" means the Python C3-CG2 reference inside the simulator
(`gb5/`, `evidence/audit6/`). "Bench core" means the Go arithmetic re-implementation in `evidence/gobench/`, not product code.

## 1. Unit and property tests (Go core, M6–M7, unless noted)

| ID | Requirement | Procedure | Pass criterion | Gate | Status |
|---|---|---|---|---|---|
| AT-U01 | Go core equals the C3-CG2.1 reference | Golden vectors, including ≥ 3 pod-epoch-change vectors | \|Δ\| ≤ 1e-9 on every vector | M6.4 | NOT RUN |
| AT-U02 | Share estimate re-bases on an epoch change (P1-1) | Counter reset at restart | Snapshot ≤ counter within 1 receipt; updates resume within 8 admissions | M6.2 | Reference: frozen XFAIL (defect shown), candidate **PASSED** `UNIT`; Go NOT RUN |
| AT-U03 | I3 under endpoint churn (P0-4) | Property test, ≥ 10 000 random interleavings of accusations and allow-list changes | After every event `excluded_k ≤ ⌊R_k/2⌋` and candidates ≥ ⌈R_k/2⌉ | M7.1 | NOT RUN |
| AT-U04 | I1: only allow-listed endpoints | Property test | 0 picks outside the allow-list | M7.1 | Bench core: `TestRouteNeverPicksExcluded` **PASSED** `UNIT` (checks excluded cells, not the allow-list); product NOT RUN |
| AT-U05 | I2: client headers never influence decisions | Crafted requests with destination, class and feedback headers | Decision identical to the same request without them | M7.1 | NOT RUN |
| AT-U06 | Guards at small R | R = 2 never excludes; R = 3 at most one | as stated | M7.1 | Reference **PASSED** `UNIT`; Go NOT RUN |
| AT-U07 | I6: 2 fresh ticks before an exclusion | Stale evidence only | No FULL → EXCLUDED transition | M7.1 | Reference **PASSED** `UNIT` (PREREG5 tests); Go NOT RUN |
| AT-U08 | No recovery from evidence decay alone | EXCLUDED cell, 120 s without receipts | Stays EXCLUDED | M7.1 | Reference **PASSED** `UNIT`; Go NOT RUN |
| AT-U09 | Clock typing (P2-1) | Lint / compile check | No arithmetic between pod and picker clock types except `PlausibleService` | M6.1 | NOT RUN |
| AT-U10 | Receipt parser robustness (P1-11) | `go test -fuzz=FuzzParse -fuzztime=10m` | 0 panics; ≤ 4 KB allocated per receipt; > 512 B rejected | M7.2 | NOT RUN |
| AT-U11 | Evidence exchange idempotency (P1-12) | Property test: duplicates, reordering, drops | Totals equal in-order delivery or the message is dropped; never double counted | M7.3 | NOT RUN |
| AT-U12 | Censoring rules (P1-4) | Table of Envoy response flags | UT, UR/UC, UF censored; DC and other downstream outcomes not; flags unavailable → censoring off | M7.2 | NOT RUN |
| AT-U13 | Decision arithmetic within budget | Per-call latency distribution, R = 30, K = 20 | p99 ≤ 2 µs | M6 | Bench core **PASSED** `UNIT`: p50 451 ns, p99 945 ns, p99.9 5.1 µs; product NOT RUN |
| AT-U14 | No mis-binding under duplicate request IDs (P1-5) | Flood with repeated `x-request-id` | 0 receipts attributed to the wrong request | M7.2 | NOT RUN |
| AT-U15 | Out-of-band receipt flood limit (P1-5) | 10× receipts without a nonce | Rejected; picker CPU ≤ +10 % | M7.2 | NOT RUN |
| AT-U16 | Gateway state garbage collection (P2-6) | Stream peer disappears | State dropped after 60 s | M7.3 | NOT RUN |
| AT-U17 | Probes stop while util_high (current frozen behaviour) | Unit check | No probe tokens while util_high | changes only if PREREG6 adopts P1-2 | Reference **PASSED** `UNIT` (documents behaviour) |

## 2. Simulation tests and experiments

| ID | Purpose | Pass criterion / output | Status |
|---|---|---|---|
| AT-S01 | PREREG5 reproduction and frozen integrity | 11/11 PREREG5 tests; 22 + 23 hashes unchanged | **PASSED** `UNIT`/`SIM` (29 Nov, after the audit runs) |
| AT-S02 | C3-CG2.1 equals frozen C3-CG2 on stored confirmatory rows | identical np99_aff | **PASSED** `SIM` 36/36; extend to all 540 rows in M0.2 |
| AT-S03 | EST-2 / EST-2b calibration under noise | exploratory tables | **DONE** `SIM` |
| AT-S04 | AUD-1 edge cases (majority-of-classes, capacity drop, recovery under surge, gateway join) | exploratory tables | **DONE** `SIM` |
| AT-S05 | PREREG6 (only if AT-R03/R04 fail) | hypotheses in P1-10 | NOT RUN |

## 3. Integration tests — Gate C0 (real proxy)

Run on the path selected at C0 (P1 or P2). Each runs three times: picker healthy, killed, and delayed beyond `messageTimeout`.

| ID | Requirement | Pass criterion | Status |
|---|---|---|---|
| AT-I01 | Dispatch accuracy | Serving pod (svc echo, testbed only) equals the picker's choice for ≥ 99.9 % of 10 000 requests | NOT RUN |
| AT-I02 | Fail-open on picker loss | Killing the picker mid-run adds 0 non-2xx | NOT RUN |
| AT-I03 | Slow picker (P0-2) | With 50 ms injected picker delay: added p99 ≤ `messageTimeout` + 1 ms, 0 non-2xx | NOT RUN |
| AT-I04 | Spoofing (P0-1) | 1 000 requests with a forged override header per picker state → 0 dispatches to the forged target | NOT RUN |
| AT-I05 | No feedback leak (P1-6) | 0 `x-graybench-feedback` headers at clients, in all three states | NOT RUN |
| AT-I06 | Fallback receipt binding (P1-5) | Receipts of fallback-served requests are rejected, or attributed to the host Envoy reports — never to the picker's choice | NOT VERIFIED (needs `selected_host_key` or attributes) |
| AT-I07 | Configuration defaults overridden | Envoy config dump shows `failure_mode_allow: true`, the configured message timeout and the processing mode | NOT RUN |
| AT-I08 | Added latency | p99 ≤ 2 ms and p99.9 ≤ 5 ms at 1 000 req/s per gateway (end to end, both phases) | NOT RUN |
| AT-I09 | Header order | Client-sent override and `x-graybench-*` headers absent from the ext_proc request message and from the upstream request | NOT RUN |
| AT-I10 | Response flags and served host available to the picker | Availability recorded; pass = documented either way | NOT VERIFIED |
| AT-I11 | Class from the route only | A forged class header changes nothing | NOT RUN |

## 4. Kubernetes tests — M8 (testbed)

| ID | Requirement | Pass criterion | Status |
|---|---|---|---|
| AT-K01 | Picker HA, C5 (P0-5) | Kill one of two replicas during a class fault, 10 paired runs: 0 GrayBench non-2xx; fail-open ≤ 2 % in the next 60 s; affected-class np99 ≤ +10 % vs no kill; streams back ≤ 2 s. Thresholds fixed in the stamped M8 safety protocol before the first enforce run | NOT RUN |
| AT-K02 | Endpoint churn (P0-4) | Rolling update of the svc Deployment during a class fault: I3 holds at every tick; 0 non-2xx | NOT RUN |
| AT-K03 | Gateway restart | Restart one Envoy pod during a class fault: 0 GrayBench non-2xx; exclusion state intact | NOT RUN |
| AT-K04 | Allow-list staleness (P2-4) | Block the API server: fail open within 30 s, recover on resync | NOT RUN |
| AT-K05 | Rollback (existing) | Mode `baseline` takes effect ≤ 5 s | NOT RUN |
| AT-K06 | Class-table mismatch (P2-4) | Picker enters shadow mode when route and picker hashes differ | NOT RUN |

## 5. Real-resource-fault tests — Gate B0, M8.5, M11

| ID | Requirement | Pass criterion | Status |
|---|---|---|---|
| AT-R01 | Fault realism (H1) | ≥ 3 of 5 fault types: affected-class p99 ≥ 2× baseline with every other class ≤ 1.25× | NOT RUN |
| AT-R02 | A/A control | Two identical arms do not differ (95 % CI includes 0) | NOT RUN |
| AT-R03 | Slow-noise level (P0-3) | sd of decayed means minus the i.i.d. prediction ≤ 0.10 log-units, per class and per pod | NOT RUN |
| AT-R04 | Replayed false accusations (P0-3) | Frozen rule on logged A/A receipts ≤ 0.02 per healthy cell-hour | NOT RUN |
| AT-R05 | Warm-up (P1-3) | Restarted healthy pod FULL for all classes ≤ 60 s in ≥ 95 % of 20 restarts | NOT RUN |
| AT-R06 | Recovery after a fault at normal load | Restore ≤ 30 s (target) | NOT RUN |
| AT-R07 | Negative controls | Class-wide dependency slowdown, fleet-wide CPU and a 3-of-5-pod majority fault → 0 exclusions | NOT RUN |
| AT-R08 | Lying pod (P2-2) | Fast lies: bound restores exclusion. Wait lies: traffic still moves away (ψ) or the class is excluded | NOT RUN |
| AT-R09 | Probe load | ≤ 1.5 % (+1 slot-second) in every run | NOT RUN (simulated max 1.19 % conf, 1.39 % stress) |

## 6. Observability, security and operations

| ID | Requirement | Pass criterion | Status |
|---|---|---|---|
| AT-O01 | Metric catalog (report §8) | Every metric exported with unit and age; console marks stale data; no unlisted metric shown | NOT RUN |
| AT-X01 | Least privilege | `kubectl auth can-i` matrix: picker reads EndpointSlices/Services in its namespace only; product chart has no runner or faultd | NOT RUN |
| AT-X02 | No sensitive data in logs | Scan: no query strings, auth/cookie headers or client IPs; request IDs hashed in traces | NOT RUN |
| AT-X03 | Dependencies | govulncheck, pip-audit, npm audit: no high or critical findings | NOT RUN |
| AT-X04 | Fault-injection authorisation | faultd: 401 without token; NetworkPolicy blocks everything but the runner | NOT RUN |
| AT-X05 | Image provenance | All images pinned by digest; contrib Envoy image only in the testbed | NOT RUN |
| AT-X06 | Misbehaving-picker alarm (P3-1) | Alert when a pod gets > 3× its fair class share for > 30 s | NOT RUN (P3) |
| AT-X07 | override_host security review (P1-13) | Written review of T1–T19 with test results, signed off | NOT RUN |

## 7. Product

| ID | Requirement | Pass criterion | Status |
|---|---|---|---|
| AT-P01 | Gate A (customer problem) | ≥ 5 of 8 platform/SRE interviews confirm the problem | NOT RUN (0 interviews) |
| AT-P02 | Stage 1 without application changes (P2-8) | Full assessment dry run on the testbed with external faults only | NOT RUN |

## 8. Research gates (thresholds unchanged; additions in bold)

| Gate | Pass criterion | Needs |
|---|---|---|
| G-B0 (month 3) | ≥ 3 of 5 fault types class-specific and A/A passes; **AT-R03 and AT-R04 reported** (they gate enforce mode, not B0) | AT-R01…R04 |
| G-C0 (month 5) | Dispatch, fail-open, spoofing, ≤ 2 ms; **plus AT-I03…I11** | AT-I01…I11 |
| Enforce mode (M8.2) | **AT-R03, AT-R04, AT-K01, AT-K02 pass** | — |
| G-P (month 12) | Safety holds in M8.2/M8.5 and validation shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest | AT-K*, AT-R05…R09 |
| G-B2 (month 17) | Pre-registered confirmatory hypotheses as frozen in PREREG-R (month 15) | PREREG-R |
