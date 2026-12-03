# 16 — Decision log and experiment deviations

Append-only. D-001 … D-005 are copied unchanged from `progress-tracker.md` §8 (28 Nov 2026). New entries start at D-006.

## 1. Decisions

| ID | Date | Decision | Evidence | Reversible? |
|---|---|---|---|---|
| D-001 | 2026-11-28 | Final direction: GrayBench empirical study with C3-CG as system under test | earlier research package | yes, at G-B2 |
| D-002 | 2026-11-28 | No capacity certificates or leases | certificates over cap 144/144 runs; leases +25.9 % worse than gate | only with new evidence |
| D-003 | 2026-11-28 | No ML in the core | supervised models lost to deterministic estimators | only with new evidence |
| D-004 | 2026-11-28 | Per-request backend feedback required; scrape-only not offered | scrape variants −3 % to −4 %, false exclusions | yes |
| D-005 | 2026-11-28 | Pre-registered H-E metric mis-specified; invariant verified directly | `exp/results3` | n/a |
| D-006 | 2026-11-29 | Stored evidence accepted as reproducible | on an isolated copy: 34/34 unit tests pass; 5 stored cells re-run bit-for-bit; regenerated `gate3_eval.json`, `gate4_eval.json`, regret and secondary CSVs and all 115 report-table lines byte-identical; FREEZE3 and PREREG4 manifests: 0 hash mismatches | n/a |
| D-007 | 2026-11-29 | Four multi-gateway defects of C3-CG v1 recorded (D-MG1 partitioned evidence, D-MG2 biased G·local compensation, D-MG3 wrong occupancy guard, D-MG4 per-gateway probe budget) | dev seeds; derivation `05` §5; v1 probe load 2.4 % mean on dev (I7 cap 1.5 %); v1 false exclusions 0.56/run in h4u in stored set A | no |
| D-008 | 2026-11-29 | Spec/reference mismatch: `architecture.md` invariant I6 (fresh evidence) is **not implemented** in the frozen reference simulator; golden vectors generated from it would contradict I6. v1 stays frozen as is; C3-CG2 implements I6 | code inspection of `TablePolicy.actions`; EST-1 stale-evidence false accusations 0.1/cell-hour | no |
| D-009 | 2026-11-29 | PREREG5 written and SHA-256-stamped before any validation run (`PREREG5_STAMP.json`, 22 files, prereg prefix 41fceab9a668e7e6) | stamp file | no |
| D-010 | 2026-11-29 | Validation tuning (equal budget) chose: C3-CG2 exponent 1 (both modes), Peak-EWMA τ 30 s, Prequal q 0.5, C3 α 0.95, class-C3 a 0.25, ORCA period 3 s, outlier detection 5 consecutive; final algorithm **c3cg2_pg** (validation worst-case regret 1.121 vs 1.147 shared) | `results/tuned5.json` | no |
| D-011 | 2026-11-29 | FREEZE5 written after validation and before any confirmatory/stress run (23 files incl. analysis script and tuned parameters) | `FREEZE5_MANIFEST.json` | no |
| D-012 | 2026-11-29 | Confirmatory outcome and decision — see §3 | `results/gate5_eval.json` | per §3 |
| D-013 | 2026-11-29 | Integration path P2 changed from EnvoyPatchPolicy to Envoy Gateway's documented **Endpoint Override** (header-based endpoint selection with the configured LB as fallback) + EnvoyExtensionPolicy ext_proc | EG load-balancing task docs (v1.10) | yes (Gate C0) |
| D-014 | 2026-11-29 | Receipt header v=2 adds `inf` and `acnt`; parser accepts v=1 and v=2 for one release | needed by share estimator and occupancy guard | yes |
| D-015 | 2026-11-29 | Name kept as "C3-CG2" for lineage although the tuned ranking (exponent 1) is no longer C3's cubic | validation | yes |
| D-016 | 2026-11-29 | Recommend ≥ 2 picker replicas with stream partitioning and evidence exchange; a picker outage forfeits class-fault protection | stress family (crash2, flaky2, part2) | yes |
| D-017 | 2026-11-29 | Envoy Gateway docs now at v1.10; testbed stays pinned to v1.9.x until M1.1 records exact versions | EG docs | yes |

## 2. Experiment deviations and disclosures (PREREG5 programme)

| # | Deviation / disclosure | Effect on claims |
|---|---|---|
| X1 | Development used dev seeds only, in two batches; batch 2 arms (fresh rule, 2 ticks, exponent variants, shared-picker exponent 1, exchange delay) were added after seeing batch 1 | exploratory; no confirmatory seed was touched |
| X2 | `fresh = True` and `bad_ticks = 2` were fixed from dev evidence (not tuned on validation) | disclosed in PREREG5 §2 |
| X3 | EST-1 was re-run once to add the 2-tick rule; all earlier rules gave identical rows (deterministic seeds) | none |
| X4 | `analyze5.py` was written after the PREREG5 stamp and before FREEZE5; it implements the statistics PREREG5 §5–7 describe | the script hash is in FREEZE5 |
| X5 | Competitors received one 3-point parameter grid each on validation; C3-CG2 additionally received design iteration on dev seeds | asymmetry disclosed; C3-CG2's tuned parameter also had 3 settings |
| X6 | ORCA, C3 and Prequal remain approximations from PREREG3 (weighted-random instead of EDF WRR; no C3 rate control; free exact Prequal probes) | no claim against the real systems |
| X7 | The stress family is exploratory (no Holm-controlled claims); it was run after the confirmatory set with frozen arms | reported separately |
| X8 | Confirmatory results were not opened until all 9 720 runs completed | — |
| X9 | `false_excl_episodes` groups exclusion decisions by pod × class × 10 s window (a new secondary metric); the v1 per-decision count is also reported | definitions in `07` |
| X10 | PREREG5 §2 prose says "STRESS = 31 exploratory scenarios"; the stamped list in `scen5.py` (the binding definition) has **32**, and all 32 were run. Counting error in the prose only: after all runs, every file in PREREG5_STAMP (22) and FREEZE5 (23) still matches its SHA-256 | none |
| X11 | The stress-family breakdown "without the three picker-outage scenarios" in `08` §5 is post hoc | labelled post hoc wherever used |
| X12 | `package5.py` (builds `benchmark_summary.json`) was written after all analyses; it reads result files and changes none | none |

## 3. Confirmatory outcome (D-012)

Recorded after `analyze5.py` (hash in FREEZE5) ran on the complete confirmatory set; every number is in
`results/gate5_eval.json` and `08_BENCHMARK_AND_RESULTS.md`.

**Integrity:** 9 720 runs (18 arms × 18 scenarios × 30 paired seeds 72000–72029), 0 failed, 158 594 166 simulated requests.

| Pre-registered item | Result | Pass |
|---|---|---|
| H1 multi-gateway class faults: c3cg2_pg better than v1 (Holm, ≥ 6 of 7) | 7 of 7, −20.2 % to −51.9 % | yes |
| H2 non-inferiority to v1 (+5 % margin, Holm) in all 18 primary scenarios | 0 failures; worst upper bound +2.1 % | yes |
| H3 worst-case regret below every EG-deployable arm and Peak-EWMA (separated 95 % bootstrap intervals) | c3cg2_pg 1.096 [1.065, 1.202]; next Peak-EWMA 2.451; least-request 3.928; outlier detection 4.368; ORCA-style 29.8; round robin 62.9 | yes |
| H4 same against the C3, class-C3 and Prequal-style approximations | 3.036, 2.546, 2.419 — all separated | yes |
| H5 vs least-request: 95 % CI upper bound < +5 % in every primary scenario | worst classw2 +1.0 % [−0.3, +2.3] | yes |
| H6 safety: (a) ≤ 0.10 false-exclusion episodes per control run; (b) excluded fraction ≤ ⌊R/2⌋/R in every run; (c) probe load ≤ 1.6 % in every run | 0.000 per run in all six controls; max 0.40; max 1.19 % | yes |
| H7 (reported) vs tuned per-class Peak-EWMA, fault scenarios | 8 better, 0 worse (cell2 +5.5 %, not significant) | — |
| H8 (reported) shared picker vs per-gateway | shared better in 4, worse in 0 | — |
| H9 (reported) ablations | every component except the I6 fresh rule has a measured np99 benefit (see `08` T-F) | — |
| R2 screen: regret ≤ 2.0 in every primary scenario | only c3cg2_pg and c3cg2_sh | — |

**Decision rules (fixed in PREREG5 §7):** D1 = true → **C3-CG2 (`c3cg2_pg`) replaces C3-CG v1 as the GrayBench system
under test.** D2 = true → the claim "lower worst-case regret than every Envoy-Gateway-deployable configuration and per-class
Peak-EWMA, *in simulation*" may be made, with the ORCA arm labelled as an approximation. D3 = true → "lower worst-case
regret than our approximations of C3, class-conditioned C3 and Prequal" may be said, never a claim against the published
systems. K1 = false, K2 = false.

**Not allowed by this outcome:** any real-world, Envoy, Kubernetes or production claim; any claim that the shared and
per-gateway modes differ in worst-case regret (intervals overlap); any claim that the I6 fresh rule improves latency.

| ID | Date | Decision | Evidence | Reversible? |
|---|---|---|---|---|
| D-018 | 2026-11-29 | The frozen selection (`c3cg2_pg`) is **not** changed after confirmatory results, although `c3cg2_sh` has the lower point estimate (1.048 vs 1.096, overlapping intervals) and is better in 4 scenarios. Choosing by confirmatory results would break the pre-registration. The shared mode is carried into the real study as H-R7 | `gate5_eval.json` H3, H8; PREREG5 §7 | yes, at G-B2 with new data |
| D-019 | 2026-11-29 | The I6 fresh-evidence rule is kept on safety grounds only, as PREREG5 §6 requires for a component without a measured np99 benefit: without it, false-exclusion episodes rise from 0.044 to 0.086 per fault run and from 0.000 to 0.033 per control run | `08` T-F (pg_v1Detect) | yes |
| D-020 | 2026-11-29 | Stress-family outcome (exploratory) accepted as stated in `08` §5: per-class Peak-EWMA has the lowest stress worst-case regret (1.89 vs C3-CG2 3.30, set by picker outages); C3-CG2 loses 8 of 32 stress scenarios to it (picker outage ×3, evidence-exchange outage/delay, short or moving faults, one gateway). Consequences: picker HA becomes a selection condition (C5 in `00`); a class-aware native fallback is added to Gate C0; the real study must include a picker-outage arm and a one-gateway arm | `results/stress_means_np99_aff.csv`, `stress_effects.csv` | yes |

## 4. Unresolved questions

1. Do real single-pod faults produce class-specific degradation (Gate B0)?
2. Does ext_proc on the chosen Envoy Gateway path receive response headers (receipt transport)?
3. Is the share estimator stable with real HTTP/2 connection reuse and Envoy's own least-request fallback?
4. Does the linear ranking (exponent 1) herd under real propagation delays that the simulator does not model?
5. What is the real cost of a picker outage, and can a class-aware native fallback be configured without the contrib build?
6. Is the share-aware compensation (T1) new relative to forward citations of C3 (not yet searched)?
7. Can the stress-family losses to Peak-EWMA in short and moving faults (restart2, migr4u) and with one gateway be reduced —
   for example by a bounded latency-penalty term in the ranking — without giving back the controls? Needs new dev seeds and a
   new pre-registration; PREREG5 results stay as they are.
8. What is the cheapest picker-HA design that removes most of the picker-outage loss (two replicas with stream
   partitioning, or a native per-class fallback policy), measured on the real testbed?
