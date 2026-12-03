# Pre-registration 5 (PREREG5): C3-CG2 versus C3-CG v1 and all baselines — simulation study

Written on 2026-11-29 AFTER the development phase (seeds 70000–70007) and BEFORE any validation (71000–71011),
confirmatory (72000–72029) or stress (73000–73019) run. Its SHA-256, and the SHA-256 of every code file it depends on, are
recorded in `PREREG5_STAMP.json` before the first validation run. All results are SIMULATED (frozen `gripsim2` engine,
extended by `simx.py` without changing frozen behaviour; parity tested). Nothing here is evidence about Envoy, Envoy Gateway
or Kubernetes.

## 1. Why this experiment exists

The PREREG3/PREREG4 results (sets A and B, immutable) showed C3-CG v1 with the lowest worst-case regret of the arms tested,
but losing to per-class Peak-EWMA by 44–64 % when a class fault met four unequally loaded gateways. The audit in the
development phase traced that loss to four multi-gateway defects of v1 (all reproduced on dev seeds):
(D-MG1) evidence is partitioned per gateway, so low-share gateways never accumulate enough receipts to exclude the faulty cell;
(D-MG2) the concurrency compensation G·outstanding_local misestimates load under unequal shares;
(D-MG3) the occupancy guard uses local in-flight × G and the local arrival rate, so it is wrong under unequal shares;
(D-MG4) the probe budget is per gateway, so fleet probe load reaches G × 1.5 % (measured 2.4 % mean on dev).
It also found that the v1 detection rule counts ticks without fresh evidence (the reference simulator does not implement
invariant I6 of `architecture.md`), which produced false accusations at low receipt rates in the estimator benchmark (EST-1).

## 2. Development-phase disclosure (exploratory; may not be used as evidence)

Dev seeds 70000–70007 were used to screen 30 arms on the 18 PRIMARY scenarios and 8 arms on the STRESS scenarios
(`results/dev.csv`). Design choices fixed from dev: evidence exchange between gateways (bus, delay 0 within one picker
process), backend-reported in-flight for occupancy, probes only for EXCLUDED/STAGE cells with one fleet-wide 1.5 % budget,
I6 fresh-evidence rule with 2 consecutive ticks, pod-epoch reset, receipt plausibility bound, censoring of expired requests.
Dev also suggested that a lower exponent of the queue term (1 or 2) beats C3's cube; the exponent is therefore TUNED on
validation, not fixed. This asymmetry is disclosed: C3-CG2 received design iteration on dev seeds; competitors are fixed
published mechanisms whose main parameter is tuned with the same budget on validation (section 4).

## 3. Seeds, scenarios, metrics

Seeds: validation 71000–71011 (12), confirmatory 72000–72029 (30 paired seeds), stress 73000–73019 (20, exploratory),
unit tests 69000–69099, smoke 69999, estimator benchmark 74000+. Workload, faults and telemetry are a pure function of
(seed, scenario): every arm sees the same requests (common random numbers).

Scenario families (`scen5.py`): PRIMARY = 18 scenarios (the 9 PREREG3 scenarios unchanged + cell4e, cell8z, mild2, two4u,
multi4u, shift4, inter4u, cpu4u, pool2); CONTROLS = h2, h4u, fleet2, classw2, burst2u, capdrop2 (no attributable single-pod
fault); FAULTS_P = the other 12. STRESS = 31 exploratory scenarios (topology, load, fault-type, failure and adversarial cases).

Primary endpoint: np99_aff (p99 of latency/SLO for affected classes over the fault window; timeouts and failures enter at the
3 000 ms timeout), exactly as PREREG3. Secondary: good_aff, np99_unaff, time-to-steer (ttd_s), time-to-restore (rec_s),
collateral diversion (collat_frac), false-exclusion episodes (decisions on a cell whose true multiplier was ≤ 1.4, grouped per
pod × class × 10 s), any_false_excl, probe load as a fraction of fleet slot-seconds, max excluded fraction per class, extra load.

## 4. Arms and the equal tuning budget (validation seeds only)

Tunable arms get exactly three settings of one parameter (`prereg5_config.GRID`): c3cg2_pg expo {3, 2, 1}; c3cg2_sh expo
{3, 2, 1}; per-class Peak-EWMA decay {10, 3, 30} s; Prequal-style q_RIF {0.5, 0.34, 0.75}; C3 α {0.9, 0.8, 0.95}; class-
conditioned C3 a_cell {0.25, 0.15, 0.5}; ORCA per-class report period {1, 3, 10} s; per-class least-request + outlier
detection consecutive failures {5, 3, 10}. Fixed: lor (EG default), rr, C3-CG v1 (frozen PREREG3 parameters).
Objective: mean over PRIMARY of log np99_aff on validation seeds; a setting within 1 % of the best (in exp(mean log)) that is
listed earlier wins. c3cg2_pg = per-gateway pickers that exchange receipts (no shared in-path state; `load = share`);
c3cg2_sh = one shared picker (exact global outstanding count of picker-routed traffic).

Selection of THE final algorithm: c3cg2_pg is selected unless c3cg2_sh has a validation worst-case regret more than 5 %
lower (tie-break toward the design without a shared in-path failure domain). Both remain confirmatory arms.

Confirmatory arms: rr, lor, envoy_od, orca_cls (approximation of Envoy CSWRR/ORCA), peakpc, c3 (approx.), c3cls, prequal
(approx.), c3cg_v1, c3cg2_pg, c3cg2_sh, six ablations of the tuned c3cg2_pg (pg_noBus, pg_gxLoad, pg_localOcc, pg_v1Probes,
pg_v1Detect, pg_altExpo) and oracle_ev (headroom reference with true fault multipliers; EXCLUDED from every regret minimum).

## 5. Statistics

Paired per-seed log ratios; mean, Student-t 95 % interval (df = n − 1), back-transformed to % change; two-sided p-values;
Holm–Bonferroni within each hypothesis family; non-inferiority by one-sided t test against a +5 % margin.
Worst-case regret: regret(a, s) = mean_s(a) / min over confirmatory arms except oracle_ev; max over the declared family;
95 % percentile bootstrap over seeds (2 000 paired resamples, rng seed 0). Power (from dev variability, n = 30, α/18,
power 0.8): minimum detectable effect ≈ 4 % (sd_log 0.05), 8 % (0.10), 16 % (0.20), 25 % (0.30).

## 6. Hypotheses (confirmatory seeds, PRIMARY family unless stated)

H1 (multi-gateway repair, primary): c3cg2_pg vs c3cg_v1 on {cell4u, cell4e, cell8z, two4u, multi4u, shift4, inter4u}:
    effect ≤ −20 % with Holm-adjusted p < 0.05 in at least 6 of 7.
H2 (no harm vs v1): c3cg2_pg non-inferior to c3cg_v1 (+5 % margin) in all 18 PRIMARY scenarios (Holm-adjusted one-sided p < 0.05).
H3 (vs deployable and native): worst-case regret of c3cg2_pg below that of lor, rr, envoy_od, orca_cls and peakpc, with its
    95 % bootstrap interval entirely below each of theirs.
H4 (vs literature approximations): same comparison against c3, c3cls, prequal.
H5 (EG default do-no-harm): c3cg2_pg vs lor: 95 % CI upper bound < +5 % in every PRIMARY scenario.
H6 (safety): (a) mean false-exclusion episodes ≤ 0.10 per run in each CONTROL scenario; (b) max excluded fraction ≤ floor(R/2)/R
    in 100 % of runs; (c) probe load ≤ 1.6 % of fleet slot capacity in 100 % of runs.
H7 (reported): c3cg2_pg vs tuned peakpc in each of the 12 FAULTS_P scenarios (Holm); count of significant wins and losses.
H8 (reported): c3cg2_sh vs c3cg2_pg per scenario (Holm).
H9 (component retention): a component is RETAINED WITH EVIDENCE if its ablation is significantly worse (Holm over 18,
    p < 0.05) in at least one PRIMARY scenario and is not significantly better by more than 5 % in any; otherwise it is
    reported as "no measured benefit" and must be justified on safety grounds only or removed.

## 7. Decision rules (fixed now)

D1: H1 and H2 and H6 pass → C3-CG2 (c3cg2_pg) replaces C3-CG v1 as the GrayBench system under test.
D2: D1 and H3 pass → the claim "lower worst-case regret than every Envoy-Gateway-deployable configuration and per-class
    Peak-EWMA, in simulation" may be made (ORCA arm labelled as an approximation).
D3: H4 decides whether "lower worst-case regret than our approximations of C3, class-conditioned C3 and Prequal" may be said;
    never a claim against the published systems.
K1: H1 or H2 fails → v1 stays the reference; v2 reported as a negative result.  K2: H6 fails → safety defect, no real-testbed
    work on v2 until fixed.  R2 (screen, reported): regret ≤ 2.0 in every PRIMARY scenario.

## 8. Exploratory (reported separately, no confirmatory claims)

STRESS family on seeds 73000–73019 for lor, peakpc, prequal, c3cls, c3cg_v1, c3cg2_pg, c3cg2_sh, pg_noSafe.
EST-1 estimator benchmark (detectability boundary, accusation rules). Deviations from this document will be logged in
`16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md` with reasons; no threshold changes after confirmatory data are opened.
