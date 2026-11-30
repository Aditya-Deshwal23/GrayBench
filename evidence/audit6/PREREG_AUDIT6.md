# PREREG_AUDIT6 — refinement-audit experiments (exploratory), 29 Nov 2026

Written and SHA-256-stamped (`AUDIT6_STAMP.json`) **before** any run of EST-2 or AUD-1. Both are exploratory: no
confirmatory claim, no change to C3-CG2, PREREG5 results or any frozen file follows from them automatically. Their only
uses are (a) the refinement risk register and acceptance thresholds, (b) deciding which candidate changes deserve a new,
separately pre-registered controlled experiment.

Frozen inputs used read-only: `frozen/` (gripsim2, FREEZE3 hashes) and `gb5/` (PREREG5 code, `tuned5.json`; FREEZE5 hashes).
`tests/test_audit6.py::test_frozen_and_prereg5_files_unchanged` checks both manifests.

## EST-2 — calibration of the frozen accusation rule on healthy cells (estimator only)

Rule under test: C3-CG2 as frozen (HCI estimator, τ = 4 s, τ²_γ = 0.36, wmin 3, z = 1.645, threshold ln 1.5, 2 consecutive
fresh ticks). One candidate rule is evaluated on the same receipts: z = 2.326, 2 fresh ticks (not adopted).
Design: R ∈ {5, 10, 30}, K = 6, 40 receipts/s per pod (except C7: 4/s), 600 s runs, first 30 s excluded; seeds from 75000;
20 / 12 / 6 runs per condition for R = 5 / 10 / 30. Conditions C0–C7 as in `est2.py`. Detection block: R = 5, one cell
slowed f ∈ {2, 3} at 60 s, per-cell rates 0.5 / 1 / 2 / 5 per s, 25 runs each, seeds from 75900.
Metrics: accusations (2 consecutive fresh bad ticks) per healthy cell-hour, raw and shared-failure-guard-eligible; Poisson
95 % intervals; detection within 60 s and delay.

Predictions (stated before running):
- E2-1 C0: guard-eligible rate ≤ 0.02 per healthy cell-hour (upper 95 % bound), consistent with the stored-run estimate.
- E2-2 C2 (cell-specific autocorrelated noise): rate rises with σ_c; at σ_c = 0.15 it is > 2× C0. If any condition's
  upper bound exceeds 0.05 per cell-hour, flag "bound calibration under dependence" as a risk that the real A/A run must
  measure, and a variance-inflation or stricter-z candidate needs its own pre-registered test.
- E2-3 C3 (pod-wide autocorrelated noise): rate ≤ 2× C0 + 0.01 (pod effects enter the peer comparison only through μ).
- E2-4 C4a/C4b (real 1.22× / 1.35× slowdown of one cell): that cell is accused at < 0.05 per cell-hour (below threshold).
- E2-5 C7 (sparse cells): rate ≤ C0 (shrinkage protects sparse cells).
- E2-6 C1, C5, C6: each ≤ 2× C0 + 0.01.
- E2-7 candidate z = 2.326: lower false rate; detection within 60 s of a 2× fault at 1 receipt/s falls below the frozen
  rule's. The trade-off is reported, nothing is adopted.

## AUD-1 — edge-case scenarios with the frozen PREREG5 arms

Arms: lor, peakpc (τ 30 s), c3cg_v1, c3cg2_pg, c3cg2_sh exactly as frozen; candidate `cand_probe_hot` (probes for
EXCLUDED/STAGE cells continue while util_high; nothing else changed). Seeds 76000–76011. Scenarios in `aud1.py`.
Metrics: np99_aff (fault window), np99_post (40 s after the fault ends), rec_s, ttd_s, false_excl_episodes,
max_excluded_frac, fail_pct. Paired log-ratio t-intervals (12 seeds), no multiplicity correction (exploratory).

Predictions:
- A1 maj4of6_4u: C3-CG2 excludes the slow pod for the slow classes (μ includes the pod effect) and its np99_aff is not
  worse than Peak-EWMA's by more than 10 %.
- A2 capcell4u: no safety violation (max excluded fraction ≤ 0.4, fail % not above least-request's by > 0.1 pt).
- A3 recover_hot vs recover_cool: frozen C3-CG2's restore time is longer under the post-fault load surge (probes stop
  while util_high); the candidate shortens it. If confirmed, "recovery stall under overload" enters the risk register and
  the candidate is proposed for a separate pre-registered test; it is not adopted here.
- A4 gwadd4: a gateway joining mid-fault does not make C3-CG2 worse than least-request.
