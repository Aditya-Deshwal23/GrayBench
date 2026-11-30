# GrayBench — Complete Refinement Report

Date: 29 Nov 2026. Scope: system refinement, product hardening and research-quality audit of the approved design
(`00_GRAYBENCH_FINAL_DECISION.md`: **SELECT WITH CONDITIONS**, system under test **C3-CG2**). Research identity unchanged.

**Evidence labels used everywhere:** `SRC` source-inspected (code or official documentation read) · `UNIT` unit-tested ·
`SIM` simulator-tested · `SEP` separate-process-tested · `PROXY` real-proxy-integrated · `K8S` Kubernetes-tested ·
`RFAULT` real-resource-fault-tested · `CUST` customer-validated · `PROD` production-validated · **NOT VERIFIED**.
Nothing in this audit reached `SEP` or higher. No Envoy, Envoy Gateway or Kubernetes was available in the sandbox.

---

## 0. Executive summary

**What was done.** I read the six source-of-truth files, the final decision package (00–16), DECISION_AND_EVIDENCE.md, the
PREREG5/FREEZE5 records and stored results, and the C3-CG2 reference code (`gb5/c3cg2.py`, `simx.py`). I also read the
frozen estimator and state machine (`frozen/gripsim2/estimators.py`, `policies.py`, `caps_policies.py`). I checked the
integration plan against current Envoy Gateway, Envoy and Gateway API Inference Extension documentation.

**What I ran.** All of it was new and pre-registered (`evidence/audit6/PREREG_AUDIT6*.md`, SHA-256-stamped before the runs). None of it touches a frozen file:
- 10 edge-case tests (9 pass; 1 expected failure that demonstrates a defect);
- an estimator calibration benchmark (EST-2, 418 runs) and a candidate-rule follow-up (EST-2b, 128 runs);
- 360 edge-case simulations (AUD-1);
- a parity check of a proposed bug fix against 36 stored confirmatory rows;
- a Go latency-distribution test.

PREREG5 regression tests: 11/11 pass. Frozen hashes: 22 + 23 files unchanged.

**Main findings, most severe first:**

| # | Finding | Evidence | Priority |
|---|---|---|---|
| 1 | **The planned anti-spoofing control runs at the wrong stage.** HTTPRoute `RequestHeaderModifier` acts only after routing, and Envoy Gateway's Endpoint Override reads only a request header. A client could therefore choose the pod whenever the picker fails open. The fix is `ClientTrafficPolicy headers.earlyRequestHeaders.remove`, which runs before routing. | `SRC` (EG docs) | **P0** |
| 2 | **Fail-open is slower and less automatic than designed or simulated.** EG ext_proc defaults: `failOpen: false` (returns 5xx), `messageTimeout: 200 ms`, and no headers sent unless `processingMode` is set. A stalled picker therefore adds up to 200 ms per request. The simulator modelled fail-open as instantaneous. | `SRC` | **P0** |
| 3 | **The bound is badly mis-calibrated under slow, autocorrelated noise.** Healthy cells with pod-wide noise (σ 0.30, θ 5 s) produce 26.6 false accusations per cell-hour (95 % CI 26.1–27.1); cell-level noise (σ 0.30, θ 2 s) produces 4.6. Independent noise produces none. The simulator used for PREREG5 contains no slow noise. Real noise levels are unknown. | `SIM` (EST-2, EST-2b) | **P0 before enforce mode** |
| 4 | **The capacity guard (I3) uses a fixed R.** During rolling updates or scale-down, more than ⌊R/2⌋ of a class's pods can stay excluded. | `SRC` | **P0 before enforce mode** |
| 5 | **Picker HA (condition C5) had no measurable acceptance test.** | `SRC`; stress `SIM` | **P0 before enforce mode** |
| 6 | **The share estimator freezes after a pod restart.** Its counter snapshot is not re-based when the pod's epoch changes, contrary to the receipt-v2 spec ("`acnt` = admissions since the pod epoch started"). Fix C3-CG2.1 is bit-identical to frozen C3-CG2 on 36/36 stored confirmatory rows. | `UNIT` (expected-failure test), `SIM` | P1 |
| 7 | **Recovery stalls under overload.** Probes stop while utilisation is high, so a cell whose fault has ended stays excluded: restore time rises from 15.9 s to 34.6 s, and 3 of 12 runs never restore. A candidate that keeps budgeted probes running restores in 13.9 s with no np99 cost. | `SIM` (AUD-1) | P1 |
| 8 | **Receipt rules need tightening.** Censoring must never count client cancellations. Fallback-served receipts cannot be attributed. Out-of-band receipts must not be keyed on `x-request-id`. | `SRC` | P1 |
| 9 | **The source-of-truth files still describe C3-CG v1** (3-tick I6, `G_eff`, EnvoyPatchPolicy P2, route header stripping). The Copilot prompts would build the wrong system. | `SRC` | P1 |

**What held up.** C3-CG2 behaved correctly in every new edge case that the simulator can represent:
- **A majority of a pod's classes slow:** C3-CG2's affected-class p99 is 32.9 % lower than Peak-EWMA's.
- **A class fault plus a fleet capacity drop:** 33.5 % lower than Peak-EWMA, with no safety violation.
- **A gateway joining mid-fault:** 18.0 % lower than Peak-EWMA.

The fail-safe properties also hold:
- With R = 2, nothing is ever excluded; with R = 3, at most one pod.
- An excluded cell never recovers on decaying evidence alone.
- Under independent noise, real slowdowns below 1.5× are not acted on, as designed.

**Final recommendation.** Keep **SELECT WITH CONDITIONS** and keep C3-CG2 as the system under test, implemented as
**C3-CG2.1**. C3-CG2.1 is C3-CG2 plus the share re-base fix; it is identical wherever PREREG5 tested.
- **Apply now:** the 13 category-A documentation and specification changes (§13). Do not change any detection or recovery rule yet.
- **New hard gate before enforce mode:** a *noise-calibration gate*, measured at Gate B0 by replaying real A/A receipt streams through the frozen estimator (§3, A-2).
- **If the gate fails:** no enforce mode until a noise-robust candidate passes a new pre-registered study (PREREG6). If none passes by G-P (month 12), the existing G-P rule applies.
- **Scope:** Runtime Intelligence remains unvalidated and is not offered.

---

## 1. Baseline assessment (before refinement)

| Question | Answer |
|---|---|
| **Established** | Problem identity; the multi-gateway defect of gateway-local evidence (pooling removed: worst-case regret 1.10 → 1.76) `SIM`. C3-CG2 lowest confirmatory worst-case regret 1.10 [1.07, 1.20] vs 2.45 per-class Peak-EWMA, 2.42 Prequal-style, 3.93 least-request; all six PREREG5 hypotheses passed `SIM`. Stress-family weaknesses: picker outages, evidence-exchange outage/delay, short/moving faults, one gateway (Peak-EWMA worst case 1.89 vs 3.30) `SIM`. Product gap: surveyed products eject on errors, not per-class latency `SRC`. |
| **Implemented** | Python reference of C3-CG2 inside the simulator (`gb5/c3cg2.py`); a Go re-implementation of the decision arithmetic for benchmarking only (`gobench/`). **No product code exists:** the GrayBench repository is "not started" (`progress-tracker.md` §1). No picker service, svc middleware, faultd, loadgen, runner or console. |
| **Only simulated** | Every performance claim; every comparison with native policies (approximations); multi-gateway behaviour; safety invariants at the system level. |
| **Only unit-tested** | Parity with stored runs; I1–I6-style invariants on the reference; Go arithmetic cost; the audit edge cases of this report. |
| **Unverified** | Every Envoy/Envoy Gateway/Kubernetes integration step (P1/P2/P3), real fault realism (Gate B0), real noise level, picker overhead, HA, header-stripping order, response-header access, served-host reporting, customer need (Gate A: 0 interviews), override_host security posture in practice. |
| **Frozen** | §14 (identity, PREREG5 data and hashes, seeds, tuned parameters, frozen thresholds, rejected mechanisms, conditions C1–C5, gate thresholds). |
| **Open to refinement** | Integration and security controls, fail-open configuration, behaviour under endpoint churn and restarts, receipt semantics, calibration under real noise (measure first), recovery under overload (needs a new experiment), observability, HA design, the real-study design, product staging. |

Conflicts found while reading (resolved by precedence 00 > later decisions > architecture/overview > frozen specs > history):

| Conflict | Resolution |
|---|---|
| The six source docs describe C3-CG v1: 3 bad ticks, `G_eff·inf` compensation, EnvoyPatchPolicy P2, VOI-era probes, golden vectors from `caps_policies.C3Caps`. | 00 rules: C3-CG2. Dated amendments in `amendments/` |
| architecture §5.4 says picker and pod durations "are never subtracted from each other", but C3-CG2's plausibility bound computes `max(S_rep, L − w_rep)`. | Clarify the rule (A-8); timestamps stay strictly separated. |
| Real-study seeds: tracker M11.1 says ≥ 10 paired seeds; 07 says ≥ 20. | Power-based rule (R-016). |
| G-B2 month: tracker says 17; 00 and 15 say 18. | Decision at month 17, analysis complete month 18 (R-019). |
| Receipt-v2 spec resets `acnt` per epoch, but the reference never re-bases its snapshot. | Bug fix C3-CG2.1 (A-3). |

---

## 2. What was run (actual commands and terminal output)

```
$ python3 -m pytest -q -rxX tests/            # evidence/audit6
.x........                                                               [100%]
XFAIL tests/test_audit6.py::test_frozen_share_estimator_resumes_after_counter_reset - finding A-3: frozen C3-CG2 freezes the share estimate after a counter reset
9 passed, 1 xfailed in 4.59s
$ python3 -m pytest -q tests/                 # gb5 (PREREG5 regression)
11 passed in 16.08s
$ python3 check_candidate_parity.py
candidate vs stored confirmatory c3cg2_pg rows: 36/36 identical
$ python3 est2.py 2      -> done 836 400 144 s      (EST-2: 418 healthy runs x 2 rules, 200 detection runs x 2 rules)
$ python3 aud1.py 2      -> done 360 failed 0 72 s  (AUD-1: 5 scenarios x 6 arms x 12 seeds)
$ python3 est2b.py 2     -> done 640 1125 32 s      (EST-2b: 128 healthy runs x 5 rules, 225 detection runs x 5 rules)
$ go test -run 'Latency|RouteNeverPicksExcluded' -count=1 -v    # evidence/gobench/latency.txt
--- PASS: TestRouteNeverPicksExcluded   --- PASS: TestLatencyDistribution (8.93s)
```

Seeds are new and disjoint from all earlier sets: tests 69100–69199, EST-2 75000–75417 and 75900–76099, AUD-1 76000–76011,
EST-2b 77000–77127 and 77900–78124. EST-2's detection block and AUD-1 share the numbers 76000–76011 but use different
generators and tuned nothing (decision log, deviation 4). The pre-registration stamps (13:18:10 and 13:23:43 IST) predate the result files
(13:20:46, 13:21:58, 13:24:16). The test-only simulator variant `SimXCounterReset` and the two candidate classes live in
`evidence/audit6/`. Nothing in `frozen/` or `gb5/` was edited, and `test_frozen_and_prereg5_files_unchanged` checks this.

---

## 3. Area A — algorithmic correctness and attribution

### A-1 False exclusions grow linearly with the number of cells (calibration at scale) — P1
Stored PREREG5 runs (confirmatory and stress), counting only cells of pods that never had a fault:

| Arm | Healthy cell-hours | False-exclusion episodes | Rate per healthy cell-hour (95 % CI) |
|---|---|---|---|
| C3-CG2 (`c3cg2_pg`), excluding the intermittent fault | 855.0 | 7 (cell16z 3, major2 2, busdown4u 1, low4u 1) | 0.0082 [0.0033, 0.0169] |
| C3-CG2, all scenarios (adds 16 in the intermittent fault) | 875.0 | 23 | 0.0263 [0.0167, 0.0394] |
| C3-CG v1, all scenarios | 875.0 | 678 | 0.775 [0.718, 0.835] |

(The exposure is conservative: faulty pods' cells are removed from the denominator but their healthy-class episodes stay in
the numerator; `evidence/audit6/results/calib_existing.csv`.)

At 0.0082 per cell-hour, a testbed with R = 5 and K = 4 (20 cells) sees one false episode every ~6 h. A fleet with R = 30
and K = 20 (600 cells) sees about 5 per hour (95 % CI 2–10). Each episode is class-scoped, capped and staged, but 5 audit events an hour
will erode operator trust.

**Change:** state a false-exclusion budget as an acceptance criterion: ≤ 0.02 episodes per healthy cell-hour (testbed A/A,
replay) and ≤ 1 per class per day for a pilot (target). Do not change the rule now.

### A-2 The bound's variance ignores slow (autocorrelated) noise — P0 before enforce mode
**Derivation.** The frozen estimator treats a cell's decayed mean as having variance `v = s²/W` (W = Σ weights). The posterior
is `V = τ²v/(τ²+v)`.

Suppose residuals contain, besides i.i.d. noise, an Ornstein–Uhlenbeck component x(t) with stationary variance σ² and
correlation time θ. The exponentially weighted mean `m = (1/τ)∫₀^∞ e^{−u/τ} x(t−u) du` then has

`Var(m) = σ²·(1/τ²)∫∫ e^{−(u+v)/τ} e^{−|u−v|/θ} du dv = σ²·θ/(θ+τ)`

This term **does not shrink with more receipts**, and `V` does not contain it. With dense evidence `V → 0`, so the peer test
`μ − peer − z√V > ln 1.5` accuses whenever slow noise alone lifts `μ − peer` above ≈ 0.41–0.46.

For τ = 4 s:
- σ = 0.30, θ = 5 s gives an extra sd of 0.22 → frequent accusations;
- σ = 0.30, θ = 2 s gives 0.17 → some;
- σ = 0.15, θ = 2 s gives 0.087 → essentially none.

**Pod-wide** slow noise enters every class of that pod, because `μ = β_k + α_b + θ_shrink·γ` contains the pod effect α_b.
So the whole pod is accused, class by class.

**Measurements** (EST-2, frozen rule z 1.645 / ln 1.5 / 2 fresh ticks; 380 healthy cell-hours per condition; R = 5, 10, 30):

| Condition | False accusations per healthy cell-hour (95 % CI) |
|---|---|
| C0 independent noise | 0 [0, 0.0097] |
| C1 traffic bursts (5×) | 0 [0, 0.0097] |
| C2a / C2b cell-level slow noise σ 0.05 / 0.15 | 0 / 0 |
| **C2c cell-level slow noise σ 0.30, θ 2 s** | **4.57 [4.35, 4.79]** |
| **C3 pod-wide slow noise σ 0.30, θ 5 s** | **26.6 [26.1, 27.1]** |
| C5 class-mix shift ×3 | 0 |
| C6 extra 2 % stragglers ×8 | 0.029 [0.015, 0.052] |
| C7 sparse cells (4 req/s per pod) | 0.011 [0.003, 0.027] |
| C4a / C4b one cell really 1.22× / 1.35× slower (accusations of that cell) | 0 / 1 event in 6.0 cell-hours |

The rate does not fall with R (C3: 35.5 / 18.2 / 27.3 at R = 5 / 10 / 30).

The PREREG5 noise model had none of this structure: per-request lognormal noise plus 0.5 % stragglers. So **C0 is the world
the confirmatory study ran in**, and the confirmatory safety result (0 false exclusions in controls) holds only in that world.

**Candidate rules** (EST-2b, exploratory, nothing adopted):

| Rule | C2c cell noise | C3 pod noise | C6 heavy tail | 2× single-cell fault detected ≤ 60 s at 1 / 2 receipts/s | 2× whole-pod fault detected |
|---|---|---|---|---|---|
| frozen | 5.02 | 29.0 | 0.053 | 0.92 / 1.00 | 1.00 (6 s) |
| z = 2.326 (EST-2) | 2.35 | 16.0 | 0.008 | 0.56 / 0.92 | — |
| 6 fresh ticks | 0.78 | 6.47 | 0 | 0.36 / 0.96 | 1.00 (10 s) |
| test class deviation γ = μ − β − α (`gamma2t`) | 6.57 | **0.005** | 0.043 | 0.92 / 1.00 | **0.12** |
| variance floor +0.02 (`floor2t`) | **0.34** | 5.07 | 0.034 | 0.64 / 0.84 | 1.00 |
| γ test + floor | 0.74 | **0** | 0.019 | 0.64 / 0.76 | 0.04 |

No single rule wins:
- Testing γ removes the pod-noise accusations but stops whole-pod faults from being excluded.
- A floor removes the cell-noise accusations but halves 2×-fault detection at sparse rates.
- Stricter z or longer persistence trade detection for only partial relief.

**Expected effect of the right design** (hypothesis for PREREG6, not a claim): γ-based class attribution, plus a separate,
slower pod-level rule (e.g. α_b significant for ≥ 10 s), plus a variance floor *calibrated from real A/A data*. This should keep
single-cell detection and whole-pod protection while bounding false accusations.

**Counterexamples to keep in mind:**
- Genuinely transient pod slowdowns of ≥ 1.5× (GC, CPU throttling) *are* real slowness. Peak-EWMA reacts to them smoothly through ranking, while C3-CG2 reacts with binary exclusions. In noisy real clusters this could reverse the simulated ranking (risk RR-03).
- A floor large enough to absorb heavy slow noise makes 2× faults undetectable. That is the detectability boundary (`05` §4), now with a noise term.

**Validation experiment (gate, category C):** in the Gate B0 A/A runs, log receipts and measure two things, separately per
class and per pod:
- the slow-noise sd, i.e. the sd of decayed means minus the i.i.d. prediction;
- the false accusations of the frozen rule, by replaying the logged receipt streams offline through the frozen estimator (`sim/gb5`).

**Pass:** slow-noise sd ≤ 0.10 and a replayed rate ≤ 0.02 per healthy cell-hour. **Fail:** no enforce-mode run until a candidate passes PREREG6 (simulator version with slow noise calibrated from the A/A
data; candidates as above; new seeds). If none passes by G-P (month 12), the existing G-P rule applies.

This gate can run in month 3, long before the Go picker exists, because it needs only the receipt middleware and the Python reference.

### A-3 Share estimator freezes after a pod restart — P1, fix now (C3-CG2.1)
**Code:** `C3CG2.on_finish` updates the share from `dc = acnt − cnt_snap[b]` only when `dc ≥ 8`. `reset_pod()` clears cells on
an epoch change but leaves `cnt_snap` and `own_snap` untouched.

The receipt-v2 spec defines `acnt` as admissions *since the pod epoch started* (`06` §4). The simulator never reset
`arr_cnt` on restart (`simx.py`), so PREREG5 never exercised this path.

**Test** (`SimXCounterReset`, restart at 55 s): 45 s after the restart, frozen C3-CG2's snapshots are still 1 889 / 1 883 while the
restarted counter is 1 376, so the share has been frozen since the restart. After a day of uptime at 40 req/s, the freeze
would last about a day. With the candidate, snapshots are 1 276 / 1 277 against counter 1 283.

**Change:** on an epoch change, set `cnt_snap[b] ← acnt` and `own_snap[b] ← own[b]`. Counters are uint64 with modular deltas.

**Parity:** identical by construction wherever no pod restarts, which covers every confirmatory scenario. Checked on 36 stored
confirmatory rows (18 scenarios × seeds 72000, 72017): 36/36 identical.

**Frozen decision affected?** No PREREG5 claim changes. Golden vectors must come from C3-CG2.1 (R-004).

### A-4 Capacity guard under EndpointSlice churn — P0 before enforce mode
**Code:** guards use the scenario's fixed `R` (`nex < R//2`, `nbad < (R+1)//2`). In Kubernetes, R is the current allow-list.
Suppose R = 5 with 2 pods excluded for a class, and a rolling update removes 2 healthy pods (R = 3). Then 2 > ⌊3/2⌋ = 1 pods
stay excluded, and with R = 2 both remaining pods could be excluded. Routing then falls back to "all allow-listed pods"
(architecture §6.6), which is safe for I1 but silently violates I3.

**Rule (spec now; test at M7/M8):**
1. Guards use `R_k(t)`, the current number of allow-listed, Ready pods for the class route.
2. After every allow-list change and every tick, while `excluded_k > ⌊R_k/2⌋`, release EXCLUDED → STAGE starting with the cell with the smallest lower bound. Log `cap_release`.
3. Removed pods drop their cells; new pods start FULL with empty cells.

**Property test:** for random interleavings of accusations and allow-list changes, `excluded_k ≤ ⌊R_k/2⌋` and `candidates ≥ ⌈R_k/2⌉` hold after every event.

**Real test:** a rolling update during a class fault, with I3 holding and 0 non-2xx responses (AT-K02).

### A-5 Recovery stalls under overload — P1, needs a new experiment
**Code:** `update_tokens`, `mirror_targets` and new exclusions all stop while `util_high` is set. An excluded cell whose fault has
ended gets neither live traffic nor probes, so it cannot gather the evidence it needs to recover.

**AUD-1** (fault 40–55 s, then load surge to ~0.8 utilisation; restore time in s, 12 seeds):

| Arm | Normal load after fault | Surge after fault | Paired difference |
|---|---|---|---|
| C3-CG2 per-gateway | 15.9 | 34.6 (3 of 12 never restored) | +17.6 [+10.9, +24.3] |
| shared picker | 13.6 | 45.7 (6 of 12 never) | +31.7 [+28.5, +34.8] |
| candidate: budgeted probes continue under `util_high` | 16.0 | 13.9 (0 never) | −2.1 [−5.7, +1.5] |

Neither np99 measure changed: affected-class np99 after the fault −0.4 % [−2.6, +1.9], and np99 in the capacity-drop and
majority scenarios within ±0.3 %. The cost of the stall is capacity held back and recovery time, not latency in these
scenarios.

**Proposal:** test the candidate in PREREG6 across overload scenarios (capacity drop, bursts, hot load) before adoption.
Probes stay inside the existing 1.5 % fleet budget.

### A-6 Warm-up trap for cold pods — P1, real testbed
A new or restarted pod with cold caches or JIT may be legitimately slower for some classes. Excluding it starves it of the
traffic it needs to warm up. The probe budget (≤ 1.5 %) may not warm it, and the simulator cannot represent
traffic-dependent warm-up.

**Measure in B0/M8.5:** restart a healthy pod with an LRU-cached class; a restarted healthy pod must be FULL for all classes
within 60 s in ≥ 95 % of restarts (AT-R05).

**If it fails,** a PREREG6 candidate is an epoch-age-aware threshold, e.g. no exclusion in the first 60 s of an epoch unless
`lb > ln 3`. Nothing changes before data.

### A-7 Censoring must never count client behaviour — P1, specify now
`architecture.md` §5.3 censors timeouts, resets and gateway 5xx with residual +2.5. A *client* cancellation (Envoy flag DC)
would then add +2.5 residuals to whichever pod the client was talking to. The reference censors only requests that expired
before service started, i.e. upstream-side.

**Rule:**
- Censor only upstream-attributable outcomes: route timeout (UT), upstream reset (UR/UC) or connection failure (UF).
- Never censor downstream resets or cancellations.
- If the picker cannot obtain response flags in ext_proc (NOT VERIFIED), disable censoring. The cost is unmeasured but probably small: removing the plausibility, epoch and censoring bundle changed np99 only in the spoof scenario.

### A-8 Clock rule: durations vs timestamps — P2, documentation
The plausibility bound compares a picker-measured latency L with a pod-reported wait. Both are **durations on monotonic
clocks**. There is no clock *offset* between them, only a rate error: crystal drift ≪ 100 ppm, and NTP slew on
CLOCK_MONOTONIC ≤ 500 ppm, i.e. ≤ 0.5 ms per second.

**Amendment:**
- Timestamps from different clock domains are never subtracted.
- A pod-domain *duration* may be compared with a picker-domain duration only in `PlausibleService(L PickerDur, w PodDur, s PodDur)`, with tolerance `max(1 ms, 0.1 %·L)`, and nowhere else (enforced by a lint rule).

### A-9 Wait-report spoofing was never simulated — P2, new experiment
The simulator's bound uses the true admission wait (`p.t_start − p.t_disp`). A pod that lies with a large `wait_us` and a small
`svc_us` defeats the bound. Its lie still raises the pod's w̄ and therefore ψ, so it repels its own traffic, but the per-class
attribution is lost.

**Add:** a spoof-wait scenario to PREREG6 and AT-R08.

### A-10…A-14 Checked and found correct (no change)

| Check | Result |
|---|---|
| A pod slow in 4 of its 6 classes (the pod effect absorbs the majority) | Exclusions still happen, because μ contains α_b (16 exclusion events on the pod). np99 −32.9 % [−38.6, −26.5] vs Peak-EWMA, −77.1 % vs least-request `SIM` |
| R = 2 / R = 3 | Never excludes / at most one (shared-failure guard and cap) `UNIT` |
| Recovery without evidence | An EXCLUDED cell stays EXCLUDED through 120 s of pure decay, because the prior variance keeps ub > ln 1.4 `UNIT` |
| Real 1.22× / 1.35× slowdowns | Not acted on (0 / 1 event in 6 cell-hours), as the ln 1.5 threshold intends; product text must say "≥ ~2× class slowdowns" `SIM` |
| Class fault + fleet capacity drop | Max excluded fraction 0.20; fail % as least-request; np99 −33.5 % vs Peak-EWMA `SIM` |
| Gateway joins mid-fault (0 → 25 % share) | −18.0 % [−24.0, −11.6] vs Peak-EWMA, −71.1 % vs least-request `SIM` |
| Peer median includes excluded pods' μ | Harmless: the excluded μ stays high until fresh probes say otherwise |

**Open (P2):** with several picker replicas, I3 holds *per decision scope*. The union of exclusions across replicas is unbounded
in principle. Measure the fleet-union excluded fraction in M8, and add no coordination unless it exceeds ½.

---

## 4. Area B — multi-gateway consistency and failure handling

**Per-gateway vs shared state** (all `SIM`):

| Criterion | Per-gateway + pooled evidence (default) | Shared global picker |
|---|---|---|
| Confirmatory worst-case regret | 1.096 [1.065, 1.202] | 1.048 [1.036, 1.158] (overlapping) |
| Scenarios where it is better | — | 4 of 18 conf (1.6–6.3 %), 6 of 32 stress |
| Scenarios where it is worse | — | 0 of 18 conf, 2 of 32 stress |
| AUD-1 | — | better: per-gateway np99 is 10.5 % [3.3, 18.2] higher in the majority scenario and 24.5 % [13.8, 36.3] higher in the capacity-drop scenario; worse recovery stall (6 of 12 runs never restored) |
| HA | streams partition across replicas; each replica keeps its own state | single replica, or coordination needed |
| Added coordination | idempotent evidence exchange only | consensus or leader election (rejected) |

**Decision unchanged (D-018):** per-gateway is the default. The shared mode stays a research arm (H-R7) and is not a deployment
option, because condition C5 requires HA. The shared mode's advantage is real but small, and the complexity of
coordinating it is not justified.

**Evidence-exchange protocol** (specification, category A). The current text says only "idempotent sum of decayed contributions"; it becomes:
- Message `{replica_id, seq, cells: [(pod_uid, epoch, class, ΔW, ΔM, n_fresh)]}`, containing increments since the last send.
- The receiver applies an increment at its **own** receive time, so no cross-host timestamps are used. A delay of ≤ 0.5 s biases the weight by ≤ 12 %, which is acceptable.
- Duplicates (`seq ≤ last_seq[replica_id]`) are dropped; out-of-order messages are dropped.
- Increments for an older epoch of the pod are dropped.
- If no message arrives for > 2 s, the replica marks the exchange stale, continues on local evidence (busdown4u: +30 % vs Peak-EWMA, still −30 % vs v1) and exports `graybench_exchange_last_message_age_seconds`.

**Other items:**

| Item | Behaviour now | Change |
|---|---|---|
| Gateway added/removed | Load state per stream peer; evidence shared; joining mid-fault fine `SIM` | GC stale gateway states after 60 s with no stream |
| Duplicate feedback | In-band: impossible (one ext_proc gRPC stream per HTTP request `SRC`) | Out-of-band: dedupe by picker nonce |
| Out-of-order receipts | Receipt applied at arrival; decay from arrival | none |
| State reconstruction after picker restart | Cold: cells empty → ranking only; exclusions re-derived within ~2 ticks of evidence | Optional: warm from the peer replica's exchange; no persistence (avoids a database in the path) |
| Configuration propagation | Class table generated once (architecture §4) | Write the class-table hash into an annotation on every class HTTPRoute and into the picker ConfigMap; picker goes to shadow on mismatch (`graybench_class_table_hash_info`) |
| Allow-list watcher loses the API server | Not specified | Keep the last allow-list ≤ 30 s, then fail open (no destination), because I1 can no longer be guaranteed |
| Fail-open correctness | Specified, not measured | Explicit EG settings and tests (§9, AT-I02/I03/I04) |

---

## 5. Area C — routing safety and security: threat table

| # | Attack / fault | Consequence | Existing protection | Missing protection | Required test |
|---|---|---|---|---|---|
| T1 | Client sends the override header (`x-gateway-destination-endpoint` or the EG Endpoint Override header) | Client picks the pod whenever the picker fails open (EG Endpoint Override is header-only `SRC`); targeted overload of one pod | HTTPRoute RequestHeaderModifier — **wrong stage**: modifies headers only before the upstream request, after routing `SRC` | `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove` (runs before routing `SRC`); on P1 prefer the dynamic-metadata source | AT-I04: 1 000 forged requests in each picker state (healthy, killed, timing out) → 0 forged dispatches |
| T2 | Client sends `x-graybench-*` or receipt-like headers | Header confusion, echo in svc | same (wrong stage) | early removal of `x-graybench-*` | AT-I04 |
| T3 | Client tries to set its class | Wrong class evidence | class from route only (I2) | — | AT-I11: forged class header has no effect |
| T4 | Client controls `x-request-id` (if `preserveXRequestID` is set) | Out-of-band receipt mis-binding | EG default `requestID: Generate` ignores client values `SRC` | Picker nonce for out-of-band receipts; never bind by rid | AT-U14 duplicate-rid flood |
| T5 | Malformed or oversized receipt | Parser crash → picker down → fail open everywhere | Parser rules; fuzz target (code-standards) | Size cap 512 B; fuzz corpus; parser never panics | AT-U10: fuzz ≥ 10 min, 0 crashes |
| T6 | Compromised pod reports fast receipts | Hides its fault | Plausibility bound (spoof2: 0.497 vs 1.470 without) `SIM` | Typed tolerance (A-8) | AT-R08 |
| T7 | Compromised pod reports a huge wait and a small service time | Defeats the bound; per-class attribution lost | w̄ in ψ penalises the liar | Simulate (A-9) | AT-R08 spoof-wait |
| T8 | Compromised pod claims another pod's UID | Frames a peer | Receipt `pod` must equal the picker's choice (architecture §5.2) | Drop the clause "or the endpoint Envoy reports" unless the served host is actually reported (`selected_host_key`/attributes NOT VERIFIED); never trust self-reported identity | AT-I06 |
| T9 | Receipt flood | Picker CPU exhaustion → fail open | In-band: one receipt per response by construction | Out-of-band: per-pod limit ≤ dispatched + 10 %; reject receipts without a known nonce | AT-U15 |
| T10 | Stale or replayed receipts across epochs | Wrong evidence after restart | epoch check | reject receipts whose epoch < current | AT-U02 |
| T11 | Unauthorised fault injection (faultd) | Induced outages | token Secret, NetworkPolicy, testbed only | Product build must not contain faultd; Stage-1 assessments need written scope, a kill switch and maximum duration | AT-X04 |
| T12 | Compromised picker replica | Routes a class to one pod, or excludes healthy pods (it ignores its own guards) | Allow-list confinement in Envoy (override host must exist in the cluster `SRC`) | Least privilege, read-only FS, no egress, signed image, alert when any pod receives > 3× its fair class share for > 30 s (detect, not prevent) | AT-X06 (P3) |
| T13 | Endpoint removed between pick and dispatch | Request to a vanished pod | Envoy override host not in cluster → fallback LB `SRC` | Reject the fallback-served receipt (T8) | AT-K02 |
| T14 | Feedback header leaks to clients (picker fails on the response phase) | Pod UIDs and timings exposed | Picker removes the header via response mutation (needs synchronous response processing) | Leak-free transport: out-of-band receipts, or `lateResponseHeaders` removal if it runs after ext_proc (NOT VERIFIED) | AT-I05: 0 feedback headers at clients across picker states |
| T15 | Tenant or class isolation | One tenant's class load excludes that class on a pod for all tenants | Class-scoped exclusion is intended; tenants cannot target pods once T1 is fixed | Per-tenant classes are out of scope (documented) | — |
| T16 | Sensitive data in logs | PII via query strings, auth headers | Log fields defined (code-standards §4.7) | Forbid query strings, auth/cookie headers and client IPs; hash rid in decision traces | AT-X02 log scan |
| T17 | Excessive permissions | Cluster compromise | Picker: read EndpointSlices only | `kubectl auth can-i` matrix in CI; runner cluster-admin in testbed only, never in the product chart | AT-X01 |
| T18 | Supply chain | Malicious dependency or image | govulncheck, pip-audit, npm audit in CI | Pin images by digest; contrib Envoy image only in testbed; SBOM optional | AT-X03, AT-X05 |
| T19 | override_host itself | Unknown security posture | Envoy says use only when both downstream and upstream are trusted `SRC` | Security review before any internet-facing use; product Stage 3 conditional on it | AT-X07 |

---

## 6. Area D — reliability and graceful degradation

| Failure | Detection | Decision | Routing behaviour | Recovery | Verification |
|---|---|---|---|---|---|
| Picker fully down | ext_proc stream error, connection refused | none (fail open) | Native fallback (per-route LeastRequest) immediately for refused connections, after ≤ `messageTimeout` for in-flight messages | Picker restarts cold; evidence rebuilds in seconds | AT-I02 (0 non-2xx); stress cost +180–232 % vs Peak-EWMA `SIM` |
| One of two replicas down | Envoy loses that stream connection | none | Streams reconnect to the healthy replica; requests in between fail open | Healthy replica already holds exchanged evidence | AT-K01 (C5 gate) |
| Slow picker (CPU, GC) | Picker latency histogram; Envoy ext_proc timeouts | Picker gives up after its 5 ms budget (no header) | Envoy waits ≤ `messageTimeout`, then continues | automatic | AT-I03: added p99 ≤ messageTimeout + 1 ms, 0 errors |
| Gateway restart | New stream peer | New load state for it; shared evidence intact | normal | Share estimate converges in seconds | gwrst4u: level with Peak-EWMA, −49 % vs v1 `SIM`; AT-K03 |
| Gateway–picker partition | Stream errors on that gateway | fail open for it | That gateway uses LeastRequest | Reconnect | part2 `SIM`; AT-K01 variant |
| Backend pod restart | New epoch in receipts | Reset that pod's cells; **re-base share snapshot (C3-CG2.1)** | Pod FULL again | Re-detected within ~2 ticks if still faulty | AT-U02; restart2 `SIM` |
| DB-pool exhaustion on one pod | Residuals of DB classes on that pod rise | Exclude those classes if guards allow | Other classes unaffected | Staged recovery with probes | F-DBPOOL in B0 (AT-R01) |
| CPU contention on one pod | All classes rise (CPU classes most) | Possibly several class exclusions on the pod, i.e. a drain | Ranking moves the rest | Staged | cpu4u `SIM`; F-CPU (AT-R01) |
| Lock contention (one class) | That cell's residuals | Exclude that cell | Others unaffected | Staged | lock4u `SIM`; F-LOCK |
| Dependency latency for one class on all pods | Class effect β_k rises; no cell stands out | No exclusion (routing cannot fix it) | Ranking unchanged | — | dbshared2 / dep4u `SIM`; negative control AT-R07 |
| Fault ends while load is high | ub falls only with evidence | **Stall: no probes while util_high (A-5)** | Class keeps running without that pod | Candidate fix in PREREG6 | AUD-1 recover_hot |
| Simultaneous capacity loss (pods removed) | Allow-list shrinks | **Cap re-evaluated with current R (A-4)** | ≥ ⌈R/2⌉ candidates per class | cap_release | AT-K02; capcell4u `SIM` (fixed R only) |
| Evidence-exchange outage | No message for > 2 s | Local evidence only | normal | Resumes | busdown4u `SIM` |
| API-server/allow-list outage | Watch stale | ≤ 30 s keep, then fail open | Native LB | Resync | AT-K04 |

**Is two picker replicas enough?** Two replicas remove the single-process outage, the largest simulated loss. The remaining
failure is correlated loss of both: same node, or a bad rollout.

**Required deployment:**
- `replicas: 2` with `topologySpreadConstraints` across nodes;
- `PodDisruptionBudget minAvailable: 1`;
- rollouts with `maxUnavailable: 0`;
- a readiness probe tied to the allow-list watcher and the class-table hash;
- the ext_proc backend Service with both replicas;
- the evidence exchange over gRPC on a headless Service.

**Measurable C5 gate (AT-K01):** kill one replica during a class fault (10 paired runs) and require all of:
- 0 non-2xx responses attributable to GrayBench;
- fail-open fraction ≤ 2 % in the 60 s after the kill;
- affected-class np99 within +10 % of the no-kill run;
- streams re-established within 2 s.

These targets are proposals, to be fixed in a stamped M8 safety protocol before the first enforce-mode run (PREREG-R comes later, in month 15). More replicas are not justified until this gate's data say so.

---

## 7. Area E — performance and scalability

**Measured** (`UNIT`, Go re-implementation of the arithmetic only, no gRPC/ext_proc/locks; cloud sandbox Xeon 2.3 GHz; one
goroutine; `evidence/gobench/latency.txt`; each sample includes a ~26 ns clock pair):

| Operation | p50 | p95 | p99 | p99.9 | mean (bench.txt) |
|---|---|---|---|---|---|
| route, R = 30, K = 20 | 451 ns | 837 ns | 945 ns | 5.1 µs (first run 0.96 µs) | 409 ns |
| route, R = 1 000, full ranking | 13.6 µs | 22.5 µs | 26.8 µs | 48.9 µs | 13.7 µs |
| route, R = 1 000, d = 4 | 855 ns | 943 ns | 1.10 µs | 13.3 µs | 841 ns |
| tick, R = 30, K = 20 | 67 µs | 85 µs | 113 µs | 308 µs | 75 µs |
| tick, R = 1 000, K = 50 | 11.7 ms | 14.3 ms | 15.8 ms | 16.9 ms | 12.5 ms |
| state per scope, R = 30 × K = 20 / R = 1 000 × K = 50 | 28.9 KB / 1.83 MB allocated | | | | |

The p99.9 tails vary between runs on this shared sandbox (scheduling and GC). Routing allocates 0 B. A tick allocates 9.8 KB
at R = 30 and 519 KB at R = 1 000.

**Theoretical complexity:**

| Operation | Complexity | Note |
|---|---|---|
| Route | O(R) for candidate filtering + O(R or d) ranking | With d-choice, the current code still filters all R candidates — that is why d = 4 costs 0.84 µs at R = 1 000 |
| Tick | O(K·R log R + R·K log K) | medians and peer sort |
| Receipt | O(1) | |
| Memory | O(R·K) per evidence table + O(R) per gateway stream | |
| Probes | ≤ 1.5 % of requests (+1 slot-second) | measured max 1.19 % (conf), 1.39 % (stress) `SIM` |

**Targets (proposed, unmeasured, verify at Gate C0 and M8):**

| Quantity | Target | Status |
|---|---|---|
| Added request latency p99 | ≤ 2 ms at 1 000 req/s per gateway | existing H5 |
| Added request latency p99.9 | ≤ 5 ms | new |
| Picker CPU | ≤ 0.5 core per 1 000 req/s including gRPC | new target; arithmetic alone is 0.04 % of a core at R = 30 |
| Picker memory | ≤ 128 MB RSS at R = 30, K = 20 | new |
| Receipt processing | ≥ 50 000 receipts/s per core including parsing | new; add a benchmark |
| Steady-state fail-open rate | ≤ 0.01 % of requests | new |
| Tick | ≤ 10 % of a core at the largest supported size | |

**Optimisations** (only if a target is missed; each needs golden-vector parity):

| Optimisation | Benchmark | Acceptable regression |
|---|---|---|
| Incremental per-class candidate lists | route R = 1 000, d = 4 p99 ≤ 300 ns | identical picks with the same RNG stream |
| Allocation-free tick (reuse buffers) | 0 allocs/op; tick p99 ≤ 100 µs at R = 30, K = 20 | bit-identical state |
| Quickselect weighted median | tick R = 1 000, K = 50 mean ≤ 6 ms | bit-identical medians |
| d-choice sampling above R = 300 | **quality never simulated** | PREREG6 arm, non-inferiority ≤ +5 % vs full ranking at R = 30 / 100 |

---

## 8. Area F — observability and debugging (catalog; every metric defined; nothing invented)

All metrics are exported by the picker (Prometheus text), measured on the picker's monotonic clock unless stated, and come
with an age gauge or a per-tick update. The console marks a value **stale** when its age exceeds 2× its period. The console
stays read-only.

| Metric | Unit / type | Window | Source | Freshness |
|---|---|---|---|---|
| `graybench_decisions_total{class,mode,outcome=override\|failopen\|shadow}` | requests, counter | cumulative | stream handler | per request |
| `graybench_failopen_total{reason=budget\|error\|no_candidates\|unknown_route\|allowlist_stale\|mode}` | requests, counter | cumulative | stream handler | per request |
| `graybench_decision_seconds` | s, histogram 25 µs…20 ms | cumulative | handler | per request |
| `graybench_streams{gateway}` | streams, gauge | instant | gRPC server | per change |
| `graybench_cell_state{pod,class}` | 0/1/2, gauge | per tick (500 ms) | state machine | stale if no tick for 1 s |
| `graybench_cell_lcb{pod,class}`, `graybench_cell_ucb{…}` | log-ratio, gauge | per tick | estimator | per tick |
| `graybench_cell_weight{pod,class}` | effective receipts (W), gauge | τ = 4 s decay | estimator | per tick |
| `graybench_cell_last_receipt_age_seconds{pod,class}` | s, gauge | instant | estimator | per tick |
| `graybench_transitions_total{class,from,to,reason}` | count | cumulative | state machine | per event |
| `graybench_guard_blocks_total{class,guard=shared_failure\|cap\|util_high}` | count | cumulative | state machine | per tick |
| `graybench_cap_releases_total{class}` | count | cumulative | churn rule | per event |
| `graybench_probe_ratio` | probes/requests, gauge | 10 s sliding | probe scheduler | per tick |
| `graybench_receipts_total{result=accepted\|parse\|pod_mismatch\|stale_epoch\|implausible\|rate_limited\|no_nonce}` | count | cumulative | receipt validator | per receipt |
| `graybench_share_estimate{gateway,pod}` + `…_age_seconds` | ratio / s | EWMA 0.3 | share estimator | per update |
| `graybench_exchange_last_message_age_seconds{peer}` | s (receiver clock) | instant | exchange | per tick |
| `graybench_allowlist_pods{class}`, `graybench_allowlist_age_seconds` | pods / s | instant | watcher | per change / tick |
| `graybench_util_estimate` | ratio | per tick | model | per tick |
| `graybench_class_table_hash_info{hash}`, `graybench_mode_info{mode}` | info | — | config | per change |

**Decision trace:** a 1 % sample plus every fail-open and every state change:
`{picker_mono_ns, rid_hash, gateway, class, candidates[(pod, ψ, state)], chosen, reason}`. It never contains query strings,
headers or client IPs.

**Audit log:** append-only JSONL with one line per transition, carrying the evidence snapshot `μ, V, lb, ub, nbad, nex, R_k,
util_high` and the config hash.

**Console additions** (read-only):
- fail-open reasons;
- evidence freshness per cell;
- exchange age;
- cap releases;
- an A/A noise-calibration panel (slow-noise sd, replayed false-accusation rate).

---

## 9. Area G — integration and deployability (documentation check, 29 Nov 2026)

Envoy Gateway's current docs install **v1.10.0**. The architecture pins v1.9.x, so **every row below must be re-checked
against the exact version pinned at M1.1** (`deploy/VERSIONS.md`).

| Item | Status | What the docs say / what is unknown |
|---|---|---|
| EG Endpoint Override (P2) | **Doc-verified** | Endpoint chosen from a header; falls back to the configured LB if missing or invalid. `EndpointOverrideExtractFrom` has only a `header` field, although the overview says "headers or metadata" |
| EG ext_proc defaults | **Doc-verified** | `failOpen` false (returns 5xx), `messageTimeout` 200 ms, `processingMode` absent → no headers or body sent, `shadowMode` = observability mode |
| Early request header removal | **Doc-verified** | `ClientTrafficPolicy spec.headers.earlyRequestHeaders` acts before routing, tracing and built-in header manipulation |
| HTTPRoute RequestHeaderModifier | **Doc-verified** | Applied before the request is sent upstream (after routing) → not an anti-spoofing control |
| `lateResponseHeaders` | Doc-only | "Global response header modification"; ordering relative to ext_proc **NOT VERIFIED** |
| Request ID | **Doc-verified** | Default `Generate` builds X-Request-ID and ignores client values |
| Envoy override_host | **Doc-verified** | Sources: headers or metadata; fallback policy; `selected_host_key` reports the served endpoint (Envoy's own inference-extension example uses metadata `envoy.lb` / `x-gateway-destination-endpoint-served`); "functional but has not had substantial production burn time"; "unknown security posture", trusted downstream and upstream only. Whether EG exposes `selected_host_key` and whether the picker can read it: **NOT VERIFIED** |
| GIE Endpoint Picker (P1) | **Doc-verified** | EPP returns the endpoint as a header **and** dynamic metadata, and the values must match; fallback and subset keys exist; nothing said about client-supplied headers |
| InferencePool failure mode | Doc (secondary) | Default FailClose → GrayBench must set FailOpen |
| EG InferencePool support | Doc-only | Must be enabled in EG; **NOT VERIFIED** |
| Response headers to ext_proc | Doc-feasible | Needs `processingMode.response`; **NOT VERIFIED** in practice |
| Envoy response flags / upstream host in ext_proc | **NOT VERIFIED** | Needed for censoring (A-7) and fallback binding (T8) |
| BackendUtilization (competitor) | **Doc-verified** | Fields `blackoutPeriod` 10 s, `weightExpirationPeriod` 3 m, `weightUpdatePeriod` 1 s, `errorUtilizationPenaltyPercent`, `metricNamesForComputingUtilization` (`named_metrics.<key>`), `keepResponseHeaders`, out-of-band option |
| Peak-EWMA (competitor) | **Doc-verified** | Envoy contrib extension, enabled at build time, needs both an LB policy and an HTTP filter, v3alpha |
| Actual integration results | **none** | — |

**Configuration checklist for P2** (category A; verify at Gate C0):
- `failOpen: true`.
- `messageTimeout` explicitly set to picker budget + margin. Start at 10 ms and fix it from the C0 latency data.
- `processingMode.request: {}` explicitly; `processingMode.response: {}` only if receipts are in-band.
- `ClientTrafficPolicy … earlyRequestHeaders.remove` for the override header and `x-graybench-*`.
- Fallback LB = per-route LeastRequest.

**Path selection (R-014):** Gate C0 picks the path that passes every C0 test (AT-I01…I11) with the lowest added latency.
Tie-break: P2, because it keeps Service backendRefs, needs no InferencePool CRD and avoids inference-specific semantics for a
SaaS API. P3 stays research-only.

**Gate C0 remains as defined** (dispatch, fail-open, spoofing, added latency). It gains AT-I03 (slow picker), AT-I05 (leak),
AT-I06 (fallback binding), AT-I07 (config defaults), AT-I09 (header order) and AT-I10 (flags available), and the spoof suite
runs in all three picker states.

---

## 10. Area H — product and customer feasibility (summary)

See `GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md`. The main refinement: **Stage 1 (Resilience Assessment) needs no change
to the customer's application.** It uses external faults (Toxiproxy on dependencies, a CPU-stress container, a DB
connection-hog job) and client-side measurement, and compares native configurations only. It therefore depends on Gate B0
and the runner, not on Gate C0 or the picker.

The feedback middleware or sidecar is required **only** for Stage 3, and that is stated plainly. Customer pain is still
unvalidated (Gate A: 0 of 8 interviews).

---

## 11. Part 5 — research and experimental hardening

| Topic | Status | Refinement |
|---|---|---|
| A/A validation | Planned in B0 (MDE) | Add the slow-noise and replay false-accusation measurement (A-2), the hard gate before enforce |
| Paired seeds | Sim: shared seeds. Real: planned by run ID | Real pairing = same fault schedule and load trace per run ID across arms |
| Independent confirmatory set | Sim: yes | Real: new run IDs, never used for tuning; PREREG-R before the first run |
| Multiplicity | Holm per family | Keep; declare families in PREREG-R |
| Power / seed count | Conflict (10 vs 20) | n = max(10, n_power), cap 30, with n_power from the A/A per-run sd of log np99 at δ = 20 %, power 0.8, Holm-adjusted α. E.g. sd 0.15 → 7 seeds; sd 0.30 → 25 |
| Workloads | One SaaS mix | Add one alternative mix to validation only |
| Negative controls | Sim: healthy, fleet-wide, class-wide, majority | Real: A/A, fleet-wide CPU, class-wide dependency, 3-of-5-pod majority fault — expected 0 exclusions (AT-R07) |
| Fault isolation | B0 H1 | Keep: affected class p99 ≥ 2× baseline, every other class ≤ 1.25×, in ≥ 3 of 5 fault types |
| Ablations (real) | Many in sim | At most two in the real study (evidence exchange if HA, occupancy), to protect power |
| Baseline tuning | Sim: ≤ 3 settings per arm on validation seeds | Real: same budget and validation runs for every arm; tuning records published |
| Strongest competitors | Per-class Peak-EWMA and ORCA approximations | Real arms: (1) per-class Peak-EWMA on the contrib build (same Envoy build for all arms, else run all arms on P3 standalone Envoy); (2) EG BackendUtilization with **genuine per-class ORCA** in two metric variants — class in-flight ratio and class service-time ratio, the latter using the same backend evidence as C3-CG2; (3) least-request; (4) outlier detection |
| Limits of the simulated competitors | Partly documented | Peak-EWMA arm = per-gateway per-class latency EWMA with P2C (approximates contrib). ORCA arm = weighted random, not Envoy's EDF WRR, no blackout → probably pessimistic. Prequal arm = optimistic (picker-side probes, no RIF reporting cost). Outlier detection = consecutive-5xx model. **No conclusion about the real products is drawn from these arms** |
| Reproducibility | Strong in sim | Image digests, FREEZE-R, raw logs, fresh-clone rerun (M14.1) |
| Sim-to-real calibration | H-R6 planned | New simulator version with slow noise calibrated from A/A (A-2); compare ranking of arms (Spearman) |
| Meaningful negative conclusion | Kill criteria exist | Pre-declare: if C3-CG2 is not better than the best native arm in ≥ 3 of 5 real class-fault scenarios by ≥ 10 %, or worse than least-request in controls by > 5 %, the result is published as negative and Stage 3 is dropped |
| Design to win? | — | The real set must include the simulated losses: picker kill, a 15 s fault ended by restart, a moving fault, one gateway (D-020) |

---

## 12. Part 6 — technology feasibility

| Technology | Requirement it meets | Why the existing stack is insufficient | Maintenance cost | Simplest alternative | New failure modes |
|---|---|---|---|---|---|
| Go (picker, svc, faultd, loadgen) | existing | — | low | — | — |
| Python (runner, stats, sim) | existing | — | low | — | — |
| Envoy Gateway + ext_proc | existing | — | medium (version churn) | P3 standalone Envoy | ext_proc defaults (§9) |
| PostgreSQL (svc, runner) | existing | — | low | — | — |
| Toxiproxy, Prometheus client, kind, Helm, FastAPI, React | existing | — | low–medium | — | — |
| gRPC between picker replicas (evidence exchange) | HA evidence sharing (C5) | — (reuses gRPC already needed for ext_proc) | low | none: replicas without exchange (measured cost: busdown4u) | stale exchange → local evidence |
| `stress-ng` container + DB connection-hog job (Stage 1) | faults in a customer's staging without code changes | faultd must be embedded in svc | low | Toxiproxy + these two | blast radius → scoped namespaces, maximum duration, kill switch |
| **Rejected:** Kafka/NATS for receipts, Redis/etcd/Raft for state, a second database, a service mesh, an OpenTelemetry collector stack, ML platforms, Chaos Mesh by default | — | no identified requirement | high | — | — |

The six-component boundary is unchanged. No new runtime technology is added.

---

## 13. Updated architecture recommendations — before / after

Category: **A** = safe and justified now · **B** = needs a new controlled experiment · **C** = needs the real testbed · **D** = reject.

| # | Area | Before | After | Cat. |
|---|---|---|---|---|
| 1 | Anti-spoofing | HTTPRoute RequestHeaderModifier strips `x-gateway-destination-endpoint`, `x-graybench-*` | `ClientTrafficPolicy headers.earlyRequestHeaders.remove`; on P1 prefer the metadata source; spoof suite in three picker states | A + C |
| 2 | Fail-open config | "picker error or > 5 ms → no header" (implicit) | Explicit `failOpen: true`, `messageTimeout` (start 10 ms), explicit `processingMode`; slow-picker test | A + C |
| 3 | Share estimator | Snapshot kept across epochs | Re-base on epoch change (C3-CG2.1); uint64 modular deltas | A |
| 4 | Capacity guard | Fixed R | Current allow-listed R_k; cap-release rule; property test | A + C |
| 5 | Censoring | Timeouts, resets, gateway 5xx | Upstream-attributable only (UT/UR/UC/UF); never downstream; disabled if flags unavailable | A + C |
| 6 | Clock rule | Picker and pod durations "never subtracted" | Timestamps never mixed; one typed cross-domain duration comparison (plausibility) with tolerance | A |
| 7 | Receipt binding | `pod` ≠ selected → reject, "or the endpoint Envoy reports" | Stream-bound in-band; picker nonce out-of-band; fallback receipts rejected unless the served host is reported by Envoy | A + C |
| 8 | Evidence exchange | "idempotent decayed sums" | Message schema with seq, epoch; receiver-clock decay; stale > 2 s | A |
| 9 | Config safety | class table generated once | Class-table hash annotation; picker shadows on mismatch | A |
| 10 | Allow-list staleness | unspecified | Keep ≤ 30 s, then fail open | A |
| 11 | Observability | partial list | Full catalog (§8) | A |
| 12 | C5 HA | "≥ 2 replicas" | Deployment spec + measurable kill-one gate (AT-K01) | A + C |
| 13 | Noise calibration | none | A/A slow-noise sd ≤ 0.10 and replayed false accusations ≤ 0.02 per healthy cell-hour before enforce; else PREREG6 | A (gate) + C |
| 14 | Recovery under overload | probes stop while util_high | Candidate: budgeted probes continue — PREREG6 | B |
| 15 | Noise-robust attribution | μ-based peer test | Candidate γ test + pod-level rule + calibrated floor — PREREG6 | B |
| 16 | Warm-up | none | Measure AT-R05; candidate epoch-age threshold only if it fails | C → B |
| 17 | Spoofed wait | not simulated | Scenario in PREREG6; AT-R08 | B + C |
| 18 | d-choice | implemented, never simulated | PREREG6 non-inferiority arm before use above R = 300 | B |
| — | Reject | z = 2.326 globally; 6-tick persistence; γ test alone; shared picker as default; any coordination layer; ML noise models; adaptive switching | — | D |

---

## 14. Decisions that must remain frozen

1. Problem identity and the six-component boundary.
2. C3-CG2 as the system under test. C3-CG2.1 is its implementation version; it differs only after pod counter resets, which PREREG5 never contained.
3. PREREG5 results, raw files and hashes: PREREG5_STAMP 22 files, FREEZE5 23 files.
4. The frozen simulator (FREEZE3). Sets A 50000–50015 and B 60000–60015. Seeds dev 70000–70007, validation 71000–71011, confirmatory 72000–72029, stress 73000–73019, EST-1 74000+.
5. Tuned parameters (`tuned5.json`): queue exponent 1; Peak-EWMA τ 30 s; Prequal q 0.5; class-C3 a 0.25.
6. Detection and recovery constants: z 1.645, ln 1.5, ln 1.4, 2 fresh ticks, τ 4 s, τ²_γ 0.36, wmin 3; probe budget 1.5 %; the guards ⌈R/2⌉ and ⌊R/2⌋.
7. Per-gateway default (D-018).
8. Rejected mechanisms (00 §2 and FIXATION 4).
9. No ML in the core.
10. Fail-open semantics; class from trusted route configuration only; clock rule for timestamps.
11. Conditions C1–C5 and all gate thresholds (B0, C0, G-P, G-B2). The refinement adds tests and gates and weakens none.
12. Evidence-level vocabulary.
13. The audit sets of this report: PREREG_AUDIT6 and ADD1, seeds 75000–78124, results.

---

## 15. Unresolved risks (top; full register in `GRAYBENCH_UPDATED_RISK_REGISTER.md`)

| Risk | Status |
|---|---|
| RR-01: real slow noise exceeds the frozen bound's tolerance | measure at B0 |
| RR-02: Envoy Gateway's actual ordering of header removal, ext_proc and override host | C0 |
| RR-03: in noisy real clusters, Peak-EWMA's smooth ranking may beat C3-CG2's exclusions | real study |
| RR-04: fault realism (B0) | open |
| RR-05: picker HA cost and behaviour | M8 |
| RR-06: customer need and adoption (Gate A: no interviews) | open |
| RR-07: override_host security posture for internet-facing use | open |
| RR-08: warm-up trap | open |
| RR-09: response-flag and served-host availability in ext_proc | open |
| RR-10: two-student capacity against an expanded test list | open |

---

## 16. Final recommendation

**Continue GrayBench under SELECT WITH CONDITIONS, with C3-CG2 (implemented as C3-CG2.1) as the system under test.**

1. Apply the category-A changes now: rows 1–13 of §13 and the amendments in `amendments/`.
2. Add P0-1…P0-5 (`GRAYBENCH_P0_P1_P2_ACTION_PLAN.md`) to Gate C0 and to the enforce-mode gate (M8.2).
3. Make the noise-calibration replay part of Gate B0 (month 3). It is the most important new research check, and it is cheap.
4. Do not touch the detection or recovery rules until B0 data exist; any change goes through PREREG6 on new seeds, before enforce mode and before PREREG-R.

This keeps the project focused and the claims honest: what C3-CG2 achieved is a simulation result, and the real study can
still produce a clear negative conclusion.

---

## Sources (official documentation read on 29 Nov 2026)

- Envoy Gateway — Load balancing (Endpoint Override): https://gateway.envoyproxy.io/docs/tasks/traffic/load-balancing/
- Envoy Gateway — HTTP request headers (Early Header Modification, RequestHeaderModifier): https://gateway.envoyproxy.io/docs/tasks/traffic/http-request-headers/
- Envoy Gateway — API reference (EndpointOverrideExtractFrom, ExtProc, HeaderSettings): https://gateway.envoyproxy.io/docs/api/extension_types/
- Envoy Gateway — Backend Utilization: https://gateway.envoyproxy.io/latest/tasks/traffic/backend-utilization/
- Envoy — Override Host load balancing policy (sources, fallback, `selected_host_key`, inference-extension example): https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/load_balancing_policies/override_host/v3/override_host.proto
- Envoy — External processing service protocol: https://envoyproxy.io/docs/envoy/latest/api-v3/service/ext_proc/v3/external_processor.proto
- Envoy — External Processing HTTP filter (v1.34.7 page): https://www.envoyproxy.io/docs/envoy/v1.34.7/configuration/http/http_filters/ext_proc_filter
- Envoy — Peak EWMA load balancer (contrib): https://www.envoyproxy.io/docs/envoy/latest/api-v3/config/contrib/load_balancing_policies/peak_ewma/peak_ewma
- Gateway API Inference Extension — Implementer's guide: https://gateway-api-inference-extension.sigs.k8s.io/guides/implementers/
- NVIDIA Dynamo — Gateway API routing reference (InferencePool failureMode default): https://docs.dynamo.nvidia.com/dynamo/reference/components/gateway-api-routing
