# GrayBench — project file index

Created 2026-11-30; updated 2026-11-30 after importing the refinement package; layout migration R3 on 2026-12-03 (§5). The folder is a git repository (branch
`main`, remote `origin` = https://github.com/Aditya-Deshwal23/GrayBench, public; first push 2026-11-30, commit `c77f958`).
`LOCAL_PATHS.md` is local-only and git-ignored. Push only on the user's explicit instruction (`CLAUDE.md`, rule 1).
Current push policy: `CLAUDE.md` rule 1 with its note of 2026-12-03.
Precedence follows R-001 (`GRAYBENCH_REFINEMENT_DECISION_LOG.md`): 00 > later decision records (D-, R-) >
architecture/project-overview > frozen specs and evidence > history. Status values: **Frozen** (append-only or read-only;
never rewrite), **Reference-only**, **Editable**.

**Provenance.** Apart from `CLAUDE.md`, this file and `GRAYBENCH_RECOVERY_CHECKPOINT.md`, every file here is
byte-identical to an entry of `~/Downloads/GrayBench_Refinement_2026-11-29.zip` (53 files; zip dated 29 Nov 2026 17:21;
checked with `cmp` on 2026-11-30). Paths match the zip except the seven amendment files: the zip stores them in
`amendments/`, here they are at the root (their original workspace location, restored on 2026-11-30 at the user's
request after an unapproved move). The 39 evidence files were copied in on 2026-11-30.

## 1. Files present in this folder

### Organisational

| File | Category | Purpose | Authority | Status | Relationships | Usage |
|---|---|---|---|---|---|---|
| `CLAUDE.md` | Session instructions | Identity, authority, frozen decisions, working and verification rules | Procedural; derives all facts from the files below | Editable (only on user request) | Summarises the refinement package; defers to it | Every session, first |
| `PROJECT_FILE_INDEX.md` | Index | This map | Procedural | Editable (update when files are added) | Indexes all files | Every session, to find the right document |
| `docs/history/GRAYBENCH_RECOVERY_CHECKPOINT.md` (root until R3) | Recovery record | 2026-11-30 integrity check, hash results, missing originals, predecessor investigation, files to obtain | Procedural record (not a decision) | Historical record (append, don't rewrite) | Complements §2 below | Before recovering or importing any research material |
| `docs/history/PLAN_2026-11-30.md` (`PLAN.md` until R3) | Plan | Months 1–3 plan to Gate B0: six components (language, folder, status), ordered steps, B0 values quoted with sources, conflicts C1–C4, 12 open questions | Supporting (plan; not a decision record) | History since R3 (append dated addenda only) | Derived from the action plan, test matrix, report, amendments; blocked items depend on the missing documents in §2 | Before any month 1–3 or Gate B0 work |

### Monorepo skeleton (created 2026-11-30; editable code, not research evidence)

| Path | Purpose | Status |
|---|---|---|
| `README.md` | Explains every folder, make targets, versions, rules | Editable |
| `Makefile`, `go.mod`, `pyproject.toml`, `.python-version`, `.golangci.yml`, `.gitignore` | Build/test/lint/fmt targets (+ `verify-frozen`, 2026-12-03); Go module `graybench`; runner package and ruff config; golangci-lint v2 config; ignore rules (experiment results ignored except `manifest.json`). Since 2026-12-03 (R1): ruff and golangci-lint exclude `sim/` and `docs/`; `.gitignore` also ignores `.pytest_cache/`, `.claude/settings.local.json` and `experiments/*/raw/**` except `manifest.json` | Editable |
| `cmd/svc/`, `cmd/loadgen/`, `cmd/picker/` | Go commands — skeleton `main.go` + one skeleton test each (`cmd/picker` new in R3; was `service/`, `loadgen/`; the `faultd/` binary was removed in R3, D-023 W10) | Skeleton, not implemented |
| `internal/feedback/` | Feedback package (was `service/feedback/`), documented parts only: `Clock`/`Instant`/`Elapsed` (monotonic, refuses cross-domain subtraction), `Receipt` (fields pod, epoch, wait_us, svc_us, inf, acnt; no timestamps), `AcntDelta` (uint64 modular), `Middleware` (svc_us + per-epoch acnt). 18 unit tests (`UNIT`). Not implemented: header encoding, wait_us, inf, epoch format. The middleware moves to `internal/svc/` in P-M1.4 with the W11 boundary fix (D-023) | Partial implementation |
| `internal/{classes,c3cg,prequal,picker,svc,faultd,loadgen}/doc.go` | Package comments only (purpose, purity rules, implementing task); `internal/picker/doc.go` carries the former `picker/README.md` text | Not started |
| `runner/graybench_runner/` (`__init__`, `__main__`, `cli`), `runner/tests/` | Python package (was flat `runner/`); console script `graybench` ≡ `python -m graybench_runner`; 14 subcommands print "not implemented (task …)" and exit 2 (D-025); one skeleton test | Skeleton, not implemented |
| `.venv/` | Python 3.13.18 virtualenv (`pip install -e '.[dev]' -r sim/requirements-frozen.txt`) | Generated; git-ignored |
| `sim/requirements-frozen.txt` | Frozen-simulator pins (D-024) | Editable only with a decision |
| `deploy/VERSIONS.md` | All pinned versions with sources (EG v1.9.4, kind v0.33.0, node v1.36.4 by digest, Go 1.27.3, Python 3.13.18 since D-024 (was 3.14.7), golangci-lint v2.15.0, ruff 0.17.6, kubectl v1.36.4, helm v3.22.1), tool SHA-256 values and the exact `.venv` package set | Editable only on user instruction |
| `deploy/kind/cluster.yaml`, `deploy/testbed/` (was `deploy/manifests/`) | kind cluster (1 control plane + 2 workers; node count is a placeholder); namespace; EnvoyProxy (NodePort service), GatewayClass, Gateway; PostgreSQL 18.7 (emptyDir storage); Toxiproxy 2.13.0 (API only, no proxies; kept until P-M1.3, then a sidecar per svc pod, W9) | Applied on kind 2026-11-30; no service Deployment or HTTPRoutes (class table missing) |
| `tools/kind-up.sh`, `tools/kind-down.sh` (were `scripts/up.sh`, `scripts/down.sh`) | Idempotent testbed bring-up / tear-down (`make kind-up`/`kind-down`, aliases `up`/`down`); kind-up.sh generates the Postgres password Secret once and skips Helm when EG v1.9.4 is already deployed | Working; idempotency verified 2026-11-30 (before the rename) |
| `experiments/README.md`, `experiments/SEED_REGISTRY.md` | Experiment-folder layout and data formats (brief §E9); seed registry (brief §F6 + Source/Registered columns). `experiments/prereg/` and `experiments/results/` were removed in R3 | Editable (registry append-only) |
| `experiments/b0-realism/prereg.md` (was `experiments/b0/PREREG-B0.md`), `B0-CONFIG.json` | Gate B0 pre-registration (DRAFT, **Revision 5**, 2026-12-03, D-027): frozen criterion quoted; C1 decided (matrix reading, `noise_gate_in_b0` = false); §13 reconciles the draft with the source documents: H1 set F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE (F-MEM reported control, F-NET dropped), affected classes, classes read/list/search/export, workload, intensities, 60 s + 180 s runs, calibration arm, receipt logging, seeds 90000–90009 / 90100–90109 / 90200–90204 / 90900–90909, loadgen → CSV conversion; pre-declared F-CPU / F-CACHE spill expectation. `R_B0_rps` and `target_pods` null | DRAFT — final freeze needs R_B0 (pilot), target pods, depstub delay and pod limits (P-M2.3b); do not run B0 or the pilot without instruction |
| `experiments/b0-realism/analyze_b0.py` | B0 analysis (stdlib): nearest-rank p99, paired geometric-mean ratios, t-intervals, H1 / A/A / decision; control fault types (F-MEM) reported, not counted; refuses SYNTHETIC input without a flag and refuses the incomplete real config (null `R_B0_rps` / `target_pods`) | Tested on fake data only (`UNIT`) |
| `experiments/b0-realism/tests/` | 22 unit tests (run with pytest in `.venv` since R3; 19 → 22 in R4); `fixtures/` = SYNTHETIC (fake) CSVs with Revision 5 class and fault names, each marked on line 1; `make_fixtures.py` regenerates them byte-identically | Fake data — never results |
| `experiments/b0-realism/FREEZE-B0-DRAFT.json` | SHA-256 of the 10 files above (draft stamp; revisions 1–3 in 2026-11-30; revision 4 on 2026-12-03 = path change only, key `PREREG-B0.md` → `prereg.md`, hashes unchanged; revision 5 on 2026-12-03 = R4 reconciliation, 9 of 10 hashes changed, `tests/__init__.py` unchanged). A final FREEZE-B0 manifest is required after approval | Draft freeze record |
| `tools/verify_frozen.py` | `make verify-frozen` (R1, 2026-12-03): checks `sim/PROVENANCE.json` (147; 186 since R3 adds the 39 `sim/audit6`/`sim/gobench` files), PREREG5_STAMP (22), FREEZE5 (23), FREEZE3 (17), PREREG4_STAMP (15), AUDIT6 (6 + 3; `sim/audit6` only since R3) and the AUDIT6 `frozen_manifests_sha256` (2). Standard library only; exit 0 only if all pass | Editable |
| `tools/install.sh` | Installs pinned golangci-lint, ruff, kind, kubectl, helm (darwin/arm64) into `.tools/bin`, checking pinned SHA-256 values | Editable only on user instruction (pins) |
| `.tools/bin/` | Installed developer tools (`make tools`) | Generated; git-ignored |
| `bin/`, `runner/**/__pycache__/` | Build output from `make build` / `make test` | Generated; git-ignored; removable with `make clean` |

### Amendments — `docs/refinement/amendments/` (root until R3), dated 2026-11-29-R1, append-only blocks (binding from 29 Nov 2026)

Each header says "Append this block, unchanged, to the END of <file>". The target files are **not in this folder**;
whether the blocks were ever appended is UNKNOWN. **Update 2026-12-03:** appended to the six root files in R2 (D-021).

| File | Category | Purpose | Authority | Status | Relationships | Usage |
|---|---|---|---|---|---|---|
| `AMENDMENT_architecture.md` | Amendment | A1–A11: system under test C3-CG2.1; censoring; clock model; receipt binding; churn cap guard; integration P2/fail-open settings; early header removal; failure behaviour; multi-gateway HA; noise gate; known weaknesses | Authoritative (records D-012…D-020, R-001…R-022); supersedes named `architecture.md` §§ | Frozen | Supersedes `architecture.md` §5.2, §5.3, §6, §7 P2/P1 preference, §12 row 1, §13 row 1; clarifies §5.4; adds to §8 | Any algorithm, integration, failure or HA work |
| `AMENDMENT_project-overview.md` | Amendment | Decision, SUT, headline `SIM` numbers, added non-claims, noise gate, G-B2 timing | Authoritative; supersedes `project-overview.md` §0, §9 where they name C3-CG | Frozen | Adds to §6, §8, §10 | Project framing, claims |
| `AMENDMENT_code-standards.md` | Amendment | Clock-type rule, explicit ext_proc settings, rules 10 (capacity guard) and 11 (counters), metric catalog, header removal, tests | Authoritative over `code-standards.md` named §§ | Frozen | Clarifies §4 rules 3, 5; adds rules 10, 11; §6, §7, §8 | Writing or reviewing code |
| `AMENDMENT_ai-workflow-rules.md` | Amendment | Reinterprets prompts: "C3-CG" = C3-CG2.1; per-prompt changes P02–P27; "Never" list | Authoritative over `ai-workflow-rules.md` | Frozen | Supersedes v1 mechanisms in prompts; references `sim/gb5`, `sim/audit6` | Before executing any implementation prompt |
| `AMENDMENT_progress-tracker.md` | Amendment | Verified status table as of 29 Nov; task changes M0.2–M11.1; new conditional PREREG6; kill rule; decision-log append | Authoritative over `progress-tracker.md` | Frozen | Appends to §1, §2, §3, §4, §8 | Status and planning |
| `AMENDMENT_ui-context.md` | Amendment | Console read-only; inspector, noise panel, audit additions; "stale" state; no invented metrics | Authoritative over `ui-context.md` | Frozen | Adds §5.5–§5.7, §6, §11 | Console/UI work |
| `AMENDMENT_final-package.md` | Amendment | Per-file amendments to final package 00, 04, 06, 07, 08 (unchanged), 09, 10, 13, 15, 16 | Authoritative; amends the package without editing it | Frozen | Points to refinement docs for 08, 09, 16 | When consulting any 00–16 document |

### Refinement documents — `docs/refinement/` (root until R3), 29 Nov 2026

| File | Category | Purpose | Authority | Status | Relationships | Usage |
|---|---|---|---|---|---|---|
| `README_REFINEMENT.md` | Guide | Package overview, reading order, evidence locations, rerun commands | Supporting | Frozen (historical record) | Introduces all refinement files | Orientation |
| `GRAYBENCH_REFINEMENT_DECISION_LOG.md` | Decision record | R-001…R-022, experiment-set records (AUDIT6, EST-2, AUD-1, EST-2b), deviations 1–4 | **Authoritative** (decision records, level 2) | Frozen, append-only | Continues D-001…D-020 (`16_…`); amendments carry its changes | Before any change touching a decision; precedence (R-001) |
| `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | Research / audit | Audit findings A–H with evidence, measurements, threat table T1–T19 (§5), metric catalog (§8), EG doc check (§9), before/after (§13), frozen list (§14), sources | Supporting evidence (binding only via R-/amendments; §8 catalog is the spec via R-021) | Frozen (historical record) | Source for R-001…R-022 and all amendments | Evidence and rationale; §8, §9, §14 |
| `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md` | Implementation plan | P0-1…P3-3 with problem, change, acceptance, verify; do-not-implement list; sequence; milestone exit criteria | Supporting (plan) | Frozen (historical record) | Implements report findings; references test IDs | Planning a task; acceptance per item |
| `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` | Acceptance criteria | AT-U, AT-S, AT-I, AT-K, AT-R, AT-O, AT-X, AT-P with pass criteria, gate and status; research gates | Supporting, but pass criteria and gate thresholds are frozen (report §14 item 11) | Frozen; status values change only with real executed evidence, via an appended record | Referenced by amendments and action plan | Defining or checking "done" |
| `GRAYBENCH_UPDATED_RISK_REGISTER.md` | Risk | RR-01…RR-30 scored, re-assessed and closed risks | Supporting | Frozen (historical record) | Extends `09_…` and `architecture.md` §15 | Risk review |
| `GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md` | Product strategy | Target customer, alternatives, Stages 1–3, deployment, friction, roles, claims evidence, what not to promise | Supporting (no customer evidence: `CUST` not reached) | Frozen (historical record) | Refines `13_…`; R-017 | Any product or external claim |

### Evidence — `sim/audit6/`, `sim/gobench/` (`evidence/` until R3; frozen, read-only; level 4 in R-001)

AUDIT6 stamp check on 2026-11-30: all 9 hashes in `AUDIT6_STAMP.json` and `AUDIT6_ADD1_STAMP.json` match. The scripts
import `../frozen` and `../gb5` (`common6.py`), which are missing, so **nothing here can be rerun yet**; the result files are
the outputs recorded on 29 Nov 2026. **Update 2026-12-03 (R3):** moved to `sim/`; `../frozen` and `../gb5` now resolve to `sim/frozen`, `sim/gb5`, and `make sim-test` runs `tests/` in place (9 passed, 1 xfailed). The 39 files are in `sim/PROVENANCE.json` (byte-identical to the refinement zip).

| Path | Category | Purpose | Relationships | Usage |
|---|---|---|---|---|
| `sim/audit6/PREREG_AUDIT6.md`, `PREREG_AUDIT6_ADD1.md` | Pre-registration | Hypotheses and metrics for AUDIT6 tests, EST-2, AUD-1 (first) and EST-2b (addendum) | Stamped by the two JSON files; decision log experiment-set records | Interpreting any audit number |
| `sim/audit6/AUDIT6_STAMP.json`, `AUDIT6_ADD1_STAMP.json` | Freeze record | SHA-256 of pre-registrations and scripts, written before runs (13:18:10 / 13:23:43 IST); also hashes of `PREREG5_STAMP.json` and `FREEZE5_MANIFEST.json` | Proves scripts predate results | Integrity checks |
| `sim/audit6/est2.py`, `est2b.py`, `aud1.py` | Experiment code | EST-2, EST-2b, AUD-1 | Report §3 A-1, A-2, A-5 | Reference only |
| `sim/audit6/c3cg2_1_candidate.py` | Reference code | `C3CG2_1` = C3-CG2 + share re-base (R-004); golden-vector source for M0.3 | `AMENDMENT_ai-workflow-rules.md` P03 | Before M0.3 / Go core work |
| `sim/audit6/common6.py`, `check_candidate_parity.py`, `analyze_*.py` | Support / analysis | Path setup; parity check; analysis written after stamps (deviation 3) | Need `../frozen`, `../gb5` | Reference only |
| `sim/audit6/tests/test_audit6.py` | Tests | 10 audit tests incl. strict XFAIL for finding A-3 and frozen-hash check | AT-U02, AT-U06–U08, AT-S01 | Reference only |
| `sim/audit6/results/` (20 files) | Raw results | CSVs/logs of EST-2, EST-2b, AUD-1, `calib_existing.csv`; recorded outputs `pytest_audit6.txt` (9 passed, 1 xfailed), `pytest_gb5_regression.txt` (11 passed), `candidate_parity.txt` (36/36 identical) | Numbers quoted in report §2–§4 | Verifying any audit figure |
| `sim/gobench/` (`go.mod`, `core_test.go`, `latency_test.go`, `bench.txt`, `latency.txt`) | Benchmark | Go re-implementation of the decision arithmetic only (not product code) and its latency results | AT-U04, AT-U13; report §7 | Performance discussions |

## 2. Referenced or related material NOT in this folder (search of 2026-11-30)

Searched read-only: `~/Desktop`, `~/Downloads`, `~/Documents`, iCloud Drive and other folders under the home directory
(exact list in the git-ignored `LOCAL_PATHS.md`), and the listings of every ZIP/TAR archive found there.

| Item | Found? | Location / note |
|---|---|---|
| `00_GRAYBENCH_FINAL_DECISION.md`, final package `01_…`–`16_…` | No | Not on disk, not in any archive. The `00_…`–`19_…` files in two unrelated local projects (paths in `LOCAL_PATHS.md`) are a different design set (HAProxy, patent docs) — **not** GrayBench — **Supplied 2026-12-03** (§4): `docs/final-package/` |
| Six source-of-truth files | No | Same-named files exist in a blank template folder and in three unrelated local projects (paths in `LOCAL_PATHS.md`) — none mention GrayBench; not GrayBench — **Supplied 2026-12-03** (§4): repo root |
| `DECISION_AND_EVIDENCE.md`, FIXATIONS, `exp/results3`, `exp/results4` | No | **Supplied 2026-12-03** (§4), except FIXATIONS (not in the bundle; still missing): `docs/research/DECISION_AND_EVIDENCE.md`, `sim/frozen/results3`, `sim/frozen/results4` |
| `gb5/` (PREREG5, FREEZE5, `c3cg2.py`, `simx.py`, `tuned5.json`, `results/conf.csv`) | No | Only its manifest hashes are known (`AUDIT6_STAMP.json`; partial prefixes in the `.docx` Appendix B) — **Supplied 2026-12-03** (§4): `sim/gb5/` |
| `frozen/gripsim2/` | No (as such) | See CAPS-LB row — **Supplied 2026-12-03** (§4): `sim/frozen/gripsim2/` |
| Refinement zip `~/Downloads/GrayBench_Refinement_2026-11-29.zip` | Yes | Source of this folder; identical. Unzipped copy `~/Downloads/GrayBench_Refinement_2026-11-29/` holds only `evidence/` (identical) and an empty `amendments/` |
| `~/Downloads/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | Yes | Duplicate, byte-identical to the root copy |
| `~/Downloads/GRAYBENCH_COMPLETE_PROJECT_REPORT.docx` (5.2 MB, 29 Nov 2026 18:21) | Yes | Draft academic project report (placeholders for names, degree, guide). Gives the formal title; Appendix D says the evidence lives in three archives: research evidence package (PREREG3/4), final decision package (00–16, `experiments_v2/`, PREREG5) and this refinement package. Derived document — not authoritative |
| CAPS-LB/GRIP predecessor folder (path in the git-ignored `LOCAL_PATHS.md`) — `CAPS_LB_Final_Research_Package.zip`, `…_verified.zip`, `final_project/`, `grip_package_original/` (2–6 Nov 2026) | Yes | Earlier CAPS-LB/GRIP research with `gripsim2/`, `PREREG_STAMP.json`, `FREEZE_MANIFEST*.json`. No file mentions GrayBench, C3-CG or `caps_policies`. Its `gripsim2/estimators.py` SHA-256 prefix `dc6fad7ef856874d` equals the FREEZE5 prefix for `frozen/gripsim2/estimators.py` quoted in the `.docx`. Relationship UNRESOLVED (likely predecessor); engine/policies hashes not compared. Not imported |

## 3. Conflicts and discrepancies observed (none silently resolved)

| # | Observation | Status |
|---|---|---|
| 1 | Source files describe C3-CG v1 vs 00 rules C3-CG2 | Resolved by R-001/amendments (report §1) |
| 2 | Clock rule: architecture §5.4 vs plausibility bound | Resolved by R-007 / amendment A3 |
| 3 | Real-study seeds: tracker ≥ 10 vs `07` ≥ 20 | Resolved by R-016 (`n = max(10, n_power)`, cap 30) |
| 4 | G-B2 month 17 vs 18 | Resolved by R-019 (decision 17, analysis complete 18) |
| 5 | `acnt` epoch semantics vs reference snapshot | Resolved by R-004 (C3-CG2.1) |
| 6 | Amendment location: README and zip use `amendments/`; this workspace keeps them at the root | Known, accepted difference (user decision 2026-11-30); contents identical to the zip. Update 2026-12-03: moved to `docs/refinement/amendments/` in R3 (D-023), matching the zip's `amendments/` |
| 7 | Parity extension to 540 rows: AT-S02 says "in M0.2"; `AMENDMENT_ai-workflow-rules.md` puts it in P03 (M0.3); action plan P1-1 says M0.2, milestone M0 | UNRESOLVED minor milestone wording; both are inside M0 |
| 8 | Envoy Gateway version: architecture pins v1.9.x; docs showed v1.10.0 on 29 Nov | Open by design: pin at M1.1, re-verify report §9 (RR-22) |
| 9 | Pod-noise false-accusation rate 26.6 (EST-2) vs 29.0 (EST-2b "frozen" row); cell noise 4.57 vs 5.02 | Not a conflict: different experiment sets. Cite the set with every number |
| 10 | P1-7 verify `grep -l "Amendment 2026-11-29" *.md` → 6 assumes the six source files | Run it where the source files live |
| 11 | Whether the six amendments were appended (Step 0 exit criterion) | UNKNOWN. Update 2026-12-03: the six files imported in R1 are the 28 Nov originals (no amendment block); R2 appends them. Update 2026-12-03 (R2): resolved — appended (D-021) |
| 12 | Path naming: README/report use `evidence/audit6` and `gb5/`, `frozen/` next to `audit6/`; `AMENDMENT_ai-workflow-rules.md` uses `sim/gb5/`, `sim/audit6/` | UNRESOLVED; the `sim/` layout is an M0.2 implementation task, not done. Update 2026-12-03: `sim/gb5/` and `sim/frozen/` exist (R1); `evidence/` moves to `sim/audit6`, `sim/gobench` in R3. **Resolved 2026-12-03 (R3, D-023):** `sim/audit6`, `sim/gobench` |
| 13 | FIXATIONS document not supplied; cited by R-020, the action plan and report §12 | Open gap (2026-12-03): its cited rules are covered by 00 §2, D-018, R-020; non-blocking |

## 4. Imported 2026-12-03 from GRAYBENCH_SOURCES_BUNDLE (`sim/PROVENANCE.json`)

Task R1 (prompt library). Source: `GRAYBENCH_SOURCES_BUNDLE` (location in the git-ignored `LOCAL_PATHS.md`), bundle
`SHA256SUMS.txt` 9/9 OK; archives extracted outside the repo and checked against `verification/inner_sha256.txt` (150/150).
Every copy is byte-identical to its archive member; `sim/PROVENANCE.json` records archive, archive SHA-256, path in archive,
bytes and SHA-256 for 147 files; `make verify-frozen` re-checks them. Authority levels follow R-001 and brief §A2.

| Path | Files | Source (archive → path) | Authority | Status |
|---|---|---|---|---|
| `project-overview.md`, `architecture.md`, `code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md` (root) | 6 | `graybench-copilot-starter.zip` → six files of 28 Nov 2026 | **Authoritative**, level 3 (architecture/project-overview, as amended); the other four are source-of-truth files below the decision records. Their C3-CG v1 text is historical where amendments supersede it | Append-only. Amended 2026-12-03, Amendment 2026-11-29-R1 appended (R2, D-021); `progress-tracker.md` also holds the decision log continuation (D-012…D-022, R-001…R-022) and Appendix AT. Provenance check is a prefix check |
| `docs/final-package/` (`00_…`–`16_…`, `README_GRAYBENCH_FINAL_PACKAGE.md`, `results/`) | 36 | `GrayBench_Final_Package.zip` | `00` = level 1; `16` (D-001…D-020) = level 2; others supporting; `results/` = level 4 stored results. Amended by `AMENDMENT_final-package.md` | Read-only |
| `sim/gb5/` | 46 | `GrayBench_Final_Package.zip` → `experiments_v2/gb5/` | Level 4: PREREG5, FREEZE5, reference code `c3cg2.py`, `simx.py`, raw results, `tuned5.json` | Read-only (PREREG5_STAMP 22/22, FREEZE5 23/23) |
| `sim/README_experiments_v2.md` | 1 | same → `experiments_v2/README.md` | Supporting | Read-only |
| `sim/frozen/` | 48 | `graybench-research-evidence.zip` → `exp/` | Level 4: frozen simulator (`gripsim2/`, `caps/`, tests), PREREG3/4, FREEZE3, `results3/`, `results4/`. The authoritative frozen simulator | Read-only (FREEZE3 17/17, PREREG4_STAMP 15/15) |
| `docs/research/` (`DECISION_AND_EVIDENCE.md`, `PRIOR_ART_MATRIX.csv`, `README.md`) | 3 | `graybench-research-evidence.zip` | Supporting / history (research decision record before 00) | Read-only |
| `docs/research/package-extras/` (`audits/`, `tools/`, `reproduce.sh`, `requirements.txt`) | 7 | same | History / reproduction aids | Read-only |
| `sim/PROVENANCE.json` | 1 | written in R1 | Procedural record | Append entries for anything added under `sim/` |
| `docs/agent/GRAYBENCH_AGENT_BRIEF.md`, `GRAYBENCH_PROMPT_LIBRARY.md` | 2 | bundle `agent/` (not in PROVENANCE: edited after import) | Not an authority (digest and prompts); sources win | Editable; keep accurate. Brief §A3 W17 citation corrected 2026-12-03 |
| `docs/agent/HANDOFF.md` | 1 | written in R1 | Session log | Append-only, newest first |

Not copied: `experiments_v2/gobench/` (identical subset of `evidence/gobench`: `go.mod`, `bench.txt`, `core_test.go` have
equal SHA-256) and the refinement zip (already in the repo, 53/53 identical in R0). Still missing: the FIXATIONS document.

## 5. Layout migration R3 (2026-12-03; decisions D-023…D-026) — old → new

Moved with `git mv` (history kept; `git log --follow`). File contents unchanged except imports, package names, paths
and the items marked *.

| Old path | New path |
|---|---|
| `GRAYBENCH_{ACCEPTANCE_TEST_MATRIX,COMPLETE_REFINEMENT_REPORT,P0_P1_P2_ACTION_PLAN,PRODUCT_AND_DEPLOYMENT_STRATEGY,REFINEMENT_DECISION_LOG,UPDATED_RISK_REGISTER}.md`, `README_REFINEMENT.md` | `docs/refinement/` (same names) |
| `AMENDMENT_*.md` (7) | `docs/refinement/amendments/` (same names) |
| `GRAYBENCH_RECOVERY_CHECKPOINT.md` | `docs/history/GRAYBENCH_RECOVERY_CHECKPOINT.md` (+ dated addendum) |
| `PLAN.md` | `docs/history/PLAN_2026-11-30.md` (+ dated "superseded" addendum) |
| `evidence/audit6/`, `evidence/gobench/` | `sim/audit6/`, `sim/gobench/` |
| `service/main.go`, `service/main_test.go` | `cmd/svc/main.go`, `cmd/svc/main_test.go` |
| `loadgen/main.go`, `loadgen/main_test.go` | `cmd/loadgen/main.go`, `cmd/loadgen/main_test.go` |
| `service/feedback/{clock,receipt,middleware}.go` + tests (6) | `internal/feedback/` |
| `faultd/main.go`, `faultd/main_test.go` | removed (W10; `internal/faultd/doc.go`) |
| `picker/README.md` | `internal/picker/doc.go`* (text → package comment) |
| `runner/__init__.py`, `runner/__main__.py` | `runner/graybench_runner/`* (`__main__` calls the new `cli.py`) |
| `scripts/up.sh`, `scripts/down.sh` | `tools/kind-up.sh`*, `tools/kind-down.sh` (*manifest path) |
| `deploy/manifests/{00,10,20,30}-*.yaml` | `deploy/testbed/` (*`30-toxiproxy.yaml`: "kept until P-M1.3" header) |
| `experiments/b0/` | `experiments/b0-realism/` (`PREREG-B0.md` → `prereg.md`; *`FREEZE-B0-DRAFT.json` revision 4) |
| `experiments/prereg/README.md`, `experiments/results/README.md` | removed; `experiments/README.md`* rewritten, `experiments/SEED_REGISTRY.md` new |

New: `cmd/picker/`, `internal/*/doc.go`, `runner/graybench_runner/cli.py`, `sim/requirements-frozen.txt`,
`.venv/` (ignored). Frozen documents keep their old path mentions as history; this table maps them.
