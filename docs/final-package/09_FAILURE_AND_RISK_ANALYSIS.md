# 09 — Failure and risk analysis

Evidence levels: [SIM] simulated, [UNIT] unit/property-tested, [DOCS] from official documentation, [UNVERIFIED] must be proven
on the testbed. Measured numbers are in `08_BENCHMARK_AND_RESULTS.md`; this file lists mechanisms, mitigations and residual risk.

## 1. Invariants (C3-CG2)

| # | Invariant | Mechanism | Evidence |
|---|---|---|---|
| I1 | never pick an endpoint outside the allow-list | allow-list from EndpointSlices; pick dropped + counted otherwise | [UNIT in Go microbenchmark test: never picks excluded pods]; real [UNVERIFIED] |
| I2 | client headers never set class, endpoint or feedback | class from route table; strip `x-graybench-*` and `x-gateway-destination-endpoint` at the route | [UNVERIFIED] spoof suite M8.5 |
| I3 | ≤ ⌊R/2⌋ pods excluded per class | guard in the state machine | [UNIT] test_I3 on two4u/major2/multi4u/cell8z; [SIM] 100 % of confirmatory runs |
| I4 | no exclusion while util_high | guard; occupancy from pod-reported in-flight | [UNIT] test_I4_I5 |
| I5 | no exclusion when accused ≥ ⌈R/2⌉ | shared-failure guard | [UNIT] test_I4_I5; [SIM] fleet2, classw2, dbshared2, major2 |
| I6 | exclusion only with fresh evidence on 2 consecutive ticks | per-cell fresh flag | [UNIT] test_I6; EST-1: 0 false accusations in 40 healthy cell-hours |
| I7 | probe load ≤ 1.5 % of fleet slot capacity | one fleet bucket | [UNIT] test_I7; [SIM] max over confirmatory runs in `08` |
| I8 | pod epoch change resets that pod's cells | receipt epoch | [UNIT] test_epoch; [SIM] restart2 |
| I9 | picker error/timeout → no destination header (fallback LB) | fail-safe wrapper, 5 ms budget | [SIM] crash2/flaky2/part2; real [UNVERIFIED] Gate C0 |
| I10 | seeded randomness, deterministic replay | injected RNG | [UNIT] parity tests reproduce stored rows |
| I11 (new) | receipt components must explain picker-observed latency | plausibility bound | [UNIT] test_plausibility (spoof2) |
| I12 (new) | evidence exchange failure degrades to local evidence, never blocks routing | exchange is asynchronous and optional | [SIM] busdown4u |

## 2. Failure modes

| Failure | Effect | Mitigation | Residual risk |
|---|---|---|---|
| Picker crash / hang | fail-open: Envoy routes by fallback least-request; **protection lost for the outage** | 5 ms budget, ≥ 2 picker replicas (stream-partitioned state, shared evidence), fast cold start (evidence rebuilds in seconds) | [SIM, exploratory] crash2 / flaky2 / part2: affected-class p99/SLO 180–232 % worse than in-proxy per-class Peak-EWMA, affected-class goodput 95.2 % vs 99.7 %; a native class-aware fallback (per-route Peak-EWMA) is not available in stock EG |
| Gateway–picker partition | that gateway alone falls back | same | as above for that gateway's share |
| Evidence-exchange outage | gateways keep local evidence (v1-like) | exchange is optional; per-gateway estimators stay valid | low-share gateways detect late [SIM busdown4u: +30 % vs Peak-EWMA, still −30 % vs v1] |
| Receipt loss | fewer samples | I6, decay, detectability shifts by 1/√(1−p) | slower detection on sparse cells |
| Receipt delay (out-of-band transport) | stale evidence | small τ, fresh rule | 2 s delay measurably slows detection [SIM delay4u: +17 % vs Peak-EWMA, −42 % vs v1] |
| Duplicate / out-of-order receipts | double counting | dedupe by request id (`rid`), discard receipts older than the cell's last update window | [UNVERIFIED] |
| Malformed feedback | none (rejected, counted) | strict parser, fuzzed | [UNVERIFIED] M6.1 |
| Pod lies "fast" | could attract traffic to a slow pod | plausibility bound I11 | a pod that also fakes admission wait is still bounded by picker-observed latency minus reported wait; residual: collusion of wait and service reports shifts blame to wait → ψ penalises it anyway |
| Pod lies "slow" | excludes itself | guards cap damage to ⌊R/2⌋ per class | capacity loss if many pods lie (needs compromise of many pods) |
| Pod restart | stale exclusion | epoch reset | a restarted pod that is still faulty receives traffic until re-detected (~2 ticks); short faults ended by a restart favour Peak-EWMA [SIM restart2: +68 %] |
| Gateway restart | local state lost | evidence exchange repopulates quickly; shares re-estimated | short window of v1-like behaviour [SIM gwrst4u: level with Peak-EWMA, −49 % vs v1] |
| Gateway loss / sudden share change | share estimates stale | EWMA tracking per receipt | [SIM gwloss4, shift4] |
| Invalid EndpointSlices / rapid topology change | allow-list churn | allow-list from the current slice only; new pod cells start empty | [UNVERIFIED] |
| Majority / class-wide / fleet-wide slowdown | nothing to attribute | guards, peer-relative test | correct behaviour is "no action"; ranking still prefers healthier pods |
| Intermittent faults (seconds) | decisions lag on/off transitions | hysteresis, dwell times | measured lagging "false" exclusions at off-transitions [SIM inter4u] |
| Migrating faults | each move needs re-detection | — | per-class Peak-EWMA reacts faster [SIM migr4u] |
| Overload | exclusion would remove capacity | util_high guard blocks exclusions and probes | ranking alone in overload |

## 3. False exclusions — how they are kept low

Peer-relative bound with z = 1.645 on a shrunken estimate; fresh-evidence rule; shared-failure guard; capacity guard;
exclusion scoped to one class; staged recovery. v1's main false-exclusion sources were partitioned evidence on low-share
gateways and stale-evidence counting; both are removed in v2 (pooled evidence, I6).

## 4. Security

Threats and controls as in `architecture.md` §12, plus: receipt v2 fields (in-flight, admission counter) are pod-supplied and
untrusted — they only influence load estimates, are clipped to plausible ranges (in-flight ≤ C × 64, counter monotonic per
epoch) and cannot select an endpoint; the evidence exchange between picker replicas uses mTLS within the cluster and carries
only cell statistics (no request contents). override_host is documented by Envoy as functional but with little production
burn time — GrayBench stays a staging/testbed tool until a security review.

## 5. Integration risks

| Risk | Likelihood | Impact | Fallback |
|---|---|---|---|
| EG cannot route to the picked endpoint (P1 and P2 fail) | medium | high | P3 standalone Envoy; drop deployability claims |
| Response headers not delivered to ext_proc on the chosen path | medium | medium | out-of-band receipt stream keyed by `rid` |
| Contrib Peak-EWMA not usable with EG | high | medium | run that arm on standalone Envoy and say so |
| Added latency > 2 ms | low–medium | high | batch/async receipt handling; shadow only |
| Version drift (EG minor every quarter) | high | low | pin versions; never upgrade mid-study |

## 6. Scalability risks

O(R) per decision and O(R K log R) per tick are cheap up to hundreds of pods (Go microbenchmark in `10`); beyond that use
d sampled candidates. A single shared picker is a throughput and failure-domain bottleneck → per-gateway mode with evidence
exchange is the default.

## 7. Research-validity risks

Simulator stylisation (no network jitter, GC, retries); approximations of ORCA, C3 and Prequal; scenario selection by the
same person who designed the algorithm (mitigated by pre-registration, fresh seeds and adversarial stress scenarios — not
eliminated); simulation-only evidence for every performance claim.
