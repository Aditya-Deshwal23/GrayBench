# GrayBench seed registry (authoritative copy)

Created 2026-12-03 (R3) from brief §F6 (`docs/agent/GRAYBENCH_AGENT_BRIEF.md`). Append-only: a new block is added here
**before its first use**; existing rows are never edited, reused or deleted.

Rules:
- Never reuse a range.
- Never tune on confirmatory seeds.
- Validation and confirmatory ranges are disjoint and declared in the experiment's prereg.
- New allocations: blocks of 100 from 91000, registered here before first use (`graybench seeds allocate --confirm`,
  task P-M2.1; until then, by hand with the user's approval).

| Range | Use | Source | Registered |
|---|---|---|---|
| 50000–50015 | set A (PREREG3 decision experiment) | `docs/final-package/07_EXPERIMENTAL_PROTOCOL.md` | 2026-12-03 (copied; defined earlier in the source) |
| 60000–60015 | set B (PREREG4) | `docs/final-package/07_EXPERIMENTAL_PROTOCOL.md` | 2026-12-03 (copied) |
| 69000–69099 | PREREG5 unit tests | `sim/gb5/PREREG5.md` (line 34) | 2026-12-03 (copied) |
| 69999 | PREREG5 smoke | `sim/gb5/PREREG5.md` (line 34); **not in brief §F6** — added here from the source | 2026-12-03 (copied) |
| 69100–69199 | AUDIT6 tests | audit6 `tests/test_audit6.py`; `CLAUDE.md` §5 item 4 | 2026-12-03 (copied) |
| 70000–70007 | PREREG5 dev | `docs/final-package/07_EXPERIMENTAL_PROTOCOL.md`, `08_BENCHMARK_AND_RESULTS.md` | 2026-12-03 (copied) |
| 71000–71011 | PREREG5 validation | same | 2026-12-03 (copied) |
| 72000–72029 | PREREG5 confirmatory | same; `02_RESEARCH_QUESTIONS_AND_HYPOTHESES.md` | 2026-12-03 (copied) |
| 73000–73019 | PREREG5 stress | `07_EXPERIMENTAL_PROTOCOL.md`, `08_BENCHMARK_AND_RESULTS.md` | 2026-12-03 (copied) |
| 74000–74999 | EST-1 (documented as "74000+"; this upper bound is a reservation) | `07_EXPERIMENTAL_PROTOCOL.md` (line 59) | 2026-12-03 (copied) |
| 75000–75417, 75900–76099 | EST-2 healthy, detection | audit6 `PREREG_AUDIT6.md` (lines 15, 17) | 2026-12-03 (copied) |
| 76000–76011 | AUD-1 (overlaps EST-2 detection numerically; deviation 4) | audit6 `PREREG_AUDIT6.md` (line 36); `GRAYBENCH_REFINEMENT_DECISION_LOG.md` deviation 4 | 2026-12-03 (copied) |
| 77000–77127, 77900–78124 | EST-2b | audit6 `PREREG_AUDIT6_ADD1.md`; `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | 2026-12-03 (copied) |
| 80000–89999 | reserved for PREREG6 (only if triggered) | brief §F6; "future sets start at 80000" (`GRAYBENCH_REFINEMENT_DECISION_LOG.md` deviation 4) | 2026-12-03 (reservation) |
| 90000–90009 / 90100–90109 | Gate B0 pair seeds / A/A seeds (DRAFT, approved 2026-11-30) | `experiments/b0-realism/prereg.md`, `B0-CONFIG.json` | 2026-12-03 (copied; approved 2026-11-30) |
| 91000+ | next allocations, in blocks of 100, registered before first use | brief §F6 | 2026-12-03 (rule) |
| 90000–90009 | Gate B0 pair seeds (baseline + 5 H1 faults + F-MEM control per seed) — confirmed in prereg Revision 5 | `experiments/b0-realism/prereg.md` §13.9; D-027 | 2026-12-03 (R4) |
| 90100–90109 | Gate B0 A/A seeds (receipts logged) — confirmed in prereg Revision 5 | `experiments/b0-realism/prereg.md` §13.9; D-027 | 2026-12-03 (R4) |
| 90200–90204 | Gate B0 calibration arm: 5 healthy runs, residual model for the AT-R03/R04 replay only; never H1 or A/A | `experiments/b0-realism/prereg.md` §13.7, §13.9; D-027 | 2026-12-03 (R4), before first use |
| 90900–90909 | Gate B0 pilot, for R_B0 only; not part of B0 | `experiments/b0-realism/prereg.md` §13.9; D-027 | 2026-12-03 (R4), before first use |
| 91000–91099 | Golden vectors for the Go core (P-M0.3, AT-U01 inputs): `sim/golden/generate.py` allocates them to its 16 cases in order (91000–91069 used; 91070–91099 spare in this block). Not an experiment; no tuning of any algorithm parameter | `sim/golden/generate.py` `SEED_BLOCK`; `sim/golden/vectors/INDEX.json` | 2026-12-03 (P-M0.3), before the committed vectors were generated; exploratory scratch runs in the same session used seeds of this block to size the cases (no output kept) |
| 91100–91199 | Testbed calibration v1 (P-M1.3): healthy svc calibration runs only (no faults), used in order from 91100; sets list base_rows, search base_iters and the depstub base delay so that each calibrated class's healthy mean is within ±15 % of its D-027 target. Not an experiment; never B0, A/A or any hypothesis test | user, 2026-12-04 (P-M1.3 prompt, decision 1); D-row "Testbed calibration v1"; `deploy/TESTBED.md` §8 | 2026-12-04 (P-M1.3), before first use |

Usage note (2026-12-04): seed 91120 was used once for the P-M1.4 `receipts_log` integration test (healthy testbed,
80 req/s for 60 s). This was instrumentation verification, not calibration or hypothesis data; no calibration or
algorithm parameter was tuned from it. The exact run is recorded in `deploy/TESTBED.md` §8.7.

Usage note (2026-12-04): seeds 91130–91136 are reserved for the P-M1.5 faultd mechanics smoke (no-fault plus
F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE and F-MEM), one run each at 80 req/s for 60 s. This is instrumentation
verification, not B0 and not hypothesis data; D-027 frozen intensities are unchanged and no value is tuned from this
smoke.

Usage note (2026-12-05): seeds 91140–91149 are reserved for the P-M2.1 preparation baseline-stability check:
10 unchanged `svc_healthy` runs (80 req/s, 60 s), alternating chart policy on/off (5 each). This is testbed stability
measurement, not B0, A/A or fault-realism data; no parameter is tuned from these runs.

Registration (2026-12-05, P-M1.7, before first use; user instruction in the P-M1.7 workspace task prompt, rule R7):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91300–91399 | P-M1.7 testbed stabilisation: healthy `svc_healthy` runs only (no faults). Sub-allocation: 91300–91319 Phase 2 characterisation (20 unchanged runs); 91320–91339 calibration v2 (only if a Phase 3 CPU-budget change applies); 91340–91344 ceiling re-measurement (80/90/100/110/120 req/s); 91350–91369 Phase 4 acceptance (20 runs); 91390–91399 instrumentation development and the sampler on/off overhead pair. Testbed stability data — not B0, not A/A, no hypothesis test | user, 2026-12-05 (P-M1.7 prompt R7); `deploy/TESTBED.md` "P-M1.7 stabilisation" | 2026-12-05 (P-M1.7), before first use |

Registration (2026-12-05, P-M1.7b, before first use; user instruction in the P-M1.7b task prompt):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91400–91499 | P-M1.7b observer-effect test for the stall sampler: healthy `svc_healthy` runs only (no faults), budget v2 + calibration v2, chart NetworkPolicy on. Sub-allocation: 91400–91419 observer-effect series (interleaved OFF, LIGHT, …: even seeds OFF, odd seeds LIGHT); 91420–91439 acceptance (20 LIGHT runs, only if the task prompt's rule A fires); 91440–91499 spare. A seed whose quiet-machine guard trips is retried, never skipped. Testbed stability data — not B0, not A/A, no hypothesis test | user, 2026-12-05 (P-M1.7b prompt); `deploy/TESTBED.md` "P-M1.7b observer-effect test" | 2026-12-05 (P-M1.7b), before first use |

Registration (2026-12-05, P-M2.1, before first use):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91200–91299 | P-M2.1 runner smoke: seed 91200 for healthy and F-CPU functional scenarios; no measurement claims (`K8S-dev`, D-042) | user instruction, 2026-12-05 (P-M2.1 prompt) | 2026-12-05 |

Registration (2026-12-05, graybench seeds allocate, before first use):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91500–91599 | P-M2.3a SIM validation (OU noise recovery; fitted-calibration replay) | user, 2026-12-05 (P-M2.3a prompt, Phase 1); runner/graybench_runner/replay.py selftest | 2026-12-05 |

Usage note (2026-12-05, P-M2.3a; the block was registered before first use in `46c9cf5`): 91500–91599 is used as 91500–91579 selftest (i)
OU noise recovery (8 (σ, θ) pairs × 10 runs, in σ-major order), 91580–91584 selftest (iii) synthetic calibration
streams, 91590–91593 the `runner/tests/test_noise.py` dense-cell recovery check, 91599 the selftest/test bootstrap
seed; the rest is spare. All `SIM`. The selftest's EST-2 reproduction uses EST-2's own seeds 75000–75417
(`sim/audit6/PREREG_AUDIT6.md`), not this block.

| Range | Use | Source | Registered |
|---|---|---|---|
| 91600–91699 | P-M5.1 integration spike (`PROXY` + `K8S-dev`, functional only, D-042; no measured claim): 91600 the picker's default draw seed in the testbed profile (`values-testbed.yaml` `picker.seed`); 91601 `picker_echo` loadgen schedule; 91602 `picker_echo` picker draw seed; 91603 `header_order` picker draw seed; 91604–91699 spare | user, 2026-12-07 (P-M5.1 task prompt: "seeded RNG (I10); seed is a flag and is logged"); `tools/it/test_picker_echo.sh`, `tools/it/test_header_order.sh` | 2026-12-07 (P-M5.1 Phase 2) |

Usage note (2026-12-07, P-M5.1): seed 91600 was first used by a development deploy of the picker (`tools/deploy-testbed.sh`,
18:25 IST) shortly before this row was committed in the same phase, and served 6 manual smoke requests through the arm;
nothing was recorded (no decision log, no run). The IT seeds 91601–91603 are used only after this row is committed.

Registration (2026-12-08, P-M1.7c Phase 0, before first use):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91700–91799 | P-M1.7c Mac qualification trial under profile M4 (D-053): healthy `svc_healthy` runs only (no faults, no arm), testbed stability / host qualification — not B0, not A/A, no hypothesis test. Sub-allocation: 91700 provisional use measurement at 50 req/s (budget v3 derivation); 91701–91709 calibration v3 (incl. the one re-check at R_q, if needed); 91710 ceiling check at R_q, 91711 at R_q + 10; 91712–91719 spare; **91720–91739 the qualification series** (20 runs, in order); 91740–91799 spare. A seed whose quiet-machine guard trips is retried, never skipped; a seed is never reused for another run | user, 2026-12-07 (P-M1.7c task prompt: "seeds from a newly registered block"); D-053; `deploy/TESTBED.md` §12 | 2026-12-08 (P-M1.7c Phase 0), before first use |

Registration (2026-12-08, P-OPS1a Phase 1, before first use):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91800–91899 | P-OPS1a codespace qualification trial under profile M4 (D-054): healthy `svc_healthy` runs only (no faults, no arm) on a 4-core GitHub Codespace, testbed stability / host qualification — not B0, not A/A, no hypothesis test. Sub-allocation: 91800 functional smoke at 50 req/s (Phase 2 bring-up, `K8S-dev`); 91801–91809 calibration on this host (D-040 method, at most 9 runs) incl. the one re-check at R_q, if needed; 91810 ceiling check at R_q, 91811 at R_q + 10; 91812–91819 spare; **91820–91839 the qualification series** (20 runs, in order); 91840–91899 spare. A seed is never reused for another run | user, 2026-12-08 (P-OPS1a task prompt, Phase 1 item 4); D-054; `deploy/TESTBED.md` §13 | 2026-12-08 (P-OPS1a Phase 1), before first use |

Registration (2026-12-08, AT-R03 v2 Phase 0, before first use; D-059):

| Range | Use | Source | Registered |
|---|---|---|---|
| 91900–91999 | AT-R03 v2 **development** (`SIM` only; may be run repeatedly while the code is developed; never the final verdict). Layout (D-059): 91900 + c for condition c = (N-major: N 20 then 10; θ 2, 5, 30, 60 s ascending; σ 0, 0.10, 0.15, 0.30 ascending), c = 0…31; 91932 / 91933 σ 0, N 20 at 60 / 65 req/s (density report); run i of replicate deployment d of seed s draws from `random.Random(f"{s}/{d}/{i}")`; 91934–91999 spare (unit tests of the v2 estimator use 91990–91999) | user, 2026-12-08 (AT-R03 v2 task prompt, Phase 0 item 3); D-059 | 2026-12-08 (AT-R03 v2 Phase 0), before first use |
| 92000–92099 | AT-R03 v2 **final validation** (`SIM`; run once on committed code; no tuning on these seeds). Layout as 91900–91999: 92000 + c, c = 0…31; 92032 / 92033 the 60 / 65 req/s density report; 92034–92099 spare, never used for development | user, 2026-12-08 (AT-R03 v2 task prompt, Phase 0 item 3); D-059 | 2026-12-08 (AT-R03 v2 Phase 0), before first use |

Registration (2026-12-08, P-M2.3b Phase 0, before first use; D-063):

| Range | Use | Source | Registered |
|---|---|---|---|
| 92200–92299 | Gate B0 **session admissions** (D-058 (d)): the calibration-check run of each B0 session's admission only (healthy, calibration mode, 90 s, at the campaign rate), used in order from 92200; 92200 = the P-M2.3b pilot session's admission; never B0 data, never pilot data. (92100–92199 stays reserved for the AT-R03 v2.1 validation, D-060.) | user, 2026-12-08 (P-M2.3b task prompt, Phase 2: "a newly registered admission seed block"); D-063 | 2026-12-08 (P-M2.3b Phase 0), before first use |

Usage note (2026-12-08, P-M2.3b Phase 0, D-063): within the registered pilot block 90900–90909, seeds 90900–90908 are the
nine pilot runs (rates 55, 60, 65 interleaved; a noise-void run is repeated with the same seed, D-062) and 90909 seeds
the target-pod draw (no run). Pilot data are labelled "pilot, not B0" and never enter B0.

Usage note (2026-12-09, P-M2.3b resume, Phase R): the interrupted P-M2.3b session of 2026-12-08 used **no** seed of
90900–90909 or 92200–92299 (no admission and no pilot run; `deploy/TESTBED.md` §13.8 interruption record). This
session's admission uses 92200; the pilot runs 90900–90908 in full as declared (D-063); 90909 stays the target-pod draw.

Usage note (2026-12-09, P-M2.3b resume, stop): **92200 used** — the admission's calibration-check run of this session
(`deploy/TESTBED.md` §13.8 stop record; admission refused at `calibration_check`, list mean −15.8 %); never B0 or pilot
data. The next unused admission seed is **92201**. Pilot seeds 90900–90909 are still **unused** (no pilot run).

Registration (2026-12-09, P-M2.3b resume — admission-refusal diagnostic, before first use):

| Range | Use | Source | Registered |
|---|---|---|---|
| 92300–92399 | **Diagnostic of the 2026-12-09 B0 admission refusal** (list −15.8 % at `calibration_check`): calibration-mode `svc_healthy` checks at 55 req/s exactly as the admission's (90 s, 30 s warm-up, sampler on, D-062 editor cap; a noise-void run is repeated once with the same seed), on the session's B0 deployment without redeploy or calibration change; 92300–92304 = the five checks; 92305–92399 spare. Diagnostic only: never B0, pilot or admission data, never used to recalibrate | user, 2026-12-09 (reply to the P-M2.3b resume stop: "option 2 … Register a new diagnostic seed block before use") | 2026-12-09, before first use |

Usage note (2026-12-09, admission-refusal diagnostic): 92300–92304 used, one run each, no repeat (0 noise-void);
92305–92399 unused. `deploy/TESTBED.md` §13.8 diagnostic record.

Usage note (2026-12-09, history test): 92305–92309 used, one run each, no repeat (0 noise-void; 92306 FAIL 2/6, one
read 504, kept); 92310–92399 unused. `deploy/TESTBED.md` §13.8 history-test result.

Usage note (2026-12-10, C3 stage 2, D-067; user answer "Reuse seed 69011"): seed **69011** — the default of
`tools/it/test_svc_healthy.sh` from the unit-test block 69000–69099, already reused by every run of that check — is
also the seed of every console testbed run (`POST /v1/demo/runs`, profile "healthy functional check": 50 req/s, 60 s,
no fault; development machine, functional check, not a measurement). Reused on purpose (each console run sends the same
schedule); no block is allocated. Never experiment, B0, pilot, A/A, calibration, qualification or admission data.
