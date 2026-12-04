# GrayBench — Progress Tracker, Roadmap and Gates

> Source of truth #4 of 6. This file records **verified** status only. A task is `done` only when its acceptance criteria passed and the command output is pasted in the task report. Update rules are in §9.

## 1. Current verified status (28 Nov 2026)

| Item | Status | Evidence level | Where |
|---|---|---|---|
| Event-driven simulator (`gripsim2`), 34 unit tests incl. M/M/c vs Erlang-C, invariants, determinism, leakage scan | done | Unit-tested | research package `exp/` |
| GRIP-3 study: 6 640 runs, ~107.7 M simulated requests, pre-registered (B1 failed) | done | Simulator-tested | research package (earlier) |
| Decision experiment A: 22 arms × 9 scenarios × 16 seeds = 3 168 runs, 52.5 M requests, 0 failed runs | done | Simulator-tested | `exp/results3/` |
| Native-first operator experiment B (fresh seeds): 1 440 runs, 23.8 M requests; decision D4 (killed) | done | Simulator-tested | `exp/results4/` |
| Multi-gateway contamination audit: 200 runs | done | Simulator-tested | `filter_contamination.csv` |
| CAPS reference-controller defect reproduction: 10 of 12 reproduced, 1 not reproduced as stated, 1 not testable in that module | done | Unit-tested | `caps_defects.json` |
| GrayBench repository | **not started** | — | — |
| Anything on Envoy, Envoy Gateway, Kubernetes, real faults | **not started** | — | — |
| Customer interviews | **not started** (none held, none invented) | — | §6 |

## 2. Milestones and task list

Status values: `todo` · `in-progress` · `blocked` · `done`. Evidence levels as in `project-overview.md` §9.

| ID | Task | Depends on | Acceptance criteria | Status | Evidence | Date |
|---|---|---|---|---|---|---|
| **M0** | **Bootstrap** | | | | | |
| M0.1 | Repo skeleton, six docs at root, `AGENTS.md`, `.github/copilot-instructions.md`, path-scoped instructions, Makefile, CI with `make check` | — | `make check` green on empty packages; files match `code-standards.md` §2 | todo | | |
| M0.2 | Import `sim/` (gripsim2 + tests) from the research package | M0.1 | `pytest -q sim` passes; stored cell `cell2/c3caps/50003` reproduces np99_aff 0.595726 exactly | todo | | |
| M0.3 | Golden-vector generator for C3-CG (inputs, estimates, states, decisions) | M0.2 | ≥ 200 vectors covering FULL/EXCLUDED/STAGE transitions, fleet-wide and class-wide negatives | todo | | |
| **M1** | **Testbed foundation** | | | | | |
| M1.1 | kind cluster + Envoy Gateway v1.9.x pinned, 2 Envoy replicas; `deploy/VERSIONS.md` | M0.1 | `make kind-up` from clean machine < 10 min; versions + image digests recorded | todo | | |
| M1.2 | `deploy/classes.yaml` + schema + Go/Python loaders | M0.1 | invalid files rejected with clear errors (tests) | todo | | |
| M1.3 | `svc`: 4 endpoint families on cache, Postgres pool (8), CPU, dependency via Toxiproxy; admission semaphore C = 8 | M1.1, M1.2 | each family's healthy p99 within its SLO at 300 req/s; pod UID echoed in a response header | todo | | |
| M1.4 | Feedback middleware (`architecture.md` §5) | M1.3 | unit tests: boundaries, outcome codes, single-clock types; header removed when feature flag off | todo | | |
| M1.5 | `faultd`: F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE, F-MEM; token-protected admin port | M1.3 | each fault start/stop/ramp logged; unauthenticated call refused | todo | | |
| M1.6 | `loadgen`: open-loop Poisson, class mix, per-gateway shares, sizes, JSONL log, seed-deterministic | M1.2 | same seed ⇒ identical schedule (test); achieved rate within 2 % of target at 1 000 req/s | todo | | |
| **M2** | **Gate B0: fault realism (month 3)** | | | | | |
| M2.1 | Runner: spec, freeze, orchestrate, collect (baseline arm only) | M1.* | resumable runs; FREEZE refuses dirty tree | todo | | |
| M2.2 | Analysis port (paired log-ratio t-CI, bootstrap regret) with golden tests on stored simulator CSVs | M0.2 | reproduces `gate4_eval.json` values to 1e-9 from `test4_by_seed.csv` | todo | | |
| M2.3 | Fault-realism experiment (H1) + A/A test | M2.1, M2.2, M1.5 | prereg file frozen first; report H1 pass/fail per fault type | todo | | |
| **M3** | **Gate A: customer validity (months 1–3, parallel)** | | §6 protocol; ≥ 5 of 8 | todo | | |
| **M4** | **Native baselines (months 3–5)** | | | | | |
| M4.1 | Per-class HTTPRoutes + LeastRequest and BackendUtilization policies verified against the pinned EG API reference | M1.1 | `kubectl get` shows Accepted/Programmed; request share changes when a pod reports high utilisation | todo | | |
| M4.2 | ORCA per-request emitter in `svc` (format verified against pinned Envoy docs) | M1.4 | Envoy weights move (observed via admin stats) in a controlled test | todo | | |
| M4.3 | Per-class Peak-EWMA via contrib image + patch policy, or documented fallback to P3 | M4.1 | arm runs end-to-end or a decision-log entry explains P3 | todo | | |
| **M5** | **Gate C0: integration spike (month 5)** | | | | | |
| M5.1 | Picker stub (random allow-listed pick) through P1, else P2, else P3 | M1.*, M4.1 | endpoint echo match ≥ 99.9 % of 10 000 requests | todo | | |
| M5.2 | Feedback transport decision: in-band response header vs out-of-band stream | M5.1 | decision-log entry with measured evidence | todo | | |
| M5.3 | Fail-open, spoof and overhead measurement | M5.1 | kill picker → 0 added non-2xx; 0/1 000 forged dispatches; added p99 ≤ 2 ms at 1 000 req/s | todo | | |
| **M6** | **C3-CG core (months 6–8)** | | | | | |
| M6.1 | `internal/feedback` codec + validation (pure) | M0.1 | fuzz: never panics; every rejection reason covered | todo | | |
| M6.2 | `internal/c3cg` cells + inference | M0.3 | golden parity on inference vectors | todo | | |
| M6.3 | Attribution + state machine + invariants I3–I6 | M6.2 | golden parity; property tests for I3–I6 | todo | | |
| M6.4 | Probe budget + scoring + censoring | M6.3 | property test I7; parity on decisions | todo | | |
| M6.5 | Full golden parity suite in CI | M6.1–M6.4 | `make golden` green | todo | | |
| **M7** | **Picker service (months 8–10)** | | | | | |
| M7.1 | ext_proc server, allow-list from EndpointSlices, 5 ms budget, fail-safe wrapper | M6.5, M5.1 | I1, I2, I9 integration tests | todo | | |
| M7.2 | Modes baseline/shadow/canary/enforce; hash-based canary | M7.1 | mode switch observed within one push; audit record written | todo | | |
| M7.3 | State scopes perGateway/shared (gateway id from stream peer) | M7.1 | unit + kind test with 2 replicas | todo | | |
| M7.4 | Decision log, audit log, `/v1/state`, `/v1/decisions`, Prometheus metrics | M7.2 | schema tests; rate limits enforced | todo | | |
| **M8** | **Picker on the testbed (months 10–12)** | | | | | |
| M8.1 | Shadow runs on all scenarios | M7.*, M2.3 | agreement and false-action report | todo | | |
| M8.2 | Canary 10 % → enforce | M8.1 | no safety violation in 10 runs per scenario | todo | | |
| M8.3 | Probe path: mirroring or direct synthetic probes | M8.2 | probe load ≤ 1.5 % slot-seconds measured | todo | | |
| M8.4 | Rollback + uninstall | M8.2 | 100 % baseline routing ≤ 5 s; uninstall leaves no GrayBench objects | todo | | |
| M8.5 | Spoof/chaos suite (kill, slow, malformed feedback, unknown class, pod restart) | M8.2 | all invariants hold; report | todo | | |
| M8.6 | Censoring effect (timeouts as evidence) on vs off | M8.2 | measured effect with CI | todo | | |
| **Gate G-P (month 12)** | Safety holds in M8.2/M8.5 and validation (exploratory) shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest | | else stop C3-CG development; continue study with native + Prequal-style arms | todo | | |
| **M9** | **Prequal-style comparator (months 12–13)** | M7.* | strategy + `svc /probe`; parity with simulator approximation on vectors | todo | | |
| **M10** | **Pre-registration (months 13–14)** | | | | | |
| M10.1 | Validation tuning (validation seeds only) of all arms | M8, M9 | tuning log; equal tuning budget per arm | todo | | |
| M10.2 | Confirmatory prereg + FREEZE | M10.1 | prereg hash recorded before any confirmatory run | todo | | |
| **M11** | **Confirmatory real study (months 14–17)** | | | | | |
| M11.1 | Runs (≥ 10 paired seeds × all scenarios × all arms) | M10.2 | 0 unexplained failed runs; all raw logs archived | todo | | |
| M11.2 | Analysis + report (H2, H3, H4, H5) | M11.1 | every number generated by script | todo | | |
| M11.3 | Simulator validity (H6) | M11.2 | Spearman ρ per regime reported | todo | | |
| **Gate G-B2 (month 17)** | H2, H3, H5 pass → C3-CG becomes a product component; otherwise negative-result paper and static recommendation | | | todo | | |
| **M12** | **Console (API from month 10; web months 15–20)** | | | | | |
| M12.1 | Console API (read-only) + SSE | M7.4, M2.1 | contract tests | todo | | |
| M12.2 | Web skeleton, tokens, layout, states | M12.1 | a11y smoke passes | todo | | |
| M12.3 | Experiments + Results screens | M12.2 | real data only; hidden confirmatory results until complete | todo | | |
| M12.4 | Run monitor + Picker inspector | M12.2 | live updates without layout shift | todo | | |
| M12.5 | Polish: keyboard, responsive, performance | M12.3, M12.4 | Lighthouse-style budget met (see `ui-context.md` §9) | todo | | |
| **M13** | **Robustness and scale (months 17–20)** | | | | | |
| M13.1 | 4 gateways, unequal shares; perGateway vs shared scope | M11 | report | todo | | |
| M13.2 | Bypass traffic and capacity change | M11 | report | todo | | |
| M13.3 | Scale: R = 30 (synthetic pods), K = 20 classes; picker CPU per 1 000 req/s | M7 | report | todo | | |
| **M14** | **Packaging, paper, demo, thesis (months 20–24)** | | | | | |
| M14.1 | Fresh-clone reproduction of smoke + one confirmatory cell | all | documented commands work on a second machine | todo | | |
| M14.2 | Paper draft (empirical study framing; honest novelty limits) | M11 | internal review | todo | | |
| M14.3 | Demo script (live class fault, steering, rollback, fail-open) | M8, M12 | rehearsed twice | todo | | |
| M14.4 | Thesis / IPD report | all | — | todo | | |

## 3. 24-month roadmap

| Months | Phase | Gate at end |
|---|---|---|
| 1–3 | M0, M1, M2, M3 | **G-A** (customer), **G-B0** (fault realism + A/A) |
| 3–5 | M4, M5 | **G-C0** (integration, fail-open, spoof, overhead) |
| 6–10 | M6, M7 | golden parity green; picker service invariants |
| 10–12 | M8 | **G-P** (picker safety + exploratory benefit) |
| 12–14 | M9, M10 | prereg frozen |
| 14–17 | M11 | **G-B2** (confirmatory) |
| 15–20 | M12, M13 | console and robustness reports |
| 20–24 | M14 | paper, demo, thesis |

**Minimum viable version (month 12):** testbed + native baselines + C3-CG picker in shadow/canary/enforce with fail-open + one fault type end to end. **Research-complete (month 18):** confirmatory study analysed. **Optional extensions (never block the core):** admission-gate arm, shared-scope HA, bring-your-own-service mode, gRPC.

## 4. Kill and re-scope rules (pre-declared)

| Gate | Fails when | Then |
|---|---|---|
| G-A | < 5 of 8 interviewees recognise the problem | keep the study (benchmark research remains valid); drop product framing in all documents |
| G-B0 | < 3 of 5 fault types produce class-specific degradation, or A/A fails | re-scope to a fault-characterisation study ("when do class-specific gray failures arise on Kubernetes?") |
| G-C0 | no integration path routes to the picked endpoint with fail-open | run the study on P3 (standalone Envoy); remove deployability claims |
| G-P | safety violation or < 20 % exploratory benefit vs LeastRequest | stop C3-CG development; study continues with native and Prequal-style arms |
| G-B2 | H2 or H3 or H5 fails | negative-result paper + static configuration recommendation; C3-CG stays a research artefact |

## 5. Blocked items (need real infrastructure or people)

- Customer interviews (G-A) — needs recruiting.
- Everything on Envoy Gateway — needs a machine with Docker and ≥ 8 cores/16 GB (or a free cloud credit).
- Peak-EWMA arm — depends on contrib image path (M4.3).

## 6. Gate A interview protocol

Recruit 8 platform/SRE engineers whose companies run an HTTP API on Kubernetes behind Envoy-based ingress with ≥ 2 replicas. 30-minute call, consent to notes, no recording without consent. Questions: (1) Describe the last time one pod was slow but healthy. (2) Was it slow for all endpoints or some? Which? (3) How was it detected and how long did it take? (4) What did you do? (5) What load-balancing settings do you use per route? (6) Would you add a small response-header middleware to get faster mitigation? (7) What would make you trust an automatic steering component (shadow, canary, kill switch)? Record answers verbatim in `experiments/gate-a/notes/` (anonymised). Pass rule in §4.

## 7. Task report template (paste after every task)

```
Task: <ID> <title>
Files changed: <list>
Commands run and actual output (trimmed): <...>
Tests added: <list>
Acceptance criteria: <each: pass/fail with evidence>
Evidence level reached: <level>
Failures / limitations: <...>
Next task: <ID>
```

## 8. Decision log (append-only)

| ID | Date | Decision | Evidence | Reversible? |
|---|---|---|---|---|
| D-001 | 2026-11-28 | Final direction: GrayBench empirical study with C3-CG as system under test | `project-overview.md` §0; research package | yes, at G-B2 |
| D-002 | 2026-11-28 | No capacity certificates or leases | certificates over cap 144/144 runs; leases +25.9 % worse than gate | only with new evidence |
| D-003 | 2026-11-28 | No ML in the core | supervised models lost to deterministic estimators | only with new evidence |
| D-004 | 2026-11-28 | Per-request backend feedback is required; scrape-only mode not offered | scrape variants −3 % to −4 %, false exclusions | yes |
| D-005 | 2026-11-28 | Pre-registered H-E metric was mis-specified (notional 1.5× cap vs enforced 2.0× cap); invariant verified directly instead | `exp/results3` peak in-system analysis | n/a |

## 9. Update rules

1. Change status only with evidence; paste command output in the task report.
2. Never mark a gate passed from simulation evidence when the gate requires real evidence.
3. Append to the decision log; never rewrite history. Changing a frozen decision needs a new entry and updates to every affected source-of-truth file in the same change.
4. Record dates in ISO format; record tool and image versions when first used.

## 10. Changelog

- 2026-11-28 — v1.0 of the six-file handoff created from the research package (simulation evidence only).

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

## Decision log continuation (append-only, started 2026-12-03)

Format: brief §A4. Never edit earlier rows; new decisions take the next free number.

| ID | Date | Decision | Evidence + approval | Supersedes | Reversible? |
|---|---|---|---|---|---|
| note | — | D-006…D-011 are recorded in docs/final-package/16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md §1; Amendment 2026-11-29-R1 names D-012…D-020, copied below (D-012…D-017 from 16 §1, D-018…D-020 from 16 §3; 16 has no Supersedes column, shown as —) | — | — | — |
| D-012 | 2026-11-29 | Confirmatory outcome and decision — see §3 | `results/gate5_eval.json` | — | per §3 |
| D-013 | 2026-11-29 | Integration path P2 changed from EnvoyPatchPolicy to Envoy Gateway's documented **Endpoint Override** (header-based endpoint selection with the configured LB as fallback) + EnvoyExtensionPolicy ext_proc | EG load-balancing task docs (v1.10) | — | yes (Gate C0) |
| D-014 | 2026-11-29 | Receipt header v=2 adds `inf` and `acnt`; parser accepts v=1 and v=2 for one release | needed by share estimator and occupancy guard | — | yes |
| D-015 | 2026-11-29 | Name kept as "C3-CG2" for lineage although the tuned ranking (exponent 1) is no longer C3's cubic | validation | — | yes |
| D-016 | 2026-11-29 | Recommend ≥ 2 picker replicas with stream partitioning and evidence exchange; a picker outage forfeits class-fault protection | stress family (crash2, flaky2, part2) | — | yes |
| D-017 | 2026-11-29 | Envoy Gateway docs now at v1.10; testbed stays pinned to v1.9.x until M1.1 records exact versions | EG docs | — | yes |
| D-018 | 2026-11-29 | The frozen selection (`c3cg2_pg`) is **not** changed after confirmatory results, although `c3cg2_sh` has the lower point estimate (1.048 vs 1.096, overlapping intervals) and is better in 4 scenarios. Choosing by confirmatory results would break the pre-registration. The shared mode is carried into the real study as H-R7 | `gate5_eval.json` H3, H8; PREREG5 §7 | — | yes, at G-B2 with new data |
| D-019 | 2026-11-29 | The I6 fresh-evidence rule is kept on safety grounds only, as PREREG5 §6 requires for a component without a measured np99 benefit: without it, false-exclusion episodes rise from 0.044 to 0.086 per fault run and from 0.000 to 0.033 per control run | `08` T-F (pg_v1Detect) | — | yes |
| D-020 | 2026-11-29 | Stress-family outcome (exploratory) accepted as stated in `08` §5: per-class Peak-EWMA has the lowest stress worst-case regret (1.89 vs C3-CG2 3.30, set by picker outages); C3-CG2 loses 8 of 32 stress scenarios to it (picker outage ×3, evidence-exchange outage/delay, short or moving faults, one gateway). Consequences: picker HA becomes a selection condition (C5 in `00`); a class-aware native fallback is added to Gate C0; the real study must include a picker-outage arm and a one-gateway arm | `results/stress_means_np99_aff.csv`, `stress_effects.csv` | — | yes |
| note | — | R-001…R-022: first sentence of each decision; full text in `docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md` (that path applies after the R3 move; until then the file is at the repo root as GRAYBENCH_REFINEMENT_DECISION_LOG.md) | — | — | — |
| R-001 | 2026-11-29 | Document precedence for the refinement: 00 > later decision records (D-, R-) > architecture/project-overview > frozen specs and evidence > history. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-002 | 2026-11-29 | Anti-spoofing control: client-supplied override header and all `x-graybench-*` headers are removed with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove` (before routing). | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §12 bullet 1, §7 Gate C0 header test; 06 §2 note | yes |
| R-003 | 2026-11-29 | Fail-open is configured explicitly: `failOpen: true`, explicit `messageTimeout` (start 10 ms, fixed from C0 data in FREEZE-R), explicit `processingMode`. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §7 ("picker error or > 5 ms" implicit) | yes |
| R-004 | 2026-11-29 | **C3-CG2.1** = C3-CG2 + share-snapshot re-base on a pod epoch change (`cnt_snap ← acnt`, `own_snap ← own`). | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | ai-workflow-rules P03 "golden vectors from caps_policies.C3Caps" | yes |
| R-005 | 2026-11-29 | Capacity guards use the current allow-listed, Ready pod count `R_k(t)`; a cap-release rule moves EXCLUDED → STAGE (smallest lower bound first) when `excluded_k > ⌊R_k/2⌋` | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §6.5 (R implicit) | yes |
| R-006 | 2026-11-29 | Censoring only for upstream-attributable outcomes (UT, UR/UC, UF); never for downstream cancellation. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §5.3 censoring sentence | yes |
| R-007 | 2026-11-29 | Clock rule clarified: timestamps from different clock domains are never subtracted. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §5.4 last sentence; code-standards §4.3 | yes |
| R-008 | 2026-11-29 | Receipt binding: in-band receipts are bound to their ext_proc stream; out-of-band receipts need a picker-generated nonce; `x-request-id` is never used for binding; fallback-served receipts are dropped unless Envoy reports the served host | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §5.2 "(or the endpoint Envoy reports …)" | yes |
| R-009 | 2026-11-29 | **Noise-calibration gate** before any enforce-mode run: from B0 A/A receipts, slow-noise sd ≤ 0.10 (per class and per pod) and frozen-rule replay ≤ 0.02 false accusations per healthy cell-hour. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | yes |
| R-010 | 2026-11-29 | The overload-recovery candidate (`cand_probe_hot`) is **not adopted**; it goes into PREREG6 | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-011 | 2026-11-29 | Noise-robust attribution candidates (γ test + pod-level rule + calibrated floor) are **not adopted**; they go into PREREG6 if R-009 fails. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-012 | 2026-11-29 | C5 made measurable: two replicas, spread, PDB and the kill-one gate AT-K01. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | 00 §1 C5 wording (kept; now testable) | — |
| R-013 | 2026-11-29 | Gate C0 test list extended with AT-I03 (slow picker), AT-I05 (leak), AT-I06 (fallback binding), AT-I07 (config defaults), AT-I09 (header order), AT-I10 (flags). | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture §7 Gate C0 list (kept, extended) | — |
| R-014 | 2026-11-29 | Integration path selection criterion: Gate C0 selects the path that passes AT-I01…I11 with the lowest added latency; tie-break P2 (Service backendRefs kept, no InferencePool CRD). | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | architecture "P1 preferred" | yes |
| R-015 | 2026-11-29 | Real competitor arms: EG BackendUtilization with genuine per-class ORCA in two metric variants; per-class Peak-EWMA on the contrib build (all arms on P3 standalone Envoy if the contrib build cannot run on EG); LeastRequest; outlier detection. | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | M4.1 arm list (extended) | — |
| R-016 | 2026-11-29 | Real confirmatory seeds: `n = max(10, n_power)`, capped at 30, with `n_power` from the A/A sd at δ = 20 %, power 0.8, Holm-adjusted α | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | tracker M11.1 "≥ 10"; 07 "≥ 20" | — |
| R-017 | 2026-11-29 | Stage 1 (Resilience Assessment) requires no application change and no picker; it depends on Gate B0 and the runner, not on Gate C0 | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | 13 §2 Offering 1 prerequisites | yes |
| R-018 | 2026-11-29 | Dated amendments issued for the six source-of-truth files (append-only) | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-019 | 2026-11-29 | G-B2: decision at month 17 (tracker), analysis complete at month 18 (00, 15); C4 wording "month 18" means analysis complete | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-020 | 2026-11-29 | Rejected (D): shared picker as default; any coordination layer (Raft, etcd, Redis); ML noise models; adaptive switching; picker-side retries or hedging; Kafka/NATS; a second database; a service mesh; console routing controls; re-tuning PREREG5 parameters on confirmatory or audit data | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | — |
| R-021 | 2026-11-29 | The observability catalog (report §8) is the specification for M7.5 and M9; no metric outside it is shown in the console | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | yes |
| R-022 | 2026-11-29 | Allow-list staleness > 30 s → fail open; class-table hash annotations, with the picker entering shadow mode on mismatch | see docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md | — | yes |
| D-021 | 2026-12-03 | Step 0 applied on 2026-12-03: amendment blocks appended to the six source-of-truth files without their one-line instruction comment; D-012…D-020, R-001…R-022 and Appendix AT appended to progress-tracker.md | commit "docs: Step 0 — append 2026-11-29 amendments, decision log continuation, Appendix AT (R2)"; user, 2026-12-03: "Execute R2 as written" … "Pre-approved: do not stop for approval." | — | no (append-only) |
| D-022 | 2026-12-03 | Push policy: user-authored rule in CLAUDE.md (commit 9536314) — after a task's acceptance passes, run `git push origin main`; never force, never with failing checks, never secrets/LOCAL_PATHS.md/settings.local.json/raw run data; prompts pre-approved; open publication accepted (00 §12, doc 11 noted) | commit 9536314 + user instruction 2026-12-03 | CLAUDE.md rule 1 (2026-11-30), brief §0.2 item 4 and §W6, library "No push" lines | yes |
| D-023 | 2026-12-03 | **Layout** (brief §A3 W1, W9, W10, W11, W16): adopt brief §R1 (library R3 STEP A) with one change — all of `service/feedback` (clock, receipt, middleware and their tests) moves to `internal/feedback` now; the middleware moves to `internal/svc` in P-M1.4 together with the W11 boundary fix (architecture §5.1: `wait_us` = accept → handler start, `svc_us` = handler start → end). The only new top-level folder is `docs/` (W16 stays true). Frozen evidence code lives in `sim/{frozen,gb5,audit6,gobench}`. faultd runs in-process in svc (`internal/faultd`, no binary; W10). Toxiproxy becomes a sidecar per svc pod at P-M1.3 (W9). Experiment folders are `experiments/<id>/`. Recorded in code-standards.md "Amendment 2026-12-03-W1" | brief §A3 W1/W9/W10/W11/W16, §R1, §R2; R0 risk R-a (`middleware_test.go` uses the unexported `newClockWithSource`); user, 2026-12-03 (R3 prompt): "D-023 Layout: library STEP A, with one change: move ALL of service/feedback (clock, receipt, middleware + tests) to internal/feedback now … Toxiproxy sidecar at P-M1.3 (W9); faultd in-process (W10)." | code-standards.md §2 where it differs (see its Amendment 2026-12-03-W1); brief §R2 rows "service/feedback/middleware.go → internal/svc/" (now P-M1.4) | yes (moves; history kept with `git mv`) |
| D-024 | 2026-12-03 | **Python** (W2): Python 3.13.18 everywhere (runner, console API, frozen simulator). Frozen pins numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, pandas 3.0.5, matplotlib 3.11.2, pytest 9.1.1 (`sim/requirements-frozen.txt`); exact installed versions in `deploy/VERSIONS.md` | brief §A3 W2, §R5; research package `requirements.txt` ("tested with python 3.13.18"); user, 2026-12-03: "D-024 Python: 3.13.18 everywhere (runner, console API, sim) … Supersedes the VERSIONS.md 3.14.7 pin." | `deploy/VERSIONS.md` Python 3.14.7 pin; code-standards.md §1 "3.12 (3.13 also tested)" | yes |
| D-025 | 2026-12-03 | **Names** (W3, W4, W5, W8): the Go core package is `internal/c3cg`, implementing C3-CG2.1; the Python package is `runner/graybench_runner` with console script `graybench` (≡ `python -m graybench_runner`); action-plan spellings map as in brief §R4; make targets per brief §R4 with `up`/`down` kept as aliases; the B0 folder is `experiments/b0-realism` with `prereg.md` | brief §A3 W3/W4/W5/W8, §R4; user, 2026-12-03: "D-025 Names: library STEP A (internal/c3cg; runner/graybench_runner + `graybench` CLI; brief §R4 make targets with up/down aliases; experiments/b0-realism/prereg.md)." | `internal/c3cg2` (15), `internal/core/state` (action plan), `python -m runner.…` / `runner c0` spellings (mapped, not edited), `experiments/b0` | yes |
| D-026 | 2026-12-03 | **Context policy** (W12): `progress-tracker.md` §2 status cells and Appendix AT Status/Evidence may be updated with evidence; everything else stays append-only; `docs/agent/HANDOFF.md` is the session log; new decisions continue as D-0NN in this continuation | brief §A3 W12, §A4; user, 2026-12-03: "D-026 Context policy: library STEP A (W12)." | `CLAUDE.md` §5 item 12 "append-only" for those status cells only | yes |
| D-027 | 2026-12-03 | **B0 reconciliation** (W6, W7; library R4 step 2 a, b, d–i), applied as `experiments/b0-realism/prereg.md` Revision 5 (§13, still DRAFT), `B0-CONFIG.json` revision 5 and `FREEZE-B0-DRAFT.json` revision 5. **Fault set (a, W6):** H1 = F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE; F-MEM = within-pod all-class control, run and reported, not counted; F-NET dropped; F-DBPOOL renamed F-POOL. **Affected class (b):** F-CPU→search, F-POOL→list, F-LOCK→export, F-DEP→export, F-CACHE→read, F-MEM→none. **Classes:** read, list, search, export (architecture §4). **Run length (W7):** 60 s warm-up + 180 s measurement kept (option a; differs from P12 "120 s runs"). **Intensities (d), fixed before any fault ran:** F-CPU 2 busy goroutines per CPU of the pod limit; F-POOL hold 6 of 8 connections in an open transaction; F-LOCK export mutex held 75 ms of every 100 ms; F-DEP Toxiproxy latency 3 × depstub base delay, 0 jitter; F-CACHE disabled + flushed; F-MEM 90 % of the memory limit; ramp 0.3 s; active for the whole measurement window; one target pod per fault type by a recorded seeded draw. **Workload (e):** mix read 38 %, list 38 %, search 22 %, export 2 %; size lognormal(0, 0.5) clipped to [0.05, 20]; size exponents 0.0 / 0.5 / 0.3 / 0.7; read keys Zipf(s 1.0) over 10 000 keys; LRU 2 000; mean-service calibration targets 12 / 35 / 70 / 260 ms (not thresholds). **Calibration arm (f):** 5 healthy runs, seeds 90200–90204, fit a_k, b_k, s²_k, α⁰_b for the AT-R03/R04 replay only; never H1 or A/A. **Receipt logging (g):** A/A and calibration runs, `svc --feedback=log`, no header, `x-loadgen-id` join (W14). **Seeds (h):** 90000–90009 pairs, 90100–90109 A/A, 90200–90204 calibration, 90900–90909 pilot (R_B0 only), registered in `experiments/SEED_REGISTRY.md`. **Input (i):** runner converts loadgen `requests.jsonl.gz` + `run.json` to the analyze_b0 CSV (prereg §13.10); analyze_b0.py stays the B0 script. **Pre-declared expectation:** simulator analogues predict F-CPU spill (others ×1.8–2.2) and possible F-CACHE spill into list; H1 rules and thresholds unchanged. Still open: R_B0 (pilot), target pods, depstub base delay and pod limits, final FREEZE-B0 (P-M2.3b) | prereg §13.1 reconciliation and §13.11 cross-check (architecture §4, §10; 07 §2; `sim/frozen/gripsim2/model.py`); user, 2026-12-03 (R4 prompt): "Approved by me (2026-12-03), apply all of them: R4 step 2 proposals a), b), d), e), f), g), h), i) exactly as written in the library. W6 = proposal a) — I knowingly reverse my 2026-11-30 draft approval of F-NET/F-DBPOOL." … "W7: keep 60 s warm-up + 180 s measurement (option a)." | prereg §4 fault types F-DBPOOL / F-NET and the 2026-11-30 approval of F-DEP/F-NET (§12); `ai-workflow-rules.md` P12 "120 s runs" for B0 | yes (B0 is still DRAFT; no B0 data exists) |
| D-028 | 2026-12-03 | **Agent context v2** (library R5, with the user's changes): `CLAUDE.md` v2 from library Appendix A, §2 rule 1 = the user-authored push-policy paragraph of commit 9536314 copied verbatim and cited as D-022; `AGENTS.md` from Appendix B with the push line "Push per CLAUDE.md §2 rule 1 (D-022)"; `.github/copilot-instructions.md` = the `ai-workflow-rules.md` §5 block exactly plus one workspace line "- Also read CLAUDE.md and docs/agent/GRAYBENCH_AGENT_BRIEF.md §0 and §W." (W16 addition); `.github/instructions/{go,python,web}.instructions.md`, with `python.instructions.md` applyTo `{runner,sim/golden,console/api}/**/*.py` (library R5) instead of ai-workflow §5 `{runner,sim,console/api}/**/*.py` (consistent with D-023: only `sim/golden/` is editable); `PROJECT_FILE_INDEX.md` v2; `README.md` v2 | user, 2026-12-03, R5 prompt: "Pre-approved, including the CLAUDE.md v2 diff: do not stop for approval." | `CLAUDE.md` v1 (kept in git history); ai-workflow §5 python applyTo glob (narrowed only); README "Never push" line | yes |
| D-029 | 2026-12-03 | **Status log**: `progress-tracker.md` stays byte-identical in its frozen prefix (first 14 527 bytes = header through §10, prefix-checked by `sim/PROVENANCE.json`; this includes §1 and the §2 table). Task status is recorded in the appended section "## Status log (append-only; supersedes D-026's in-place status updates)" (columns task, status, evidence, date, commit); every later status change is a new row there; the newest row for a task wins; §2 status cells stay as written on 2026-11-28. Appendix AT is outside the prefix (it starts after the decision-log continuation), so its Status/Evidence cells stay updatable in place under D-026. Brief §W5 and `CLAUDE.md` §1/§5 wording updated to match | index §3 row 22 (R6: commit 3b1551f, CI run 47092675339); user, 2026-12-03 (R6b prompt): "D-029 \"Status log\": progress-tracker.md §2 stays byte-identical (frozen prefix). Append at the end a section … All future status changes are new rows there." | D-026 for tracker §2 status cells only (Appendix AT part and the rest of D-026 unchanged); tracker §9 rule 1 applies to the Status log | yes |
| D-030 | 2026-12-03 | **M0.1 layout deferral**: the M0.1 criterion "files match `code-standards.md` §2" is met for everything except `console/` (created by M12), `deploy/helm/graybench/` (M7.5), `deploy/arms/` (M4.1) and `go.sum` (the first Go dependency); each is created by its owning task, not as an empty skeleton. P01's "Go toolchain version recorded in progress-tracker.md §1" is met by a Status-log row (§1 is in the frozen prefix, D-029): Go 1.27.3 (`go.mod`, `deploy/VERSIONS.md`). With this, M0.1 → done in the Status log, evidence CI run 47093077400 (success on 32a5511) | index §3 row 21; HANDOFF R6; user, 2026-12-03 (R6b prompt): "D-030 \"M0.1 layout deferral\": console/, deploy/helm/graybench/, deploy/arms/ and go.sum are created by their owning tasks (M12, M7.5, M4.1, first Go dependency). Log Go 1.27.3 toolchain and M0.1 → done in the Status log, with the green CI run URL 47093077400 as evidence." | M0.1 acceptance (layout part) and P01 "recorded in §1" wording, for M0.1 only | yes |
| D-031 | 2026-12-03 | **CI kind `it` job**: not added at M1.1; the testbed is the local C1 machine and hosted-runner timings and resources are not comparable; revisit at P-M5.1 / Gate C0 | `deploy/VERSIONS.md` CI section ("The nightly kind `it` job is not added (P-M1.1 decides)"); `deploy/TESTBED.md`; user, 2026-12-03 (P-M1.1 prompt step 7): "record it as the next free D-row (expected D-031) — ‘CI kind `it` job: not added at M1.1; the testbed is the local C1 machine and hosted-runner timings and resources are not comparable; revisit at P-M5.1 / Gate C0’" | the open "P-M1.1 decides" item (VERSIONS.md CI section; library R6) | yes |
| D-032 | 2026-12-03 | **C1 interpretation**: C1 binds the machine, as 00 §1 says literally ("a machine with Docker and ≥ 8 cores / 16 GB") → **C1 met** (10 cores, `hw.memsize` 17179869184 bytes; measured 2026-12-03, `deploy/TESTBED.md` §1–§2). The Docker VM figures (`docker info` NCPU 10, MemTotal 12528381952 bytes = 11.668 GiB; user-set 8 CPUs / 12 GB) are recorded in `deploy/TESTBED.md` as the testbed's effective resources, not as C1. If testbed runs later show CPU throttling or memory pressure, revisit via P-OPS1 | `deploy/TESTBED.md`; user, 2026-12-03 (P-M1.1 additions): "C1 interpretation decided (append the next free D-row ‘C1 interpretation’): C1 binds the machine, as 00 §1 says literally … → C1 met (10 cores, hw.memsize 17179869184 bytes). The Docker VM figures are recorded in TESTBED.md as the testbed's effective resources, not as C1. If testbed runs later show CPU throttling or memory pressure, revisit via P-OPS1." | P-M1.1 prompt wording "VM interpretation: open — user decision"; tracker §5 bullet 2 ("needs a machine with Docker and ≥ 8 cores/16 GB") is met for the machine | yes |
| D-033 | 2026-12-03 | **P1 unavailable on EG v1.9.4**: per `deploy/EG_V1_9_4_DOC_CHECK.md` (row 10, `SRC`: the v1.9 docs and API reference document no InferencePool / Gateway API Inference Extension support, the v1.9.4 tag tree has no inference path, and no InferencePool CRD is installed — 0 of 21 CRDs), Gate C0 evaluates **P2**, with **P3** as the fallback; **P1** is evaluated only after a recorded EG upgrade decision (a pin change needs the user: `deploy/VERSIONS.md` header; D-017). Resolves `PROJECT_FILE_INDEX.md` §3 row 27 | `deploy/EG_V1_9_4_DOC_CHECK.md` rows 8–10; index §3 row 27; user, 2026-12-03 (P-M1.2 prompt, item 5): "D-033 ‘P1 unavailable on EG v1.9.4’: per deploy/EG_V1_9_4_DOC_CHECK.md (no InferencePool docs or CRD), Gate C0 evaluates P2, P3 as fallback; P1 only after a recorded EG upgrade decision; resolves index §3 row 27." | architecture amendment A-block "Gate C0 selects the path that passes AT-I01…AT-I11 with the lowest added latency; tie-break P2", `CLAUDE.md` §1 "Gate C0 selects P1 or P2", brief §S6: P1 is not a C0 candidate on the pinned v1.9.4; the C0 pass criteria and the tie-break are unchanged | yes |
| D-034 | 2026-12-03 | **Class table v1** (P-M1.2): `deploy/classes.yaml` schema_version 1 (`deploy/classes.schema.json`, JSON Schema 2020-12, `additionalProperties: false` at every level). **Values only from architecture §4 and D-027 "B0 reconciliation":** read `GET /api/read` SLO 100 ms, cache, mix 0.38, size exponent 0.0, params keys 10 000, Zipf s 1.0, LRU capacity 2 000; list `GET /api/list` 250 ms, db_pool, 0.38, 0.5, pool size 8; search `GET /api/search` 400 ms, cpu, 0.22, 0.3; export `GET /api/export` 1 500 ms, dependency, 0.02, 0.7; all idempotent; route timeout = 3 × SLO (300 / 750 / 1 200 / 4 500 ms); size lognormal(μ 0, σ 0.5) clipped to [0.05, 20] for every class. Not in the table (recorded in neither source): depstub base delay, CPU work units — P-M1.3 inputs. **Probe templates:** same method and path as the class, query `size=1` (read: `size=1&key=0`); both loaders reject a probe whose method or path differs. **Extra rules:** unique names, unique (method, path), Σ mix = 1 ± 1e-9, size min < max. **Classify:** exact, case-sensitive (method, path); query string (after the first `?`) ignored; no headers. **Hash scheme:** table hash = lowercase hex SHA-256 of the RFC 8785 (JCS) canonical JSON of the parsed table (comments, layout, key order and int/float spelling do not count); JCS implemented in both languages (`internal/classes/jcs.go`, `runner/graybench_runner/jcs.py`) and checked on shared edge-case fixtures whose expected output was computed independently with Node.js. The YAML is read in a restricted form identical in both languages (YAML 1.2 core scalars, decimal integers only, |n| ≤ 2^53; no anchors, aliases, explicit tags, duplicate keys or non-finite numbers). v1 table hash `232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63`. **Dependencies:** PyYAML 6.0.4 and jsonschema 4.26.0 become runtime dependencies of the `graybench` package (exact pins); go.yaml.in/yaml/v3 v3.0.6 is the first Go dependency (go.sum, D-030); `deploy/VERSIONS.md` | user, 2026-12-03 (P-M1.2 prompt): "Values: only from D-027 and architecture §4 … Values not recorded there (e.g. depstub base delay, CPU work units) are NOT in classes.yaml"; "Probe templates approved: same method and path as the class, query “size=1” (read: “size=1&key=0”). Record in the class-table D-row."; "Table hash = SHA-256 of RFC 8785 (JCS) canonical JSON of the parsed table"; "pyyaml and jsonschema become runtime dependencies … the Go YAML library is the first Go dependency" | brief §S3 "Class mix, size distributions and probe templates are testbed parameters that no document gives" (now recorded); library P-M1.2 hash wording "numbers in shortest round-trip form" (refined to RFC 8785) and its "D-026" (= D-027 here) | yes |
| D-035 | 2026-12-04 | **Testbed calibration v1** (P-M1.3): work per request = base × size^e / exp(0.5·σ²·e²) (σ, e from `deploy/classes.yaml`), so the class mean of work ≈ base. **Constants:** list base_rows **31 000** (`SELECT md5(payload) FROM items ORDER BY id LIMIT n` through the per-pod pgx pool; items = 200 000 rows of 256 B, deterministic seed; largest n at size 20 = 134 371), search base_iters **640 000** (chained SHA-256 rounds, no sleeping), depstub base delay **257 ms** (timer; 16 384 B per work unit, code constant `svc.ExportUnitBytes`). Calibrated on healthy runs only (no faults), seeds 91100–91112 of the new block 91100–91199 (`experiments/SEED_REGISTRY.md`), with the CPU budget of `deploy/TESTBED.md` §8.2 at 80 req/s (D-036). Final run 91112 (`K8S`, client-side latency through Envoy, measured window [30, 90) s): list mean 30.80 ms (−12.0 %), search 62.27 ms (−11.0 %), export 249.83 ms (−3.9 %) vs the D-027 targets 35 / 70 / 260 ms (calibration targets, not thresholds); p99 102.51 / 196.44 / 448.96 ms. **Deviations from library P-M1.3:** (1) the constants live in `deploy/helm/graybench/values-testbed.yaml` and `deploy/TESTBED.md` §8, **not** in `classes.yaml` params (class-table hash `232d0370…` unchanged; R-022); (2) **read is not calibrated**: no artificial work, cache + primary-key SELECT on a miss; measured mean 1.65 ms vs target 12 ms (−86.2 %); the ±15 % rule covers list, search and export only. Never claimed to match the simulator. Any change of a constant needs a new D-row | `deploy/TESTBED.md` §8.3–§8.4; user, 2026-12-04 (P-M1.3 prompt, decisions 1–2): "Calibration constants (list base_rows, search base_iters, depstub base delay) … until each class's healthy mean is within ±15 % of its target … Record constants + measured means/p99 (K8S) in deploy/TESTBED.md and as a D-row “Testbed calibration v1”"; "calibration constants live in the Helm testbed values and TESTBED.md, NOT in classes.yaml"; user, 2026-12-04 (read): "Leave read uncalibrated" | library P-M1.3 step 2 "record the chosen values and the measured means in deploy/TESTBED.md and classes.yaml params"; brief §S3 / HANDOFF "P-M1.3 inputs: depstub base delay, CPU work units" (now set) | yes |
| D-036 | 2026-12-04 | **M1.3 IT rate deviation**: the library/tracker M1.3 acceptance "healthy p99 within SLO at 300 req/s" is **not feasible on the 8-CPU Docker VM**; `make it TEST=svc_healthy` runs at **80 req/s** (calibration D-035 also at 80 req/s). Predicted svc CPU use at 300 req/s (CPU per request measured × 300 / svc CPU limits) 128.7–139.6 % with the final budget and constants (runs 91111–91114; 111.6–170.1 % over all runs), so the user rule of 2026-12-04 ("300 req/s if predicted svc CPU ≤ 60 %, else the highest rate giving ≤ 50 %") gives ≈ 107–117 req/s; measured there the testbed is unstable: runs **91106** (120 req/s: 13 non-2xx incl. 11 × 504; p99 read 138, list 511, search 418 ms; Postgres throttled 269/906 periods, 40.8 s), **91107** (105 req/s, svc 350m+50m / Postgres 2: search p99 436 ms, 1 × 504) and **91108** (105 req/s, GOMAXPROCS 1: 150 × 504, list p99 675 ms; Postgres throttled 152/918, 37.1 s) fail; **91103** (80 req/s) and **91109** (80 req/s) pass every SLO with 0 non-2xx. With the final constants: **90 req/s passes (91113), 100 req/s fails (91114**: list p99 508 ms, 3 × 504; Postgres throttled 167/925 periods, 24.6 s). Cause: CFS quota throttling of Postgres and the svc pods (requests = limits) under bursts; whole-VM CPU use at 80 req/s was ≈ 1.6 of 8 CPUs. Predicted and measured svc CPU are both reported by the IT (`deploy/TESTBED.md` §8.5). SLO thresholds unchanged | `deploy/TESTBED.md` §8.4–§8.5; reports under `.graybench-data/calibration/svc/` (not committed); user, 2026-12-04: "Option 1, with additions … Calibrate list/search/depstub at 80 req/s … then run the IT at 80 req/s. Record as a D-row “M1.3 IT rate deviation”: library acceptance “300 req/s” not feasible on the 8-CPU Docker VM; evidence = failing runs 91106–91108 (504s, CFS throttling) and passing 91103/91109; predicted vs measured CPU both reported." | library P-M1.3 integration "300 req/s total for 60 s" and acceptance; tracker M1.3 acceptance rate (300 req/s); the user's rate rule of 2026-12-04 (decision 3), for the M1.3 IT only | yes |
| D-037 | 2026-12-04 | **Implementation agent and product intent.** (a) Implementation from P-M1.4 on is done by GitHub Copilot agent mode in VS Code; every HANDOFF entry names the tool and model; a full review/refinement pass by Claude follows at the end of the testbed work. (b) Product intent: after the research gates (G-P, G-B2, the noise gate, the HA gate, the override_host review AT-X07) a production-grade service for SaaS teams and startups will be built in a separate top-level folder whose name is decided then by a new D-row (amending the 'no new top-level folders' rule at that time). Until then every testbed design choice keeps that path open: no testbed-only shortcuts or testbed assumptions inside shared packages (`internal/classes`, `internal/feedback`, `internal/c3cg`, `internal/prequal`, `internal/picker`); testbed-only behaviour stays behind flags/profiles (Helm profile testbed vs product, P-M7.5). No product or performance claim is made before G-B2; the G-B2 negative-result rule (refinement report §11) stays binding. | user instruction 2026-12-04 | — | yes |
| D-038 | 2026-12-04 | **Clock rule scope.** The clock rules (architecture.md Amendment A3; code-standards.md §4 rule 3 and Amendment 2026-11-29-R1) govern runtime code: every Go package under `cmd/` and `internal/`. There, durations from different clock domains meet only in `feedback.PlausibleService`, and AT-U09 enforces this. Offline analysis code (`tools/it/**` reports, runner analysis and reports) may compare durations from different monotonic clock domains on the same host as reported plausibility checks and overhead measurements (e.g. client latency − (wait_us + svc_us)), never as inputs to any runtime decision. Timestamps from different clock domains are never subtracted anywhere. | user decision 2026-12-04; tracker M1.4 acceptance does not require the comparison; library P-M1.4 IT does | — (clarifies scope; A3 and rule 3 unchanged) | yes |

Note: later Phase R decisions (Layout, Python, Names, Context policy, B0 reconciliation) take the next free numbers and are referred to by name.

## Appendix AT — acceptance tests (copied 2026-12-03 from GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md; Status is updated only with evidence)

Pass criteria are fixed (matrix). Where a matrix section has no Gate column, the Gate cell names the matrix section. Only Status and Evidence may change (brief §A3 W12).

| ID | Requirement | Pass criterion | Gate | Status | Evidence |
|---|---|---|---|---|---|
| AT-U01 | Go core equals the C3-CG2.1 reference | \|Δ\| ≤ 1e-9 on every vector | M6.4 | NOT RUN (Go core not written); inputs ready (P-M0.3) | Inputs: `sim/golden/vectors/` 234 vectors (16 cases, seeds 91000–91069, 9 epoch-change), schema `sim/golden/SCHEMA.md`; `make golden` drift check passes (darwin/arm64, `SIM`) |
| AT-U02 | Share estimate re-bases on an epoch change (P1-1) | Snapshot ≤ counter within 1 receipt; updates resume within 8 admissions | M6.2 | Reference: frozen XFAIL (defect shown), candidate **PASSED** `UNIT`; Go NOT RUN |  |
| AT-U03 | I3 under endpoint churn (P0-4) | After every event `excluded_k ≤ ⌊R_k/2⌋` and candidates ≥ ⌈R_k/2⌉ | M7.1 | NOT RUN |  |
| AT-U04 | I1: only allow-listed endpoints | 0 picks outside the allow-list | M7.1 | Bench core: `TestRouteNeverPicksExcluded` **PASSED** `UNIT` (checks excluded cells, not the allow-list); product NOT RUN |  |
| AT-U05 | I2: client headers never influence decisions | Decision identical to the same request without them | M7.1 | NOT RUN |  |
| AT-U06 | Guards at small R | as stated | M7.1 | Reference **PASSED** `UNIT`; Go NOT RUN |  |
| AT-U07 | I6: 2 fresh ticks before an exclusion | No FULL → EXCLUDED transition | M7.1 | Reference **PASSED** `UNIT` (PREREG5 tests); Go NOT RUN |  |
| AT-U08 | No recovery from evidence decay alone | Stays EXCLUDED | M7.1 | Reference **PASSED** `UNIT`; Go NOT RUN |  |
| AT-U09 | Clock typing (P2-1) | No arithmetic between pod and picker clock types except `PlausibleService` | M6.1 | implemented (Go unit, type-checker) | `UNIT`: `golang.org/x/tools/go/packages` loads every non-test package under `cmd/**` and `internal/**`, uses `types.Info.Types`, rejects field/call/comparison/conversion/bridge and alias mixing; `PlausibleService` and same-domain fixtures pass; race tests pass |
| AT-U10 | Receipt parser robustness (P1-11) | 0 panics; ≤ 4 KB allocated per receipt; > 512 B rejected | M7.2 | NOT RUN |  |
| AT-U11 | Evidence exchange idempotency (P1-12) | Totals equal in-order delivery or the message is dropped; never double counted | M7.3 | NOT RUN |  |
| AT-U12 | Censoring rules (P1-4) | UT, UR/UC, UF censored; DC and other downstream outcomes not; flags unavailable → censoring off | M7.2 | NOT RUN |  |
| AT-U13 | Decision arithmetic within budget | p99 ≤ 2 µs | M6 | Bench core **PASSED** `UNIT`: p50 451 ns, p99 945 ns, p99.9 5.1 µs; product NOT RUN |  |
| AT-U14 | No mis-binding under duplicate request IDs (P1-5) | 0 receipts attributed to the wrong request | M7.2 | NOT RUN |  |
| AT-U15 | Out-of-band receipt flood limit (P1-5) | Rejected; picker CPU ≤ +10 % | M7.2 | NOT RUN |  |
| AT-U16 | Gateway state garbage collection (P2-6) | State dropped after 60 s | M7.3 | NOT RUN |  |
| AT-U17 | Probes stop while util_high (current frozen behaviour) | No probe tokens while util_high | changes only if PREREG6 adopts P1-2 | Reference **PASSED** `UNIT` (documents behaviour) |  |
| AT-S01 | PREREG5 reproduction and frozen integrity | 11/11 PREREG5 tests; 22 + 23 hashes unchanged | — (matrix §2: Simulation tests and experiments) | **PASSED** `UNIT`/`SIM` (29 Nov, after the audit runs); re-verified in repo 2026-12-03 (P-M0.2) | `make sim-test` 34 OK / 11 passed / 9 passed + 1 xfailed; `make verify-frozen` ALL OK (22 + 23 hashes) |
| AT-S02 | C3-CG2.1 equals frozen C3-CG2 on stored confirmatory rows | identical np99_aff | — (matrix §2: Simulation tests and experiments) | **PASSED** `SIM` 36/36; extended to all 540 rows and re-verified in repo 2026-12-03 (P-M0.2) | `sim/golden/results/parity_540.txt`: 540/540 within 1e-12 rel, 539/540 bit-identical (classw2/72004 41 ULP; frozen C3CG2 = C3CG2_1 there) |
| AT-S03 | EST-2 / EST-2b calibration under noise | exploratory tables | — (matrix §2: Simulation tests and experiments) | **DONE** `SIM` |  |
| AT-S04 | AUD-1 edge cases (majority-of-classes, capacity drop, recovery under surge, gateway join) | exploratory tables | — (matrix §2: Simulation tests and experiments) | **DONE** `SIM` |  |
| AT-S05 | PREREG6 (only if AT-R03/R04 fail) | hypotheses in P1-10 | — (matrix §2: Simulation tests and experiments) | NOT RUN |  |
| AT-I01 | Dispatch accuracy | Serving pod (svc echo, testbed only) equals the picker's choice for ≥ 99.9 % of 10 000 requests | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I02 | Fail-open on picker loss | Killing the picker mid-run adds 0 non-2xx | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I03 | Slow picker (P0-2) | With 50 ms injected picker delay: added p99 ≤ `messageTimeout` + 1 ms, 0 non-2xx | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I04 | Spoofing (P0-1) | 1 000 requests with a forged override header per picker state → 0 dispatches to the forged target | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I05 | No feedback leak (P1-6) | 0 `x-graybench-feedback` headers at clients, in all three states | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I06 | Fallback receipt binding (P1-5) | Receipts of fallback-served requests are rejected, or attributed to the host Envoy reports — never to the picker's choice | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT VERIFIED (needs `selected_host_key` or attributes) |  |
| AT-I07 | Configuration defaults overridden | Envoy config dump shows `failure_mode_allow: true`, the configured message timeout and the processing mode | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I08 | Added latency | p99 ≤ 2 ms and p99.9 ≤ 5 ms at 1 000 req/s per gateway (end to end, both phases) | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I09 | Header order | Client-sent override and `x-graybench-*` headers absent from the ext_proc request message and from the upstream request | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-I10 | Response flags and served host available to the picker | Availability recorded; pass = documented either way | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT VERIFIED |  |
| AT-I11 | Class from the route only | A forged class header changes nothing | — (matrix §3: Integration tests — Gate C0 (real proxy)) | NOT RUN |  |
| AT-K01 | Picker HA, C5 (P0-5) | Kill one of two replicas during a class fault, 10 paired runs: 0 GrayBench non-2xx; fail-open ≤ 2 % in the next 60 s; affected-class np99 ≤ +10 % vs no kill; streams back ≤ 2 s. Thresholds fixed in the stamped M8 safety protocol before the first enforce run | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-K02 | Endpoint churn (P0-4) | Rolling update of the svc Deployment during a class fault: I3 holds at every tick; 0 non-2xx | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-K03 | Gateway restart | Restart one Envoy pod during a class fault: 0 GrayBench non-2xx; exclusion state intact | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-K04 | Allow-list staleness (P2-4) | Block the API server: fail open within 30 s, recover on resync | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-K05 | Rollback (existing) | Mode `baseline` takes effect ≤ 5 s | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-K06 | Class-table mismatch (P2-4) | Picker enters shadow mode when route and picker hashes differ | — (matrix §4: Kubernetes tests — M8 (testbed)) | NOT RUN |  |
| AT-R01 | Fault realism (H1) | ≥ 3 of 5 fault types: affected-class p99 ≥ 2× baseline with every other class ≤ 1.25× | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R02 | A/A control | Two identical arms do not differ (95 % CI includes 0) | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R03 | Slow-noise level (P0-3) | sd of decayed means minus the i.i.d. prediction ≤ 0.10 log-units, per class and per pod | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R04 | Replayed false accusations (P0-3) | Frozen rule on logged A/A receipts ≤ 0.02 per healthy cell-hour | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R05 | Warm-up (P1-3) | Restarted healthy pod FULL for all classes ≤ 60 s in ≥ 95 % of 20 restarts | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R06 | Recovery after a fault at normal load | Restore ≤ 30 s (target) | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R07 | Negative controls | Class-wide dependency slowdown, fleet-wide CPU and a 3-of-5-pod majority fault → 0 exclusions | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R08 | Lying pod (P2-2) | Fast lies: bound restores exclusion. Wait lies: traffic still moves away (ψ) or the class is excluded | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN |  |
| AT-R09 | Probe load | ≤ 1.5 % (+1 slot-second) in every run | — (matrix §5: Real-resource-fault tests — Gate B0, M8.5, M11) | NOT RUN (simulated max 1.19 % conf, 1.39 % stress) |  |
| AT-O01 | Metric catalog (report §8) | Every metric exported with unit and age; console marks stale data; no unlisted metric shown | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-X01 | Least privilege | `kubectl auth can-i` matrix: picker reads EndpointSlices/Services in its namespace only; product chart has no runner or faultd | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-X02 | No sensitive data in logs | Scan: no query strings, auth/cookie headers or client IPs; request IDs hashed in traces | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-X03 | Dependencies | govulncheck, pip-audit, npm audit: no high or critical findings | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-X04 | Fault-injection authorisation | faultd: 401 without token; NetworkPolicy blocks everything but the runner | — (matrix §6: Observability, security and operations) | PARTIAL (P-M1.5) | `UNIT`: 401/404/400/409/loopback checks pass. `K8S` smoke: localhost 9091 listener plus bearer Secret verified. Superseded 2026-12-05: the earlier port-forward TCP 9091 probe was invalid for NetworkPolicy evidence because port-forward reaches the pod through the container runtime and bypasses the CNI policy path. A direct in-pod client-to-pod-IP test found NetworkPolicy `enforced` on the kind CNI: deny-all-ingress blocked TCP 9091, deletion restored reachability. The chart policy on svc pods allowed pod-IP 8080/healthz and pod-IP 9091 remained unreachable because the admin listener is bound only to 127.0.0.1, independently of policy. |
| AT-X05 | Image provenance | All images pinned by digest; contrib Envoy image only in the testbed | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-X06 | Misbehaving-picker alarm (P3-1) | Alert when a pod gets > 3× its fair class share for > 30 s | — (matrix §6: Observability, security and operations) | NOT RUN (P3) |  |
| AT-X07 | override_host security review (P1-13) | Written review of T1–T19 with test results, signed off | — (matrix §6: Observability, security and operations) | NOT RUN |  |
| AT-P01 | Gate A (customer problem) | ≥ 5 of 8 platform/SRE interviews confirm the problem | — (matrix §7: Product) | NOT RUN (0 interviews) |  |
| AT-P02 | Stage 1 without application changes (P2-8) | Full assessment dry run on the testbed with external faults only | — (matrix §7: Product) | NOT RUN |  |

## Status log (append-only; supersedes D-026's in-place status updates)

Decision D-029. The §2 table and §1 are inside the frozen prefix and are never edited; status changes are appended here
as new rows (newest row per task wins; evidence levels per brief §F5). Appendix AT keeps its in-place Status/Evidence
(D-026; outside the prefix).

| Task | Status | Evidence | Date | Commit |
|---|---|---|---|---|
| M0.1 (P01: Go toolchain) | recorded | Go 1.27.3 (`go.mod` `go 1.27.3`; `deploy/VERSIONS.md`; `GOTOOLCHAIN=local`) — `SRC` | 2026-12-03 | c77f958 |
| M0.1 | done | `UNIT`: CI run https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47093077400 conclusion success on 32a5511 (ubuntu-24.04: `make check`, golden SKIPPED until P-M0.3, verify-frozen ALL OK; `make sim-test`); layout criterion per D-030 | 2026-12-03 | 32a5511 |
| M0.2 | done | `UNIT`/`SIM`: frozen suites in `.venv` 34 OK / 11 passed / 9 passed + 1 xfailed (A-3); `sim/golden/tests/test_repro_cell.py` cell2/c3caps/50003 np99_aff 0.5957257054950169 (= 0.595726, 6 d.p.); `make sim-parity` 540/540 within 1e-12 rel (539/540 bit-identical; classw2/72004 41 ULP, frozen C3CG2 gives the same value as C3CG2_1 here), `sim/golden/results/parity_540.txt`; `make verify-frozen` ALL OK | 2026-12-03 | commit "sim: frozen suites, repro cell, 540-row C3-CG2.1 parity (P-M0.2)" (SHA in HANDOFF) |
| M0.3 | done | `SIM`/`UNIT`: 234 golden vectors from `C3CG2_1` (PG, expo 1) in `sim/golden/vectors/` (18.7 MB gz; 61.9 MB plain), 16 cases incl. 9 epoch-change vectors and the negatives; `pytest sim/golden/tests` 22 passed (determinism, schema, invariants, case properties); `make golden` match (darwin/arm64); linux CI and sim-parity: see HANDOFF | 2026-12-03 | commit "sim: C3-CG2.1 golden-vector generator and vectors (P-M0.3)" |
| M1.1 | done | `K8S` (testbed infrastructure only: kind v0.33.0 + EG v1.9.4 + 2 Envoy replicas; no GrayBench component ran): two clean `make kind-up` 106 s and 108 s (< 600 s; node image cached, other images pulled); re-run on the healthy cluster 3 s, nothing changed (helm skipped, every apply "unchanged"); `make it TEST=kind_up` "IT kind_up: PASS 7/7 checks" after each clean bring-up (Gateway Programmed; 2 Envoy pods Ready on graybench-worker and graybench-worker2; replicas/resources/spread/concurrency read back, QoS Guaranteed; image digests = `deploy/VERSIONS.md`; node image; run-data mount written as UID 0 and 65532 on both workers and read on the host); `deploy/TESTBED.md` (C1 machine met, D-032); `deploy/EG_V1_9_4_DOC_CHECK.md` (`SRC`, 15 rows + 5 items, none DIFFERENT); `make check`, `make verify-frozen` ALL OK | 2026-12-03 | commit "deploy: 2 Envoy replicas, run-data mount, EG v1.9.4 doc check, kind_up IT (P-M1.1)" (SHA in HANDOFF) |
| M1.2 | done | `UNIT`: `deploy/classes.yaml` (class table v1, D-034) + `deploy/classes.schema.json`; Go `internal/classes` (`go test ./internal/classes/... -race`: 54 PASS, incl. 29 rule mutations, 11 invalid fixtures rejected with the field named, 50 pairs, JCS cases; fuzz targets also run 20 s + 10 s without failure) and Python `graybench_runner.classes` (`pytest runner/tests/test_classes.py`: 54 passed); cross-language test `runner/tests/test_classes_xlang.py` passed — Go and Python agree on the 50 (method, path) pairs, on the hash or rejection of all 13 tables (12 fixtures + `deploy/classes.yaml`) and on all 58 RFC 8785 edge cases, which also equal the Node.js-computed expectations; table hash `232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63`; `make check` and `make verify-frozen` ALL OK | 2026-12-03 | commit "core: class table, schema, Go/Python loaders (P-M1.2)" (SHA in HANDOFF) |
| M1.6 | done | `UNIT` + `K8S`: `internal/loadgen` + `cmd/loadgen` (`go test … -race` PASS): same (seed, scenario, spec) ⇒ identical schedule (golden hash `76cffe47…` on darwin/arm64, linux/arm64, linux/amd64); rapid CRN properties; shares and mix within 1 pp over 100 000 draws; exact Zipf (s 1.0) χ² z −0.488, Python reference equal; in-process 1 000 req/s for 10 s: 1 005.0 req/s; 500 ms server does not reduce the send rate (lag bound 100 ms, user decision 2026-12-04). Clean-tree `make it TEST=loadgen_rate` (image `graybench/loadgen:a900c1f96904`) "PASS 5/5": **996.00 req/s over 60 s (−0.40 %, Poisson count 59 761), dropped 0, send lag p99 1 327 µs**, 498.45 / 497.57 req/s per Envoy pod, all 404 (no route yet). `make check` exit 0, `make verify-frozen` ALL OK. Details: `deploy/TESTBED.md` §7, HANDOFF | 2026-12-04 | a900c1f |
| M1.3 | done | `UNIT` + `K8S`: `go test ./internal/svc/... ./cmd/svc/... -race` PASS (29 + 4 tests: handlers with a DB fake and an httptest dependency/Toxiproxy API, semaphore bound, cache on/off, echo on/off, depstub timer, flags); routes golden + header xlang tests (pytest 64 passed); `make check` exit 0. Clean-tree `make deploy-testbed` (3aa9b71) + `make it TEST=svc_healthy` "PASS 6/6" at **80 req/s for 60 s (D-036: 300 req/s not feasible on the 8-CPU Docker VM)**: p99 read 51.40 / list 101.27 / search 244.62 / export 479.02 ms (SLO 100 / 250 / 400 / 1 500), 0 non-2xx of 4 772, 4 772/4 772 with `x-graybench-pod` (5/5 pods); calibration v1 (D-035) means list 30.70 / search 62.88 / export 258.40 ms; `make it TEST=kind_up` "PASS 7/7"; class hash `232d0370…` unchanged; `make verify-frozen` ALL OK (`deploy/TESTBED.md` §8) | 2026-12-04 | 3aa9b71 |
| M1.4 | done | `UNIT` + `K8S`: typed clock/receipt v2 and middleware/logging tests; `AT-U09` Go AST check with forbidden fixture; targeted race tests and `make check` pass. Local testbed `receipts_log` run `it-receipts-20261204t141139z`: 4,884/4,884 2xx joined, 0 duration exceptions, 0 client feedback headers, 0 dropped logs; `svc_healthy` after restoring feedback off PASS 6/6; `kind_up` PASS 7/7; details and per-class overhead table in `deploy/TESTBED.md` §8.7. `make verify-frozen` ALL OK. | 2026-12-04 | svc/feedback: typed clocks, receipt v2, middleware boundaries, receipt log (P-M1.4) |
| M1.5 | done | `UNIT` + `K8S` smoke (not B0): six-fault lifecycle, loopback admin, constant-time bearer token, strict validation, run/receipt switch concurrency, cgroup and pool/memory fakes, Toxiproxy toxics and cleanup, runner typed client, and Helm Secret/NetworkPolicy pass unit/race checks and `make check`. `faults_smoke` PASS 7 runs at 80 req/s × 60 s (seeds 91130–91136); `receipts_log` PASS 4,884/4,884 joins and 0 drops; `svc_healthy` final PASS 6/6 (seed 69011); `kind_up` PASS 7/7; `make verify-frozen` ALL OK. Superseded 2026-12-05: the earlier port-forward result did not test NetworkPolicy correctly; direct in-pod enforcement evidence is `enforced` (AT-X04). A/B: b1e8337 A passed twice; current B passed with migration restored. Details: `deploy/TESTBED.md` §8.8 and the 2026-12-05 correction. | 2026-12-05 | faultd: six real faults, admin API, token, run switch, NetworkPolicy, smoke IT (P-M1.5) |
