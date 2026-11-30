# GrayBench — project file index

Created 2026-11-30; updated 2026-11-30 after importing the refinement package. The folder is a git repository (branch
`main`, remote `origin` = https://github.com/Aditya-Deshwal23/GrayBench, public; first push 2026-11-30, commit `c77f958`).
`LOCAL_PATHS.md` is local-only and git-ignored. Push only on the user's explicit instruction (`CLAUDE.md`, rule 1).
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
| `GRAYBENCH_RECOVERY_CHECKPOINT.md` | Recovery record | 2026-11-30 integrity check, hash results, missing originals, predecessor investigation, files to obtain | Procedural record (not a decision) | Historical record (append, don't rewrite) | Complements §2 below | Before recovering or importing any research material |
| `PLAN.md` | Plan | Months 1–3 plan to Gate B0: six components (language, folder, status), ordered steps, B0 values quoted with sources, conflicts C1–C4, 12 open questions | Supporting (plan; not a decision record) | Editable (on user request) | Derived from the action plan, test matrix, report, amendments; blocked items depend on the missing documents in §2 | Before any month 1–3 or Gate B0 work |

### Monorepo skeleton (created 2026-11-30; editable code, not research evidence)

| Path | Purpose | Status |
|---|---|---|
| `README.md` | Explains every folder, make targets, versions, rules | Editable |
| `Makefile`, `go.mod`, `pyproject.toml`, `.python-version`, `.golangci.yml`, `.gitignore` | Build/test/lint/fmt targets; Go module `graybench`; runner package and ruff config; golangci-lint v2 config; ignore rules (experiment results ignored except `manifest.json`) | Editable |
| `service/`, `loadgen/`, `faultd/` | Go commands — skeleton `main.go` + one skeleton test each | Skeleton, not implemented |
| `service/feedback/` | Feedback middleware, documented parts only: `Clock`/`Instant`/`Elapsed` (monotonic, refuses cross-domain subtraction), `Receipt` (fields pod, epoch, wait_us, svc_us, inf, acnt; no timestamps), `AcntDelta` (uint64 modular), `Middleware` (svc_us + per-epoch acnt). 18 unit tests (`UNIT`). Not implemented: header encoding, wait_us, inf, epoch format — they need `06` §4 / `architecture.md` §5.2 | Partial implementation |
| `runner/` | Python package (`python -m runner`) + unittest skeleton test | Skeleton, not implemented |
| `picker/` | `README.md` only — empty placeholder | Not started |
| `deploy/VERSIONS.md` | All pinned versions with sources (EG v1.9.4, kind v0.33.0, node v1.36.4 by digest, Go 1.27.3, Python 3.14.7, golangci-lint v2.15.0, ruff 0.17.6, kubectl v1.36.4, helm v3.22.1) and tool SHA-256 values | Editable only on user instruction |
| `deploy/kind/cluster.yaml`, `deploy/manifests/` | kind cluster (1 control plane + 2 workers; node count is a placeholder); namespace; EnvoyProxy (NodePort service), GatewayClass, Gateway; PostgreSQL 18.7 (emptyDir storage); Toxiproxy 2.13.0 (API only, no proxies) | Applied on kind 2026-11-30; no service Deployment or HTTPRoutes (class table missing) |
| `scripts/up.sh`, `scripts/down.sh` | Idempotent testbed bring-up / tear-down (`make up`, `make down`); up.sh generates the Postgres password Secret once and skips Helm when EG v1.9.4 is already deployed | Working; idempotency verified 2026-11-30 |
| `experiments/` (`prereg/`, `results/`) | Pre-registrations and results | Empty |
| `experiments/b0/PREREG-B0.md`, `B0-CONFIG.json` | Gate B0 pre-registration (DRAFT): frozen criterion quoted; baseline, load rule, run length, seeds 90000–90009 / 90100–90109, fault types F-DEP/F-NET approved by the user 2026-11-30; C1 decided (matrix reading, `noise_gate_in_b0` = false); class table, fault intensities, R_B0 and target pods still UNKNOWN | DRAFT — final freeze blocked by the UNKNOWN items; do not run B0 or the pilot without instruction |
| `experiments/b0/analyze_b0.py` | B0 analysis (stdlib): nearest-rank p99, paired geometric-mean ratios, t-intervals, H1 / A/A / decision; refuses SYNTHETIC input without a flag and refuses the incomplete real config | Tested on fake data only (`UNIT`) |
| `experiments/b0/tests/` | 19 unit tests; `fixtures/` = SYNTHETIC (fake) CSVs, each marked on line 1; `make_fixtures.py` regenerates them byte-identically | Fake data — never results |
| `experiments/b0/FREEZE-B0-DRAFT.json` | SHA-256 of the 10 files above (draft stamp; re-stamped once for a quote fix, noted inside). A final FREEZE-B0 manifest is required after approval | Draft freeze record |
| `tools/install.sh` | Installs pinned golangci-lint, ruff, kind, kubectl, helm (darwin/arm64) into `.tools/bin`, checking pinned SHA-256 values | Editable only on user instruction (pins) |
| `.tools/bin/` | Installed developer tools (`make tools`) | Generated; git-ignored |
| `bin/`, `runner/**/__pycache__/` | Build output from `make build` / `make test` | Generated; git-ignored; removable with `make clean` |

### Amendments — root, dated 2026-11-29-R1, append-only blocks (binding from 29 Nov 2026)

Each header says "Append this block, unchanged, to the END of <file>". The target files are **not in this folder**;
whether the blocks were ever appended is UNKNOWN.

| File | Category | Purpose | Authority | Status | Relationships | Usage |
|---|---|---|---|---|---|---|
| `AMENDMENT_architecture.md` | Amendment | A1–A11: system under test C3-CG2.1; censoring; clock model; receipt binding; churn cap guard; integration P2/fail-open settings; early header removal; failure behaviour; multi-gateway HA; noise gate; known weaknesses | Authoritative (records D-012…D-020, R-001…R-022); supersedes named `architecture.md` §§ | Frozen | Supersedes `architecture.md` §5.2, §5.3, §6, §7 P2/P1 preference, §12 row 1, §13 row 1; clarifies §5.4; adds to §8 | Any algorithm, integration, failure or HA work |
| `AMENDMENT_project-overview.md` | Amendment | Decision, SUT, headline `SIM` numbers, added non-claims, noise gate, G-B2 timing | Authoritative; supersedes `project-overview.md` §0, §9 where they name C3-CG | Frozen | Adds to §6, §8, §10 | Project framing, claims |
| `AMENDMENT_code-standards.md` | Amendment | Clock-type rule, explicit ext_proc settings, rules 10 (capacity guard) and 11 (counters), metric catalog, header removal, tests | Authoritative over `code-standards.md` named §§ | Frozen | Clarifies §4 rules 3, 5; adds rules 10, 11; §6, §7, §8 | Writing or reviewing code |
| `AMENDMENT_ai-workflow-rules.md` | Amendment | Reinterprets prompts: "C3-CG" = C3-CG2.1; per-prompt changes P02–P27; "Never" list | Authoritative over `ai-workflow-rules.md` | Frozen | Supersedes v1 mechanisms in prompts; references `sim/gb5`, `sim/audit6` | Before executing any implementation prompt |
| `AMENDMENT_progress-tracker.md` | Amendment | Verified status table as of 29 Nov; task changes M0.2–M11.1; new conditional PREREG6; kill rule; decision-log append | Authoritative over `progress-tracker.md` | Frozen | Appends to §1, §2, §3, §4, §8 | Status and planning |
| `AMENDMENT_ui-context.md` | Amendment | Console read-only; inspector, noise panel, audit additions; "stale" state; no invented metrics | Authoritative over `ui-context.md` | Frozen | Adds §5.5–§5.7, §6, §11 | Console/UI work |
| `AMENDMENT_final-package.md` | Amendment | Per-file amendments to final package 00, 04, 06, 07, 08 (unchanged), 09, 10, 13, 15, 16 | Authoritative; amends the package without editing it | Frozen | Points to refinement docs for 08, 09, 16 | When consulting any 00–16 document |

### Refinement documents — root, 29 Nov 2026

| File | Category | Purpose | Authority | Status | Relationships | Usage |
|---|---|---|---|---|---|---|
| `README_REFINEMENT.md` | Guide | Package overview, reading order, evidence locations, rerun commands | Supporting | Frozen (historical record) | Introduces all refinement files | Orientation |
| `GRAYBENCH_REFINEMENT_DECISION_LOG.md` | Decision record | R-001…R-022, experiment-set records (AUDIT6, EST-2, AUD-1, EST-2b), deviations 1–4 | **Authoritative** (decision records, level 2) | Frozen, append-only | Continues D-001…D-020 (`16_…`); amendments carry its changes | Before any change touching a decision; precedence (R-001) |
| `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | Research / audit | Audit findings A–H with evidence, measurements, threat table T1–T19 (§5), metric catalog (§8), EG doc check (§9), before/after (§13), frozen list (§14), sources | Supporting evidence (binding only via R-/amendments; §8 catalog is the spec via R-021) | Frozen (historical record) | Source for R-001…R-022 and all amendments | Evidence and rationale; §8, §9, §14 |
| `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md` | Implementation plan | P0-1…P3-3 with problem, change, acceptance, verify; do-not-implement list; sequence; milestone exit criteria | Supporting (plan) | Frozen (historical record) | Implements report findings; references test IDs | Planning a task; acceptance per item |
| `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` | Acceptance criteria | AT-U, AT-S, AT-I, AT-K, AT-R, AT-O, AT-X, AT-P with pass criteria, gate and status; research gates | Supporting, but pass criteria and gate thresholds are frozen (report §14 item 11) | Frozen; status values change only with real executed evidence, via an appended record | Referenced by amendments and action plan | Defining or checking "done" |
| `GRAYBENCH_UPDATED_RISK_REGISTER.md` | Risk | RR-01…RR-30 scored, re-assessed and closed risks | Supporting | Frozen (historical record) | Extends `09_…` and `architecture.md` §15 | Risk review |
| `GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md` | Product strategy | Target customer, alternatives, Stages 1–3, deployment, friction, roles, claims evidence, what not to promise | Supporting (no customer evidence: `CUST` not reached) | Frozen (historical record) | Refines `13_…`; R-017 | Any product or external claim |

### Evidence — `evidence/` (frozen, read-only; level 4 in R-001)

AUDIT6 stamp check on 2026-11-30: all 9 hashes in `AUDIT6_STAMP.json` and `AUDIT6_ADD1_STAMP.json` match. The scripts
import `../frozen` and `../gb5` (`common6.py`), which are missing, so **nothing here can be rerun yet**; the result files are
the outputs recorded on 29 Nov 2026.

| Path | Category | Purpose | Relationships | Usage |
|---|---|---|---|---|
| `evidence/audit6/PREREG_AUDIT6.md`, `PREREG_AUDIT6_ADD1.md` | Pre-registration | Hypotheses and metrics for AUDIT6 tests, EST-2, AUD-1 (first) and EST-2b (addendum) | Stamped by the two JSON files; decision log experiment-set records | Interpreting any audit number |
| `evidence/audit6/AUDIT6_STAMP.json`, `AUDIT6_ADD1_STAMP.json` | Freeze record | SHA-256 of pre-registrations and scripts, written before runs (13:18:10 / 13:23:43 IST); also hashes of `PREREG5_STAMP.json` and `FREEZE5_MANIFEST.json` | Proves scripts predate results | Integrity checks |
| `evidence/audit6/est2.py`, `est2b.py`, `aud1.py` | Experiment code | EST-2, EST-2b, AUD-1 | Report §3 A-1, A-2, A-5 | Reference only |
| `evidence/audit6/c3cg2_1_candidate.py` | Reference code | `C3CG2_1` = C3-CG2 + share re-base (R-004); golden-vector source for M0.3 | `AMENDMENT_ai-workflow-rules.md` P03 | Before M0.3 / Go core work |
| `evidence/audit6/common6.py`, `check_candidate_parity.py`, `analyze_*.py` | Support / analysis | Path setup; parity check; analysis written after stamps (deviation 3) | Need `../frozen`, `../gb5` | Reference only |
| `evidence/audit6/tests/test_audit6.py` | Tests | 10 audit tests incl. strict XFAIL for finding A-3 and frozen-hash check | AT-U02, AT-U06–U08, AT-S01 | Reference only |
| `evidence/audit6/results/` (20 files) | Raw results | CSVs/logs of EST-2, EST-2b, AUD-1, `calib_existing.csv`; recorded outputs `pytest_audit6.txt` (9 passed, 1 xfailed), `pytest_gb5_regression.txt` (11 passed), `candidate_parity.txt` (36/36 identical) | Numbers quoted in report §2–§4 | Verifying any audit figure |
| `evidence/gobench/` (`go.mod`, `core_test.go`, `latency_test.go`, `bench.txt`, `latency.txt`) | Benchmark | Go re-implementation of the decision arithmetic only (not product code) and its latency results | AT-U04, AT-U13; report §7 | Performance discussions |

## 2. Referenced or related material NOT in this folder (search of 2026-11-30)

Searched read-only: `~/Desktop`, `~/Downloads`, `~/Documents`, iCloud Drive and other folders under the home directory
(exact list in the git-ignored `LOCAL_PATHS.md`), and the listings of every ZIP/TAR archive found there.

| Item | Found? | Location / note |
|---|---|---|
| `00_GRAYBENCH_FINAL_DECISION.md`, final package `01_…`–`16_…` | No | Not on disk, not in any archive. The `00_…`–`19_…` files in two unrelated local projects (paths in `LOCAL_PATHS.md`) are a different design set (HAProxy, patent docs) — **not** GrayBench |
| Six source-of-truth files | No | Same-named files exist in a blank template folder and in three unrelated local projects (paths in `LOCAL_PATHS.md`) — none mention GrayBench; not GrayBench |
| `DECISION_AND_EVIDENCE.md`, FIXATIONS, `exp/results3`, `exp/results4` | No | — |
| `gb5/` (PREREG5, FREEZE5, `c3cg2.py`, `simx.py`, `tuned5.json`, `results/conf.csv`) | No | Only its manifest hashes are known (`AUDIT6_STAMP.json`; partial prefixes in the `.docx` Appendix B) |
| `frozen/gripsim2/` | No (as such) | See CAPS-LB row |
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
| 6 | Amendment location: README and zip use `amendments/`; this workspace keeps them at the root | Known, accepted difference (user decision 2026-11-30); contents identical to the zip |
| 7 | Parity extension to 540 rows: AT-S02 says "in M0.2"; `AMENDMENT_ai-workflow-rules.md` puts it in P03 (M0.3); action plan P1-1 says M0.2, milestone M0 | UNRESOLVED minor milestone wording; both are inside M0 |
| 8 | Envoy Gateway version: architecture pins v1.9.x; docs showed v1.10.0 on 29 Nov | Open by design: pin at M1.1, re-verify report §9 (RR-22) |
| 9 | Pod-noise false-accusation rate 26.6 (EST-2) vs 29.0 (EST-2b "frozen" row); cell noise 4.57 vs 5.02 | Not a conflict: different experiment sets. Cite the set with every number |
| 10 | P1-7 verify `grep -l "Amendment 2026-11-29" *.md` → 6 assumes the six source files | Run it where the source files live |
| 11 | Whether the six amendments were appended (Step 0 exit criterion) | UNKNOWN |
| 12 | Path naming: README/report use `evidence/audit6` and `gb5/`, `frozen/` next to `audit6/`; `AMENDMENT_ai-workflow-rules.md` uses `sim/gb5/`, `sim/audit6/` | UNRESOLVED; the `sim/` layout is an M0.2 implementation task, not done |
