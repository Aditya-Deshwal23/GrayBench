# GrayBench — updated risk register

Date: 29 Nov 2026. Supersedes nothing: it extends `09_FAILURE_AND_RISK_ANALYSIS.md` (final package) and
`architecture.md` §15. Likelihood (L) and impact (I) are H / M / L; score = L × I with H = 3, M = 2, L = 1.

Evidence labels: `SRC` source-inspected, `UNIT`, `SIM`, NOT VERIFIED. Owners are roles in a two-student team plus a
supervisor: **RL** research lead, **EL** engineering lead, **SV** supervisor.

## Open risks, highest score first

| ID | Risk | Area | L | I | Score | Evidence | Mitigation / action | Trigger or indicator | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| RR-13 | Capacity guard ignores endpoint churn: more than ⌊R/2⌋ of a class's pods stay excluded after a rolling update or scale-down | algorithm | H | H | 9 | `SRC` (fixed R in code) | P0-4 cap-release rule and property test; AT-K02 | any `excluded_k > ⌊R_k/2⌋` in a property test or testbed run | EL | open — fix specified |
| RR-17 | Source-of-truth files still describe C3-CG v1, so an assistant would implement the wrong system | process | H | H | 9 | `SRC` | P1-7 amendments appended before any code (Step 0) | a prompt or PR referencing `caps_policies.C3Caps`, `G_eff` or EnvoyPatchPolicy | RL | open — amendments ready |
| RR-01 | Real slow (autocorrelated) noise exceeds the bound's tolerance: false exclusions churn capacity | algorithm / research | M | H | 6 | `SIM` EST-2: 26.6 / 4.6 false accusations per healthy cell-hour at σ 0.30 | P0-3 B0 noise replay gate; PREREG6 candidates (P1-10) | slow-noise sd > 0.10 or replayed rate > 0.02 per healthy cell-hour | RL | open |
| RR-02 | Envoy Gateway behaves differently from its docs: header-removal order, override-header precedence, response headers to ext_proc, `lateResponseHeaders` order | integration | M | H | 6 | `SRC` only | Gate C0 suites AT-I01…I11; P3 standalone Envoy fallback | any C0 test failure | EL | open |
| RR-04 | Real single-pod faults are not class-specific (Gate B0 fails) | research | M | H | 6 | none yet | Re-scope to a fault-characterisation study (existing) | < 3 of 5 fault types pass H1 | RL | open |
| RR-05 | Picker outage or slowness: protection lost and latency added (up to `messageTimeout` per request) | reliability | M | H | 6 | `SIM` +180–232 % vs Peak-EWMA in outages; `SRC` EG timeout default 200 ms | P0-2 explicit fail-open; P0-5 HA gate | `graybench_failopen_total` rising; AT-I03 or AT-K01 failure | EL | open |
| RR-14 | Client header spoofing selects a pod when the picker fails open | security | M | H | 6 | `SRC` (EG Endpoint Override reads a header; route filter runs after routing) | P0-1 early header removal; spoof suite in three picker states | any forged dispatch in AT-I04 | EL | open — fix specified |
| RR-27 | Real picker latency (gRPC, parsing, response phase) misses the 2 ms budget | performance | M | H | 6 | `UNIT` arithmetic only: 0.45 µs p50 at R = 30 | Gate C0 measurement; P2-9 optimisations; out-of-band receipts to keep the response path free | AT-I08 failure | EL | open |
| RR-10 | Two-student capacity versus the expanded test list delays gates | schedule | H | M | 6 | — | Do P0 items first; reuse one runner suite per gate; defer P2/P3; supervisor reviews scope monthly | a gate slips by > 1 month | SV | open |
| RR-07 | override_host's documented security posture ("unknown"; trusted downstream and upstream only) blocks internet-facing use | product / security | H | M | 6 | `SRC` (Envoy docs) | P1-13 security review; Stage 3 limited to staging or internal gateways | review not passed | SV | open |
| RR-18 | Simulator validity: no slow noise, fixed R, no warm-up, instant fail-open, approximated native arms | research | H | M | 6 | `SRC` (simulator code) | Label every result `SIM`; simulator v3 calibrated from A/A (P1-10); H-R6 rank correlation | real ranking of arms differs from the simulated one | RL | open (known) |
| RR-03 | In noisy real clusters per-class Peak-EWMA's smooth ranking beats C3-CG2's binary exclusions | research | M | M | 4 | `SIM` stress: Peak-EWMA wins short or moving faults and has the lower stress worst case | Fair arms (P1-8); pre-declared negative conclusion | H-R2 fails | RL | open (publishable either way) |
| RR-06 | Customers do not recognise or pay for class-specific gray failures | product | M | M | 4 | none: Gate A 0 of 8 interviews | Gate A before any product claim; Stage 1 requires no app change | < 5 of 8 interviews confirm the problem | SV | open |
| RR-08 | Warm-up trap: a cold restarted pod is excluded and cannot warm | algorithm | M | M | 4 | `SRC` (mechanism) | P1-3 cold-start test; candidate only if it fails | AT-R05 < 95 % | RL | open |
| RR-11 | Recovery stalls under overload (probes stop while util_high) | algorithm | M | M | 4 | `SIM` AUD-1: restore 15.9 → 34.6 s, 3 of 12 never | P1-2 candidate in PREREG6 | restore time > 30 s at high load in M8 | RL | open |
| RR-15 | Feedback header (pod UID, timings) leaks to clients when the picker fails mid-response | security | M | M | 4 | `SRC` | P1-6 leak-free transport | any feedback header at a client in AT-I05 | EL | open |
| RR-19 | Real study underpowered | research | M | M | 4 | `07` power table; A/A sd unknown | P1-9 power-based n (≥ 10, cap 30) | MDE > 20 % | RL | open |
| RR-20 | Contrib Peak-EWMA cannot run on Envoy Gateway, so the strongest competitor is missing or unfair | research | M | M | 4 | `SRC`: contrib build, v3alpha, needs an HTTP filter | Run all arms on P3 standalone Envoy of one version if needed (P1-8) | contrib image fails in M4.1 | EL | open |
| RR-21 | BackendUtilization with genuine per-class ORCA is stronger than its simulated approximation | research | M | M | 4 | `SRC` (EG fields); `SIM` arm is an approximation | P1-8: two real metric variants with the same tuning budget | — | RL | open |
| RR-22 | Envoy Gateway version churn (docs now show v1.10) changes fields | integration | M | M | 4 | `SRC` | Pin at M1.1; re-verify every field in report §9 against the pinned version | upgrade notes mention changed fields | EL | open |
| RR-24 | Class-table mismatch between routes and picker produces wrong class evidence | operations | M | M | 4 | `SRC` | P2-4 hash annotation; shadow on mismatch | `graybench_class_table_hash_info` differs between picker and routes | EL | open |
| RR-23 | Probes mirror a non-idempotent request | safety | L | H | 3 | `SRC` (idempotent classes only) | Keep the class-table `idempotent` flag; test that probes never use non-idempotent classes | any probe on a POST/PUT class | EL | mitigated |
| RR-25 | Fault injection in a customer's staging (Stage 1) causes an outage | product / safety | L | H | 3 | — | P2-8: written authorisation, scoped namespace, maximum duration, kill switch | — | SV | open |
| RR-09 | ext_proc cannot provide response flags or the served host | integration | M | L | 2 | NOT VERIFIED | P1-4 disables censoring if flags are absent; P1-5 drops fallback receipts | AT-I10 records unavailability | EL | open |
| RR-12 | The share-estimator freeze (fixed in C3-CG2.1) is carried into the Go core through old golden vectors | algorithm | L | M | 2 | `UNIT` XFAIL; candidate passes | P1-1: golden vectors only from C3-CG2.1, with epoch-change vectors | AT-U02 failure | EL | mitigated in spec |
| RR-16 | A compromised pod reports false receipts (fast, slow, framing, wait inflation) | security | L | M | 2 | `SIM` spoof2 (fast lies); wait lies not simulated | Plausibility bound; binding (P1-5); spoof-wait test (P2-2); guards cap slow lies | AT-R08 failure | RL | open |
| RR-26 | Union of exclusions across picker replicas exceeds half of a class's pods | multi-gateway | L | M | 2 | none | P2-5 measure in M8; P3-3 only if needed | fleet-union fraction > ½ | RL | open |
| RR-28 | PII or secrets in logs | privacy | L | M | 2 | `SRC` | P2-7 field allow-list; AT-X02 log scan | a forbidden field appears in a log | EL | open |
| RR-30 | Allow-list watcher stale (API-server problems); routing to removed pods | reliability | L | M | 2 | `SRC` | P2-4: fail open after 30 s stale | `graybench_allowlist_age_seconds` > 30 | EL | open |
| RR-29 | Novelty is modest; the paper is weaker than hoped | publication | M | L | 2 | `03` novelty ledger | Position as an empirical systems study (unchanged) | reviewer feedback | RL | accepted |

## Risks re-assessed by this audit

| Earlier risk | Change |
|---|---|
| Picker outage (09) | Raised: fail-open also costs up to `messageTimeout` per request (EG default 200 ms) unless P0-2 is applied |
| Header spoofing (09) | Raised: the specified control acts after routing (P0-1) |
| False exclusions (09) | Split: well calibrated under i.i.d. noise (`SIM`); mis-calibrated under slow noise (`SIM` EST-2) |
| Multi-gateway defects D-MG1…4 | Unchanged: pooled evidence repairs them (`SIM`) |
| Shared-picker regret advantage | Unchanged: not adopted (D-018) |

## Closed or non-risks found by the audit (evidence)

| Item | Why closed |
|---|---|
| A pod slow in a majority of its classes escapes exclusion | Not so: μ contains the pod effect, so exclusions happen (16 events); np99 −32.9 % vs Peak-EWMA `SIM` |
| A gateway joining mid-fault confuses state | No: −18.0 % vs Peak-EWMA, −71.1 % vs least-request `SIM` |
| Class fault plus capacity drop violates capacity safety | No (with fixed R): maximum excluded fraction 0.20 `SIM` |
| Excluded cells recover on decaying evidence alone | No: still excluded after 120 s without receipts `UNIT` |
| Exclusion with R = 2, or more than one with R = 3 | Impossible by the guards `UNIT` |
