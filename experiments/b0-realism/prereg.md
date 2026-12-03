# PREREG-B0 — Gate B0 (fault realism) pre-registration — **DRAFT**

Drafted 2026-11-30, **before any B0 data exists**. No B0 run, pilot or measurement has been made. Status: **DRAFT —
all items marked PROPOSED were approved by the user on 2026-11-30, and conflict C1 was decided (matrix reading) the same
day (§12); still awaiting the items marked UNKNOWN before the final freeze.** The
draft is stamped in `FREEZE-B0-DRAFT.json`; the final freeze will be a new manifest written after approval and before
the first B0 run. This file is never edited after the final freeze; changes after that are dated addenda.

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

## 3. Pass / fail criterion — FROZEN, quoted exactly

| Element | Exact text | Source |
|---|---|---|
| Gate | "≥ 3 of 5 fault types class-specific and A/A passes; **AT-R03 and AT-R04 reported** (they gate enforce mode, not B0)" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §8, row "G-B0 (month 3)" |
| H1 | "≥ 3 of 5 fault types: affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×" | matrix §5, AT-R01 |
| H1 + A/A, milestone form | "≥ 3 of 5 fault types give affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×, and the A/A control passes (two identical arms do not differ); **added:** slow-noise sd and replayed false-accusation rate reported, gate P0-3 evaluated" | `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md`, Milestone exit criteria, Gate B0 |
| A/A | "Two identical arms do not differ (95 % CI includes 0)" | matrix §5, AT-R02 |
| AT-R03 (reported) | "sd of decayed means minus the i.i.d. prediction ≤ 0.10 log-units, per class and per pod" | matrix §5 |
| AT-R04 (reported) | "Frozen rule on logged A/A receipts ≤ 0.02 per healthy cell-hour" | matrix §5 |

**Conflict C1 (`PLAN.md` §3.6, question 8) — DECIDED by the user on 2026-11-30: matrix reading (§12).** The matrix
says AT-R03/R04 "gate enforce mode, not B0"; the refinement report §16 item 3 says "Make the noise-calibration replay
part of Gate B0 (month 3)". The user chose the matrix reading: the B0 decision rests on H1 and A/A only; AT-R03/R04 are
reported at B0 and gate enforce mode (R-009). `B0-CONFIG.json` `noise_gate_in_b0` = `false`.

**AT-R03 / AT-R04 cannot be computed yet:** they need receipts in the (unspecified) v2 wire format and the frozen
estimator from `gb5/` / `frozen/`, which are missing. `analyze_b0.py` reports them as `NOT COMPUTED`.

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

## 7. Seeds — PROPOSED

- **Pair seeds:** 10 — `90000 … 90009`. Each seed fixes the load trace (arrival times, class sequence) and the run order.
  10 follows the documented minimum for real studies, `n = max(10, n_power)` (R-016), which is defined for the
  confirmatory study, not for B0.
- **A/A seeds:** 10 — `90100 … 90109` (two identical arms per seed).
- **Why 90000+:** "future sets start at 80000" (decision log, deviation 4), but PREREG6 reserves "seeds 80000+"
  with no upper bound (`AMENDMENT_progress-tracker.md` §2). A separate 90000 block avoids any overlap. OPEN if the user
  prefers another block.

## 8. Analysis

- **Script:** `experiments/b0/analyze_b0.py` (Python 3.14 standard library only), configuration `B0-CONFIG.json`.
- **Input:** one CSV of per-request records with columns
  `run_id, arm, fault_type, seed, class, t_rel_s, latency_us, status`;
  `arm ∈ {baseline, fault, aa_a, aa_b}`; `fault_type` is `none` for baseline and A/A rows.
- **Output:** JSON report with per-fault-type ratios and intervals, H1 result, A/A result, AT-R03/R04 status, and the
  B0 decision (or `UNDECIDED (C1)`).
- **Tests:** `experiments/b0/tests/` run the script against **synthetic CSVs that are clearly marked fake** (first line
  `# SYNTHETIC — FAKE DATA — NOT B0 RESULTS`). The script refuses any file carrying that marker unless
  `--allow-synthetic` is given, and labels such output `"synthetic": true`, so fake data can never be reported as a result.
- **Command (after approval and data collection only):**
  `python3 experiments/b0/analyze_b0.py --config experiments/b0/B0-CONFIG.json --requests <path> --out <path>`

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
