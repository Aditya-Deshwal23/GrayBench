# GrayBench — P0 / P1 / P2 action plan

Date: 29 Nov 2026. Companion to `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md`. Evidence labels as defined there
(`SRC`, `UNIT`, `SIM`, …, NOT VERIFIED).

**Priority:** P0 = correctness or safety blocker before the named gate · P1 = needed for credible validation · P2 = product
quality · P3 = after the core gates.

**Category:** A = safe and justified now · B = needs a new controlled experiment · C = needs the real testbed · D = reject.

**Complexity:** S ≤ 2 days · M ≤ 2 weeks · L > 2 weeks (two students).

## Summary

| ID | Title | Pri. | Cat. | Gate it blocks | Changes a frozen decision? |
|---|---|---|---|---|---|
| P0-1 | Strip client override and `x-graybench-*` headers before routing | P0 | A + C | C0 | No (replaces an architecture control; amendment) |
| P0-2 | Explicit fail-open configuration and slow-picker test | P0 | A + C | C0 | No |
| P0-3 | Noise-calibration gate before enforce mode | P0 | A (gate) + C | M8.2 enforce | No (adds a gate; thresholds unchanged) |
| P0-4 | Capacity guard with the current allow-list size and cap release | P0 | A + C | M8.2 enforce | No (implements I3 as intended) |
| P0-5 | Measurable picker-HA gate (C5) | P0 | A + C | M8.2 enforce, Stage 3 | No (makes C5 measurable) |
| P1-1 | C3-CG2.1: re-base share snapshots on a pod epoch change | P1 | A | M0.3 golden vectors | Implementation version of C3-CG2; identical on all PREREG5 scenarios |
| P1-2 | Recovery under overload (budgeted probes while util_high) | P1 | B | PREREG-R freeze | Only if adopted after PREREG6 |
| P1-3 | Warm-up trap measurement | P1 | C (→ B) | M8.5 | No |
| P1-4 | Censor only upstream-attributable outcomes | P1 | A + C | C0 | No |
| P1-5 | Receipt binding: stream, nonce, fallback rule | P1 | A + C | C0 | No |
| P1-6 | Leak-free feedback transport | P1 (P0 before any customer traffic) | C | C0, Stage 3 | No |
| P1-7 | Amend the six source-of-truth files | P1 | A | M0 (before any code) | No (records 00 and later decisions) |
| P1-8 | Fair, strongest real competitor arms | P1 | A + C | M4.1, PREREG-R | No |
| P1-9 | Power-based seed count; include the simulated losses | P1 | A | PREREG-R | No (resolves 10 vs 20 conflict) |
| P1-10 | PREREG6: simulator v3 with slow noise and candidate rules | P1 | B | PREREG-R (only if P0-3 fails) | Only via a new decision |
| P1-11 | Receipt parser size cap and fuzzing | P1 | A | M7.2 | No |
| P1-12 | Evidence-exchange protocol specification | P1 | A | M7.3 | No |
| P1-13 | override_host security review before Stage 3 | P1 | C | Stage 3 | No |
| P2-1 | Typed cross-domain duration comparison (clock rule) | P2 | A | M6.1 | No (clarifies the rule) |
| P2-2 | Spoofed-wait scenario | P2 | B + C | PREREG6 / M8.5 | No |
| P2-3 | Observability catalog | P2 | A | M7.5, M9 | No |
| P2-4 | Class-table hash check; allow-list staleness fail-open | P2 | A | M7.3 | No |
| P2-5 | Fleet-union excluded-fraction metric | P2 | C | M8 | No |
| P2-6 | Garbage-collect stale gateway states | P2 | A | M7.3 | No |
| P2-7 | Logging, RBAC and supply-chain checks | P2 | A | M14.2 | No |
| P2-8 | Stage-1 external fault toolkit | P2 | A + C | Stage 1 | No |
| P2-9 | Performance optimisations, only if targets are missed | P2 | A | M7.6 | No |
| P2-10 | Harmonise G-B2 timing | P2 | A | — | No |
| P3-1 | Alarm for a compromised or misbehaving picker | P3 | C | after G-P | No |
| P3-2 | d-choice sampling quality | P3 | B | before R > 300 | No |
| P3-3 | Fleet-level I3 coordination | P3 | B | only if P2-5 shows > ½ | Would need a new decision |

---

## P0 — blockers

### P0-1 Strip client override and `x-graybench-*` headers before routing
- **Problem:** `architecture.md` §12 strips spoofable headers with an HTTPRoute RequestHeaderModifier. Envoy Gateway applies that filter only before the request is sent upstream, i.e. after routing. On P2, Endpoint Override reads the endpoint from a request header (`EndpointOverrideExtractFrom` has only `header`), so whenever the picker fails open, a client-supplied header would choose the pod.
- **Evidence:** `SRC` (EG task docs and API reference, 29 Nov 2026).
- **Change:** Add a `ClientTrafficPolicy` on the Gateway with `spec.headers.earlyRequestHeaders.remove` covering the override header and every `x-graybench-*` name; per the docs this runs before routing. Keep the route filter as a second layer. On P1, configure the override source to dynamic metadata only, if EG allows it (NOT VERIFIED).
- **Why it matters:** I2 ("client headers never influence the endpoint") is a fixation; otherwise a client can pin traffic to one pod.
- **Affects:** `deploy/` manifests and Helm chart, architecture §7/§12, the Gate C0 test suite.
- **Complexity:** S. **Depends on:** M1.1 version pin.
- **Acceptance:** AT-I04 — 1 000 forged requests in each of three picker states (healthy, killed, delayed beyond `messageTimeout`) give 0 dispatches to the forged target (svc echoes the serving pod in the testbed only). AT-I09 — the header is absent in the ext_proc request message.
- **Regression risk:** removing the header the picker itself sets. The picker sets it in the ext_proc response, after early removal; AT-I01 (≥ 99.9 % dispatch accuracy) catches this.
- **Verify:** `runner c0 --suite spoof --picker-state healthy,killed,slow`.
- **Frozen decision changed?** No.

### P0-2 Explicit fail-open configuration and a slow-picker test
- **Problem:** EG ext_proc defaults are `failOpen: false` (returns 5xx), `messageTimeout: 200 ms` and, if `processingMode` is omitted, no headers sent. The design's "picker error or > 5 ms → native fallback" holds only if these are set. A stalled picker would add up to 200 ms per request, while the simulator modelled fail-open as instantaneous.
- **Evidence:** `SRC` (EG API reference); `SIM` stress losses assume zero fail-open latency.
- **Change:** `EnvoyExtensionPolicy`:
  - `failOpen: true`;
  - `messageTimeout` set explicitly — start at 10 ms (5 ms picker budget + margin), final value from C0 latency data, fixed in FREEZE-R;
  - `processingMode.request: {}`, plus `response: {}` only for in-band receipts.
  The picker returns "no header" after its own 5 ms budget. Export `graybench_failopen_total{reason}`.
- **Why it matters:** FIXATION 5 (no GrayBench-originated 5xx) and C5 both depend on fast, error-free fail-open.
- **Affects:** deploy manifests, picker server, Gate C0, architecture §7.
- **Complexity:** S. **Depends on:** M1.1, M5.1.
- **Acceptance:**
  - AT-I02: killing the picker mid-run adds 0 non-2xx responses.
  - AT-I03: with the picker artificially delayed 50 ms, added p99 ≤ `messageTimeout` + 1 ms and 0 non-2xx.
  - AT-I07: `egctl` config dump shows `failure_mode_allow: true`, the configured timeout and the processing mode.
- **Regression risk:** a timeout so short that healthy picker responses fail open. Steady-state fail-open must stay ≤ 0.01 %.
- **Verify:** `runner c0 --suite failopen`; `egctl config envoy-proxy all -o yaml | grep -A3 ext_proc`.
- **Frozen decision changed?** No.

### P0-3 Noise-calibration gate before enforce mode
- **Problem:** The bound's variance omits slow, autocorrelated noise. Healthy cells then give:
  - pod-wide noise σ 0.30 / θ 5 s → 26.6 false accusations per cell-hour;
  - cell-level noise σ 0.30 / θ 2 s → 4.6 per cell-hour;
  - σ ≤ 0.15 → none.
  The PREREG5 simulator had no slow noise, and real noise levels are unknown.
- **Evidence:** `SIM` EST-2 (380 healthy cell-hours per condition, 95 % CIs in the report), EST-2b; derivation `Var = σ²θ/(θ+τ)`.
- **Change:** Add to Gate B0, M2.3:
  1. Log per-request receipts in all A/A runs.
  2. Estimate the slow-noise sd per class and per pod: the sd of decayed means minus the i.i.d. prediction.
  3. Replay the logged streams offline through the frozen estimator (`sim/gb5/c3cg2.py` path via a replay harness) to count accusations per healthy cell-hour.
  Gate before any enforce-mode run (M8.2): slow-noise sd ≤ 0.10 **and** replayed false accusations ≤ 0.02 per healthy cell-hour. If either fails: no enforce-mode run until a PREREG6 candidate (P1-10) passes; if none passes by G-P (month 12), the existing G-P rule applies (stop C3-CG development; the study continues with native and Prequal-style arms).
- **Why it matters:** False exclusions in a noisy real cluster would churn capacity and could reverse the simulated advantage over Peak-EWMA (risk RR-03).
- **Affects:** svc middleware (receipt logging), runner (replay harness), B0 protocol, tracker.
- **Complexity:** M. **Depends on:** M1.4 middleware, M2.1 baseline.
- **Acceptance:** AT-R03, AT-R04 as stated.
- **Regression risk:** none — measurement only.
- **Verify:** `python -m runner.replay --receipts runs/aa/*.jsonl --rule frozen` → `replay_false_accusations.csv`.
- **Frozen decision changed?** No. Thresholds z, ln 1.5 and 2 ticks are unchanged; the gate only adds a check.

### P0-4 Capacity guard with the current allow-list size and cap release
- **Problem:** Guards use a fixed R. During a rolling update or scale-down, the excluded count per class can exceed ⌊R_now/2⌋, silently violating I3. The simulator never changes R.
- **Evidence:** `SRC` (frozen `policies.py` and `c3cg2.py`).
- **Change:**
  - Guards use `R_k(t)`, the current allow-listed Ready pods of the class route.
  - After each allow-list event and each tick, while `excluded_k > ⌊R_k/2⌋`, move EXCLUDED → STAGE starting with the smallest lower bound. Count each move in `graybench_cap_releases_total`.
  - Removed pods drop their cells; new pods start FULL.
- **Why it matters:** I3 is the capacity-safety invariant.
- **Affects:** Go core (`internal/core/state`), property tests, architecture §6.5/§13.
- **Complexity:** S–M. **Depends on:** M6.
- **Acceptance:**
  - AT-U03: property test over random interleavings of accusations and allow-list changes — after every event `excluded_k ≤ ⌊R_k/2⌋` and candidates ≥ ⌈R_k/2⌉.
  - AT-K02: rolling update during a class fault, I3 holds, 0 non-2xx.
- **Regression risk:** releasing a genuinely faulty cell during scale-down. That is accepted: capacity beats attribution, as in the existing guard philosophy.
- **Verify:** `go test ./internal/core/... -run Churn -rapid.checks=10000`.
- **Frozen decision changed?** No — fixed-R operation is identical.

### P0-5 Measurable picker-HA gate (C5)
- **Problem:** C5 says "≥ 2 picker replicas" but gives no acceptance test. Picker outages are the largest simulated loss (+180–232 % vs in-proxy Peak-EWMA).
- **Evidence:** `SIM` stress crash2, flaky2, part2.
- **Change:**
  - Deployment `replicas: 2`, topology spread across nodes, `PodDisruptionBudget minAvailable: 1`, `maxUnavailable: 0`;
  - readiness tied to the allow-list watcher and the class-table hash;
  - ext_proc backend Service with both replicas;
  - gRPC evidence exchange (P1-12).
- **Why it matters:** without it, enforce mode is unsafe in the one failure the simulator showed to be costly.
- **Affects:** Helm chart, picker, Gate M8.
- **Complexity:** M. **Depends on:** M7, P1-12.
- **Acceptance (AT-K01):** kill one replica during a class fault, 10 paired runs; all of the following hold. These are proposed values, to be fixed in a stamped M8 safety protocol before the first enforce run (PREREG-R comes later, in month 15) and never weakened afterwards.
  - 0 non-2xx attributable to GrayBench;
  - fail-open fraction ≤ 2 % in the 60 s after the kill;
  - affected-class np99 within +10 % of the no-kill run;
  - streams re-established ≤ 2 s.
- **Regression risk:** exchange bugs producing inconsistent evidence → caught by AT-U11.
- **Verify:** `runner ha --kill picker-0 --at 50s --seeds 10`.
- **Frozen decision changed?** No.

---

## P1 — research and integration gaps

### P1-1 C3-CG2.1: re-base share snapshots on a pod epoch change
- **Problem:** `cnt_snap`/`own_snap` survive a pod restart, but receipt v2 defines `acnt` as admissions since the epoch started. The share estimate then freezes until the new counter passes the old snapshot: 45 s after a restart the snapshot is 1 889 while the counter is 1 376.
- **Evidence:** `UNIT` — `test_frozen_share_estimator_resumes_after_counter_reset` XFAIL (strict), candidate test passes; `SIM` — 36/36 stored confirmatory rows identical with the fix.
- **Change:** in `reset_pod`, `cnt_snap[b] ← acnt`, `own_snap[b] ← own[b]`. Counters are uint64 with modular deltas; reject a decreasing `acnt` within an epoch.
- **Why it matters:** after every pod restart or rollout, share-aware load (a measured component) silently stops tracking.
- **Affects:** golden-vector generator (M0.3) — vectors come from `evidence/audit6/c3cg2_1_candidate.py:C3CG2_1`; Go share estimator (M6.2).
- **Complexity:** S. **Depends on:** none.
- **Acceptance:** AT-U02 — after a counter reset the snapshot is ≤ the counter within one receipt and updates resume within 8 admissions. AT-S02 — parity with stored PREREG5 rows (36/36 now; extend to all 540 c3cg2_pg confirmatory rows in M0.2).
- **Regression risk:** none where no epoch changes, which holds by construction.
- **Verify:** `pytest evidence/audit6/tests -k counter_reset`; `python check_candidate_parity.py`.
- **Frozen decision changed?** It is a new implementation version of the approved system and must be recorded (R-004). No PREREG5 result changes.

### P1-2 Recovery under overload
- **Problem:** While `util_high` is set, probes stop, so a cell whose fault has ended cannot recover. Restore time rises from 15.9 to 34.6 s; 3 of 12 runs never restore.
- **Evidence:** `SIM` AUD-1 recover_hot vs recover_cool. The candidate restores in 13.9 s, with np99 unchanged (−0.4 % [−2.6, +1.9]).
- **Change (B):** test `cand_probe_hot` (budgeted probes for EXCLUDED/STAGE cells continue under util_high, inside the 1.5 % budget) in PREREG6. Scenarios: capdrop, burst, hot, recover_hot, plus all PREREG5 controls. Non-inferiority +5 % on np99 and a restore-time improvement are required for adoption.
- **Why it matters:** capacity stays withheld when it is most needed.
- **Affects:** C3-CG2 reference (new version only if adopted), Go core later.
- **Complexity:** M. **Depends on:** PREREG6 infrastructure.
- **Acceptance:** PREREG6 hypotheses as stated; no frozen claim changes unless adopted before PREREG-R.
- **Regression risk:** probe load during overload, bounded at ≤ 1.5 %.
- **Verify:** `python aud1.py` (exploratory, done); PREREG6 runner.
- **Frozen decision changed?** Only if adopted, with a new decision and confirmatory testing.

### P1-3 Warm-up trap
- **Problem:** A cold, restarted pod may be legitimately slow for cache-heavy classes. Exclusion starves it of warming traffic, and probes (≤ 1.5 %) may not warm it. The simulator cannot model this.
- **Evidence:** `SRC` (mechanism); no data.
- **Change (C):** M8.5 cold-start test — restart a healthy pod with an LRU-cached class under load.
- **Acceptance:** AT-R05 — the restarted pod is FULL for all classes within 60 s in ≥ 95 % of 20 restarts. If not, a PREREG6 candidate (epoch-age threshold `lb > ln 3` during the first 60 s) is evaluated; nothing changes before data.
- **Affects:** testbed scenarios. **Complexity:** S. **Depends on:** M8.
- **Regression risk:** none. **Verify:** `runner scenario cold_restart --seeds 20`.
- **Frozen decision changed?** No.

### P1-4 Censor only upstream-attributable outcomes
- **Problem:** architecture §5.3 censors "timeouts, resets, gateway 5xx" with residual +2.5. A client cancellation would then inject evidence against whichever pod served it.
- **Evidence:** `SRC`. The PREREG5 reference censors only requests that expired before service, i.e. upstream-side.
- **Change:** censor only Envoy response flags UT, UR/UC and UF. Never censor downstream resets or cancellations (DC). If ext_proc cannot provide response flags (NOT VERIFIED), disable censoring. Removing the plausibility, epoch and censoring bundle had no measured np99 effect except in the spoof scenario.
- **Affects:** picker receipt handler, architecture §5.3. **Complexity:** S. **Depends on:** C0 (AT-I10).
- **Acceptance:** AT-U12 classification table; AT-I10 records flag availability.
- **Regression risk:** losing censoring if flags are unavailable; small, see evidence.
- **Verify:** `go test ./internal/feedback -run Censor`.
- **Frozen decision changed?** No (matches the reference semantics).

### P1-5 Receipt binding
- **Problem:** Three gaps:
  - Fallback-served requests (override host invalid, Envoy retries) carry a self-reported `pod`.
  - Out-of-band receipts would be correlated by `x-request-id`, which clients control if `preserveXRequestID` is set.
  - Receipt floods are unbounded out-of-band.
- **Evidence:** `SRC`. EG default `requestID: Generate`; Envoy `selected_host_key` can report the served host, but EG exposure is NOT VERIFIED.
- **Change:**
  - In-band receipts are bound to the ext_proc stream.
  - Accept a receipt only if `pod` equals the picker's own choice, or Envoy reports the served host.
  - Out-of-band: the picker sets a random nonce header in its request-phase response; svc echoes it; receipts without an outstanding nonce are dropped.
  - Per-pod out-of-band limit ≤ dispatched + 10 %.
- **Affects:** picker, svc middleware, receipt spec. **Complexity:** M. **Depends on:** M5.2 transport decision.
- **Acceptance:** AT-I06 (fallback receipts rejected or correctly attributed); AT-U14 (duplicate-rid flood: 0 misattributed); AT-U15 (flood limit).
- **Regression risk:** evidence loss on fallback — small and measured (`graybench_receipts_total{result}`).
- **Verify:** `runner c0 --suite binding`.
- **Frozen decision changed?** No.

### P1-6 Leak-free feedback transport
- **Problem:** If the picker fails during the response phase (fail-open), `x-graybench-feedback` (pod UID, timings) reaches clients.
- **Evidence:** `SRC`; `lateResponseHeaders` ordering relative to ext_proc is NOT VERIFIED.
- **Change (C):** In M5.2 choose between:
  - (a) in-band, with header removal proven to run after ext_proc;
  - (b) out-of-band receipt stream with a picker nonce (P1-5);
  - (c) `shadowMode` ext_proc for receipts plus a separate removal step.
  Pick the option with 0 leaks across picker states and the lowest added latency.
- **Acceptance:** AT-I05 — 0 feedback headers at clients with the picker healthy, killed and slow.
- **Affects:** svc middleware, picker, deploy. **Complexity:** M. **Depends on:** C0.
- **Regression risk:** added response-path latency in option (a); covered by AT-I08.
- **Verify:** `runner c0 --suite leak`.
- **Frozen decision changed?** No.

### P1-7 Amend the six source-of-truth files
- **Problem:** The six files describe C3-CG v1, EnvoyPatchPolicy P2 and route header stripping; ai-workflow-rules would build v1.
- **Evidence:** `SRC`.
- **Change:** append the dated amendment blocks in `amendments/`. Earlier text is kept, superseded passages are named, and nothing is rewritten.
- **Affects:** all six files. **Complexity:** S. **Depends on:** none.
- **Acceptance:** each file ends with its amendment, and the tracker decision log lists R-001…R-022.
- **Regression risk:** none. **Verify:** `grep -l "Amendment 2026-11-29" *.md | wc -l` → 6.
- **Frozen decision changed?** No.

### P1-8 Fair, strongest real competitor arms
- **Problem:** The simulated native arms are approximations. The strongest simulated competitor (per-class Peak-EWMA) needs the contrib build, and genuine per-class ORCA has never been run.
- **Change:** Real study arms:
  1. **EG BackendUtilization with genuine per-class ORCA**, two metric variants: class in-flight ÷ capacity, and class service-time ratio (same backend evidence as C3-CG2). Tune `blackoutPeriod`, `weightUpdatePeriod` and `errorUtilizationPenaltyPercent` on validation runs.
  2. **Per-class Peak-EWMA** on the contrib build. If the contrib image cannot run on EG, run *all* arms on P3 standalone Envoy of the same version.
  3. LeastRequest.
  4. Outlier detection.
  5. C3-CG2.1.
  Every arm gets the same tuning budget: ≤ 3 settings, the same validation runs.
- **Affects:** svc (ORCA headers), deploy, runner arms, PREREG-R. **Complexity:** M–L. **Depends on:** M4.1, C0.
- **Acceptance:** each arm has a recorded config, digests and tuning log; arm parity checks pass.
- **Regression risk:** none. **Verify:** `runner arms --validate`.
- **Frozen decision changed?** No.

### P1-9 Power-based seed count, including the simulated losses
- **Problem:** tracker M11.1 says ≥ 10 paired seeds, `07` says ≥ 20; the real noise level is unknown.
- **Change:** `n = max(10, n_power)`, capped at 30, where `n_power = ((z_{1−α_H/2} + z_{0.8}) · sd_d / ln(1/0.8))²` and `sd_d` is the A/A per-run sd of log np99 differences.
  - α_H is the Holm-adjusted level for the family size: 12 comparisons → z ≈ 2.87; sd_d 0.15 → 7; sd_d 0.30 → 25.
  - The real scenario set must include a picker-replica kill, a 15 s fault ended by a restart, a moving fault and a one-gateway topology (D-020).
- **Affects:** PREREG-R, runner. **Complexity:** S. **Depends on:** B0 A/A.
- **Acceptance:** PREREG-R states n with its calculation; MDE ≤ 20 %.
- **Regression risk:** none. **Verify:** `python -m runner.power --aa runs/aa`.
- **Frozen decision changed?** No.

### P1-10 PREREG6 — simulator v3 with slow noise and candidate rules (only if P0-3 fails)
- **Change (B):**
  - New simulator version `gripsim3`: adds per-cell and per-pod OU noise calibrated from the B0 A/A measurements, and a spoofed-wait pod. FREEZE3/PREREG5 stay untouched.
  - Candidates: γ-based class attribution + a slower pod-level rule (α_b significant for ≥ 10 s) + a variance floor from A/A; P1-2 probes under overload; d-choice above R = 300 (P3-2).
  - New seeds 80000+. Hypotheses fixed before any run; adoption only on validation seeds, before PREREG-R.
- **Evidence for the design:** `SIM` EST-2b — γ test: pod-noise false rate 29.0 → 0.005, single-cell detection 0.92 (unchanged), whole-pod detection 1.00 → 0.12. Floor: cell-noise 5.0 → 0.34, 2× detection at 1/s 0.92 → 0.64.
- **Complexity:** L. **Depends on:** B0 data.
- **Acceptance:** under calibrated noise, false accusations ≤ 0.02 per healthy cell-hour; single-cell 2× detection within 60 s at 1 receipt/s ≥ 0.9; whole-pod 2× detection within 60 s ≥ 0.9; PREREG5 primary scenarios non-inferior (+5 %).
- **Regression risk:** losing replica-fault protection; hence the explicit pod-level criterion.
- **Frozen decision changed?** Only if a candidate is adopted, through a new decision (C3-CG3) and new confirmatory testing.

### P1-11 Receipt parser size cap and fuzzing
- **Change:** reject receipts > 512 B or with unknown keys > 8; the parser never panics; `go test -fuzz=FuzzParse -fuzztime=10m`.
- **Acceptance:** AT-U10 — 0 crashes, no allocations > 4 KB per receipt.
- **Complexity:** S. **Depends on:** M7.2. **Risk:** rejecting valid v1 receipts, covered by golden receipts. **Frozen?** No.

### P1-12 Evidence-exchange protocol specification
- **Change:** message `{replica_id, seq, cells[(pod_uid, epoch, class, ΔW, ΔM, n_fresh)]}`.
  - Applied at the receiver's own receive time (no cross-host timestamps).
  - Duplicate or out-of-order `seq` dropped; older epochs dropped.
  - Stale after 2 s → local evidence only; `graybench_exchange_last_message_age_seconds`.
- **Acceptance:** AT-U11 — property test: any interleaving, duplication or reordering gives the same totals as in-order delivery (within float tolerance) or drops; never double counts.
- **Complexity:** M. **Depends on:** M7.3. **Risk:** delay bias ≤ 12 % weight at 0.5 s. **Frozen?** No.

### P1-13 override_host security review before Stage 3
- **Problem:** Envoy documents override_host as "functional but has not had substantial production burn time" and, for security, as usable only where both downstream and upstream are trusted.
- **Change:** Stage 3 (Runtime Intelligence) requires a written security review (threat table T1–T19 with test results) and is limited to staging or internal gateways until it passes.
- **Acceptance:** AT-X07 review signed off by the supervisor and one external reviewer.
- **Complexity:** M. **Frozen?** No.

---

## P2 — product quality

| ID | Change | Acceptance | Cat. | Complexity |
|---|---|---|---|---|
| P2-1 | Clock rule: timestamps from different domains never subtracted; one typed function `PlausibleService(L PickerDur, w PodDur, s PodDur)` with tolerance `max(1 ms, 0.1 %·L)`; lint forbids other cross-domain arithmetic | AT-U09 (lint / compile check) | A | S |
| P2-2 | Spoofed-wait pod scenario (PREREG6) and testbed test | AT-R08: the faulty class is still excluded, or traffic is still moved away by ψ | B + C | S |
| P2-3 | Observability catalog (report §8), decision traces, audit log | AT-O01: every catalog metric exported with unit and age; console marks stale data | A | M |
| P2-4 | Class-table hash annotation on routes and in the picker ConfigMap; shadow on mismatch. Allow-list stale > 30 s → fail open | AT-K04, AT-K06 | A | S |
| P2-5 | Fleet-union excluded fraction across picker replicas | Reported in M8; act only if > ½ (P3-3) | C | S |
| P2-6 | Garbage-collect gateway load state after 60 s without a stream | AT-U16 | A | S |
| P2-7 | Logs: no query strings, auth/cookie headers or client IPs; rid hashed. RBAC `can-i` matrix. Digest-pinned images. govulncheck / pip-audit / npm audit | AT-X01…X05 | A | S |
| P2-8 | Stage-1 toolkit: Toxiproxy (dependencies), `stress-ng` container (CPU), DB connection-hog job (pool). Scoped namespace, maximum duration, kill switch, written authorisation | AT-P02 dry run on the testbed without application changes | A + C | M |
| P2-9 | Only if a target is missed: incremental per-class candidate lists; allocation-free tick; quickselect medians — each with golden parity | report §7 targets | A | S each |
| P2-10 | G-B2 decision at month 17, analysis complete at month 18 (tracker and 00 agree) | tracker amendment | A | S |

## P3 — later

| ID | Item | Why later |
|---|---|---|
| P3-1 | Alarm when any pod receives > 3× its fair class share for > 30 s (compromised or buggy picker); detection only | needs a running picker; no evidence it is needed |
| P3-2 | d-choice sampling quality above R = 300 | testbed has R ≤ 30 |
| P3-3 | Fleet-level I3 coordination across replicas | only if P2-5 shows the union of exclusions > ½; coordination complexity otherwise unjustified |

---

## Do NOT implement (category D)

| Proposal | Reason |
|---|---|
| Raise z to 2.326 globally | EST-2: halves false accusations under slow noise (4.6 → 2.4; 26.6 → 16.0) but cuts 2×-fault detection within 60 s at 1 receipt/s from 1.00 to 0.56 |
| Require 6 fresh ticks | EST-2b: detection 0.92 → 0.36 at 2×/1 s; pod noise still 6.5 per cell-hour |
| γ-based attribution on its own | EST-2b: whole-pod faults no longer excluded (1.00 → 0.12) |
| Shared global picker as the default | D-018 / FIXATION 4; incompatible with HA (C5) |
| Raft, etcd, Redis or any coordinator for picker state | no measured need; the exchange is idempotent |
| ML noise models or anomaly detectors | FIXATION 3; deterministic calibration not yet tried on real data |
| Adaptive switching between C3-CG2 and Peak-EWMA | rejected mechanism |
| Picker-side retries or hedging | changes request semantics; outside scope |
| Kafka/NATS for receipts; a second database; a service mesh; an OTel collector stack | no requirement (report §12) |
| Any console control that changes routing | ui-context: read-only |
| Re-tuning any PREREG5 parameter on confirmatory or audit data | FIXATION 8 |

---

## Dependency-aware implementation sequence

```mermaid
flowchart LR
  A0[Step 0 now: P1-7 amendments, R-decisions, acceptance matrix] --> A1[Step 1 M0: import sim/gb5/audit6; golden vectors C3-CG2.1 P1-1]
  A1 --> A2[Step 2 M1-M2: testbed, middleware with receipt logging, faultd, loadgen]
  A2 --> B0{Gate B0 month 3: H1 realism + A/A + P0-3 noise replay}
  B0 -->|noise gate fails| P6[PREREG6 P1-10, P1-2, P2-2: sim v3, new seeds, before PREREG-R]
  B0 --> A3[Step 3 M3-M5: native baselines incl. P1-8; C0 spike with P0-1 P0-2 P1-4 P1-5 P1-6]
  A3 --> C0{Gate C0 month 5: path selection}
  C0 --> A4[Step 4 M6-M7: Go core C3-CG2.1, P0-4 churn, P1-11 fuzz, P1-12 exchange, P2-1 P2-3 P2-4 P2-6]
  A4 --> A5[Step 5 M8: shadow, canary, enforce; P0-5 HA kill; P1-3 cold start; P2-5]
  P6 --> A5
  A5 --> GP{G-P month 12}
  GP --> A6[Step 6: PREREG-R with P1-9 seeds; confirmatory; G-B2 month 17; analysis month 18]
  A6 --> A7[Step 7: Stage 2 Benchmark Platform; Stage 3 only after P1-13]
```

## Milestone exit criteria (measurable)

| Milestone | Exit criterion |
|---|---|
| Step 0 (week 1) | 6/6 amendments appended; tracker decision log has R-001…R-022; acceptance matrix copied into the tracker |
| M0 (month 1) | `sim/` hashes match FREEZE3/PREREG5/AUDIT6; golden vectors from C3-CG2.1 including ≥ 3 epoch-change vectors; parity on all 540 stored c3cg2_pg confirmatory rows |
| Gate B0 (month 3) | unchanged: ≥ 3 of 5 fault types give affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×, and the A/A control passes (two identical arms do not differ); **added:** slow-noise sd and replayed false-accusation rate reported, gate P0-3 evaluated |
| Gate C0 (month 5) | AT-I01…I11 all pass on the selected path; added p99 ≤ 2 ms and p99.9 ≤ 5 ms at 1 000 req/s per gateway |
| M6–M7 (months 6–8) | AT-U01…U16 pass; fuzz 10 min clean; golden parity \|Δ\| ≤ 1e-9 |
| M8 (months 8–12) | AT-K01…K06 pass; AT-R05 measured; probe load ≤ 1.5 % (+1 slot-second); 0 GrayBench 5xx |
| G-P (month 12) | unchanged: safety holds in M8.2/M8.5 and validation (exploratory) shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest; **added:** P0-3 and P0-5 passed before any enforce run |
| PREREG-R (month 15) | hypotheses, families, n (P1-9), arms (P1-8), scenario set (D-020) frozen and hashed before the first confirmatory run |
| G-B2 (month 17) / analysis (month 18) | unchanged thresholds; negative outcome publishable as pre-declared |
