<!-- Append this block, unchanged, to the END of progress-tracker.md (decision log entries are appended, not inserted). -->

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**§1 verified status — additions (29 Nov 2026).**

| Item | Status | Evidence |
|---|---|---|
| PREREG5 study (C3-CG2) | done | Simulator-tested; 9 720 confirmatory runs, 0 failed; all six hypotheses passed |
| Stress family (32 scenarios × 8 arms × 20 seeds) | done | Simulator-tested, exploratory |
| Refinement audit tests (10) | done | Unit-tested: 9 pass, 1 expected failure (share-estimator defect A-3) |
| EST-2 / EST-2b / AUD-1 | done | Simulator-tested, exploratory |
| C3-CG2.1 parity with stored confirmatory rows | 36/36 identical | Simulator-tested |
| Go decision-arithmetic latency | measured | Unit-tested (arithmetic only) |
| Anything on Envoy, Envoy Gateway or Kubernetes | not started | — |

**§2 task changes.**
- **M0.2** imports `gb5/` and `audit6/` with the simulator.
- **M0.3** golden vectors come from **C3-CG2.1** (not `caps_policies.C3Caps`) and include ≥ 3 epoch-change vectors.
- **M2.3** adds A/A receipt logging, slow-noise measurement and frozen-rule replay (AT-R03/R04).
- **M5.1–M5.3** add the Gate C0 tests AT-I03, I05, I06, I07, I09, I10, with the spoof test in three picker states.
- **M7.1** adds the churn property test AT-U03 and the class-table hash check.
- **M8** adds the HA kill test AT-K01, the rolling-update test AT-K02 and the cold-start test AT-R05.
- **M11.1** seed count `n = max(10, n_power)`, capped at 30.
- **New, conditional:** PREREG6 (simulator v3 with slow noise; candidate rules; seeds 80000+). Run only if AT-R03/R04 fail; complete before PREREG-R.

**§4 kill and re-scope rules — addition.** If AT-R03 or AT-R04 fails and no PREREG6 candidate meets its criteria by G-P
(month 12), G-P fails on safety grounds and the existing G-P rule applies: stop C3-CG development; the study continues with
native and Prequal-style arms; the calibration failure is reported as a result.

**§8 decision log — append:**
- D-012…D-020 as recorded in the final package `16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md`;
- R-001…R-022 as recorded in `GRAYBENCH_REFINEMENT_DECISION_LOG.md`, one line each with ID, date 2026-11-29 and title.

**§3 roadmap — clarification.** G-B2 decision at month 17; analysis complete at month 18 (R-019).
