# PREREG-B0 — Gate B0 (fault realism) pre-registration — **DRAFT**

Drafted 2026-11-30, **before any B0 data exists**. No B0 run, pilot or measurement has been made. Status: **DRAFT —
all items marked PROPOSED were approved by the user on 2026-11-30, and conflict C1 was decided (matrix reading) the same
day (§12); still awaiting the items marked UNKNOWN before the final freeze.** The
draft is stamped in `FREEZE-B0-DRAFT.json`; the final freeze will be a new manifest written after approval and before
the first B0 run. This file is never edited after the final freeze; changes after that are dated addenda.

**Revision 5 (2026-12-03): reconciliation with the source documents, still DRAFT.** The values approved by the user on
2026-12-03 are in §13 (decision D-027). Where §13 differs from §2–§12, §13 applies; the earlier text is kept as history
and each superseded place points to §13. Still open before the final freeze: R_B0 (pilot), target pods, final freeze
(§13.12).

**Labels.** **FROZEN** = quoted from a project document (file and section given). **PROPOSED** = drafted here, not in
any document; needs the user's approval. **UNKNOWN** = defined in a document that is not in the workspace.
**OPEN** = documents conflict or a decision is needed. Machine-readable values: `B0-CONFIG.json` (same directory).

---

## 1. Purpose and hypothesis

**H1 (fault realism), FROZEN as a test:** single-pod resource faults on the testbed are *class-specific*: each slows the
request class that depends on the faulted resource while leaving the other classes nearly unaffected.
Source of the test and its name: `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §5, AT-R01 "Fault realism (H1)".

**A/A control, FROZEN as a test:** two identically configured arms do not differ (AT-R02, matrix §5).

Gate B0 asks whether the testbed produces the phenomenon GrayBench studies at all. It does **not** involve the picker
(decision R-017) and does not test C3-CG2.

## 2. Setting (PROPOSED unless stated)

| Item | Value | Label |
|---|---|---|
| Cluster | kind v0.33.0, node image Kubernetes v1.36.4 (digest-pinned), 1 control plane + 2 workers | infrastructure as built 2026-11-30 (`deploy/VERSIONS.md`); node count PROPOSED |
| Gateway | Envoy Gateway v1.9.4; per-class HTTPRoutes; native per-route LeastRequest load balancing | EG pin: user decision 2026-11-30. "Fallback LB = per-route LeastRequest" — refinement report §9 |
| Service pods | R = 5 svc pods | user instruction 2026-11-30 ("start with 5 pods"); consistent with "a testbed with R = 5 and K = 4" (report §3 A-1, illustrative) — PROPOSED as the B0 value |
| Request classes | **UNKNOWN** — the class table is in `architecture.md` §4 (missing). The user has named four classes (read, list, search, export); no document present confirms these names or their resources | UNKNOWN |
| Latency measurement | at the client (loadgen), per request, monotonic clock of the loadgen process | PROPOSED; "Latency is measured at the client" — strategy §4 Stage 1 |

> **Revision 5:** request classes resolved from `architecture.md` §4 (`read`, `list`, `search`, `export`); class mix
> and sizes fixed — §13.2.

## 3. Pass / fail criterion — FROZEN, quoted exactly

| Element | Exact text | Source |
|---|---|---|
| Gate | "≥ 3 of 5 fault types class-specific and A/A passes; **AT-R03 and AT-R04 reported** (they gate enforce mode, not B0)" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §8, row "G-B0 (month 3)" |
| H1 | "≥ 3 of 5 fault types: affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×" | matrix §5, AT-R01 |
| H1 + A/A, milestone form | "≥ 3 of 5 fault types give affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×, and the A/A control passes (two identical arms do not differ); **added:** slow-noise sd and replayed false-accusation rate reported, gate P0-3 evaluated" | `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md`, Milestone exit criteria, Gate B0 |
| A/A | "Two identical arms do not differ (95 % CI includes 0)" | matrix §5, AT-R02 |
| AT-R03 (reported) | "sd of decayed means minus the i.i.d. prediction ≤ 0.10 log-units, per class and per pod" | matrix §5 |
| AT-R04 (reported) | "Frozen rule on logged A/A receipts ≤ 0.02 per healthy cell-hour" | matrix §5 |

**Conflict C1 (`docs/history/PLAN_2026-11-30.md` §3.6, question 8; `PLAN.md` until R3) — DECIDED by the user on 2026-11-30: matrix reading (§12).** The matrix
says AT-R03/R04 "gate enforce mode, not B0"; the refinement report §16 item 3 says "Make the noise-calibration replay
part of Gate B0 (month 3)". The user chose the matrix reading: the B0 decision rests on H1 and A/A only; AT-R03/R04 are
reported at B0 and gate enforce mode (R-009). `B0-CONFIG.json` `noise_gate_in_b0` = `false`.

**AT-R03 / AT-R04 cannot be computed yet:** they need receipts in the (unspecified) v2 wire format and the frozen
estimator from `gb5/` / `frozen/`, which are missing. `analyze_b0.py` reports them as `NOT COMPUTED`.

> **Revision 5:** the frozen estimator is now in the repo (`sim/gb5/`, `sim/frozen/`, imported in R1). AT-R03/R04 stay
> `NOT COMPUTED` until receipts are logged (§13.8), the residual model is fitted (§13.7) and the replay harness exists.

### 3.1 Operationalisation of the frozen criterion — PROPOSED

The documents do not say how per-run values are aggregated across seeds. Proposed, fixed before any data:

1. **Window.** Only requests whose client-side send time is in `[warmup_s, warmup_s + measure_s)` of the run count.
2. **Responses counted.** Only 2xx responses enter the latency percentile; the non-2xx count is reported per run.
3. **p99.** Nearest-rank: the ⌈0.99·n⌉-th smallest latency of the run's counted requests of that class.
4. **Paired ratio.** For fault type *f*, seed *s*, class *k*: `ratio = p99(fault f, s, k) / p99(baseline, s, k)`.
5. **Aggregate.** Geometric mean of the paired ratios over all pair seeds; its 95 % t-interval (on log ratios) is reported.
6. **Class-specific (per fault type).** Geometric-mean ratio of the affected class **≥ 2.0** and of **every** other
   class **≤ 1.25** (inclusive bounds, as written: "≥", "≤").
7. **H1 passes** when at least 3 of the 5 fault types are class-specific.
8. **A/A passes** when, for every class, the 95 % t-interval of the paired differences `log p99(aa_a) − log p99(aa_b)`
   over the A/A seeds includes 0. No multiplicity adjustment (the frozen text says "95 % CI").
9. **B0 decision** (C1 decided as "matrix", §12): PASS iff H1 passes and A/A passes; AT-R03/R04 reported.

## 4. Fault types

| ID | Fault | Label / source |
|---|---|---|
| F-DBPOOL | DB-pool exhaustion on one pod | FROZEN name: "DB-pool exhaustion on one pod … F-DBPOOL in B0 (AT-R01)" — report §6 |
| F-CPU | CPU contention on one pod | FROZEN name: "CPU contention on one pod … F-CPU (AT-R01)" — report §6 |
| F-LOCK | Lock contention (one class) | FROZEN name: "Lock contention (one class) … F-LOCK" — report §6 |
| F-DEP | Dependency latency for one pod (Toxiproxy latency toxic on that pod's dependency path) | **PROPOSED.** Fault types 4–5 are not named in any document present. Tool taken from the documented external-fault list "Toxiproxy on dependencies" — strategy §4 Stage 1 |
| F-NET | Network delay on one pod | **PROPOSED.** From the same documented list: "network delay on one pod" — strategy §4 Stage 1 |

Affected class per fault type: **UNKNOWN** (needs the class table). Fault intensity, injection mechanism details and
target pod selection: **UNKNOWN** (the B0 protocol in `07_EXPERIMENTAL_PROTOCOL.md` is missing). PROPOSED default for the
target pod: the same pod index for every seed of a fault type, chosen before the first run and recorded here.

> **Superseded by Revision 5 (§13.3, §13.4).** H1 set = F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE; F-MEM is a reported
> within-pod control; F-NET is dropped; F-DBPOOL is renamed F-POOL. Affected classes, mechanisms and intensities are
> fixed in §13.3–§13.4.

## 5. Baseline definition — PROPOSED

The documents use "baseline" without defining it. Proposed: **a paired run with the same seed (same load trace), same
cluster, same pods and same routing configuration, with no fault injected.** One baseline run per pair seed, shared by
all fault types (pairing by seed, as in "Real pairing = same fault schedule and load trace per run ID across arms" —
report §11, "Paired seeds").

## 6. Load level and run length — PROPOSED

| Item | Proposed | Note |
|---|---|---|
| Load | constant-rate open-loop arrivals, class mix as in the class table (UNKNOWN), total rate **R_B0** | R_B0 is **OPEN**: no document gives a B0 load. Proposed rule: the rate at which baseline pod CPU utilisation is about 0.5, measured in a pilot that is not part of B0 and is recorded here before the final freeze. A pilot needs the user's approval because it runs the testbed |
| Run length | 240 s = 60 s warm-up (`warmup_s`) + 180 s measurement (`measure_s`) | fault active from the start of the measurement window to its end |
| Order | baseline and fault runs of one seed back-to-back; order of fault types randomised per seed with the seed as RNG seed | |

> **Revision 5:** run length kept at 60 s + 180 s (W7 decided by the user, conflict with P12 "120 s runs" recorded in
> §13.6); class mix in §13.2; R_B0 still open, pilot seeds in §13.9.

## 7. Seeds — PROPOSED

- **Pair seeds:** 10 — `90000 … 90009`. Each seed fixes the load trace (arrival times, class sequence) and the run order.
  10 follows the documented minimum for real studies, `n = max(10, n_power)` (R-016), which is defined for the
  confirmatory study, not for B0.
- **A/A seeds:** 10 — `90100 … 90109` (two identical arms per seed).
- **Why 90000+:** "future sets start at 80000" (decision log, deviation 4), but PREREG6 reserves "seeds 80000+"
  with no upper bound (`AMENDMENT_progress-tracker.md` §2). A separate 90000 block avoids any overlap. OPEN if the user
  prefers another block.

> **Revision 5:** adds calibration seeds 90200–90204 and pilot seeds 90900–90909 (§13.9); all four blocks registered
> in `experiments/SEED_REGISTRY.md`.

## 8. Analysis

- **Script:** `experiments/b0-realism/analyze_b0.py` (Python 3.13 standard library only; D-024), configuration
  `B0-CONFIG.json`.
- **Input:** one CSV of per-request records with columns
  `run_id, arm, fault_type, seed, class, t_rel_s, latency_us, status`;
  `arm ∈ {baseline, fault, aa_a, aa_b}`; `fault_type` is `none` for baseline and A/A rows.
- **Output:** JSON report with per-fault-type ratios and intervals, H1 result, A/A result, AT-R03/R04 status, and the
  B0 decision (or `UNDECIDED (C1)`).
- **Tests:** `experiments/b0-realism/tests/` run the script against **synthetic CSVs that are clearly marked fake** (first line
  `# SYNTHETIC — FAKE DATA — NOT B0 RESULTS`). The script refuses any file carrying that marker unless
  `--allow-synthetic` is given, and labels such output `"synthetic": true`, so fake data can never be reported as a result.
- **Command (after approval and data collection only):**
  `.venv/bin/python experiments/b0-realism/analyze_b0.py --config experiments/b0-realism/B0-CONFIG.json --requests <path> --out <path>`

> **Revision 5:** the conversion from the loadgen log (brief §E9) to this CSV is specified in §13.10; control fault
> types (F-MEM) are reported under `controls` and never counted in H1. Paths in this section corrected in place
> (R3 layout, D-023/D-025; Python per D-024).

## 9. Pre-declared consequences

| Outcome | Consequence | Source |
|---|---|---|
| H1 fails (< 3 of 5 fault types class-specific) | "Re-scope to a fault-characterisation study (existing)"; trigger "< 3 of 5 fault types pass H1" | `GRAYBENCH_UPDATED_RISK_REGISTER.md`, RR-04 — FROZEN |
| A/A fails | B0 fails (the frozen gate requires "A/A passes"). Proposed: investigate testbed noise, fix, and re-run B0 under a new dated addendum with new seeds — PROPOSED | matrix §8 (gate); remedy PROPOSED |
| AT-R03 or AT-R04 fails (when computable) | "If it fails, no enforce-mode run until a PREREG6 candidate passes; if none passes by G-P (month 12), the existing G-P rule applies" | decision log R-009 — FROZEN |
| B0 passes | Continue to native baselines and the Gate C0 spike (action plan sequence, Step 3) | action plan — FROZEN sequence |

## 10. Deviations

None so far. Any deviation after the final freeze is recorded here as a dated addendum, never by editing the text above.

## 11. Items to settle before the final freeze

1. Class table (classes, affected class per fault type) — needs `architecture.md`.
2. Conflict C1 — is the noise gate part of B0?
3. Approve or change: R = 5, fault types F-DEP and F-NET, baseline definition, aggregation rule (§3.1), load rule and
   pilot, run length, seed counts and blocks.
4. Fault intensities and injection mechanisms — needs `07_EXPERIMENTAL_PROTOCOL.md` or the user.

> **Revision 5:** items 1, 3 (W6, W7, run length, seeds) and 4 are settled in §13; what remains is listed in §13.12.

## 12. Approval record

**2026-11-30 — the user approved every PROPOSED item "as proposed"**, with no data in existence. Approved, unchanged:

| Item | Approved value | Section |
|---|---|---|
| Service pods | R = 5 | §2 |
| Node count | 1 control plane + 2 workers | §2 |
| Latency measurement | at the client, loadgen monotonic clock | §2 |
| Aggregation rule | window; 2xx only; nearest-rank p99; paired ratio; geometric mean with 95 % t-interval; inclusive bounds; H1 ≥ 3 of 5; A/A per-class 95 % t-interval includes 0, no multiplicity adjustment | §3.1 |
| Fault types 4–5 | F-DEP (Toxiproxy dependency latency, one pod), F-NET (network delay, one pod) | §4 |
| Target pod | same pod index for all seeds of a fault type, chosen and recorded before the first run | §4 |
| Baseline | paired no-fault run, same seed, cluster, pods and routing; one per pair seed | §5 |
| Load rule | constant-rate open-loop; R_B0 = rate giving baseline pod CPU ≈ 0.5, from a pilot recorded before the final freeze | §6 |
| Run length and order | 60 s warm-up + 180 s measurement; baseline and fault runs of a seed back-to-back; fault-type order randomised with the seed | §6 |
| Seeds | pair seeds 90000–90009 (10); A/A seeds 90100–90109 (10) | §7 |
| A/A-failure remedy | investigate testbed noise, fix, re-run under a dated addendum with new seeds | §9 |

Approving the load rule does not by itself authorise running the pilot: the pilot runs the testbed and will be started
only on the user's instruction.

**Still required before the final freeze (not covered by this approval):**
1. Class table and the affected class per fault type (UNKNOWN — `architecture.md` missing).
2. ~~Conflict C1: is the noise gate part of B0?~~ — decided 2026-11-30, see below.
3. Fault intensities and injection mechanisms (UNKNOWN — `07_EXPERIMENTAL_PROTOCOL.md` missing).
4. R_B0 from the pilot, and the recorded target pod per fault type.

Prerequisites outside this document: service class handlers and routes, loadgen and faultd implementations.

**2026-11-30 — conflict C1 decided by the user: "No, matrix reading".** The noise-calibration gate is not part of the
B0 pass/fail decision. B0 = PASS iff H1 passes (≥ 3 of 5 fault types class-specific) and the A/A control passes.
AT-R03 and AT-R04 are reported at B0 ("AT-R03 and AT-R04 reported (they gate enforce mode, not B0)" — matrix §8) and
gate enforce mode under R-009. `B0-CONFIG.json`: `noise_gate_in_b0` set from `null` to `false`. Still required before
the final freeze: items 1, 3 and 4 above.

## 13. Revision 5 (2026-12-03) — reconciliation with the source documents

Written 2026-12-03 (task R4), **before any B0 data, pilot run or fault injection exists**. Status remains **DRAFT**.
Machine-readable values: `B0-CONFIG.json` (`"revision": 5`). Decision record: D-027 (`progress-tracker.md`,
decision-log continuation). Proposal letters refer to `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md` §R4 step 2.

**Approval (the user, 2026-12-03, R4 prompt), quoted:** "Approved by me (2026-12-03), apply all of them: R4 step 2
proposals a), b), d), e), f), g), h), i) exactly as written in the library. W6 = proposal a) — I knowingly reverse my
2026-11-30 draft approval of F-NET/F-DBPOOL." — "W7: keep 60 s warm-up + 180 s measurement (option a). Still show the
cost table and the export-class p99 sample estimate in the report, for the record." — "Pre-declare in prereg.md, as a
stated expectation before any data: the simulator analogues predict F-CPU spill (others ×1.8–2.2) and possible F-CACHE
spill into list, so these two may fail H1's ≤ 1.25× rule. H1 rules and thresholds are unchanged."

### 13.1 Reconciliation of the draft against the source documents

| Draft item | Source checked | Status | Outcome |
|---|---|---|---|
| §2 kind cluster, 1 control plane + 2 workers | `deploy/VERSIONS.md`; no source gives a node count | CONFIRMED (approved 2026-11-30) | unchanged |
| §2 EG v1.9.4, per-class HTTPRoutes, LeastRequest | `architecture.md` §11 "per-class least-request (EG default), one HTTPRoute per class"; §4 class table generates the HTTPRoutes | CONFIRMED | unchanged |
| §2 R = 5 | `architecture.md` §2: svc "Deployment, 5 pods (default)" | CONFIRMED (now has a source) | unchanged |
| §2 request classes UNKNOWN | `architecture.md` §4 | NOW RESOLVABLE | resolved, §13.2 |
| §2 client-side latency | `architecture.md` §9: "Latency is the loadgen-measured client latency (loadgen monotonic clock)" | CONFIRMED | unchanged |
| §3 criterion (H1, A/A, AT-R03/R04) | matrix §5, §8; `project-overview.md` §5 H1 row; `progress-tracker.md` Appendix AT rows AT-R01…AT-R04 | CONFIRMED | unchanged |
| §3 C1 matrix reading | R-009; `architecture.md` A10 "Before any enforce-mode run"; action plan P0-3 | CONFIRMED (the noise gate gates enforce mode) | unchanged |
| §3 "frozen estimator missing" | `sim/gb5/`, `sim/frozen/` present since R1 | NOW RESOLVABLE in part (receipts and replay harness still missing) | still `NOT COMPUTED`; §13.7, §13.8 |
| §3.1 aggregation | `07_EXPERIMENTAL_PROTOCOL.md` §7 "Per-seed paired log ratios; mean with Student-t 95 % interval (df = n − 1), back-transformed"; `architecture.md` §9 last bullet | CONFIRMED (consistent) | unchanged |
| §4 fault set F-DBPOOL, F-CPU, F-LOCK, F-DEP, F-NET | `architecture.md` §10; 07 §2 | CONFLICT (W6) | decided, §13.3 |
| §4 affected class UNKNOWN | `architecture.md` §10 | NOW RESOLVABLE | resolved, §13.3 |
| §4 mechanisms and intensities UNKNOWN | `architecture.md` §10 (mechanism and parameter name only); 07 §2 (simulator analogues) | STILL OPEN in the sources | fixed by approval, §13.4 |
| §4 target pod | no source | STILL OPEN | rule §13.4; value null |
| §5 baseline | P12 "baseline arm"; report §11 "Paired seeds" | CONFIRMED | unchanged |
| §6 load rule, R_B0 | no source gives a B0 rate (07 §1: simulator 200 req/s ≈ 45 % utilisation) | STILL OPEN | pilot seeds §13.9; R_B0 null |
| §6 run length 60 s + 180 s | `ai-workflow-rules.md` P12 "10 seeds, 120 s runs" | CONFLICT (W7) | decided: 60 s + 180 s kept, §13.6 |
| §6 class mix | no testbed source; 07 §1 and `sim/frozen/gripsim2/model.py` give the simulator mix | STILL OPEN in the sources | fixed by approval, §13.2 |
| §7 seeds, 10 + 10 | P12 "10 seeds"; R-016 | CONFIRMED | calibration and pilot seeds added, §13.9 |
| §8 analysis input | brief §E9 loadgen `requests.jsonl.gz`; P12 "report generated by script" | NOW RESOLVABLE | conversion specified, §13.10 |
| §8 paths and Python version | D-023, D-025 (layout); D-024 (Python 3.13.18) | CONFLICT (stale) | corrected in place in §8 |
| §9 consequences | RR-04; R-009; matrix §8 | CONFIRMED | unchanged |
| §12 approval of F-DEP and F-NET | `architecture.md` §10 | superseded by the user (2026-12-03) | F-DEP kept (catalogue mechanism); F-NET dropped |

### 13.2 Request classes and workload — classes from `architecture.md` §4; workload approved (proposal e)

| Class | Route match | Resource path in svc | SLO (p99) |
|---|---|---|---|
| `read` | `GET /api/read` | pod-local cache, DB on miss | 100 ms |
| `list` | `GET /api/list` | Postgres via a per-pod pool of 8 connections | 250 ms |
| `search` | `GET /api/search` | CPU-bound in-process scoring | 400 ms |
| `export` | `GET /api/export` | dependency stub via Toxiproxy | 1,500 ms |

Workload (derived from the stylised simulator model `sim/frozen/gripsim2/model.py`, "ALL NUMBERS ARE STYLISED
ASSUMPTIONS, NOT MEASUREMENTS"):
- Arrivals: open loop, constant total rate R_B0 (§6).
- Mix: read 38 %, list 38 % (simulator list 24 + write 14), search 22 % (search 12 + complex 10), export 2 %.
- Request size x: lognormal(μ 0, σ 0.5), clipped to [0.05, 20].
- Size exponents (service time ∝ x^e): read 0.0, list 0.5, search 0.3, export 0.7.
- Read keys: Zipf(s = 1.0) over 10 000 keys; pod-local LRU cache of 2 000 entries.
- Healthy mean service times near read 12, list 35, search 70, export 260 ms: **calibration targets, not thresholds**.

### 13.3 Fault set and affected classes (proposals a, b; W6 decided)

| Fault | Role | Affected class | Source |
|---|---|---|---|
| F-CPU | H1 | `search` | `architecture.md` §10: "`search` (mostly), others mildly" |
| F-POOL | H1 (was F-DBPOOL) | `list` | §10 |
| F-LOCK | H1 | `export` | §10 |
| F-DEP | H1 | `export` | §10 |
| F-CACHE | H1 | `read` | §10: "falls back to DB; may spill into `list`" |
| F-MEM | within-pod all-class control: run and reported, **not counted** in H1 | none (all classes) | §10: "all (negative control within pod)" |
| F-NET | **dropped** (not in the catalogue) | — | absent from §10 and 07 §2 |

The H1 set has 5 fault types, so the frozen "≥ 3 of 5" is unchanged. Pair runs per seed: baseline + 5 H1 faults +
F-MEM = 7.

### 13.4 Fault mechanisms and intensities (proposal d) — fixed before any fault has ever run

All faults: ramp 0.3 s (07 §2 "ramp 0.3 s unless stated"); active for the whole measurement window
`[warmup_s, warmup_s + measure_s)`; applied to one svc pod. Target pod: one pod index per fault type, the same for
every pair seed, chosen by a recorded seeded draw before the first B0 run (combines proposal d with the 2026-11-30 rule
in §4); the value is still open (`target_pods` = null).

The simulator's resource fault slows class k by 1 + σ·u_k, with u_k the class's usage of the resource (`model.py`
`USE`); this reproduces every multiplier quoted in 07 §2 (e.g. F-POOL list 1 + 4·0.60 = 3.4).

| Fault | Mechanism and intensity | Simulator analogue (07 §2) | Rationale (engineering estimate, not measured) |
|---|---|---|---|
| F-CPU | 2 busy goroutines per CPU of the pod's CPU limit | resource 0 (cpu), σ 4 → search ×3.8, complex ×2.8, others ×1.8–2.2 | with twice the limit in runnable burners, CPU-bound handlers keep about a third of the quota or less: ≈ ×3 on CPU work, the order of σ 4 |
| F-POOL | hold N = 6 of 8 connections in an open transaction | resource 1 (db), σ 4 → write ×4, list ×3.4, complex ×3, export ×2.6 | 2 of 8 connections remain: DB-path capacity ÷ 4, the order of ×(1 + σ) = ×5 on purely DB-bound work |
| F-LOCK | export handler's mutex held 75 ms of every 100 ms | cell fault on export ×6 | the mutex is free 25 % of the time: lock-guarded throughput ÷ 4 before queueing |
| F-DEP | Toxiproxy latency toxic of 3 × the depstub base delay, 0 jitter | resource 3 (ext), σ 8 → export ×4.2 | the dependency call becomes ×4 (base + 3 × base); export is dominated by that call |
| F-CACHE | cache disabled, entries flushed | resource 2 (cache), σ 4 → read ×3.4, search ×2.2 | every read misses and goes to Postgres; on the testbed `search` does not use the cache (§4), list can be hit through the shared DB |
| F-MEM | allocate to 90 % of the memory limit | replica ×2 | value from `architecture.md` §10 |

The ms value of F-DEP, the goroutine count of F-CPU and the byte count of F-MEM follow from the depstub base delay and
the pod limits once the deployment fixes them (P-M1.x); the factors above are fixed now and are not tuned on data.

### 13.5 Pre-declared expectation (stated before any data)

The simulator analogues predict **F-CPU spill** (other classes ×1.8–2.2: read 1 + 4·0.30 = 2.2, list 2.2, export
1 + 4·0.20 = 1.8) and **possible F-CACHE spill into list** (1 + 4·0.10 = 1.4 by the same rule; `architecture.md` §10
"may spill into `list`"). **These two fault types may therefore fail H1's ≤ 1.25× rule.** This is an expectation, not
a change: H1's rules and thresholds (§3, §3.1) are unchanged, and a fault type that spills is reported as not
class-specific.

### 13.6 Run length (W7) — decided: 60 s warm-up + 180 s measurement

Conflict: `ai-workflow-rules.md` P12 specifies "10 seeds, 120 s runs"; the draft's 240 s was approved on 2026-11-30
without access to P12. The user kept 60 s + 180 s on 2026-12-03 (option a). For the record:

| Run set | Runs | 60 + 180 s (kept) | P12 120 s |
|---|---|---|---|
| Pair seeds: 10 × (baseline + 5 H1 + F-MEM) | 70 | 280 min | 140 min |
| A/A: 10 × 2 | 20 | 80 min | 40 min |
| Calibration: 5 healthy | 5 | 20 min | 10 min |
| **B0 total** | **95** | **380 min (6 h 20 min)** | **190 min (3 h 10 min)** |
| Pilot (10 seeds; run length not yet fixed, shown at the same length) | 10 | 40 min | 20 min |

Run time only; setup, fault ramp-down and cluster resets are not estimated.

Export-class p99 samples per run: n = 0.02 × R_B0 × measured seconds; the values at or above the nearest-rank p99 are
n − ⌈0.99 n⌉ + 1. R_B0 is unknown; the simulator's 200 req/s (07 §1, `SIM` setting, not a testbed rate) is used only
as an illustration:

| Measurement | n (export, per run) | Samples at or above p99 |
|---|---|---|
| 180 s (kept) | 3.6 × R_B0 → 720 | 8 |
| P12 120 s, all measured | 2.4 × R_B0 → 480 | 5 |
| P12 120 s as 30 s warm-up + 90 s (illustrative split) | 1.8 × R_B0 → 360 | 4 |

### 13.7 Calibration arm (proposal f)

5 healthy (no-fault) runs, seeds 90200–90204, same configuration as the baseline arm. Used **only** to fit the residual
model (a_k, b_k, s²_k, α⁰_b; the quantities of `model.py` `calibrate()`) for the AT-R03/AT-R04 replay. **Never used for
H1 or A/A.**

### 13.8 Receipt logging (proposal g)

In the A/A runs and the calibration runs, svc logs receipts (`svc --feedback=log`, no response header; the picker is
not involved, R-017). loadgen sends `x-loadgen-id`; svc writes it only to the testbed receipt log as `lid`, the join key
to the loadgen log (brief §A3 W14). The picker never reads it.

### 13.9 Seeds (proposal h)

| Seeds | Use |
|---|---|
| 90000–90009 | pair seeds (baseline + 5 H1 faults + F-MEM control) — kept |
| 90100–90109 | A/A seeds — kept |
| 90200–90204 | calibration arm (§13.7) — new |
| 90900–90909 | pilot, for R_B0 only; not part of B0 — new |

Registered in `experiments/SEED_REGISTRY.md` on 2026-12-03, before first use. The new blocks lie inside the B0 block
90000–90999, not in the "91000+" sequence of brief §F6; no overlap with any registered range.

### 13.10 Input conversion (proposal i)

`analyze_b0.py` stays the B0 analysis script and keeps its CSV input (§8). The runner (P-M2.1 conversion, used in
P-M2.3b) writes one CSV row per loadgen record (`requests.jsonl.gz`, brief §E9) of each B0 run:

| CSV column | From |
|---|---|
| `run_id` | `run.json` `run_id` |
| `arm` | `run.json` `arm`: `baseline`, `fault`, `aa_a` or `aa_b`. Calibration and pilot runs are not converted |
| `fault_type` | the run's fault ID (F-CPU … F-MEM); `none` for baseline and A/A runs |
| `seed` | `run.json` `seed` |
| `class` | `class` |
| `t_rel_s` | (`t_send_us` − `t0_us`) / 10⁶, with `t0_us` = loadgen's run start on the same LoadgenMonoUs clock |
| `latency_us` | `t_done_us` − `t_send_us` |
| `status` | `status`; a record with `err` set and no HTTP status gets 0 (counted as non-2xx) |

`t0_us` is not in the brief §E9 field list: P-M2.1 adds it to the loadgen log (a data-format contract change, recorded
then). It is never derived from the wall-clock fields of `run.json` (clocks from different domains are never
subtracted). Rows outside the measurement window are kept; `analyze_b0.py` applies the window.

### 13.11 Cross-check of each approved value (architecture §10, 07 §2, `model.py`)

CONFIRMED = matches the source. NO SOURCE = not given by any of the three sources, no conflict. CONFLICT = differs.

| Value | Checked against | Result |
|---|---|---|
| H1 set F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE | §10 rows 1–5; 07 §2 rows 1–5 | CONFIRMED |
| F-MEM as within-pod control | §10 "all (negative control within pod)"; 07 §2 replica ×2 | CONFIRMED |
| F-NET dropped | §10, 07 §2 (no F-NET) | CONFIRMED |
| F-DBPOOL → F-POOL | §10 ID | CONFIRMED |
| F-CPU → search | §10; 07 §2 (search ×3.8 is the largest) | CONFIRMED |
| F-POOL → list | §10; 07 §2 list ×3.4 (write ×4 merges into list) | CONFIRMED |
| F-LOCK → export; F-DEP → export | §10; 07 §2 export ×6, ×4.2 | CONFIRMED |
| F-CACHE → read | §10; 07 §2 read ×3.4 | CONFIRMED |
| F-MEM → none | §10 "all" | CONFIRMED (no single affected class) |
| F-CPU 2 goroutines per CPU of limit | §10 parameter "cores burned"; 07 §2 σ 4 | CONFIRMED form; value NO SOURCE |
| F-POOL N = 6 of 8 | §10 "hold N of 8"; §4 pool of 8 | CONFIRMED form; N NO SOURCE |
| F-LOCK 75 ms of 100 ms | §10 parameter "duty %" | CONFIRMED form; value NO SOURCE |
| F-DEP 3 × base delay, 0 jitter | §10 parameter "added ms" | CONFIRMED form; value NO SOURCE |
| F-CACHE disabled + flushed | §10 "on/off" | CONFIRMED (flush NO SOURCE) |
| F-MEM 90 % of the memory limit | §10 | CONFIRMED |
| ramp 0.3 s | 07 §2 | CONFIRMED |
| active for the whole measurement window | 07 §2 window 40–75 s of 100 s is the simulator's run design | NO SOURCE for the testbed (approved 2026-11-30, §6) |
| mix 38 / 38 / 22 / 2 | `model.py` `CLASSES` mix | CONFIRMED arithmetic; the mapping write → list, complex → search is an inference (`complex` uses db 0.50, cpu 0.45) |
| size lognormal(0, 0.5) | `model.py` `SIZE_SIG = 0.5`, `lognormvariate(0, SIZE_SIG)` | CONFIRMED |
| size clip [0.05, 20] | `model.py` (no clip) | NO SOURCE (ln 0.05 ≈ −6 σ, ln 20 ≈ +6 σ) |
| size exponents 0.0 / 0.5 / 0.3 / 0.7 | `model.py` `EXPO` (read_hot, list, search, export) | CONFIRMED |
| Zipf s 1.0, 10 000 keys; LRU 2 000 | `model.py` (cache modelled as a usage share only) | NO SOURCE |
| mean targets 12 / 35 / 70 / 260 ms | `model.py` `MEAN` | CONFIRMED |
| calibration fits a_k, b_k, s²_k, α⁰_b | `model.py` `calibrate()` returns `a`, `b`, `s2`, `alpha0` | CONFIRMED |
| run length 60 s + 180 s | `ai-workflow-rules.md` P12 "120 s runs" (not one of the three sources) | CONFLICT (W7), decided by the user, D-027 |

### 13.12 Still required before the final freeze (task P-M2.3b)

1. R_B0 from the pilot (seeds 90900–90909); the pilot runs the testbed and starts only on the user's instruction.
2. The target pod per fault type (recorded seeded draw).
3. The depstub base delay and the pod CPU and memory limits (they turn the §13.4 factors into ms, goroutines, bytes).
4. The final FREEZE-B0 manifest, written after 1–3 and before the first B0 run.

Prerequisites outside this document: svc class handlers and routes, loadgen (with `t0_us`), faultd, receipt logging,
the runner conversion (§13.10) and the replay harness.

### 13.13 Addendum 2026-12-03 (R5) to Revision 5 — written before any data

Written 2026-12-03 (task R5), **before any B0 data, pilot run or fault injection exists**; status remains **DRAFT**.
The user's note, added as stated: "F-POOL may also spill into read via cache misses (read uses Postgres on miss,
architecture §4); stated as an expectation; H1 rules unchanged." (`architecture.md` §4: `read` = "pod-local cache, DB
on miss".) Like §13.5, this is an expectation, not a change: H1's rules and thresholds (§3, §3.1) are unchanged, and a
fault type that spills is reported as not class-specific.
