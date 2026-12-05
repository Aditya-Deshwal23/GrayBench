# GrayBench — project file index (v2, 2026-12-03)

v1 created 2026-11-30 (refinement package import), updated in R1–R4; regenerated as v2 in R5 (2026-12-03). v1 is in git
history (`git show a37b4dd:PROJECT_FILE_INDEX.md`). Repository: branch `main`, remote `origin` =
https://github.com/Aditya-Deshwal23/GrayBench (public; first push 2026-11-30, commit `c77f958`). Push policy:
`CLAUDE.md` §2 rule 1 (D-022). Local-only, git-ignored: `LOCAL_PATHS.md`, `.claude/settings.local.json`, `.venv/`,
`.tools/`, `bin/`, `.graybench-data/` (run-data staging area, P-M1.1).

**Columns.** *Authority* = brief §A1 level: **L1** `00` + `AMENDMENT_final-package.md`; **L2** decision records
(D-001…D-020, R-001…R-022, D-021+) and dated amendment blocks; **L3** `architecture.md`, `project-overview.md` as amended;
**L4** frozen specifications and evidence; **L5** history; **Domain** binding in its own domain, yields to L1–L3
(`code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md`, final package 01–15);
**Supporting** explains and plans, never overrides a decision; **Procedural** agent/context files (no authority: sources
win); **Code** own code and configuration. *Status*: **frozen** (hash-checked; never change) · **read-only** (never
edit; dated addenda only where a prompt says so) · **append-only** · **editable** · **generated**.
Coverage: every tracked file outside `sim/frozen/` and `sim/gb5/` is named below; those trees and the large data folders
are one row each with a file count and their manifest.

## 1. Map of tracked files

### 1.1 Agent and context files (root, `.github/`, `docs/agent/`)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `CLAUDE.md` | Session rules | Permanent instructions v2: status, standing rules (push = D-022), map, R-001, frozen list, procedure, verification | Procedural | editable (on user request) | supersedes v1 (2026-11-30); derived from library Appendix A | every session, first |
| `AGENTS.md` | Session rules | 5-line entry point for any agent | Procedural | editable | derived from library Appendix B | non-Claude agents, first |
| `.github/copilot-instructions.md` | Agent rules | Copilot project instructions: `ai-workflow-rules.md` §5 block (exact) + workspace rules (D-037) | Procedural | editable | derived from ai-workflow §5 and D-037 | Copilot sessions |
| `.github/instructions/{go,python,web,workflow}.instructions.md` | Agent rules | Path-scoped Go, Python, web, and repository-wide workflow rules (`**/*.go`; `{runner,sim/golden,console/api}/**/*.py`; `console/web/**`; `**`) | Procedural | editable | condensed from code-standards, ui-context, and brief §W; sources win | editing code or performing repository tasks |
| `.github/workflows/ci.yml` | CI | GitHub Actions on push and PR (ubuntu-24.04): checkout, Go from `go.mod`, Python 3.13.18, `.venv`, `tools/install.sh`, `make check`, `make sim-test`; actions pinned by commit SHA; no secrets | Code | editable | pins in `deploy/VERSIONS.md`; brief §R6 | CI failures, adding a CI step |
| `.github/workflows/sim-parity.yml` | CI | Job `sim-parity` (ubuntu-24.04): `make sim-parity JOBS=4`, prints the result header and every row not bit-identical; on `workflow_dispatch` and on pushes touching `sim/**` or `tools/sim/**`; same pinned actions as ci.yml; no secrets (P-M0.3) | Code | editable | pins in `deploy/VERSIONS.md`; AT-S02; §3 row 23 | linux/amd64 parity evidence |
| `PROJECT_FILE_INDEX.md` | Index | This map: authority, status, relationships, conflicts | Procedural | editable (keep current) | indexes every file | finding the right document |
| `README.md` | Entry point | Project one-liner, status, session start, folders, make targets, versions, rules | Procedural | editable (keep current) | summarises `CLAUDE.md`, `deploy/VERSIONS.md` | humans, first |
| `docs/agent/GRAYBENCH_AGENT_BRIEF.md` | Digest | Brief: §0 start, §W protocol, §A authority, §F frozen, §S/§C/§E/§G/§R/§U design and plan digests | Procedural (not an authority) | editable; keep accurate | derived from all sources; sources win | every session (§0, §W), then per §0.3 |
| `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md` | Prompts | S0–S3 session prompts, Phase R, P-M0.2…P-M14 task prompts, Appendices A, B | Procedural | editable | uses the brief | choosing and pasting the next task |
| `docs/agent/HANDOFF.md` | Session log | One entry per session, newest first | Procedural | append-only (D-026) | — | session start (newest entry) and end |

### 1.2 Six source-of-truth files (root, 28 Nov 2026 + Amendment 2026-11-29-R1, appended in R2)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `project-overview.md` | Source of truth | Problem, scope, claims, evidence levels | L3 (as amended) | append-only | amended-by its 2026-11-29-R1 block (= `AMENDMENT_project-overview.md`) | framing, claims |
| `architecture.md` | Source of truth | Components, classes (§4), receipt (§5), algorithm, integration, faults (§10) | L3 (as amended) | append-only | amended-by its block A1–A11 (= `AMENDMENT_architecture.md`) | any design work |
| `code-standards.md` | Source of truth | Stack, layout, commands, coding, testing, data rules | Domain | append-only | amended-by 2026-11-29-R1 and 2026-12-03-W1 (layout, D-023/D-025); §1 Python superseded by D-024 | writing or reviewing code |
| `progress-tracker.md` | Source of truth | Status, tasks (§2), gates, kill rules; decision-log continuation (D-012…D-020, R-rows, D-021…D-030); Appendix AT (58 tests); Status log (D-029) | Domain; continuation rows = L2 | append-only; first 14 527 bytes (header–§10) frozen by prefix check; task status = appended Status log (D-029); Appendix AT status in place (D-026) | amended-by its block | status, decisions, acceptance tests |
| `ai-workflow-rules.md` | Source of truth | Agent rules, Copilot setup (§5), prompts P01–P31 | Domain | append-only | amended-by its block (read "C3-CG" as C3-CG2.1) | before implementation prompts |
| `ui-context.md` | Source of truth | Console UX, states, API, charts | Domain | append-only | amended-by its block | console work |

### 1.3 Build and configuration (root)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `Makefile` | Build | Targets of brief §R4 (D-025): tools, build, test, lint, fmt, golden (regenerate + compare the C3-CG2.1 vectors; Go parity from P-M6.2), verify-frozen, sim-test (+ repro cell, golden tests), sim-parity (slow), check, kind-up/down, it, images (P-M1.6: build loadgen on the pinned distroless/static base, load into kind, write `bin/image/<name>.ref`; svc since P-M1.3), deploy-testbed (P-M1.3: images + `tools/deploy-testbed.sh`); lint also runs `helm lint` / `helm template` of the testbed profile and checks that profile=product refuses to render | Code | editable | implements code-standards §3 (as amended) | any build or check |
| `go.mod`, `go.sum` | Build | Go module `graybench`, Go 1.27.3; first dependency go.yaml.in/yaml/v3 v3.0.6 and `go.sum` (P-M1.2, D-034, D-030); test-only pgregory.net/rapid v1.3.0 (P-M1.6, user-approved 2026-12-03); github.com/jackc/pgx/v5 v5.13.0 + indirect puddle, pgpassfile, pgservicefile, x/text, x/sync (P-M1.3) | Code | editable | pins in `deploy/VERSIONS.md` | Go work |
| `pyproject.toml`, `.python-version` | Build | Runner package, console script `graybench`, ruff/mypy config; Python 3.13.18 (D-024); runtime dependencies PyYAML 6.0.4, jsonschema 4.26.0 (P-M1.2, D-034) | Code | editable | `deploy/VERSIONS.md` | Python work |
| `.golangci.yml` | Lint | golangci-lint v2 config; excludes `sim/` and `docs/` | Code | editable | — | lint issues |
| `.gitignore` | Config | Ignores build output, tools, venv, caches, raw run data (except each run manifest), the run-data staging area `/.graybench-data/` (P-M1.1), `LOCAL_PATHS.md`, `.claude/settings.local.json` | Code | editable | push rule (D-022) | before committing |

### 1.4 Go code

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `cmd/picker/main.go`, `cmd/picker/main_test.go` | Code | Skeleton command (prints "skeleton, not implemented") + one banner test | Code | editable | layout D-023 (`cmd/picker` new in R3) | P-M5.1 |
| `cmd/svc/main.go`, `cmd/svc/main_test.go` | Code | svc command: validated flags including `--feedback=off\|header\|log\|both`, `--data-dir`, and `GRAYBENCH_RUN_ID`; unknown flags and flags of the other role are errors; log modes require a run ID and data directory (`UNIT`) | Code | editable | `internal/svc`; Helm chart args; D-035 | P-M1.5 |
| `cmd/loadgen/main.go`, `cmd/loadgen/main_test.go` | Code | loadgen command (P-M1.6): flags `-spec`, `-version`; wiring only; exit 0 / 1 error / 2 usage / 3 cancelled; end-to-end test against an in-process server (`UNIT`) | Code | editable | `internal/loadgen` | P-M2.1 (runner) |
| `internal/feedback/{clock,receipt,headers}.go`, tests, `clock_ast_test.go` | Code | Pure typed clocks, receipt v2 type/encoder/test parser, `PlausibleService`, header names, and AT-U09 AST checker for non-test `cmd/**` + `internal/**` (`UNIT`); middleware moved to `internal/svc` in P-M1.4 | Code | editable | code-standards §4; D-038 | P-M6.1 |
| `internal/{c3cg,prequal,picker,faultd}/doc.go` and `internal/faultd/{faultd,admin}.go` | Code | Package comments plus P-M1.5 six-fault implementations and authenticated loopback admin/run-switch API; test-only fakes cover pool, lock, cache, cgroup, Toxiproxy and clock | Code | editable | D-023, D-025, D-027 | P-M1.5 and later runner orchestration |
| `internal/feedback/headers.go`, `internal/feedback/headers_test.go` | Code | Canonical header names (`x-graybench-pod`, `x-graybench-class`, `x-gateway-destination-endpoint`) and `EarlyRemovedRequestHeaders`, the list the ClientTrafficPolicy removes before routing (A7); Go dump for the cross-language test (P-M1.3, `UNIT`) | Code | editable (add new x-graybench-* names here and in the Python mirror) | mirror `runner/graybench_runner/headers.py`; `runner/tests/test_headers_xlang.py` | any new internal header |
| `internal/svc/{doc,work,cache,admission,store,service,depstub,clock,feedback_mode,middleware,receipt_log}.go` and tests | Code | svc backend (P-M1.3) plus P-M1.4 receipt middleware, typed pod clock, header/log/both modes, and bounded async receipt JSONL logger; log drops/status and errors exposed; fake-backed tests (`UNIT`) | Code | editable | `cmd/svc`; Helm testbed profile; D-038 | P-M1.5 |
| `internal/classes/{doc,classes,validate,yamltree,jcs}.go`, `internal/classes/{classes,jcs,xlang}_test.go` | Code | Class table (P-M1.2): `Load`/`Parse` (restricted YAML → schema-mirroring rules + extra rules), `(*Table).Classify` (method + path, query ignored), `(*Table).Hash` (SHA-256 of RFC 8785 JCS), `SchemaVersion`; table tests per rule, fixtures, 50 pairs, schema mirror, JCS cases, fuzz targets, cross-language dump (`UNIT`) | Code | editable | D-034; `deploy/classes.yaml`, `deploy/classes.schema.json`; Python twin `runner/graybench_runner/classes.py` | anything that reads the class table (svc, picker, loadgen, P-M1.3 routes) |
| `internal/loadgen/{doc,spec,stream,zipf,schedule,clock,httpclient,sender,record,summary}.go`, tests | Code | Open-loop load generator with typed clock alias, no retries, explicit deadlines, `requests.jsonl.gz`, and `loadgen_summary.json`; response records now include `feedback_header` for receipt leak checks (`UNIT`) | Code | editable | `deploy/classes.yaml` (D-034); brief §E9 | P-M2.1 |
| `internal/classes/testdata/` (`valid.yaml`, 11 `invalid_*.yaml`, `hash_golden.txt`, `classify_pairs.tsv`, `jcs_cases.yaml`, `jcs_expected.tsv`) | Test fixtures | Shared by the Go and Python loaders and the cross-language test: valid table (= deploy table, other layout), one invalid file per rule group, the golden table hash, 50 (method, path) pairs with expected class, 58 RFC 8785 / restricted-YAML edge cases with expected output (computed with Node.js) | Code | editable (golden hash changes only with a new class-table D-row) | D-034 | changing the loaders or the table |

### 1.5 Python runner

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `runner/graybench_runner/{__init__,__main__,cli}.py` | Code | Package, `python -m graybench_runner`; CLI: `routes render` (P-M1.3), `freeze`, `run`, `report`, `seeds check|allocate` (P-M2.1); remaining task commands are stubs (exit 2) | Code | editable | D-025; brief §R4 | runner commands |
| `runner/graybench_runner/{routes,headers}.py` | Code | `graybench routes render` (P-M1.3): one HTTPRoute per class (Exact path + method, `timeouts.request` = route_timeout_ms, backendRef svc:8080, class-hash annotation) + the early-header-removal ClientTrafficPolicy; `headers.py` mirrors `internal/feedback/headers.go` (`UNIT`) | Code | editable | fields checked in `deploy/EG_V1_9_4_DOC_CHECK.md` §3; golden `runner/tests/testdata/routes_golden.yaml` | route changes |
| `runner/tests/test_routes.py`, `runner/tests/test_headers_xlang.py`, `runner/tests/testdata/routes_golden.yaml` | Tests | Golden rendered YAML, per-class route fields, header policy, CLI; Go/Python header lists equal (runs the Go dump) | Code | editable (regenerate the golden only on an intended change) | `routes.py`, `headers.go` | `make test` |
| `runner/graybench_runner/{classes,jcs,strict_yaml}.py` | Code | Class table loader (P-M1.2): `load`, `parse`, `classify`, `table_hash`, `SCHEMA_VERSION`; validation with `deploy/classes.schema.json` (jsonschema) + extra rules; RFC 8785 canonical JSON; restricted YAML from PyYAML parser events (`UNIT`) | Code | editable | D-034; Go twin `internal/classes` | runner work that reads the class table |
| `runner/tests/{__init__,test_skeleton}.py` | Tests | One skeleton test | Code | editable | — | `make test` |
| `runner/tests/test_classes.py`, `runner/tests/test_classes_xlang.py` | Tests | Python class-table tests (fixtures, one test per rule, 50 pairs, JCS cases, hypothesis properties) and the cross-language test (runs the Go dump with `go test`, compares pairs, hashes and JCS output) | Code | editable | `internal/classes/testdata/` | `make test` |
| `runner/tests/test_loadgen_zipf_xlang.py` | Tests | Python reference for the loadgen Zipf (P-M1.6): runs the Go dump (`TestZipfXLangDump`), compares CDF (exact for s 0 and 1.0) and 20 000 indices per case, and checks the analytic pmf | Code | editable | `internal/loadgen/zipf.go` | `make test` |
| `runner/graybench_runner/{spec,seeds,kube,freeze,faults}.py` | Code | P-M2.1 experiment validation and seed registry; bounded kubectl/port-forward access; freeze snapshots; typed faultd admin client and run orchestration support | Code | editable | D-038; `experiments/SEED_REGISTRY.md`; `deploy/testbed/templates/loadgen-job.yaml` | experiment spec, freeze, or Kubernetes access |
| `runner/graybench_runner/{orchestrate,backend,backend_base,backend_admin,backend_jobs,backend_resources}.py` | Code | P-M2.1 deterministic resumable runs and Kubernetes backend: baseline checks, idle/run switching, loadgen jobs, fault timing/cleanup, rollback and own-run collection | Code | editable | `runner/graybench_runner/kube.py`; `internal/faultd/admin.go`; D-038 | runner lifecycle or backend changes |
| `runner/graybench_runner/{collect,report}.py` | Code | P-M2.1 per-run counts/latency summaries, deterministic gzip, B0 request-table conversion, file manifest hashes and report generation | Code | editable | B0 preregistration §8; `runner/graybench_runner/analysis.py` | collection or report changes |
| `runner/graybench_runner/{analysis,stats}.py` | Code | P-M2.2 pure per-run metrics and statistical helpers; R-016 z-based confirmatory seed count plus separately named GB5 t-refined reference helper; no file I/O or clock reads (`UNIT`) | Code | editable | architecture §9; 07 §§6–7; R-016 | runner analysis or statistics |
| `runner/tests/{test_spec,test_seeds,test_kube,test_freeze,test_faults,test_orchestrate,test_backend,test_collect,test_report,test_cli_p_m2_1}.py` | Tests | P-M2.1 validation, deterministic freeze, kube wrapper, fake-backend lifecycle/resume, baseline/run-switch/fault alignment/cleanup, collection, report and CLI regressions | Tests | editable | matching `graybench_runner` modules | runner changes |
| `runner/tests/{test_analysis,test_statistics,test_golden_gate4,test_golden_gate5}.py` | Tests | P-M2.2 metric/statistics tests, 1 000-trial t-interval coverage, and golden reproduction of stored Gate 4/5 results | Tests | editable | `analysis.py`, `stats.py`; frozen result CSV/JSON inputs | runner analysis or statistics |
| `runner/graybench_runner/replay_adapter.py` | Code | P-M2.3a: the only runner module that imports `sim/` (path setup of `sim/audit6/common6.py`, `sys.dont_write_bytecode`); frozen `Cells`/`infer` and C3-CG2 constants read from the reference code; the est2 per-tick accusation loop (z 1.645, ln 1.5, 2 fresh ticks, shared-failure guard) | Code | editable | `sim/audit6/est2.py`; `sim/gb5/c3cg2.py`, `prereg5_config.py`; `sim/frozen/gripsim2/estimators.py` (all read-only) | replay or anything that touches frozen code |
| `runner/graybench_runner/{runjoin,calibrate,replay,noise}.py` | Code | P-M2.3a AT-R03/R04 tooling: receipt ↔ loadgen join by `lid` on the loadgen clock with unmatched counts; calibration (frozen `model.calibrate()` procedure) from B0 calibration runs only (seeds 90200–90204); `graybench replay` → `replay_false_accusations.csv`, `slow_noise.csv`, `summary.json`, `calibration.json` | Code | editable | architecture §6.1–6.2, A3, A10; action plan P0-3; report §3 A-2; R-009; D-027 (prereg §13.7); D-038 | AT-R03/R04 analysis of B0 A/A runs |
| `runner/graybench_runner/{replay_synth,replay_selftest}.py` | Code | P-M2.3a `graybench replay --selftest` (`SIM`): est2-equivalent synthetic streams in the real record schemas; OU noise recovery, EST-2 reproduction, fitted-calibration variant | Code | editable | `sim/audit6/est2.py`, `results/est2_{summary,healthy}.csv` (read-only); seeds 91500–91599 | re-validating the replay tooling |
| `runner/tests/{test_replay_adapter,test_runjoin,test_calibrate,test_replay,test_noise,test_replay_synth,test_replay_selftest}.py` | Tests | P-M2.3a: adapter parity with `est2.run_healthy` (identical counts), join/unmatched/ordering, frozen `cal.pkl` reproduction (1e-9), outputs byte-identical, noise arithmetic and dense-cell recovery, generator equal to `est2.receipts` for all 11 conditions | Tests | editable | matching `graybench_runner` modules | replay tooling changes |

### 1.6 deploy

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `deploy/VERSIONS.md` | Pins | Every pinned version with source, checksums, `.venv` package set | Code (authoritative for pins) | editable (on user instruction) | brief §R5 | adding or checking a version |
| `deploy/kind/cluster.yaml` | Testbed | kind cluster **template** (P-M1.1): 1 control plane + 2 workers (node count a placeholder); pinned node image; both workers mount the host run-data folder at `/graybench-data` via `extraMounts`, with a hostPath placeholder that `tools/kind-up.sh` renders (kind needs an absolute path) | Code | editable | rendered by `tools/kind-up.sh`; `deploy/TESTBED.md` §3.1 | P-M1.1, testbed changes |
| `deploy/testbed/{00-namespace,10-gateway}.yaml` | Testbed | Namespace; EnvoyProxy (P-M1.1: **2 Envoy replicas**, requests = limits 1 CPU / 512Mi + shutdown-manager 100m / 128Mi via patch, spread over both workers, `concurrency: 1`), GatewayClass, Gateway. `20-postgres.yaml` moved into the Helm chart and `30-toxiproxy.yaml` removed in P-M1.3 (W9: sidecar per svc pod) | Code | editable | applied by `tools/kind-up.sh`; settings in `deploy/TESTBED.md` §3 | P-M1.1 |
| `deploy/helm/graybench/` (`Chart.yaml`, values, templates, migration files) | Testbed chart | Testbed svc/depstub/Postgres chart; svc feedback defaults to quoted `off`, accepts receipt modes and run ID; `/graybench-data` hostPath appears only in testbed profile; product refuses to render until P-M7.5 | Code (values: testbed settings) | editable | `tools/deploy-testbed.sh`; `deploy/TESTBED.md` §8 | M1.4; P-M7.5 |
| `deploy/testbed/templates/loadgen-job.yaml`, `deploy/images/go-static.Dockerfile` | Testbed | loadgen Job template with `__PLACEHOLDERS__` filled by the runner / IT (not applied by `kind-up.sh`: subfolder); Dockerfile for static Go binaries on the pinned distroless/static-debian13 nonroot base (P-M1.6) | Code | editable | `deploy/TESTBED.md` §7; `deploy/VERSIONS.md` "M1.6" | P-M1.6, P-M2.1, svc/picker images later |
| `deploy/classes.yaml`, `deploy/classes.schema.json` | Config + schema | Class table v1 (4 classes; values from architecture §4 + D-027, probe templates per D-034; hash `232d0370…0f75c8f63`) and its JSON Schema 2020-12 (`additionalProperties: false` at every level) | Code (values: D-034) | editable only through a new class-table D-row | brief §S3; loaders `internal/classes`, `runner/graybench_runner/classes.py`; routes P-M1.3 | anything per class |
| `deploy/TESTBED.md` | Testbed record | Machine/C1 record; §§7–8 loadgen and svc profile, calibration/ceiling runs, P-M1.3 healthy IT, and P-M1.4 receipt log + healthy IT results (`K8S`, §8.7); §8.9 2026-12-05 baseline stability (recorded late); §9 P-M1.7 stabilisation (instrumentation, Phase 2 attribution, CPU budget v2 D-039, calibration v2 D-040, ceiling D-041, Phase 4 not accepted) | Evidence record | editable (new sections per host or task) | `deploy/VERSIONS.md`; brief §S2; seed registry | testbed evidence |
| `deploy/EG_V1_9_4_DOC_CHECK.md` | Doc check (`SRC`) | Refinement report §9 (15 rows) and the 5-item P2 checklist re-checked against EG v1.9 docs / API reference and Envoy v1.39.6 docs (amendment P05), with quotes, access date, status, CRD v1.9.4 presence; none DIFFERENT. §3 (P-M1.3): the fields of the generated HTTPRoutes and ClientTrafficPolicy (G1–G8) | Supporting (documentation evidence) | editable (re-check on a version change) | report §9; AT-I01…I11 (Gate C0); §3 row 27 | Gate C0 planning (P-M5.x) |

### 1.7 experiments

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `experiments/README.md` | Guide | Folder layout and data formats | Procedural | editable | brief §E9 | creating an experiment |
| `experiments/SEED_REGISTRY.md` | Registry | Every seed range (brief §F6 + B0 blocks) | L4 for frozen sets | append-only | brief §F6 | before using any seed |
| `experiments/smoke/{experiment.yaml,analysis.json,analyze_smoke.py}` | Experiment inputs + analysis | P-M2.1 kind functional smoke (healthy and F-CPU, seed 91200); development-host validation only, not a measured result | Code | editable | D-042; seed block 91200–91299; runner P-M2.1 | runner smoke checks |
| `experiments/b0-realism/prereg.md` | Pre-registration | Gate B0 DRAFT, Revision 5 (D-027) + R5 addendum §13.13 (F-POOL read-spill expectation) | Domain (criterion frozen, quoted from the matrix) | editable while DRAFT; append-only after the final freeze | stamped by `FREEZE-B0-DRAFT.json`; values in `B0-CONFIG.json` | any B0 work |
| `experiments/b0-realism/B0-CONFIG.json` | Config | Machine-readable B0 values (revision 5; `R_B0_rps`, `target_pods` null) | Domain | editable while DRAFT | prereg §13 | B0 analysis |
| `experiments/b0-realism/analyze_b0.py` | Analysis | Stdlib B0 analysis; refuses SYNTHETIC input without a flag and the incomplete real config | Code | editable while DRAFT | tested by `tests/` | B0 analysis |
| `experiments/b0-realism/tests/{__init__,test_analyze_b0,make_fixtures}.py`, `experiments/b0-realism/tests/fixtures/{synthetic_pass,synthetic_fail_two_of_five,synthetic_aa_shifted}.csv`, `experiments/b0-realism/tests/fixtures/test_config.json` | Tests | 22 unit tests; SYNTHETIC (fake) fixtures, regenerated byte-identically by `make_fixtures.py` | Code | editable while DRAFT | — | `make test` (fixtures are never results) |
| `experiments/b0-realism/FREEZE-B0-DRAFT.json` | Freeze record | SHA-256 of the 10 B0 files; draft stamp, revision 6 (R5: prereg.md hash only) | L4 (draft) | regenerated only on a recorded revision | stamps the files above | after any change to a stamped file |

### 1.8 tools

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `tools/install.sh` | Tooling | Pinned golangci-lint, ruff, kind, kubectl, helm (darwin/arm64, linux/amd64; selected by `uname`, others refused) into `.tools/bin`, SHA-256 checked | Code | editable (pins on user instruction) | `deploy/VERSIONS.md` | `make tools` |
| `tools/kind-up.sh`, `tools/kind-down.sh` | Tooling | Idempotent testbed bring-up / tear-down; generates the Postgres Secret once (keys password + dsn since P-M1.3); applies only namespace + Gateway (workloads: `make deploy-testbed`). kind-up (P-M1.1) creates `.graybench-data`, renders the cluster template into a temporary file, refuses an existing cluster without the run-data mount ("recreate: make kind-down && make kind-up"), and waits for the Envoy Deployment rollout; kind-down never touches `.graybench-data` | Code | editable | `deploy/`; `deploy/TESTBED.md` | `make kind-up` / `kind-down` |
| `tools/it/test_kind_up.sh` | Tests (IT, `K8S`) | `make it TEST=kind_up` (P-M1.1): Gateway Programmed; 2 Envoy pods Ready on 2 workers; Envoy Deployment settings read back vs EnvoyProxy (QoS Guaranteed); every image digest vs `deploy/VERSIONS.md` (own images `graybench/<name>` vs `bin/image/<name>.ref` tag and node repo digest, P-M1.3); kind node image; run-data write as UID 0 and 65532 per worker, read on the host; cleanup. Last line "IT kind_up: PASS\|FAIL …" | Code | editable | `deploy/VERSIONS.md` (read only); `deploy/TESTBED.md` | after `make kind-up`; local only (D-031: no CI job) |
| `tools/deploy-testbed.sh` | Tooling | `make deploy-testbed` (P-M1.3): ensures Secret `postgres-auth` (password + dsn), deletes pre-P-M1.3 non-Helm postgres/toxiproxy objects once, `helm upgrade --install` (testbed profile, `--set-file classesYaml`, image from `bin/image/svc.ref`), prints the migration log, applies `graybench routes render` and waits for Accepted / ResolvedRefs | Code | editable | Helm chart; `routes.py` | after `make kind-up` |
| `tools/it/test_svc_healthy.sh`, `tools/it/svc_healthy_report.py` | Tests (IT, `K8S`) | `make it TEST=svc_healthy` (P-M1.3): 5 svc pods Ready (svc + sidecar, Guaranteed, spread, image), loadgen Job through both Envoy pods at **80 req/s** for 60 s (D-036; seed 69011), rate vs the scheduled count, per-class p50/p99 vs SLO, 0 non-2xx, 100 % `x-graybench-pod` naming current pods, per-pod CPU and CFS throttling, predicted svc CPU at 300 req/s. `SVC_IT_MODE=calibration` + seed/rate/duration overrides for the calibration runs (`.graybench-data/calibration/svc/`) | Code | editable | `deploy/TESTBED.md` §8; D-035, D-036 | after `make deploy-testbed`; local only (D-031) |
| `tools/it/test_receipts_log.sh`, `tools/it/receipts_log_report.py` | Tests (IT, `K8S`) | P-M1.4 receipt logging: seed 91120, 80 req/s × 60 s, joins by `lid`, checks join/plausibility thresholds, client header leak count, per-pod drop/error counters, and restores feedback off | Code | editable | brief §S4/§E9; `deploy/TESTBED.md` §8.7; D-038 | after `make deploy-testbed`; local only (D-031) |
| `tools/it/test_loadgen_rate.sh` | Tests (IT, `K8S`) | `make it TEST=loadgen_rate` (P-M1.6): discovers the 2 Envoy pod IPs + targetPort, runs the loadgen Job at 1 000 req/s for 60 s (seed 69010, shares 0.5/0.5), checks Job complete + QoS Guaranteed + image identity, achieved rate within 2 %, dropped 0, one JSONL line per arrival; prints per-gateway rates. Last line "IT loadgen_rate: PASS\|FAIL …" | Code | editable | `deploy/testbed/templates/loadgen-job.yaml`; `bin/image/loadgen.ref` | after `make kind-up` and `make images`; local only (D-031) |
| `tools/it/stall_sampler.py`, `tools/it/stall_timeline.py`, `tools/it/stall_series_report.py`, `tools/it/stability_series.sh` | Tests (IT tooling, `K8S`; report-only) | P-M1.7 stall instrumentation: background 1 s sampler (VM PSI, `/proc/stat`, pod-cgroup `cpu.stat`/`cpu.pressure`, docker stats, macOS load, Postgres checkpointer/activity; explicit timeouts; started and stopped by `test_svc_healthy.sh`, `SVC_IT_SAMPLER=on\|off`); per-run `timeline.json` (1 s bins, stall episodes, co-occurrence indicators, VM-clock alignment only); series report with the primary attribution rule (user decision 2026-12-05) and the rule as originally written; series runner asserting `items` = 200 000 before each run. Never changes PASS/FAIL | Code | editable | `tools/it/test_svc_healthy.sh` (also the quiet-machine guard: caffeinate, AC power); `deploy/TESTBED.md` §9; seed block 91300–91399 | local only; raw output in `.graybench-data/stability/` (git-ignored) |
| `tools/it/loadgen_record_keys.json` | Tests (IT schema) | The one loadgen `requests.jsonl.gz` key list (brief §E9 + Amendment 2026-12-04-W5, incl. `feedback_header`), read by the `loadgen_rate` records check and the `receipts_log` report's `record_keys` check; pinned to `loadgen.RecordFields` by `TestRecordFieldsMatchITSchema` (P-M1.7b) | Code | editable (with `internal/loadgen/record.go`) | `tools/it/test_loadgen_rate.sh`, `tools/it/receipts_log_report.py`, `internal/loadgen/record_test.go` | changing the loadgen record schema |
| `tools/it/stall_sampler.py` (v2), `tools/it/observer_effect_report.py`, `tools/it/tests/test_stall_timeline.py`, `tools/it/tests/fixtures/` | Tests (IT tooling, `K8S`; report-only; unit tests `UNIT`) | P-M1.7b: sampler v2 = one long-lived reader per kind node (pod + container cgroups, VM PSI), one psql `\watch` session, host load in-process, no host process per second (replaces v1; `stall_timeline.py` reads v2 dirs and v1 `samples.jsonl`); `stability_series.sh` arms (`off,on`) and guard retry; observer/acceptance report with the P-M1.7b decision rules; parser unit tests on committed fixtures (`make test`) | Code | editable | `deploy/TESTBED.md` §10; `tools/it/test_svc_healthy.sh` | stability series, sampler cost, stall attribution |
| `tools/git-hooks/pre-push` | Tooling | Pre-push guard: runs `make check` (`set -euo pipefail`); non-zero exit blocks the push; enabled by `git config core.hooksPath tools/git-hooks` (README) | Code | editable | push rule (D-022) | every clone, once |
| `tools/sim/parity_c3cg2_1.py` | Tooling | 540-row stored-row parity (P-M0.2): C3CG2_1 with PG options on 18 PRIMARY × seeds 72000–72029 vs `sim/gb5/results/conf.csv`; `--jobs N`; tolerance 1e-12 rel, bit-identity counted | Code | editable | imports `sim/audit6`, `sim/gb5`, `sim/frozen` read-only | `make sim-parity` |
| `tools/verify_frozen.py` | Tooling | `make verify-frozen`: PROVENANCE (186), PREREG5_STAMP 22, FREEZE5 23, FREEZE3 17, PREREG4_STAMP 15, AUDIT6 6 + 3, manifest self-hashes 2 | Code | editable | `sim/README.md` | Guide | sim/ subfolders, frozen rules, environment (D-024), how to run each suite, evidence level, parity result | Procedural | editable | describes `sim/` | orientation in sim/ |
| `sim/golden/tests/test_repro_cell.py` | Tests | P02 reproduction cell: cell2/c3caps/50003 via frozen `run3.run_one` + `frozen3.json` → np99_aff 0.595726 | Code | editable | imports `sim/frozen` read-only; AT-S01 | `make sim-test` |
| `sim/golden/results/parity_540.txt` | Result (`SIM`) | 540-row C3CG2_1 vs `conf.csv` `c3cg2_pg` parity: date, environment, cores, wall time, per-row values and ULPs | Evidence record | regenerated only by `make sim-parity` | AT-S02; brief §C4 | citing the parity |
| `sim/golden/recorder.py` | Tooling | Recording subclasses of the reference (P-M0.3): `RecC3CG2_1(C3CG2_1)` calls `super()` in every hook and records inputs/outputs; `RecSimX`/`RecSimXCounterReset` (receipt loss, window snapshots); `RecRandom` continues the policy RNG via `setstate` and logs every draw with its purpose; reference locals (ψ, lb/ub/peer/accused, occupancy terms) read with a scoped `sys.settrace` | Code | editable | imports `sim/audit6`, `sim/gb5`, `sim/frozen` read-only; `DESIGN.md` | P-M0.3, Go core P-M6.x |
| `sim/golden/generate.py` | Tooling | Golden-vector generator: 16 cases derived from `scen5.SC5` entries, seeds 91000–91069 in case order, PG + expo 1.0 (asserted = `run5.conf_arms()["c3cg2_pg"]`), two passes, equal windows ≤ 800 events, deterministic `.json.gz` (mtime 0) + `INDEX.json`; deletes only files matching the vector name pattern | Code | editable | `recorder.py`; `experiments/SEED_REGISTRY.md` | regenerating vectors |
| `sim/golden/compare.py` | Tooling | Drift check for `make golden`: same files and structure; ints, strings, states, decisions, reasons and draws exact; other floats ≤ 1e-12·max(1,\|x\|); provenance ignored; `--regenerate` uses a TemporaryDirectory | Code | editable | `generate.py`; §3 row 23 | `make golden` |
| `sim/golden/DESIGN.md` | Design (`SIM`) | One page: hooks recorded and why, where randomness is consumed, Go replay, observations (shared-failure guard never binds; cap reached, not binding; detection and recovery timing) | Procedural | editable | brief §C4; §3 row 24 | P-M6.x |
| `sim/golden/SCHEMA.md`, `sim/golden/schema_v1.json` | Contract | Golden vector schema 1: files, gzip rule, conventions, every field (human) and JSON Schema 2020-12 (machine) | Contract | editable only with a new schema version | brief §C4; `tests/test_generate.py` | Go parity tests (P-M6.2+) |
| `sim/golden/tests/test_generate.py` | Tests | Determinism (two runs byte-identical), schema + index, invariants on every vector (I1, I3–I6, probes, censoring, draw/candidate/decision consistency), the 16 case properties, comparator tolerances | Code | editable | AT-U01 inputs | `make sim-test` |
| `sim/golden/vectors/` (234 `.json.gz` + `INDEX.json`, 18.7 MB) | Evidence (`SIM`) | C3-CG2.1 golden vectors: 16 cases × 3–5 seeds, 158 331 events, 9 epoch-change vectors; per-case transitions per seed in `INDEX.json` | Evidence record | generated (only by `generate.py`; `make golden` fails on drift) | AT-U01; P-M6.2–M6.5 | Go parity |
| `sim/PROVENANCE.json` | every session and before every push |

### 1.9 sim (read-only frozen code and evidence)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `sim/frozen/` (48 files) | Frozen simulator | Research package exp/: `gripsim2/`, `caps/`, tests, PREREG3/4, FREEZE3, `results3/`, `results4/` | L4 | frozen (manifest `sim/frozen/FREEZE3_MANIFEST.json`, `sim/frozen/PREREG4_STAMP.json`, `sim/PROVENANCE.json`) | source of golden vectors (via gb5) | P-M0.2, any simulator question |
| `sim/gb5/` (46 files) | Frozen study | PREREG5, FREEZE5, `c3cg2.py`, `simx.py`, `tuned5.json`, raw results | L4 | frozen (manifest `sim/gb5/PREREG5_STAMP.json`, `sim/gb5/FREEZE5_MANIFEST.json`) | reference for C3-CG2; PREREG5 results | algorithm and parity work |
| `sim/audit6/{PREREG_AUDIT6,PREREG_AUDIT6_ADD1}.md` | Pre-registration | AUDIT6 tests, EST-2, AUD-1; addendum EST-2b | L4 | frozen | stamped by the two JSON files | interpreting any audit number |
| `sim/audit6/{AUDIT6_STAMP,AUDIT6_ADD1_STAMP}.json` | Freeze record | SHA-256 of preregs and scripts before the runs; hashes of PREREG5_STAMP and FREEZE5 | L4 | frozen | proves scripts predate results | integrity checks |
| `sim/audit6/{est2,est2b,aud1}.py` | Experiment code | EST-2, EST-2b, AUD-1 | L4 | frozen | report §3 A-1, A-2, A-5 | reference |
| `sim/audit6/c3cg2_1_candidate.py` | Reference code | `C3CG2_1` = C3-CG2 + share re-base (R-004); golden-vector source | L4 | frozen | ai-workflow amendment P03 | P-M0.3, Go core |
| `sim/audit6/{common6,check_candidate_parity,analyze_aud1,analyze_est2,analyze_est2b}.py` | Support / analysis | Path setup, parity check, analyses (deviation 3) | L4 | frozen | import `sim/frozen`, `sim/gb5` | reference |
| `sim/audit6/tests/test_audit6.py` | Tests | 10 audit tests (9 pass + 1 strict XFAIL, finding A-3) | L4 | frozen | AT-U02, AT-U06–U08, AT-S01 | `make sim-test` |
| `sim/audit6/results/` (20 files) | Raw results | EST-2, EST-2b, AUD-1 CSVs/logs; recorded pytest and parity outputs | L4 | frozen (manifest `sim/PROVENANCE.json`) | numbers in report §2–§4 | verifying an audit figure |
| `sim/gobench/{go.mod,core_test.go,latency_test.go,bench.txt,latency.txt}` | Benchmark | Go re-implementation of the decision arithmetic only and its latency results (own module) | L4 | frozen | AT-U04, AT-U13; report §7 | performance discussions |
| `sim/PROVENANCE.json` | Provenance | 186 entries: archive, archive SHA-256, original path, bytes, SHA-256 | Procedural record | append entries only | checked by `tools/verify_frozen.py` | anything added under `sim/` |
| `sim/README_experiments_v2.md` | Guide | Final package experiments_v2/README.md, verbatim | Supporting | frozen | describes `sim/gb5/` | orientation in gb5 |
| `sim/requirements-frozen.txt` | Pins | Frozen-simulator environment (D-024) | Code | editable only with a decision | `deploy/VERSIONS.md` | creating `.venv` |

### 1.10 docs/final-package (read-only; `GrayBench_Final_Package.zip`, hash-checked via `sim/PROVENANCE.json`)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `docs/final-package/00_GRAYBENCH_FINAL_DECISION.md` | Decision | Verdict SELECT WITH CONDITIONS, C1–C5, rejected mechanisms | **L1** | read-only | amended-by `AMENDMENT_final-package.md` | any decision question |
| `docs/final-package/16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md` | Decision record | D-001…D-020, deviations | L2 | read-only | continued by R-001…R-022, D-021+ | decision history |
| `docs/final-package/{04_FINAL_ALGORITHM_DESIGN,05_MATHEMATICAL_MODEL,06_FINAL_SYSTEM_ARCHITECTURE,07_EXPERIMENTAL_PROTOCOL,09_FAILURE_AND_RISK_ANALYSIS,10_SCALABILITY_AND_DEPLOYMENT_DESIGN,13_SERVICE_AND_PRODUCT_SCOPE,15_TWO_YEAR_IPD_ROADMAP}.md` | Design / plan | Algorithm, maths, architecture, protocol, invariants and risks, deployment, services, roadmap | Domain | read-only | amended-by `AMENDMENT_final-package.md` | per brief §0.3 |
| `docs/final-package/{01_PROJECT_CHARTER,02_RESEARCH_QUESTIONS_AND_HYPOTHESES,03_PRIOR_ART_AND_COMPETITOR_MATRIX,08_BENCHMARK_AND_RESULTS,11_IP_AND_PATENT_SCREENING,12_AI_ML_DECISION,14_IEEE_RESEARCH_AND_PUBLICATION_PLAN}.md` | Charter / research | Charter, research questions, prior art, PREREG5 results (`SIM`), IP screening, no-ML decision, publication plan | Domain | read-only | 08 points to refinement docs | framing, results, publication |
| `docs/final-package/README_GRAYBENCH_FINAL_PACKAGE.md` | Guide | Package overview | Supporting | read-only | — | orientation |
| `docs/final-package/results/` (18 files: `gate5_eval.json`, `tuned5.json`, `benchmark_summary.json`, `tables/` 11, `figures/` 4) | Stored results | PREREG5 tables, figures, gate evaluation (`SIM`) | L4 | read-only (manifest `sim/PROVENANCE.json`) | derived from `sim/gb5/` | quoting a PREREG5 number |

### 1.11 docs/refinement (read-only; refinement package of 29 Nov 2026)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md` | Decision record | R-001…R-022, experiment-set records, deviations 1–4 | **L2** | read-only (append-only record) | continues 16; carried by the amendments | precedence (R-001), any decision |
| `docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | Audit | Findings A–H, threats T1–T19 (§5), metric catalog (§8, spec via R-021), EG check (§9), frozen list (§14) | Supporting | read-only | source of R-rows and amendments | evidence and rationale |
| `docs/refinement/GRAYBENCH_P0_P1_P2_ACTION_PLAN.md` | Plan | P0-1…P3-3, do-not-implement list, milestone exit criteria | Supporting | read-only | implements report findings | planning a task |
| `docs/refinement/GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` | Acceptance | AT-* tests with pass criteria (frozen) and research gates | Supporting; pass criteria frozen | read-only | copied as tracker Appendix AT (D-021) | defining "done" |
| `docs/refinement/GRAYBENCH_UPDATED_RISK_REGISTER.md` | Risk | RR-01…RR-30 | Supporting | read-only | extends 09 | risk review |
| `docs/refinement/GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md` | Strategy | Customer, stages, claims evidence, what not to promise | Supporting | read-only | refines 13; R-017 | product claims |
| `docs/refinement/README_REFINEMENT.md` | Guide | Package overview, reading order | Supporting | read-only | — | orientation |
| `docs/refinement/amendments/AMENDMENT_final-package.md` | Amendment | Per-file amendments to 00, 04, 06, 07, 09, 10, 13, 15, 16 | **L1** (with 00) | read-only | amends the final package | consulting 00–16 |
| `docs/refinement/amendments/AMENDMENT_{architecture,project-overview,code-standards,ai-workflow-rules,progress-tracker,ui-context}.md` | Amendment | 2026-11-29-R1 blocks for the six files (appended to them in R2, D-021) | L2 | read-only | supersede the named §§ of the six files | before work touching those files |

### 1.12 docs/research and docs/history (read-only)

| Path | Category | Purpose | Authority | Status | Relationships | Use when |
|---|---|---|---|---|---|---|
| `docs/research/{DECISION_AND_EVIDENCE,README}.md`, `docs/research/PRIOR_ART_MATRIX.csv` | Research record | Research decision record before 00; prior-art matrix | Supporting | read-only | precedes 00 | history of the decision |
| `docs/research/package-extras/` (7 files: `audits/` 4, `tools/` 1, `reproduce.sh`, `requirements.txt`) | Reproduction aids | CAPS defect audit, contamination audit, table tool | L5 | read-only (manifest `sim/PROVENANCE.json`) | — | reproduction questions |
| `docs/history/GRAYBENCH_RECOVERY_CHECKPOINT.md` | Recovery record | 2026-11-30 integrity check, missing originals; addenda R1, R3, R5 | L5 | read-only (dated addenda) | — | recovering or importing material |
| `docs/history/PLAN_2026-11-30.md` | Plan (history) | Months 1–3 plan to Gate B0 (was PLAN.md until R3) | L5 | read-only (dated addenda) | superseded by the library and tracker | history only |

## 2. Referenced or related material NOT in the repo (search of 2026-11-30; updated 2026-12-03)

| Item | Status / location |
|---|---|
| `00_…`–`16_…`, six source-of-truth files, `DECISION_AND_EVIDENCE.md`, `gb5/`, `frozen/gripsim2/`, `exp/results3`, `exp/results4` | Missing on 2026-11-30; **supplied 2026-12-03 (R1, §4)** — now in the repo (§1.2, §1.9, §1.10, §1.12) |
| FIXATIONS document | **Still missing** (not in the bundle); cited by R-020, the action plan and report §12 (§3 row 13) |
| `~/Downloads/GrayBench_Refinement_2026-11-29.zip` | Outside the repo; source of `docs/refinement/` and `sim/audit6`, `sim/gobench` (53/53 identical) |
| `~/Downloads/GRAYBENCH_COMPLETE_PROJECT_REPORT.docx` | Outside the repo; draft academic report (formal title); derived, not authoritative |
| CAPS-LB/GRIP predecessor folder (path in `LOCAL_PATHS.md`) | Outside the repo; relationship UNRESOLVED (likely predecessor); not imported |
| `GRAYBENCH_SOURCES_BUNDLE` (path in `LOCAL_PATHS.md`) | Outside the repo; source of the R1 import (§4) |
| Same-named `00_…` and six-file sets in unrelated local projects (paths in `LOCAL_PATHS.md`) | Not GrayBench; never import |

## 3. Conflicts and discrepancies (history of observations; carried forward, none silently resolved)

| # | Observation | Status |
|---|---|---|
| 1 | Source files describe C3-CG v1 vs 00 rules C3-CG2 | Resolved by R-001/amendments (report §1) |
| 2 | Clock rule: architecture §5.4 vs plausibility bound | Resolved by R-007 / amendment A3 |
| 3 | Real-study seeds: tracker ≥ 10 vs `07` ≥ 20 | Resolved by R-016 (`n = max(10, n_power)`, cap 30) |
| 4 | G-B2 month 17 vs 18 | Resolved by R-019 (decision 17, analysis complete 18) |
| 5 | `acnt` epoch semantics vs reference snapshot | Resolved by R-004 (C3-CG2.1) |
| 6 | Amendment location: README and zip use `amendments/`; the workspace kept them at the root | Resolved by D-023 (R3): moved to `docs/refinement/amendments/`, matching the zip |
| 7 | Parity extension to 540 rows: AT-S02 says "in M0.2"; `AMENDMENT_ai-workflow-rules.md` puts it in P03 (M0.3); action plan P1-1 says M0.2 | Approved by the user for P-M0.2 (W13, R3 prompt); recorded as a D-row when applied |
| 8 | Envoy Gateway version: architecture pins v1.9.x; docs showed v1.10.0 on 29 Nov | Pinned v1.9.4 (`deploy/VERSIONS.md`); re-verify report §9 at P-M1.1 (RR-22) — open by design. 2026-12-03 (P-M1.1): P05 re-verification done, `deploy/EG_V1_9_4_DOC_CHECK.md` (`SRC`; 15 rows + 5 checklist items; none DIFFERENT; NOT DOCUMENTED items in row 27 and the file) |
| 9 | Pod-noise false-accusation rate 26.6 (EST-2) vs 29.0 (EST-2b "frozen" row); cell noise 4.57 vs 5.02 | Not a conflict: different experiment sets. Cite the set with every number |
| 10 | P1-7 verify `grep -l "Amendment 2026-11-29" *.md` → 6 assumes the six source files | Resolved: the six files are at the root (R1) and amended (R2, D-021) |
| 11 | Whether the six amendments were appended (Step 0 exit criterion) | Resolved 2026-12-03 (R2): appended (D-021) |
| 12 | Path naming `evidence/audit6`, `gb5/`, `frozen/` vs `sim/gb5/`, `sim/audit6/` | Resolved 2026-12-03 (R3, D-023): `sim/audit6`, `sim/gobench`, `sim/gb5`, `sim/frozen` |
| 13 | FIXATIONS document not supplied; cited by R-020, the action plan and report §12 | Open gap: its cited rules are covered by 00 §2, D-018, R-020; non-blocking |
| 14 | Brief/library expected decision numbers (D-022 Layout … D-026 B0) vs actual (D-022 Push policy, D-023 Layout … D-027 B0) | Resolved by the library rule "refer by name"; brief §A3 note (R3) |
| 15 | Push: brief §0.2 item 4, §W6, library S0/S1 and per-prompt "No push" lines vs `CLAUDE.md` §2 rule 1 | Resolved by D-022; dated pointer lines added to the brief and library on 2026-12-03 (R5); the old lines stay as history |
| 16 | `ai-workflow-rules.md` §5 gives `python.instructions.md` `applyTo: "{runner,sim,console/api}/**/*.py"`; library R5 gives `{runner,sim/golden,console/api}` | Resolved by D-028 (R5 as written; consistent with D-023: only `sim/golden/` is editable) |
| 17 | Library Appendix A names `docs/design/` and `deploy/TESTBED.md`, which do not exist yet | Open: omitted from `CLAUDE.md` v2 until a later prompt creates them (P-M12.0, P-M1.1). 2026-12-03 (P-M1.1): `deploy/TESTBED.md` exists and is in `CLAUDE.md` §3; `docs/design/` still open (P-M12.0) |
| 18 | `cmd/svc/main.go` banner says component "service" (binary `bin/svc`) | Open (R3 HANDOFF); behaviour unchanged by design |
| 19 | Brief §E5 (R4 update) says `FREEZE-B0-DRAFT.json` revision 5; it is revision 6 since R5 (prereg §13.13) | Resolved in R6 (2026-12-03): brief §E5 now says revision 6; brief v1.3 |
| 20 | Library R6 says "Python per D-023" and "code-standards §2 as amended by D-022"; the Python decision is D-024 and the layout amendment is D-023 (D-022 is the push policy) | Resolved (R6b): applied by name — Python 3.13.18 = D-024, layout = D-023, push = D-022; library not edited |
| 21 | Tracker M0.1 acceptance ("files match code-standards §2"; P01: "Go toolchain version recorded in progress-tracker.md §1") not yet met: `console/{api,web}`, `deploy/helm/graybench/`, `deploy/arms/`, `go.sum` absent; tracker §1 has no Go version (it is in `deploy/VERSIONS.md`) | Resolved by D-030 (R6b): folders and `go.sum` deferred to their owning tasks (M12, M7.5, M4.1, first Go dependency); Go 1.27.3 and M0.1 `done` recorded in the tracker Status log (CI run 47093077400) |
| 22 | D-026 allows `progress-tracker.md` §2 status cells to change with evidence; `sim/PROVENANCE.json` (frozen) prefix-checks the first 14 527 bytes of `progress-tracker.md`, which include §2, so any status change fails `make verify-frozen` (found in R6: commit 3b1551f, CI run 47092675339) | Resolved by D-029 (R6b): prefix stays byte-identical; status goes to the appended Status log; Appendix AT (outside the prefix) stays in place under D-026 |
| 23 | Brief §C4 (from the 2026-11-30 scratch copy) says all 540 rows reproduce **bit-identically**; the in-repo re-run (P-M0.2, darwin/arm64) gives 540/540 within the specified 1e-12 relative tolerance but 539/540 bit-identical (`classw2`/72004, 41 ULP; frozen `C3CG2` = `C3CG2_1` on that row) | Observation, not blocking: acceptance (1e-12) met; brief §C4 now states both counts (v1.5). Platform cause NOT VERIFIED. 2026-12-03 (P-M0.3): `sim-parity` on linux/amd64 (ubuntu-24.04, Python 3.13.18, numpy 2.5.3), https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47137643444 (success, 9c2bcad): 540/540 within 1e-12 rel, **540/540 bit-identical** — the 41-ULP row is a darwin/arm64 vs linux difference; the stored rows match linux exactly |
| 24 | Prompt P-M0.3 and brief §C4 list "two pods faulty with R = 3 → shared-failure guard" and "the cap at ⌊R/2⌋" among the golden cases. In the reference the guard `accused_k < ⌈R/2⌉` can never bind (accusation is relative to the class median, so at most ⌈R/2⌉ − 1 cells are accused; with R = 2 the peer is the maximum and nothing is accused), and the cap ⌊R/2⌋ was reached but did not bind in any configuration tried (P-M0.3, `SIM`; `sim/golden/DESIGN.md` §4) | Observation, not blocking: the vectors show the outcomes (no majority exclusion; excluded_k ≤ ⌊R/2⌋, reached); binding cases need synthetic Go unit tests at P-M6.3 (AT-U03) |
| 25 | C1: 00 §1 says "a machine with Docker and ≥ 8 cores / 16 GB"; it does not say whether the Docker VM must also have 8 cores / 16 GB. Machine: 10 cores, `hw.memsize` 17179869184 bytes; Docker VM (`docker info`): NCPU 10, MemTotal 12528381952 bytes = 11.668 GiB (below 16 GB) | Resolved by D-032 (user, 2026-12-03): C1 binds the machine → C1 met; the VM figures are the testbed's effective resources (`deploy/TESTBED.md` §2); revisit via P-OPS1 on CPU throttling or memory pressure |
| 26 | Docker Desktop CPUs: the user reports setting 8 CPUs / 12 GB and restarting (2026-12-03); `docker info` reported NCPU 10 at 21:44 and 22:00 IST (P-M1.1) | Open, not blocking (D-032 makes C1 independent of the VM): both figures recorded in `deploy/TESTBED.md` §1; cause NOT VERIFIED (the Docker Desktop settings file was not read). If 8 CPUs are wanted for noise control, the user can re-check the setting; `docker info` is the measurement Update 2026-12-03 22:23 IST (P-M1.2): `docker info` now reports NCPU 8, MemTotal 10418937856 bytes (9.703 GiB) — `deploy/TESTBED.md` §6; cause of the change NOT VERIFIED |
| 27 | P1 on the pinned EG v1.9.4: the v1.9 docs and API reference say nothing about InferencePool / the Gateway API Inference Extension, the v1.9.4 tag tree has no inference path, and no InferencePool CRD is installed (0 of 21 CRDs); report §9 (from v1.10 docs) said "Must be enabled in EG". Also NOT DOCUMENTED in v1.9: an EG field for override_host's `selected_host_key`; the order of `lateResponseHeaders` vs ext_proc (`deploy/EG_V1_9_4_DOC_CHECK.md` rows 5, 7–10) | Resolved by D-033 (user, 2026-12-03): Gate C0 evaluates P2, P3 as fallback; P1 only after a recorded EG upgrade decision. History: open (P-M1.1, `SRC`): C0 plan impact: pending user decision; no plan changed. P2 (tie-break winner, R-014) is fully documented in v1.9; P1 would need a cluster test or a different EG version (a version change needs the user, D-017) |
| 28 | **B0 load risk** (P-M1.3, 2026-12-04): the B0 rule (baseline pod CPU ≈ 0.5) may fall in the unstable zone measured in P-M1.3 — with calibration v1 (D-035) the healthy svc testbed passed at 90 req/s and failed at 100 req/s (CFS throttling of Postgres and the svc pods; `deploy/TESTBED.md` §8.5), while the rule rate for ≤ 50 % svc CPU is ≈ 107–117 req/s (D-036) | Open: the P-M2.3b pilot must measure stability at the candidate R_B0 and, before the B0 freeze, the user decides via a D-row among: Docker 10 CPUs, P-OPS1 Linux host, or a recorded lower load rule. No B0 value changed (user, 2026-12-04) |

## 4. Imported 2026-12-03 from GRAYBENCH_SOURCES_BUNDLE (history; task R1)

Bundle `SHA256SUMS.txt` 9/9 OK; extracted archives vs `verification/inner_sha256.txt` 150/150; every copy byte-identical
to its archive member and recorded in `sim/PROVENANCE.json` (147 entries; 186 after R3 added the 39 `sim/audit6` /
`sim/gobench` files). Imported: the six source-of-truth files (6), `docs/final-package/` (36), `sim/gb5/` (46),
`sim/README_experiments_v2.md` (1), `sim/frozen/` (48), `docs/research/` (10), and the agent brief, library and HANDOFF
(not in PROVENANCE: edited after import). Not copied: `experiments_v2/gobench/` (identical subset of `sim/gobench`).

## 5. Layout migration R3 (history; 2026-12-03, decisions D-023…D-026) — old → new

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
