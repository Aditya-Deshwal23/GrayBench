# GrayBench Agent Brief

`v1.0 · 2026-11-30 · written from repo main@f9f7083 + the hash-verified final package, research package, six source-of-truth files and refinement package`
`v1.1 · 2026-12-03 · R4: §E5 draft status updated to prereg Revision 5 (D-027); §A3 W6/W7 applied; §F6 B0 seed rows`
`v1.2 · 2026-12-03 · R5: push-policy pointer (D-022) in §0.2 item 4 and §W6; §0.4 superseded by HANDOFF`
`v1.3 · 2026-12-03 · R6: §E5 FREEZE-B0-DRAFT revision 6 (R5, prereg §13.13); CI and linux/amd64 pins live (deploy/VERSIONS.md)`
`v1.5 · 2026-12-03 · P-M0.2: §C4 stored-row parity re-run in the repo`
`v1.4 · 2026-12-03 · R6b: §W5 task status → tracker Status log (D-029); file-status table; §A3 W12 note; pre-push hook (§W6)`
`v1.6 · 2026-12-03 · P-M0.3: §C4 golden vectors (location, schema, drift check, coverage note); §F6 seed block 91000–91099`
`v1.7 · 2026-12-03 · P-M1.1: §S2 run-data path, C1 status (D-032), Envoy settings (2 replicas, resources, spread, concurrency); §0.1 evidence line; §A3 external-facts note`
`v1.8 · 2026-12-03 · D-033: §S6 P1 unavailable on EG v1.9.4 (C0 evaluates P2, P3 fallback)`
`v1.9 · 2026-12-03 · P-M1.2: §S3 final class table v1, hash scheme and hash (D-034)`
`v1.10 · 2026-12-04 · P-M1.6: §0.1 evidence line; §E9 loadgen run spec and loadgen_summary.json (t0_us, approved by the user 2026-12-03); requests.jsonl.gz err values`
`v1.11 · 2026-12-04 · P-M1.3: §0.1 evidence line; §S2 svc testbed profile as built (budget, sidecar, chart; D-035, D-036); §S3 calibration constants location (D-035); §R4 CLI routes render`
`v1.12 · 2026-12-04 · P-M1.4: §0.1 evidence update; §S4 runtime receipt v2 implementation; §E9 plain receipt JSONL and loadgen feedback-header record`
`v1.13 · 2026-12-04 · P-M1.5 prep / AT-U09: go/packages type-checker clock-domain guard; W5 amendment title corrected`
`v1.14 · 2026-12-05 · P-M1.5: faultd lifecycle/admin/run switch, smoke IT, fault log and NetworkPolicy evidence`
`v1.15 · 2026-12-05 · P-M2.1 prep: corrected in-network NetworkPolicy evidence (`enforced`) and P-M1.5 evidence supersession`
`v1.16 · 2026-12-05 · P-M1.7: §S2 CPU budget v2, calibration v2, ceiling v2 (D-039–D-041), stall instrumentation, Phase 4 not accepted; v1.14 line restored (overwritten in 75e392d)`
`v1.17 · 2026-12-05 · P-M1.7b: §S2 stall sampler v2 (low overhead) and observer-effect result (rule B: instability without instrumentation; P-OPS1 recommended)`
`v1.18 · 2026-12-05 · P-M2.1: §0.1 development-host smoke evidence; §R4 runner CLI/resume; §E9 runner outputs and clock domains`
`v1.19 · 2026-12-05 · P-M2.3a Phase 0: §E9 P-M2.2 record (failed_baseline_check, dirty-tree rule, D-043, stats/analysis modules)`
`v1.20 · 2026-12-06 · P-M2.3a (stopped at Phase 6 (i)): §E9 replay/slow-noise tooling and outputs; AT-R03 quantity pending a decision`
`v1.21 · 2026-12-06 · D-044: AT-R03 operational definition and density rule; calibration without the 0.5 ms floor (§E9)`
`v1.22 · 2026-12-06 · P-M3: §E9 calibration on the frozen 0.5 ms floored transform (corrects v1.21); §G1 Gate A kit and tally (0 of 8 interviews)`
`v1.23 · 2026-12-06 · C1 (P-M12.0): §U1 dated note (D-045 console now, planned state; D-046 fonts and icons); §U2 approved (UI-A1)`
`v1.24 · 2026-12-06 · C1 (P-M12.1 adapted by D-045): §U1 console API as built (endpoints, sources[], planned/sealed/not_measured, SSE heartbeat; live bins deferred; TS client → P-M12.2)`
`v1.25 · 2026-12-06 · C2 (P-M12.2, P-M12.4 Overview + Picker): §U1 dated note — API corrections (H8/H9, seven gates, GET /, chain endpoint, SSE ?last_event_id=, run dirty flag) and console/web as built`
`v1.26 · 2026-12-07 · P-M5.1: §S5 picker stub as built and the ext_proc stream/connection model (D-050); §S6 P2 functional on EG v1.9.4, ReferenceGrant, Accepted vs xDS convergence (D-049, D-051)`
`v1.27 · 2026-12-08 · P-M1.7c Phase 0: §S5 per-gateway key = Envoy pod IP (D-052)`
`v1.28 · 2026-12-08 · P-M1.7c Phase 2: §S2 profile M4 (overlay, budget v3, calibration v3; trial stopped at the R_q re-check)`
`v1.29 · 2026-12-08 · P-OPS1a: §S2 second host (4-core codespace), calibration on that host, busiest-pod R_q (D-054), qualification PASS under M4 at 55 req/s (D-055)`
`v1.30 · 2026-12-08 · C3 stage 1: §U dated note — console = product interface (D-056, ui-context Amendment UI-A2), demo-data contract v1, three design explorations awaiting the user's pick`
`v1.31 · 2026-12-08 · P-OPS1b: §U dated note — frontend frozen after C3 stage 1 (D-057); §S2 dated note — codespace campaign protocol (D-058): host calibration overlays, TESTBED_HOST, deploy record, session admission`
`v1.32 · 2026-12-08 · AT-R03 v2: §E9 dated note — D-059 estimator (pooled centring, total variance with 1/(1 − Q̄), jackknife over runs), slow_noise_v2.csv, final SIM validation FAIL on coverage (bias met); user decision pending`
`v1.33 · 2026-12-08 · D-060: §E9 dated note — AT-R03 at B0 = v2 point estimate reported (interval approximate, too-few-runs cells "not assessed"); v2.1 with a skew-aware interval required before any AT-R03 gate`
`v1.34 · 2026-12-10 · C3 stage 2: §U dated note — Switchyard production console (D-067, ui-context Amendment UI-A3), the console testbed run (one POST, `console/api/demo.py`), demo-data endpoint, frontend frozen (D-068)`

**What this is.** A dense digest so that any coding agent, in any account or tool, can work on GrayBench without chat
history. It is **not an authority**: if it disagrees with a source document (§A1), the source wins. Report the
difference and correct this brief (§W5). Section IDs are stable; grep `^## ` or `^### ` and read only what you need:

- **Every session:** §0 and §W (about 4k tokens).
- **Then:** the sections listed for your task in §0.3.

Location: `docs/agent/GRAYBENCH_AGENT_BRIEF.md` (after Phase R). Companion: `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md`
(task prompts) and `docs/agent/HANDOFF.md` (session log, newest first).

---

## 0 · Start here

### 0.1 Identity

| Item | Fact (source) |
|---|---|
| Project | **GrayBench** — *Class-Aware Self-Healing Load Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway Distributed Services* (00 §1). The longer title in `project-overview.md` §1 is historical. |
| Kind | Two-year undergraduate IPD project. Research comes first, product second (01). Month 1 = December 2026; month 24 = November 2028 (15). Team: two students and a supervisor (roles RL, EL, SV in the risk register). |
| Phenomenon | A backend pod keeps passing health checks while **one request class** (endpoint family such as search, export, list or read) becomes several times slower **on that pod**. Causes include a starved DB pool, a hot lock, a cold cache, a slow dependency link or CPU contention. Several Envoy Gateway replicas share the same pods. |
| Deliverable | A **pre-registered empirical systems study** with an open Kubernetes testbed. A positive or a negative real result is equally valid. |
| System under test | **C3-CG2** (`c3cg2_pg`: per-gateway, queue exponent x = 1), implemented as **C3-CG2.1** (R-004). C3-CG2.1 = C3-CG2 plus a share-snapshot re-base on pod epoch change. It is a deterministic, fail-open, per-request endpoint picker behind Envoy Gateway ext_proc. |
| Verdict | **SELECT WITH CONDITIONS** (00, 29 Nov 2026). The five conditions:<br>**C1** a machine with Docker and ≥ 8 cores / 16 GB by month 1.<br>**C2** Gate B0 by month 3; otherwise re-scope to a fault-characterisation study.<br>**C3** Gate C0 by month 5; otherwise standalone Envoy and no deployability claims.<br>**C4** every claim stays at "simulation" level until G-B2 passes (decision month 17, analysis month 18; R-019).<br>**C5** ≥ 2 picker replicas in any enforce-mode use, plus a recorded class-aware native fallback (measured by AT-K01; R-012). |
| Evidence so far | Only `SRC`, `UNIT` and `SIM` (2026-12-03, M1.1: plus `K8S` for the testbed infrastructure only — kind + EG v1.9.4 + 2 Envoy replicas, `deploy/TESTBED.md`).<br>**PREREG5 confirmatory (`SIM`):** 30 paired seeds, 9 720 runs, 0 failed. Worst-case regret: c3cg2_pg **1.096 [1.065, 1.202]** (rounded 1.10 [1.07, 1.20]); per-class Peak-EWMA 2.451; Prequal-style 2.419; C3-CG v1 2.092; LeastRequest 3.928. H1–H6 passed.<br>**Exploratory stress (`SIM`):** Peak-EWMA has the lower worst case (1.89 vs 3.30), driven by picker outages.<br>**Real systems:** nothing has carried traffic through Envoy, Envoy Gateway or Kubernetes; 0 of 8 Gate A interviews held. **2026-12-04 (P-M1.6, `K8S`):** loadgen sent 1 000 req/s for 60 s to the two Envoy pods in kind (all 404: no route or backend yet); no svc or picker has run. **2026-12-04 (P-M1.3, `K8S`):** svc (5 pods, each with a Toxiproxy sidecar; depstub; Postgres) served the four classes through Envoy at 80 req/s with every p99 within its SLO and 0 non-2xx (`deploy/TESTBED.md` §8; 300 req/s is not feasible on the 8-CPU Docker VM, D-036); no picker has run. |

**Amendment 2026-12-04-W4 (P-M1.4 evidence).** Receipt v2 logging was exercised on kind at 80 req/s for 60 s
(`K8S`): 4,884/4,884 2xx requests joined by `lid`, 0 duration plausibility exceptions, 0 client feedback headers and
0 dropped log records across 5 pods. With feedback off, `svc_healthy` passed 6/6 checks and `kind_up` passed 7/7 checks.
This supersedes the earlier dated statement that no svc had run; no picker has run and no fault has been injected.
Detailed results are in `deploy/TESTBED.md` §8.7.

**Amendment 2026-12-05-W5 (P-M2.1 functional smoke).** The kind smoke carried healthy and F-CPU traffic through the
svc and Envoy Gateway on the D-042 development Mac (`K8S-dev`): seed 91200, baseline arm, 80 req/s, 10 s warmup,
60 s measure and 10 s cooldown. The append-only state has seven earlier `rejected_baseline` attempts and two final
`ok` attempts; both successful runs rolled back and collected their own files. This is functional runner validation,
not B0 evidence or a measured result. It supersedes the dated statement above that no fault had been injected; no
picker has run and no B0 study data exists.

### 0.2 Non-negotiables

1. **Never invent** results, status, numbers, references, dates, interviews or completed work. Missing → `UNKNOWN`;
   unchecked → `NOT VERIFIED`; not executed → `NOT RUN (reason)`.
2. **Label every claim** with its evidence level (§F5). Simulation is always `SIM` and never presented as real.
3. **Frozen items (§F)** change only through a decision the user approves and that is recorded (§A4). If a task
   conflicts with a frozen item, STOP and report it.
4. **Never push.** No `git push`, publishing, remote creation, releases or PRs unless the user says so in the current
   session. Never commit secrets.
   2026-12-03: push policy is D-022 / CLAUDE.md §2 rule 1.
5. **Inspect before editing** (§W1). One bounded task at a time. No unrelated edits, renames, reformatting or
   "improvements".
6. **Read-only trees.** Never edit, format or lint:
   - `sim/frozen/`, `sim/gb5/`, `sim/audit6/`, `sim/gobench/`;
   - `docs/final-package/`, `docs/refinement/`, `docs/research/`, `docs/history/`;
   - and `evidence/` before the restructure.

   Append-only: decision logs, amendment blocks, pre-registrations after freeze, HANDOFF.
7. **Run the commands** and paste the real (trimmed) output. Never write "passes" without output. Never delete or
   weaken a failing test.
8. **GrayBench only.** Never import material from WarmPath, the HAProxy/SHLB self-healing project, the CAPS-LB/GRIP
   predecessor folder or any other project. The CAPS/GRIP lineage exists here only as frozen simulator code in
   `sim/frozen/`.
9. **Sync context.** After every change, run the context sync (§W5). A task is not done until the context files agree
   with the repo.
10. **When unsure, ask.** A wrong guess costs more than a question.

### 0.3 Task routing

| Task | Brief sections | Source documents (read the named parts in full) |
|---|---|---|
| Any | §0, §W | `CLAUDE.md`; latest `docs/agent/HANDOFF.md` entry; `progress-tracker.md` §1–§2 and the latest decision-log entries |
| Restructure / documents | §A, §R | `PROJECT_FILE_INDEX.md`, `code-standards.md` §2, all amendment blocks |
| Algorithm / Go core | §C, §F4, §S4, §S5 | `docs/final-package/04_…`, `05_…`; `architecture.md` §6 with amendments A1 and A5; `sim/gb5/c3cg2.py`; `sim/audit6/c3cg2_1_candidate.py`; R-004…R-008 |
| svc / faultd / loadgen | §S2–§S4, §E9 | `architecture.md` §4, §5, §10 with A2–A4; `06_…` §4; `07_…` §1–§3 |
| Runner / statistics | §E | `architecture.md` §9; `07_…` §6–§8; `code-standards.md` §9; `sim/gb5/stats5.py`, `analyze5.py` |
| Gate B0 | §E5, §G1 | `experiments/b0-realism/prereg.md`; acceptance matrix §5 and §8; action plan P0-3; R-009 |
| Integration / Gate C0 | §S6, §S7, §E6 | `architecture.md` §7 with A6–A8; refinement report §5 and §9; action plan P0-1, P0-2, P1-4…P1-6 |
| Picker service / HA | §S5, §S8 | `06_…` §3–§5; `10_…`; report §8; action plan P0-4, P0-5, P1-11, P1-12, P2-3…P2-6 |
| Experiments (M8–M11) | §E, §G | `07_…`, `15_…`; matrix §4–§5; action plan P1-8, P1-9 |
| Console | §U, §S8 | `ui-context.md` with its amendment; report §8 |
| Product / customers | §G1 | `docs/refinement/GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md`, `13_…` |
| Security | §S7 | report §5 (T1–T19), risk register, matrix §6 |

### 0.4 Status snapshot (2026-11-30)

> Superseded by HANDOFF from 2026-12-03 (`docs/agent/HANDOFF.md`, newest entry); the snapshot below is kept as
> history.

Live status is in `progress-tracker.md` and `docs/agent/HANDOFF.md`, not here.

**Repo.** `main@f9f7083` ("Docs: record that the workspace is now a git repository"), two commits, public GitHub
remote.

**What exists:**
- The refinement package at the root.
- `evidence/audit6` and `evidence/gobench`: 39 files, byte-identical to the refinement zip; AUDIT6 stamps 9/9.
- `CLAUDE.md`, `PROJECT_FILE_INDEX.md`, `GRAYBENCH_RECOVERY_CHECKPOINT.md`, `PLAN.md`.
- Go skeletons: `service/`, `loadgen/`, `faultd/`. `service/feedback` has a monotonic duration, `acnt` and the field
  set, with 18 tests.
- Python skeleton: `runner/`.
- `deploy/`: kind, Envoy Gateway v1.9.4 via Helm, a NodePort EnvoyProxy, a Gateway, Postgres 18.7 and one shared
  Toxiproxy.
- `experiments/b0/`: DRAFT pre-registration and analysis, with 19 tests on synthetic data.
- `tools/install.sh` (darwin/arm64 pins) and a Makefile with `build`, `test`, `lint`, `fmt`, `tools`, `up`, `down`.

**What the repo lacks.** These are supplied in `GRAYBENCH_SOURCES_BUNDLE` (hash-verified 2026-11-30):
- the six source-of-truth files;
- the final package `00`–`16` and `experiments_v2/gb5`;
- the research package: `exp/` (the frozen simulator), PREREG3/4, FREEZE3, results3/4, DECISION_AND_EVIDENCE.

**Divergences from the frozen design** (fixed in Phase R and M1; details in §A3 and §R2):
- code folders: `service/`, `faultd/` as a binary, a flat `runner/`;
- one shared Toxiproxy instead of a per-pod sidecar;
- the middleware's `svc_us` includes the admission wait;
- EnvoyProxy replicas are not set to 2;
- no `make check`, `AGENTS.md` or `.github/`;
- the B0 draft fault list (F-DBPOOL, F-NET) predates access to the fault catalogue.

**Next:** Phase R (R0 → R6), then P-M0.2.

---

## W · Session protocol (every task, every tool)

**W1 Inspect (no writes).**
```
git status --short; git log --oneline -15; git branch --show-current
find . -maxdepth 3 -type d -not -path './.git*' -not -path '*/node_modules*' -not -path './sim/*' | sort
make verify-frozen        # if the target exists; otherwise report "verify-frozen not available yet"
```
- Read the §0.3 rows for your task, the prompt's "Read first" list and every file you will change.
- Before creating anything, `rg -n` for existing implementations, names and TODOs.
- Check prerequisites: the tracker status of the tasks you depend on.
- If the prompt assumes something the repo contradicts, the repo plus the authoritative documents win. Report the
  difference.

**W2 Plan, then confirm when required.** Print:
- the files to create, modify, move or delete;
- the invariants and tests affected;
- the decisions needed;
- any conflicts.

**STOP and wait for the user** if the task:
- (a) moves, renames or deletes files;
- (b) edits an authoritative or frozen document;
- (c) needs a decision;
- (d) runs anything on the testbed whose output could become experiment data;
- (e) conflicts with §F.

Otherwise continue.

**W3 Implement.** Build the smallest complete behaviour and follow §R3. No placeholder data, no fake results, no
TODO stubs presented as done. Pure packages stay pure.

**W4 Verify.**
- Run the prompt's commands, `make check` (or the subset that exists, named), `make verify-frozen`, and `make it
  TEST=…` for cluster work.
- Capture the output.
- State the evidence level reached (§F5). Never claim more than what actually ran.

**W5 Context sync** (before reporting):

| If you… | Update |
|---|---|
| added, moved or removed a file | `PROJECT_FILE_INDEX.md` row; `README.md` folder table if a component folder changed; `sim/PROVENANCE.json` for anything under `sim/` |
| passed every acceptance criterion of a tracker task | a new row in the `progress-tracker.md` Status log at the end of the file (task, status, evidence level, ISO date, commit; D-029 — never edit the §2 table, it is in the frozen prefix) and the Appendix AT test status (in place, D-026). Never before. |
| needed or made a decision | append a `D-0NN` row to the decision-log continuation at the end of `progress-tracker.md` (§A4); if a source-of-truth file's meaning changes, append a dated amendment block to that file |
| pinned or changed a tool, library or image | `deploy/VERSIONS.md` (version, checksum or digest, source URL, date) |
| allocated seeds | `experiments/SEED_REGISTRY.md`, before first use |
| changed a contract (receipt, CLI, API, schema, classes.yaml, data format) | its specification (via amendment if frozen), its tests, the matching brief section and the brief version line |
| reached a milestone or gate | `CLAUDE.md` §1 status line, `README.md` status, HANDOFF |
| found a conflict or an unknown | `PROJECT_FILE_INDEX.md` §3, HANDOFF "Open"; ask the user |
| ended the session | a new HANDOFF entry |

**W6 Report and commit.**
```
Task: <prompt ID / tracker ID> <title>
State before: <commit sha, relevant status>
Files: created … | modified … | moved … | deleted …
Commands and actual output (trimmed): …
Tests added / run: …
Acceptance criteria: <each: PASS | FAIL | NOT RUN — evidence>
Evidence level reached: <SRC|UNIT|SIM|SEP|PROXY|K8S|RFAULT>
Decisions recorded / needed: …
Context sync done: <files>
Problems, limitations, deviations: …
Next: <prompt ID>
```
Commit rules:
- Commit locally, only the paths of this task: `git add <paths>`, then
  `git commit -m "<area>: <summary> (<task ID>)"`. The body names the tests run and the evidence level. Use the
  co-author trailer your tool requires.
- Never run `git add -A` blindly.
- Never commit `.tools/`, `bin/`, `node_modules/`, raw run data, secrets or `LOCAL_PATHS.md`.
- Never push unless told to in this session.
- 2026-12-03: push policy is D-022 / CLAUDE.md §2 rule 1.
- 2026-12-03 (R6b): `tools/git-hooks/pre-push` runs `make check` and blocks the push on failure; enable once per clone with
  `git config core.hooksPath tools/git-hooks` (README).

HANDOFF entry (`docs/agent/HANDOFF.md`, newest first, append only):
```
## <YYYY-MM-DD HH:MM TZ> — <prompt ID> — <tool / model>
Done: …  (evidence: …)        Commit(s): …
Open / blocked: …
Decisions pending: …
Next prompt: <ID>    Notes for the next session: …
```

---

## A · Authority

### A1 Precedence (R-001, applied as written)

Highest first:
1. `docs/final-package/00_GRAYBENCH_FINAL_DECISION.md`, plus `AMENDMENT_final-package.md`.
2. Decision records:
   - D-001…D-020 (`docs/final-package/16_…`; D-001–D-005 also in `progress-tracker.md` §8);
   - R-001…R-022 (`docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md`);
   - D-021 and later (the continuation at the end of `progress-tracker.md`).

   Dated amendment blocks carry these decisions into the source files.
3. `architecture.md` and `project-overview.md`, as amended. Their C3-CG v1 text is historical wherever it conflicts.
4. Frozen specifications and evidence: PREREG3/4/5, FREEZE3/5, the AUDIT6 stamps, stored results and the `sim/` code.
5. History: the checkpoint, PLAN, the draft IPD report and predecessor projects.

**Binding in their own domain, but not ranked by R-001.** They yield to levels 1–3:
- `code-standards.md` (code);
- `progress-tracker.md` (tasks and gates);
- `ai-workflow-rules.md` (prompt rules);
- `ui-context.md` (console);
- final package `01`–`15`: 04 algorithm, 05 maths, 06 architecture, 07 protocol, 09 invariants and risks,
  10 deployment, 13 services, 15 roadmap.

**Supporting.** These explain and plan; they never override a decision:
- the refinement report;
- the action plan;
- the acceptance matrix (its pass criteria are fixed);
- the risk register;
- the product strategy;
- DECISION_AND_EVIDENCE.

If two documents at the same level disagree, quote both and ask the user.

### A2 Document map (paths after Phase R; for current paths see §R2)

| Path | Contents | Mutability |
|---|---|---|
| `project-overview.md`, `architecture.md`, `code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md` (root) | six-file handoff of 28 Nov 2026, each with Amendment 2026-11-29-R1 appended (Phase R) | append-only, except Appendix AT status (W12, D-026); tracker task status goes to the appended Status log (D-029) |
| `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md` | agent rules | on user request |
| `PROJECT_FILE_INDEX.md`, `README.md` | file map with authority and conflicts; human entry point | keep current |
| `docs/final-package/` | 00–16, README, `results/` (tables, figures, gate5_eval.json) | read-only |
| `docs/refinement/` + `amendments/` | refinement report, action plan, acceptance matrix, risk register, strategy, decision log R-001…R-022, README, 7 amendment blocks | read-only |
| `docs/research/` | DECISION_AND_EVIDENCE.md, PRIOR_ART_MATRIX.csv, README.md, `package-extras/` (audits, tools, reproduce.sh, requirements.txt) | read-only |
| `docs/history/` | recovery checkpoint; PLAN of 2026-11-30 | read-only (dated addenda allowed) |
| `docs/agent/` | this brief, the prompt library, HANDOFF | editable; keep accurate |
| `docs/design/` | console design language; system diagrams | editable |
| `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench` | frozen code and data | read-only |
| `sim/golden/` | golden-vector generator and vectors | editable (M0.3) |
| `experiments/<id>/prereg.md`, `FREEZE.json` | pre-registrations | append-only after the freeze |
| `experiments/SEED_REGISTRY.md` | every seed range | append-only |

### A3 Conflict register (2026-11-30)

**Resolved by recorded decisions — do not reopen:**
- C3-CG v1 vs C3-CG2 (R-001);
- the clock rule (R-007);
- real seeds, 10 vs 20 (R-016);
- G-B2 month 17 vs 18 (R-019);
- `acnt` semantics (R-004);
- P2 via EnvoyPatchPolicy → Endpoint Override (D-013, R-014);
- header stripping at the route → early removal (R-002);
- censoring scope (R-006);
- receipt binding (R-008);
- the C3-CG v1 real arm listed in 07 §5 → not built (`AMENDMENT_ai-workflow-rules.md`: do not implement the v1
  mechanisms).

**Open — resolved in Phase R.** The proposal is in the right column. It becomes D-021 or later **only after the user
approves it**:

| # | Conflict | Proposed resolution |
|---|---|---|
| W1 | Layout. code-standards §2 vs the repo: `service/`, a `faultd/` binary, a flat `runner/`, `evidence/`, `scripts/`, root refinement docs, no `docs/`. | Adopt the §R1 tree. The only new top-level folder is `docs/`, recorded by a dated amendment to code-standards §2. |
| W2 | Python version. code-standards §1 says "3.12 (3.13 also tested)"; VERSIONS.md pins 3.14.7; the frozen reproduction environment is 3.13.18. | Python 3.13.18 everywhere, so the simulator and its golden ports share one numeric stack. |
| W3 | Core package name: `internal/c3cg` (code-standards), `internal/c3cg2` (15), `internal/core/state` (action plan). | `internal/c3cg`, documented as implementing C3-CG2.1. |
| W4 | Runner entry point: `python -m graybench_runner` (ai-workflow, code-standards) vs `python -m runner.replay` and `runner c0 …` (action plan). | Package `runner/graybench_runner` with console script `graybench`. Action-plan commands map to `graybench <subcommand>`. |
| W5 | Make targets: `kind-up`, `kind-down`, `check`, `golden`, `it` (code-standards) vs `up`, `down`, `build`, `test`, `lint` (repo). | Provide the specified targets; keep the repo's targets as aliases. |
| W6 | B0 fault set. The draft has F-DBPOOL, F-CPU, F-LOCK, F-DEP, F-NET; the catalogue (architecture §10, 07 §2) has F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE, F-MEM. | H1 set = F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE. F-MEM runs as a reported within-pod control. F-NET is dropped (not in the catalogue). This is an inference; the user must approve it. |
| W7 | B0 run length: the draft's 240 s (60 + 180), approved 2026-11-30, vs ai-workflow P12 "10 seeds, 120 s runs". | The user decides. The draft approval was given without access to P12. |
| W8 | B0 directory: `experiments/b0` vs P12 `experiments/b0-realism`. | `experiments/b0-realism/` with `prereg.md`. |
| W9 | Toxiproxy: one shared Deployment (repo) vs a sidecar per svc pod (architecture §2; F-DEP is per pod). | A sidecar per pod. |
| W10 | faultd: a separate binary (repo) vs in-process in svc with a separate admin port (architecture §2). | In-process (`internal/faultd`); no `cmd/faultd`. |
| W11 | Middleware measurement boundary. The repo measures svc time from admission; architecture §5.1 has `wait_us` = accept → handler start and `svc_us` = handler start → end. | Follow the architecture. |
| W12 | "Append-only everything" (CLAUDE.md §5.12) vs tracker §9 status updates. | Tracker §2 status cells and Appendix AT status are updatable; everything else is append-only. |
| W13 | 540-row parity in M0.2 (matrix) vs M0.3 (ai-workflow amendment). | Do it in M0.2; M0.3 reuses it. |
| W14 | Correlating loadgen and receipts when `x-graybench-*` headers are removed before routing (R-002). | loadgen sends `x-loadgen-id` (not an `x-graybench-*` name); svc writes it only to the testbed receipt log; the picker never reads it. |
| W15 | The second application (15, months 13–14) is not in the tracker. | Optional; decide at G-P. |
| W16 | `ai-workflow-rules.md` §5 tells Copilot "never introduce new top-level folders". | Still true after W1's single recorded addition. |
| W17 | The Step 0 exit criterion in `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md` (line 349) says "acceptance matrix copied into the tracker". | Append it as "Appendix AT" with a status column. |

> **Correction 2026-12-03 (R1).** W17 originally cited `progress-tracker.md` as the source of "acceptance matrix copied
> into the tracker". The phrase is not in `progress-tracker.md` or `AMENDMENT_progress-tracker.md`; it is the Step 0 row of
> the milestone exit criteria in `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md:349` (R0 report §6, §9 item 1). The proposal is unchanged.

> **Applied 2026-12-03 (R2).** W17 approved by the user (R2 prompt, 2026-12-03: "W17 is approved by me"). Appendix AT
> (58 rows, columns ID | Requirement | Pass criterion | Gate | Status | Evidence) is appended to `progress-tracker.md`;
> recorded under D-021.

> **Applied 2026-12-03 (R3).** Statuses (user approval in the R3 prompt, 2026-12-03; rows in the `progress-tracker.md`
> decision-log continuation):
> - W1 — decided D-023 (Layout; with the change that all of `service/feedback` moves to `internal/feedback` now).
> - W2 — decided D-024 (Python 3.13.18 everywhere).
> - W3, W4, W5 — decided D-025 (Names).
> - W8 — decided D-025 (`experiments/b0-realism/prereg.md`).
> - W9, W10 — decided D-023 (Toxiproxy sidecar at P-M1.3; faultd in-process).
> - W11 — decided D-023 (boundary fix applied in P-M1.4, when the middleware moves to `internal/svc`).
> - W12 — decided D-026 (Context policy); §2 status cells superseded by D-029 (Status log, R6b).
> - W16 — decided D-023 (still true: `docs/` is the only new top-level folder).
> - W13, W14 — approved by the user for their later prompts (W13: 540-row parity in P-M0.2; W14: `x-loadgen-id` in
>   P-M1.6 / P-M1.4); recorded as D-rows when applied.
> - Still open: W6, W7 (R4); W15 (G-P). The expected numbers in §A4 shifted by one (D-022 = Push policy); B0
>   reconciliation takes the next free number (D-027).

> **Applied 2026-12-03 (R4).** W6 and W7 decided by the user under D-027 (B0 reconciliation): W6 as proposed; W7 = the
> draft's 60 s + 180 s kept (differs from P12 "120 s runs"). Still open: W15 (G-P).

**External facts — verify on the pinned versions, never assume:**
- every row of refinement report §9 on EG v1.9.4;
- `selected_host_key`, served host and response flags in ext_proc (AT-I10);
- the order of `lateResponseHeaders` relative to ext_proc;
- EG InferencePool support and its failure-mode default;
- the Peak-EWMA contrib image on EG;
- the ORCA header name and format;
- kind `extraMounts` for run data.

> **2026-12-03 (P-M1.1).** Docs part done: every §9 row and the 5-item P2 checklist on EG v1.9 / Envoy v1.39.6 docs in
> `deploy/EG_V1_9_4_DOC_CHECK.md` (`SRC`; none DIFFERENT). Not documented in v1.9: an EG field for `selected_host_key`,
> the `lateResponseHeaders` order vs ext_proc, and any InferencePool support (no CRD on v1.9.4; index §3 row 27, user
> decision pending). Response flags / upstream host have a documented path (`processingMode.response.attributes`), still
> a cluster test (AT-I10). kind `extraMounts` verified on the cluster (`K8S`, `deploy/TESTBED.md` §3.1).

### A4 Recording decisions

Append one row to the **"Decision log continuation"** table at the end of `progress-tracker.md`:
```
| D-0NN | YYYY-MM-DD | decision | evidence + the user's approval (quote) | supersedes | reversible? |
```
- Find the next free number in the file. D-020 is the last in the final package; R-022 is the last refinement entry.
- If the decision changes what a source-of-truth file says, also append `## Amendment YYYY-MM-DD-Wn (workspace;
  append-only)` to that file, naming the superseded passage.
- Never edit earlier entries.
- Expected workspace decisions from Phase R:

  | Expected | Name |
  |---|---|
  | D-021 | Step 0 applied |
  | D-022 | Layout |
  | D-023 | Python version |
  | D-024 | Names |
  | D-025 | Context policy |
  | D-026 | B0 reconciliation |

  If a number is taken, use the next free one and refer to the decision by its name.

---

## F · Frozen

### F1 Frozen — change only through a recorded decision

1. The problem identity and the six-component boundary: svc, faultd, loadgen, picker, runner, console.
2. C3-CG2 as the system under test, with C3-CG2.1 as its implementation version. PREREG5 results remain C3-CG2's.
3. Hashes and results:
   - PREREG5 results, raw files and hashes: PREREG5_STAMP (22 files) and FREEZE5 (23);
   - FREEZE3 (17) and PREREG4_STAMP (15);
   - the AUDIT6 stamps (6 + 3).
4. The frozen simulator code (`sim/frozen`) and every existing seed set (§F6).
5. Tuned values (`tuned5.json`):
   - c3cg2_pg x = 1;
   - Peak-EWMA τ 30 s;
   - Prequal q 0.5;
   - C3 α 0.95;
   - class-C3 a 0.25;
   - ORCA period 3 s;
   - outlier detection 5 consecutive.
6. The detection and recovery constants in §C1.
7. The per-gateway default (D-018). The shared picker is a research arm only.
8. The rejected mechanisms (§F2). No ML in the core (D-003, `12_…`).
9. Fail-open semantics. Class comes from trusted route configuration only. Timestamps from different clock domains are
   never subtracted.
10. Conditions C1–C5, all gate thresholds (B0, C0, G-P, G-B2) and the acceptance-matrix pass criteria.
11. The evidence-level vocabulary (§F5).
12. The audit sets PREREG_AUDIT6 and ADD1 (seeds 69100–69199 and 75000–78124) and their results.

### F2 Rejected — never implement

**From the earlier studies and the C3-CG v1 design:**
- C3-CG v1 mechanisms: `G_eff·inf`, VOI probes, the 3-tick I6, golden vectors from `caps_policies.C3Caps`;
- capacity certificates, leases, escrow; receipt-driven CAPS steering;
- an out-of-band operator that changes EndpointSlices or policies.

**Integration:**
- EnvoyPatchPolicy for P2;
- an HTTPRoute header filter as *the* anti-spoofing control.

**Detection rules:**
- z = 2.326 globally;
- 6 fresh ticks;
- the γ test on its own;
- Bonferroni-strict or 1-tick detection.

**Architecture and infrastructure:**
- a shared picker as the default;
- Raft, etcd, Redis or any coordinator;
- ML predictors, anomaly detectors or noise models;
- adaptive switching between algorithms;
- picker-side retries or hedging;
- Kafka or NATS; a second database; a service mesh; an OTel collector stack;
- console routing controls.

**Process and variants:**
- re-tuning any PREREG5 parameter on confirmatory or audit data;
- Peak-EWMA or least-request ranking under C3-CG2 exclusion (worse in development).

**Non-goals (ai-workflow §3):**
- a chaos platform for arbitrary services;
- autoscaling;
- admission control in the default path;
- multi-cluster;
- gRPC streaming;
- dashboards before the APIs exist;
- rewriting the simulator;
- changing thresholds after confirmatory data are seen.

### F3 Not adopted — PREREG6 candidates only

- Probes under util_high (`cand_probe_hot`, R-010).
- γ attribution with a pod-level rule and a calibrated variance floor (R-011).
- An epoch-age warm-up threshold (lb > ln 3 for 60 s).
- d-choice sampling above R = 300.

PREREG6 runs only if AT-R03 or AT-R04 fails. It uses seeds 80000+ and a new simulator `gripsim3`; FREEZE3 and PREREG5
stay untouched. Adopting a candidate needs a new recorded decision and new confirmatory testing.

### F4 Invariants (09 §1 plus amendments) — every one needs a named test

| ID | Invariant |
|---|---|
| I1 | Never return an endpoint outside the current allow-list (EndpointSlices of the target Service, Ready). |
| I2 | Client headers never influence class, endpoint or feedback. |
| I3 | `excluded_k ≤ ⌊R_k(t)/2⌋`, where `R_k(t)` = current allow-listed Ready pods of the class route. Cap release (EXCLUDED → STAGE, smallest lb first) runs after every allow-list event and every tick (R-005). |
| I4 | No exclusion while util_high. |
| I5 | No exclusion when `accused_k ≥ ⌈R/2⌉` (shared-failure guard). |
| I6 | FULL → EXCLUDED only after lb > ln 1.5 on 2 consecutive ticks, each with fresh evidence for that cell. |
| I7 | Probe load ≤ 1.5 % of fleet slot capacity: one fleet bucket, rolling 10 s; test tolerance +1 slot-second. |
| I8 | A pod epoch change resets that pod's cells and, in C3-CG2.1, re-bases its share snapshots. |
| I9 | A picker error, an exceeded 5 ms budget or an Envoy messageTimeout ⇒ no destination header ⇒ native fallback. GrayBench never originates a 5xx. |
| I10 | All randomness comes from an injected seeded source (deterministic replay). |
| I11 | `S_eff = max(S_rep, L − w_rep − δ)` with `δ = max(1 ms, 0.1 %·L)`, computed only in `feedback.PlausibleService`. |
| I12 | An evidence-exchange failure degrades to local evidence and never blocks routing. |

**Also binding:**
- Censor only UT, UR/UC and UF (R-006).
- Never bind receipts by `x-request-id` (R-008).
- Allow-list stale for more than 30 s ⇒ fail open. Class-table hash mismatch ⇒ shadow mode (R-022).
- Set `failOpen: true`, `messageTimeout` and `processingMode` explicitly (R-003).
- Remove client headers early with ClientTrafficPolicy (R-002).
- The I6 rule is kept for safety only; never claim it improves latency (D-019).

### F5 Vocabulary

**Evidence ladder (low → high):**

| Label | Meaning |
|---|---|
| `SRC` | source or documentation inspected |
| `UNIT` | unit- or property-tested |
| `SIM` | simulator-tested |
| `SEP` | separate-process-tested |
| `PROXY` | real-proxy-integrated |
| `K8S` | Kubernetes-tested |
| `RFAULT` | real-resource-fault-tested |
| `CUST` | customer-validated |
| `PROD` | production-validated |

The console says "Simulator" or "Real testbed" (the exact level goes in a tooltip). Never "production".

**Status words:** designed · planned · implemented · unit-tested · simulated · real-testbed-tested (name the level).

**Labels:**
- VERIFIED — checked by a command now, with the output recorded;
- ASSUMPTION;
- UNKNOWN;
- NOT VERIFIED;
- NOT RUN.

**Tracker status:** `todo` · `in-progress` · `blocked` · `done`. A task is `done` only when every acceptance criterion
passed and the output is pasted.

### F6 Seed registry

Authoritative copy: `experiments/SEED_REGISTRY.md` (created in Phase R).

| Range | Use |
|---|---|
| 50000–50015 | set A (PREREG3 decision experiment) |
| 60000–60015 | set B (PREREG4) |
| 69000–69099 | PREREG5 unit tests |
| 69100–69199 | AUDIT6 tests |
| 70000–70007 | PREREG5 dev |
| 71000–71011 | PREREG5 validation |
| 72000–72029 | PREREG5 confirmatory |
| 73000–73019 | PREREG5 stress |
| 74000–74999 | EST-1 (documented as "74000+"; this upper bound is a reservation) |
| 75000–75417, 75900–76099 | EST-2 healthy, detection |
| 76000–76011 | AUD-1 (overlaps EST-2 detection numerically; deviation 4) |
| 77000–77127, 77900–78124 | EST-2b |
| 80000–89999 | reserved for PREREG6 (only if triggered) |
| 90000–90009 / 90100–90109 | Gate B0 pair seeds / A/A seeds (DRAFT, approved 2026-11-30) |
| 90200–90204 / 90900–90909 | Gate B0 calibration arm / pilot for R_B0 (D-027, registered 2026-12-03) |
| 91000–91099 | golden vectors for the Go core (P-M0.3; 91000–91069 used), registered 2026-12-03 |
| 91100+ | next allocations, in blocks of 100, registered before first use |

Rules:
- Never reuse a range.
- Never tune on confirmatory seeds.
- Validation and confirmatory ranges are disjoint and declared in the prereg.

---

## S · System design

### S1 Components (06 §1, architecture §2)

| Component | Language | Package / binary | Role | In the request path |
|---|---|---|---|---|
| svc and feedback middleware | Go | `cmd/svc`, `internal/svc` | The test backend: four classes on distinct resources. Emits receipt v2. Testbed-only `x-graybench-pod` echo. `GET /probe` for the Prequal arm. ORCA reports for the ORCA arms only. `--role=depstub` runs the dependency stub. | yes (backend) |
| faultd | Go | `internal/faultd` (inside svc, separate admin port) | Real faults on one pod. Bearer token, NetworkPolicy, JSONL fault log. Testbed only. | no |
| loadgen | Go | `cmd/loadgen`, `internal/loadgen` | Open-loop Poisson load: class mix, sizes, per-gateway shares by Envoy pod IP, JSONL per request. | client |
| picker | Go | `cmd/picker`; `internal/picker` (I/O); pure `internal/c3cg`, `internal/prequal`, `internal/feedback`; `internal/classes` | C3-CG2.1 per-request choice behind ext_proc, fail-open. Also hosts the Prequal-style strategy. | yes (one ext_proc call per request) |
| runner | Python | `runner/graybench_runner`, CLI `graybench` | Prereg and freeze, orchestration, arm apply and rollback, fault schedules, collection, statistics, replay, power, reports, picker mode switch. | no |
| console | Python + TS | `console/api` (FastAPI), `console/web` (React) | Read-only research console. | no |

Supporting pieces, not components:
- Envoy Gateway with 2–4 Envoy replicas;
- Postgres;
- Toxiproxy sidecars;
- the dependency stub;
- `sim/` (offline only).

### S2 Testbed (kind)

**Cluster.**
- kind v0.33.0; node `kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed`.
- 1 control plane + 2 workers (approved 2026-11-30).
- EG v1.9.4 (chart digest in VERSIONS.md); Gateway API v1.6.1; Envoy distroless-v1.39.6 (chosen by the chart).

**Namespaces.**
- `envoy-gateway-system`: Envoy Gateway.
- `graybench`: Gateway, svc, Postgres, depstub, loadgen.
- `graybench-system`: picker.

**Workloads.**
- **EnvoyProxy:** NodePort Service; **2 replicas** (2–4 in multi-gateway scenarios); explicit resources.
  As built at M1.1 (`deploy/TESTBED.md` §3; testbed settings, not frozen): envoy requests = limits 1 CPU / 512Mi,
  shutdown-manager 100m / 128Mi (StrategicMerge patch) → QoS Guaranteed; `concurrency: 1`; topology spread over the two
  workers (hostname, maxSkew 1, DoNotSchedule, `nodeTaintsPolicy: Honor`, `matchLabelKeys: [pod-template-hash]`).
- **svc Deployment:**
  - R = 5 by default; admission semaphore C = 8; Postgres pool of 8 per pod;
  - a Toxiproxy sidecar per pod (localhost dependency link);
  - fixed CPU and memory limits, recorded (noise control);
  - pod UID via the downward API.
- **depstub:** a Deployment running the svc binary with `--role=depstub`.
- **loadgen:** an in-cluster Job targeting Envoy pod IPs with configured shares.
- **picker:** in `graybench-system`; 2 replicas for HA and enforce mode (C5).

**svc testbed profile as built at M1.3** (2026-12-04, `deploy/TESTBED.md` §8; testbed settings, not frozen): Helm chart
`deploy/helm/graybench` (profile testbed; `make deploy-testbed`); svc pods 400m / 256Mi + Toxiproxy native sidecar 50m /
64Mi (proxy `dep` 127.0.0.1:20001 → depstub; API 127.0.0.1:8474), spread 3 + 2; depstub 100m; Postgres 1.75 CPU / 1Gi with a
migration Job (200 000 rows × 256 B); requests = limits; budget = the VM's 8 CPUs (Envoy 2.2, loadgen 1, controller 0.2,
reserve 0.5). Calibration v1 (D-035): list 31 000 rows, search 640 000 SHA-256 rounds, depstub 257 ms; read not calibrated.
`make it TEST=svc_healthy` runs at **80 req/s** (D-036; measured ceiling 90 pass / 100 fail, CFS throttling).

**CPU budget v2 and calibration v2 (P-M1.7, 2026-12-05; D-039, D-040, D-041; `deploy/TESTBED.md` §9; testbed settings,
not frozen):** Envoy container 250m (+ shutdown-manager 100m), loadgen Job 250m for the 80 req/s svc ITs (1 CPU kept for
`loadgen_rate`), svc container 670m + sidecar 50m, Postgres 2 650m, depstub 100m; total 8.0 with controller 0.2 and
reserve 0.5; Guaranteed QoS. Calibration v2: list 35 000 rows, search 850 000 rounds, depstub 257 ms (list +10.0 %,
search −2.7 %, export +4.3 % at 80 req/s). Ceiling v2: 80 pass / 90 fail. Stall instrumentation (report-only) and a
quiet-machine guard (caffeinate, AC power) in the svc IT. Phase 4 acceptance (20 runs, 20/20 PASS and 0 non-2xx needed)
was **not met**: 12/20 PASS, 211 non-2xx (Phase 2 baseline 10/20, 994) — the healthy testbed at 80 req/s is still not
stable; next step is a user decision (HANDOFF).

**Stall sampler v2 and observer-effect test (P-M1.7b, 2026-12-05; `deploy/TESTBED.md` §10; report-only, no pass
criterion changed):** `tools/it/stall_sampler.py` v2 = one long-lived reader per kind node (pod and container cgroups,
VM PSI), one psql `\watch` session, host load in-process; ≈ +0.011 VM cores idle (v1 ≈ +0.116), 0 host processes
spawned during a run. Observer-effect series (seeds 91400–91419, OFF/LIGHT interleaved, budget v2 + calibration v2):
OFF 6/10 PASS (181 non-2xx), LIGHT 9/10 PASS (0) → task-prompt rule B: the 80 req/s healthy baseline is unstable
without any instrumentation (Phase 4 with sampler v1: 12/20). LIGHT episodes coincide with svc container throttling;
svc CPU per request drifted 12.0 → 17–22 ms across the series (cause not verified). Recommendation: P-OPS1.

**Run data.** Files are written to a host-visible path under `experiments/<id>/raw/<run_id>/`. Use kind `extraMounts`
→ hostPath; verify this at M1.1, and if it fails choose an alternative and record it.
Verified at M1.1 (2026-12-03, `K8S`): host `<repo>/.graybench-data` (git-ignored staging area) → `/graybench-data` on both
workers; pods use a hostPath volume (`type: Directory`); root and UID 65532 can write (host owner shows the macOS user).
`deploy/kind/cluster.yaml` is a template rendered by `tools/kind-up.sh`; the runner moves files into
`experiments/<id>/raw/<run_id>/` (P-M2.1 step g).

**C1 check.** Record machine cores, RAM and Docker resources in `deploy/TESTBED.md`. If they are below 8 cores / 16 GB,
say C1 is not met; never hide it. Optional Linux host: prompt P-OPS1.
Status (2026-12-03, D-032): C1 binds the machine → **C1 met** (10 cores, `hw.memsize` 17179869184 bytes). Docker VM =
effective testbed resources, not C1: `docker info` NCPU 10 (user-set 8), MemTotal 12528381952 bytes (11.668 GiB);
revisit via P-OPS1 on CPU throttling or memory pressure.

**2026-12-08 (P-M1.7c, D-053; `K8S-dev`, qualification, not B0).** Profile **M4** for a 4-CPU Docker VM: overlay
`deploy/helm/graybench/values-testbed-m4.yaml`, deployed with `make deploy-testbed TESTBED_PROFILE=m4` (or
`TESTBED_PROFILE=m4 tools/deploy-testbed.sh` to keep the already built images); budget v2 stays the default. CPU
budget v3: svc 210m (+ 50m sidecar) × 5, Postgres 950m, picker 100m, other rows as v2 (3.6 + 0.4 reserve);
calibration v3: list 31 000, search 440 000, depstub 257 ms (means within ±15 % at 50 req/s). The qualification trial
stopped before its series: R_q by the svc-only load rule = 90 req/s, where Postgres saturates and the calibration
re-check failed (`deploy/TESTBED.md` §12.3; index §3 row 31). M4 is recorded, not qualified; D-042 stands.

**2026-12-08 (P-OPS1a, D-054, D-055; `K8S`, qualification, not B0).** Second host: a 4-core GitHub Codespace (AMD EPYC
7763, 2 cores × 2 SMT threads, 16 GB; Docker-in-Docker, kind on the codespace kernel; setup `tools/codespace-setup.sh`;
`deploy/TESTBED.md` §13). Profile M4 with budget v3 unchanged; calibration redone on this host: list 7 000, search
240 000, depstub 257 ms, deployed with `TESTBED_CALIBRATION="7000 240000 257"` (overlay unchanged). R_q by the
busiest-pod rule (D-054; `qualification_report.py rq`): Postgres 0.42 of its limit at 50 req/s → **R_q = 55**. Series
of 20 × (60 + 180 s) at 55 req/s: 20/20 PASS 6/6, c_w max/min 1.051, steal 0 % → **D-055: this codespace type
qualifies under M4 at 55 req/s for the recorded CPU model** (D-042 superseded for exactly that host and profile; the
Mac stays a development host). Campaign record/re-check rules: supervisor. Linux host sampler `tools/it/host_sampler.py`.

**2026-12-08 (P-OPS1b, D-058; `UNIT`).** Campaign protocol for profile M4 on the admitted codespace host
(`deploy/TESTBED.md` §13.8; user decision, supervisor to confirm). Deploy M4 only with a host:
`make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763` (or `mac-m5` on the Mac); `values-testbed-m4.yaml`
= budget v3, `values-host-<host>.yaml` = that host's calibration; m4 without `TESTBED_HOST` is refused;
`TESTBED_CALIBRATION` = calibration work only (deploy marked calibration-only). Every deploy writes
`.graybench-data/deploy-records/latest.json`. Before a session's first measured run:
`tools/it/host_admission.py` (host facts, deploy record, images, `kind_up` incl. 5/5 svc pods, host sampler, a 90 s
calibration-check run at the campaign rate within ±15 %); any refusal ⇒ STOP, never recalibrate inside a campaign.
One session = one segment = one boot_id; quiet conditions; per-run steal, CPU/IO/memory PSI, busy cores, load1; c_w
max/min > 1.15 warns; each session's raw data archived with SHA-256 and copied to the laptop.

### S3 Request classes

`deploy/classes.yaml` is the single source for routes, the picker, loadgen and the runner.

| Class | Route | Resource path in svc | SLO (p99) | Idempotent |
|---|---|---|---|---|
| read | `GET /api/read` | pod-local cache; DB on miss | 100 ms | yes |
| list | `GET /api/list` | Postgres via a per-pod pool of 8 | 250 ms | yes |
| search | `GET /api/search` | CPU-bound in-process scoring | 400 ms | yes |
| export | `GET /api/export` | dependency stub via the Toxiproxy sidecar | 1 500 ms | yes |

Rules:
- Route timeout = 3 × SLO.
- Class = f(method, path) only. Query strings and headers are ignored.
- Unknown route ⇒ fallback LB, no evidence, no action.
- A schema version is checked at start-up by svc, picker, loadgen and runner. A mismatch ⇒ refuse to start.
- Table hash = SHA-256 of the canonical JSON of the parsed table. It is annotated on the routes and placed in the picker
  config; a mismatch ⇒ the picker goes to shadow mode.
- Class mix, size distributions and probe templates are testbed parameters that no document gives. Proposed values must
  be approved and recorded before the B0 freeze (§E5, P-M1.2).

**Class table v1 (2026-12-03, D-034; `deploy/classes.yaml`, schema_version 1, `deploy/classes.schema.json`).** Values from
architecture §4 and D-027 only; probe templates per D-034:

| Class | Route | SLO / route timeout | Resource, params | Mix | Size exponent | Probe query |
|---|---|---|---|---|---|---|
| read | `GET /api/read` | 100 / 300 ms | cache: keys 10 000, Zipf s 1.0, LRU capacity 2 000 | 0.38 | 0.0 | `size=1&key=0` |
| list | `GET /api/list` | 250 / 750 ms | db_pool: pool size 8 | 0.38 | 0.5 | `size=1` |
| search | `GET /api/search` | 400 / 1 200 ms | cpu: none | 0.22 | 0.3 | `size=1` |
| export | `GET /api/export` | 1 500 / 4 500 ms | dependency: none | 0.02 | 0.7 | `size=1` |

All classes: idempotent; size lognormal(μ 0, σ 0.5) clipped to [0.05, 20]; probe method and path = the class's.
Not in the table (no recorded value): depstub base delay, CPU work units (P-M1.3 inputs) — set by D-035 "Testbed
calibration v1" in the Helm testbed values and `deploy/TESTBED.md` §8, deliberately not in `classes.yaml` (hash unchanged). Loaders: `internal/classes`
(Go) and `runner/graybench_runner/classes.py` (Python); both reject invalid tables with the field named, classify the
same 50 shared pairs and give the same hash (cross-language test, `UNIT`). **Hash** = lowercase hex SHA-256 of the RFC 8785
(JCS) canonical JSON of the parsed table (restricted YAML: core-schema scalars, no anchors/aliases/tags/duplicate keys);
v1 hash `232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63` (`internal/classes/testdata/hash_golden.txt`).

### S4 Receipt v2 contract (06 §4, architecture §5, amendments A2–A4)

```
x-graybench-feedback: v=2;rid=<x-request-id>;pod=<pod UID>;ep=<pod epoch>;cls=<class>;svc_us=<int>;wait_us=<int>;qlen=<int>;inf=<int>;acnt=<uint64>;out=<ok|err|cancel>
```

All durations are measured on the pod's monotonic clock.

| Field | Meaning |
|---|---|
| `wait_us` | request accepted by the pod's HTTP server → handler start (admission semaphore, C = 8) |
| `svc_us` | handler start → handler end, including DB-pool, lock and dependency waits inside the handler |
| `qlen` | requests waiting at the semaphore when the response is written |
| `inf` | requests admitted and not finished after this response |
| `acnt` | admissions since this pod epoch started (uint64, modular deltas; restarts at 0 with the process) |
| `ep` | pod epoch (pod start time, unix seconds). An identifier only; never subtracted. |
| `out` | `ok`; `err` (5xx from the handler); `cancel` (client or proxy cancelled) |

**Validation.** Reject and count by reason; never crash. Reject when:
- a field is missing, non-integer or negative;
- `svc_us` > 600 000 000;
- `cls` ≠ the derived class;
- `pod` ≠ the dispatched pod (a fallback-served receipt is dropped unless Envoy reports the served host, which is NOT
  VERIFIED);
- `v` is unknown;
- `inf` > 64·C;
- `acnt` decreases within an epoch;
- the epoch is older than the current one;
- the receipt is larger than 512 B;
- it has more than 8 unknown keys.

`v=1` is accepted for one release; it updates evidence but not share or occupancy. Counted in
`graybench_receipts_total{result}`.

**Binding (R-008).**
- In-band: the ext_proc gRPC stream of that request. Envoy opens one stream per HTTP request.
- Out-of-band: a picker nonce that svc echoes. Per-pod limit ≤ dispatched + 10 %.
- Never `x-request-id`.

**Censoring (R-006).** Residual +2.5 only for Envoy response flags UT, UR/UC and UF. Never for DC or client cancels. If
flags are unavailable, censoring is off.

**Clock types** (code-standards §4.3 and amendment):
- Types: `PodMonoUs`, `PodDurUs`, `PickerMonoMs`, `PickerDurUs`, `LoadgenMonoUs`. No conversions between them.
- The only cross-domain comparison is
  `feedback.PlausibleService(l PickerDurUs, w PodDurUs, s PodDurUs) PodDurUs`.
- Enforced by AT-U09 (lint or compile test).

**Transport** (decided at M5.2, P1-6). One of:
- (a) in-band header with proven removal (needs `processingMode.response`);
- (b) out-of-band gRPC with a nonce;
- (c) shadowMode ext_proc plus a separate removal step.

Whichever is chosen must give 0 leaks in every picker state (AT-I05).

**Testbed-only headers.**
- Response `x-graybench-pod: <pod UID>`: the svc echo for AT-I01; off in the product profile.
- Request `x-loadgen-id`: for the offline analysis join only (W14).

**Amendment 2026-12-04-W3 (P-M1.4 implementation).** `ep` is the process-start Unix-second identifier, captured once and
never subtracted. `acnt` is an atomic `uint64` admission count since process start. `inf` and `qlen` are sampled when the
receipt is assembled for the response: admitted requests still active, and requests waiting at the semaphore,
respectively. `out=cancel` means the request context was cancelled; `out=err` means handler 5xx or admission rejection
(503); otherwise `out=ok`. Middleware is in `internal/svc`; `wait_us` runs from middleware entry through semaphore
acquisition, and `svc_us` is handler start through handler end (including waits performed inside the handler). The pure
`internal/feedback` package owns the distinct clock types, receipt v2 encoder/parser-for-tests, and the sole cross-domain
function `PlausibleService`; AT-U09 checks non-test Go under exactly `cmd/**` and `internal/**`.

Delivery modes are `--feedback=off|header|log|both`. `off` emits no receipt header or file; `header` returns the
testbed-only `x-graybench-feedback`; `log` writes no receipt response header; `both` does both. Logging requires
`GRAYBENCH_RUN_ID` other than `none` and writes one receipt plus `lid` and `t_pod_us` per line to
`<data-dir>/<run_id>/receipts-<POD_UID>.jsonl`. The file is intentionally plain JSONL (not gzip) so partial flushes
remain readable; the runner compresses at collection (P-M2.1). One writer goroutine drains a bounded queue without disk
I/O on the request path; drops and write errors are counted and exposed at the direct-service
`GET /v1/receipt-log` endpoint on the loopback faultd admin listener and shutdown log. B0 uses `log` (no feedback header to clients).

### S5 Picker

**State per gateway g.** The key is the Envoy peer address of the ext_proc connection.
- `o[g,b]`: outstanding requests.
- `ŝhr[g,b]`: share estimate, with snapshots of `own` and `acnt`.
- `I[g,b]`: pod-reported in-flight.
- `q̄`, `w̄`: EWMAs, α 0.9.
- λ, occupancy, util_high.

**Shared evidence table, per cell (b, k).**
- Raw: W, M, last update, fresh flag.
- Derived: μ, V, lb, ub, state, counters, time in state, fresh receipts since STAGE, probe tokens.

**Fleet:** one probe bucket with a cap of 1 slot-second. **Ticker:** 500 ms.

**Request handling.** Class lookup → candidates → ψ → argmin → header (or none).
- The 5 ms budget is enforced; exceeding it ⇒ fail open.
- The allow-list comes from the EndpointSlices of the target Service. RBAC is get/list/watch on EndpointSlices and
  Services in that namespace only.
- An allow-list stale for more than 30 s ⇒ fail open.

**Modes.** Set via ConfigMap with hot reload; every change is audit-logged.
- `baseline`: the route points at the Service; the picker is not in the path.
- `shadow`: decide and log `{rid_hash, would_pick, state hash}`; return no header.
- `canary(p)`: return the header when `hash(rid) mod 100 < p`.
- `enforce`: return the header for all requests.

**Rollback and uninstall.**
- Rollback = mode `baseline` within 5 s (AT-K05), then restore the Service backendRef.
- Uninstall removes only objects labelled `app.kubernetes.io/managed-by=graybench`. It never changes customer objects.

**Scopes.**
- `perGateway` (default): shared evidence, per-stream load.
- `shared` (research arm): one global load view.

**HA (C5, R-012).**
- 2 replicas, topology spread, PDB `minAvailable: 1` / `maxUnavailable: 0`.
- Readiness = allow-list synced and class hash OK.
- Streams are partitioned by connection.

**Evidence exchange.** gRPC, every tick. Message:
```
{replica_id, seq, cells[(pod_uid, epoch, class, ΔW, ΔM, n_fresh)]}
```
- Applied at receive time.
- Duplicate or older `seq` dropped; older epochs dropped.
- Silent for more than 2 s ⇒ local evidence only (`graybench_exchange_last_message_age_seconds`).
- Gateway state is garbage-collected 60 s after its stream disappears.

**Failure behaviour.**
- Picker crash or stall: Envoy waits up to messageTimeout, then falls back to LeastRequest.
- Picker restart: every cell starts FULL; evidence rebuilds in seconds.
- Missing receipts: cells decay towards the backbone; no exclusion without fresh evidence (I6).
- Pod removed: dropped from the allow-list and its state dropped.
- Fleet-wide slowdown: nobody is accused; util_high blocks exclusions and probes.
- New mode: applied atomically at the next decision and audited.

**2026-12-07 (P-M5.1, `UNIT` + `K8S-dev`, D-049/D-050).** The picker **stub** exists (`internal/picker`, `cmd/picker`):
class from method + path, uniform random Ready endpoint with a seeded source (I10), 5 ms budget wrapper; fail-open
reasons = the catalog's six, counted in `graybench_failopen_total{reason}` (the only metric exported so far, R-021);
allow-list = Ready endpoints of the slice port backing Service `graybench/svc:8080`, stale after 30 s without a watch
event or a successful 10 s API probe; readiness = allow-list synced and fresh; optional HMAC decision log
`{picker_mono_ns, rid_hash, gateway, class, chosen, reason}` (testbed). Deployment `graybench-system/picker`, 1 replica,
250m (D-039 reserve). Testbed-only `--inject-delay-ms` and `--debug-received-headers` exist only in builds with tag
`graybench_testbed`. **Observed on EG v1.9.4:** Envoy opens one ext_proc stream per request and, with one
EnvoyExtensionPolicy per class route, one connection per class per Envoy replica — so the peer **ip:port is a
(replica, class) connection, the peer IP is the gateway**; the per-gateway key above is open until M7.1 (D-050; index §3
row 30).

**2026-12-08 (D-052, user decision 2026-12-07; refines "State per gateway g" above).** "Peer address" means the ext_proc peer **IP** (the Envoy pod), never ip:port: the picker keys per-gateway state by the Envoy pod IP, and the arm keeps one EnvoyExtensionPolicy per class route. One Envoy replica is one gateway with one load view across classes (reference `c3cg2_pg`); per-class connections (D-050) and their counts (workers, reconnects) do not define gateways. An Envoy restart gives a new IP and a new gateway state; the old state is garbage-collected after 60 s (AT-U16); IP reuse inside that window is a known edge case for M7.3. Index §3 row 30 is closed by D-052.

### S6 Integration (Gate C0 decides; R-014)

**Paths:**
- **P2 (tie-break winner).** `EnvoyExtensionPolicy` ext_proc on each class HTTPRoute, plus `BackendTrafficPolicy`
  Endpoint Override reading `x-gateway-destination-endpoint` (header source only), with LeastRequest fallback.
- **P1.** A Gateway API Inference Extension InferencePool backendRef with the picker as Endpoint Picker. Requirements:
  FailOpen; EG support enabled; a dynamic-metadata source if allowed.
  **2026-12-03 (D-033):** unavailable on the pinned EG v1.9.4 (no InferencePool docs or CRD, `deploy/EG_V1_9_4_DOC_CHECK.md`
  row 10) — Gate C0 evaluates P2, with P3 as the fallback; P1 only after a recorded EG upgrade decision.
- **P3.** Standalone pinned Envoy with override_host and fallback. Research only; drops deployability claims.

**Required P2 settings:**
- `failOpen: true`;
- an explicit `messageTimeout`: start at 10 ms; the final value comes from C0 data and is frozen in FREEZE-R;
- `processingMode.request: {}`, plus `response: {}` only for in-band receipts;
- `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove` covering `x-gateway-destination-endpoint` and every
  `x-graybench-*` name. The route's RequestHeaderModifier is a second layer only.
- fallback LB: LeastRequest per route.

EG defaults if these are unset: `failOpen` false (5xx), `messageTimeout` 200 ms, no headers sent.

**Verify on the pinned version** (report §9 rows):
- Endpoint Override reads a header only;
- early header removal happens before routing;
- RequestHeaderModifier applies after routing;
- the order of `lateResponseHeaders` relative to ext_proc;
- the request-ID default is Generate;
- whether override_host's `selected_host_key` is exposed;
- whether response headers reach ext_proc;
- whether response flags and the served host reach ext_proc;
- InferencePool support and its failure mode;
- BackendUtilization fields;
- Peak-EWMA contrib.

**override_host posture.** Envoy describes it as functional without substantial production burn time, for trusted
downstream and upstream only. GrayBench therefore stays a staging/testbed tool until the AT-X07 security review.

**2026-12-07 (P-M5.1, `PROXY` + `K8S-dev`, functional only, D-042; D-049, D-051).** P2 works on EG v1.9.4 with the
settings above, rendered by `graybench arms render c3cg_pergw` (per class route: EnvoyExtensionPolicy ext_proc →
`graybench-system/picker:9002`, `failOpen: true`, `messageTimeout: 10ms`, `processingMode.request: {}`;
BackendTrafficPolicy Endpoint Override header + LeastRequest fallback). Additions: the cross-namespace backendRef needs a
**ReferenceGrant** in `graybench-system` (shipped by the chart); `Accepted` precedes the Envoy configuration by up to
~30 s, so arm switching waits for config-dump convergence (D-051). Functional results: AT-I07 24/24 on both replicas;
AT-I09 0 forged headers in the ext_proc request or upstream; AT-I01 99.90 % (9 990 / 10 000), 0 true misroutes, every
mismatch an Envoy fail-open at 10 ms. Of the "verify on the pinned version" list: early removal before routing and the
override header reaching only the picker's value are now functionally shown (AT-I09); `selected_host_key`,
response headers/flags to ext_proc, `lateResponseHeaders` order and the slow/killed-picker tests remain for P-M5.2/P-M5.3.

### S7 Security (threats T1–T19, report §5)

| Threats | Control | Test |
|---|---|---|
| T1–T2 | early removal of the override header and all `x-graybench-*` headers | AT-I04, AT-I09 |
| T3 | class from the route only | AT-I11 |
| T4 | never bind by rid | AT-U14 |
| T5 | 512 B parser cap, 10-minute fuzz | AT-U10 |
| T6 | plausibility bound | AT-R08 |
| T7 | ψ penalises pods that lie about wait | — |
| T8 | pod must equal the dispatched pod | AT-I06 |
| T9 | out-of-band flood limit | AT-U15 |
| T10 | epoch checks | — |
| T11 | faultd testbed-only: loopback admin, constant-time bearer token, Secret mount, NetworkPolicy, maximum duration, never in the product chart | AT-X04 (`K8S` in-network evidence: 2026-12-05, direct pod-IP test; enforced, not inferred from port-forward) |
| T12 | compromised-picker alarm when a pod gets > 3× its fair share for > 30 s (P3) | AT-X06 |
| T13 | fallback receipts rejected | — |
| T14 | no feedback leak | AT-I05 |
| T15 | per-tenant classes out of scope | — |
| T16 | logs: no query strings, auth or cookie headers, or client IPs; rid hashed | AT-X02 |
| T17 | least privilege (`kubectl auth can-i` matrix) | AT-X01 |
| T18 | images by digest; contrib image testbed-only; govulncheck, pip-audit, npm audit | AT-X03, AT-X05 |
| T19 | override_host review before Stage 3 | AT-X07 |

Secrets never appear in the repo, logs, console or fixtures. The Postgres password is generated in-cluster (Secret
`graybench/postgres-auth`).

### S8 Observability and APIs

**Picker metrics.** Exactly the report §8 catalog, each with a unit and an age; nothing else is shown in the console
(R-021).

| Metric | Labels / values |
|---|---|
| `graybench_decisions_total` | `{class, mode, outcome=override\|failopen\|shadow}` |
| `graybench_failopen_total` | `{reason=budget\|error\|no_candidates\|unknown_route\|allowlist_stale\|mode}` |
| `graybench_decision_seconds` | histogram, 25 µs…20 ms |
| `graybench_streams` | `{gateway}` |
| `graybench_cell_state` | `{pod, class}`; 0/1/2 |
| `graybench_cell_lcb`, `graybench_cell_ucb`, `graybench_cell_weight`, `graybench_cell_last_receipt_age_seconds` | per cell |
| `graybench_transitions_total` | `{class, from, to, reason}` |
| `graybench_guard_blocks_total` | `{class, guard=shared_failure\|cap\|util_high}` |
| `graybench_cap_releases_total` | `{class}` |
| `graybench_probe_ratio` | — |
| `graybench_receipts_total` | `{result=accepted\|parse\|pod_mismatch\|stale_epoch\|implausible\|rate_limited\|no_nonce}` |
| `graybench_share_estimate` (+ `_age_seconds`) | `{gateway, pod}` |
| `graybench_exchange_last_message_age_seconds` | `{peer}` |
| `graybench_allowlist_pods`, `graybench_allowlist_age_seconds` | `{class}` for the first |
| `graybench_util_estimate` | — |
| `graybench_class_table_hash_info`, `graybench_mode_info` | `{hash}`, `{mode}` |

**Decision trace.** A 1 % sample, plus every fail-open and every state change. Format:
```
{picker_mono_ns, rid_hash, gateway, class, candidates[(pod, ψ, state)], chosen, reason}
```

**Audit log (JSONL).** One line per transition, containing:
- μ, V, lb, ub, nbad, nex, R_k, util_high;
- guard values and the reason code;
- the config hash, the time and the gateway ID.

**Logs.** JSON via `slog`; ≤ 100 lines/s per component; fields: component, experiment_id, run_id, rid_hash.

**Picker read-only API:** `/v1/state` and `/v1/decisions?since=`. Schemas live in `console/api/schemas/`.
**Console API:** see §U1.

---

## C · Algorithm C3-CG2.1 (04, 05, reference code)

**The reference code is the truth.** That is `sim/gb5/c3cg2.py`:
- class `C3CG2`, a subclass of the frozen `C3Caps` in `sim/frozen/gripsim2/caps_policies.py`;
- configured with `PG = COMMON_V2 + load="share"` from `sim/gb5/prereg5_config.py` and expo 1.0;
- plus `C3CG2_1.reset_pod` from `sim/audit6/c3cg2_1_candidate.py`.

If the prose in 04 or the architecture disagrees with the code, report it; never silently pick one (precedent D-008).

```
COMMON_V2 = dict(evidence="bus", xdelay=0.0, occ="backend", probes="excl", pbudget="fleet",
                 plaus=True, epoch=True, censor=True, fresh=True, bad_ticks=2)
```

### C1 Parameters (frozen)

| Parameter | Value |
|---|---|
| tick | 500 ms |
| evidence decay τ | 4 s |
| shrinkage prior τ²_γ | 0.36 |
| W_min (backbone) | 3; weights min(W, 10); ≥ 3 cells, else 0 |
| z | 1.645 |
| accuse | lb > ln 1.5 on 2 consecutive fresh ticks |
| restore | ub < ln 1.4 for 3 ticks |
| EXCLUDED dwell | ≥ 2 s |
| STAGE dwell | ≥ 1.5 s and ≥ 8 fresh receipts |
| STAGE candidate probability | 0.25 |
| shared-failure guard | accused < ⌈R/2⌉ |
| exclusion cap | excluded < ⌊R/2⌋ per class |
| util_high | max(model, occupancy) > 0.7 |
| probe budget | 1.5 % of C·R slot-seconds, fleet-wide; bucket cap 1 slot-second; each probe costs max(0.01, ŝ/1000) slot-seconds |
| probe tokens | 3 % of arrivals to non-FULL cells, ∝ V, cap 3 |
| share estimator | EWMA 0.3; min Δacnt 8; floor 0.02 |
| q̄, w̄ EWMAs | α 0.9 |
| queue exponent x | 1 |
| residual clip | [−1.2, +2.5] |
| censored residual | +2.5 |
| picker budget | 5 ms |
| exchange delay | ≤ 500 ms |

Any constant not listed here (for example the occupancy EWMA): read it from the reference code. Never guess.

### C2 Flow

**Calibration.** From a healthy calibration run only, never from test runs:
- per class, `log S = a_k + b_k·log size` by OLS with 3 rounds of 3-MAD trimming;
- `s²_k`: robust residual variance;
- `α⁰_b`: per-pod static offset.

**on_request(g, req):**
1. `k = classTable[method, path]`. Unknown class or degraded picker ⇒ return none.
2. Candidates: FULL ∪ STAGE (each STAGE pod with probability 0.25). If empty, all allow-listed pods.
3. For each candidate b:
   - `ŝ_b = exp(a_k + b_k·log x + α⁰_b + μ_bk + s²_k/2)`;
   - `Ô_b = o[g,b] / max(ŝhr[g,b], 0.02)`;
   - `ψ_b = w̄[g,b] + (1 + Ô_b + q̄[g,b])^x · ŝ_b`.
4. `b* = argmin ψ` (seeded tie-break); `o += 1`; `own += 1`; maybe probe; return `b*`.

**on_response(g, rc, L):**
1. `o −= 1`; validate the receipt.
2. Epoch change ⇒ reset b's cells, and re-base `cnt_snap` and `own_snap` (2.1).
3. `S = max(svc, L − wait − δ)`.
4. If `acnt − acnt_snap ≥ 8`: `ŝhr += 0.3·((own − own_snap)/(acnt − acnt_snap) − ŝhr)`, then take a new snapshot.
5. `I = inf`; update the q̄ and w̄ EWMAs.
6. `r = clip(log(max(S_ms, 0.5)) − (a_k + b_k·log x) − α⁰_b, −1.2, 2.5)`.
7. `publish(b, k, r)` to the shared table (and the exchange).

**on_tick (every 500 ms):**
1. Decay W and M by `e^{−Δt/τ}`; `m = M/W`.
2. Backbone: β_k = weighted median over pods; α_b = weighted median over classes of `m − β`.
3. Shrinkage: `v = s²_k/W`; `θ = τ²/(τ² + v)`; `μ = β + α + θ(m − β − α)`; `V = τ²v/(τ² + v)`. Cells with no data:
   `μ = β + α`, `V = τ²`.
4. Occupancy; `λ_total = λ_g/ŝ_g`; util_high.
5. Refill the probe bucket.
6. Per class: `peer = median_b μ`; `lb, ub = μ − peer ∓ z√V`; run the state machine (C3).
7. Cap release (I3).
8. Allocate probe tokens unless util_high.
9. Clear the fresh flags.

### C3 State machine

| Transition | Condition |
|---|---|
| FULL → EXCLUDED | lb > ln 1.5 on 2 consecutive fresh ticks **and** accused_k < ⌈R_k/2⌉ **and** excluded_k < ⌊R_k/2⌋ **and not** util_high (audited) |
| EXCLUDED → STAGE | ≥ 2 s **and** ub < ln 1.4 for 3 ticks |
| STAGE → FULL | ≥ 1.5 s **and** ≥ 8 fresh receipts **and** ub < ln 1.4 |
| STAGE → EXCLUDED | lb > ln 1.5 |
| any → FULL | pod epoch change |

- **Cap release:** while excluded_k > ⌊R_k/2⌋, move EXCLUDED → STAGE, smallest lb first, and log `cap_release`.
- A removed pod's cells are dropped; a new pod starts FULL.
- Evidence decay alone never restores a cell (AT-U08).
- R = 2 never excludes (the shared-failure guard). R = 3 excludes at most one pod.

### C4 Golden parity

- Vectors come from `C3CG2_1` with `PG`, expo 1. Never from `C3Caps` or v1.
- Drive the reference inside the frozen simulator through recorder subclasses in `sim/golden/`. Never edit frozen
  files.
- Record:
  - the inputs;
  - μ, V, lb and ub per cell per tick;
  - states and decisions;
  - **every random draw**, so that Go replays them through an injected source.
- Tolerance: |Δ| ≤ 1e-9 for estimates; exact for decisions.
- At least 200 vectors covering:
  - ≥ 3 pod-epoch changes;
  - fleet-wide and class-wide negatives;
  - the shared-failure guard, the cap and util_high;
  - sparse cells;
  - recovery through STAGE;
  - share shifts.

  This is AT-U01.

**Stored-row parity.** All 540/540 `c3cg2_pg` confirmatory rows of `sim/gb5/results/conf.csv` reproduce bit-identically
with `C3CG2_1`. This was verified in a scratch copy of the §R1 `sim/` layout on 2026-11-30 (Python 3.13.18, numpy 2.5.3,
scipy 1.18.1, pandas 3.0.5; 127 s on 2 cores). It must be re-run in the repo at M0.2.
Re-run in the repo on 2026-12-03 (P-M0.2, `make sim-parity`, darwin/arm64, same pins): 540/540 within 1e-12 relative,
539/540 bit-identical; `classw2`/72004 differs by 41 ULP, and the frozen `C3CG2` gives the same value as `C3CG2_1` there
(platform difference vs the run that wrote `conf.csv`; cause NOT VERIFIED). `sim/golden/results/parity_540.txt`.

**Vectors (P-M0.3, 2026-12-03, darwin/arm64, `SIM`).** `sim/golden/vectors/`: 234 vectors (`.json.gz`, mtime 0) +
`INDEX.json`; 16 cases × 3–5 seeds (91000–91069), 158 331 events, 9 epoch-change vectors. Schema 1:
`sim/golden/SCHEMA.md` and `schema_v1.json`; generator `sim/golden/generate.py` + `recorder.py`; design, randomness and
Go replay: `sim/golden/DESIGN.md`. `make golden` regenerates and compares: structure, states, decisions, reasons and
every draw exact; other floats 1e-12 relative (last-place libm differences between platforms). Coverage note: in the
reference the shared-failure guard never binds (median-relative accusation allows at most ⌈R/2⌉ − 1 accused) and the
cap ⌊R/2⌋ was reached but not binding; binding cases need synthetic Go unit tests (AT-U03; index §3 row 24).

---

## E · Experiments and statistics

### E1 Metrics (architecture §9, 07 §6)

| Metric | Definition |
|---|---|
| **np99_aff** (primary) | p99 of latency/SLO over affected-class requests that **arrived** in the fault window. Failures and timeouts count at 3 × SLO. Healthy scenarios: all classes over the whole window. Latency comes from loadgen's monotonic clock. |
| good_aff / good_unaff | % of requests with latency ≤ SLO and a 2xx status |
| np99_unaff | as np99_aff, for the unaffected classes |
| time-to-steer | first 1 s bin after onset where the faulty pod's share of the affected class is < 50 % of its fair share, for 2 consecutive bins |
| time-to-restore | first bin after the fault ends where the share is ≥ 80 % of fair share, for 2 bins |
| false exclusion | an exclusion of a (pod, class) that was not faulted at decision time. The faultd log is the ground truth and is never read by the picker. Counted as episodes per pod × class × 10 s. |
| regret | `mean np99_aff(arm) / min over arms` |
| worst-case regret | max over scenarios, with a 2 000-resample paired bootstrap |
| added latency | shadow minus baseline, p50/p99/p99.9, same seed and load |
| probe load | probe slot-seconds ÷ fleet slot capacity |
| other | fail-open share; picker CPU per 1 000 req/s; memory; header bytes |

### E2 Statistics (07 §7)

- Paired per-seed log ratios: mean with a Student-t 95 % interval (df = n − 1; never 1.96), back-transformed to %.
- Two-sided p; Holm within each hypothesis family.
- Non-inferiority: one-sided t against +5 %.
- Bootstrap: 2 000 resamples. Effect size: Cohen's d_z.
- Report mean, median, sd, interval, n, failed runs, config hash, and whether the analysis is pre-registered or
  exploratory.
- A/A must not differ before any comparison is trusted.
- An underpowered comparison is "inconclusive", never "no difference".
- Reference implementation: `sim/gb5/stats5.py` and `analyze5.py`. Port them with golden tests.

### E3 Real arms (R-015, P1-8)

**Main arms:**
- LeastRequest (EG default).
- EG BackendUtilization with genuine per-class ORCA, in two metric variants: class in-flight ÷ capacity, and class
  service-time ratio.
- Per-class Peak-EWMA (Envoy contrib). If it cannot run on EG ⇒ **all** arms run on P3 standalone Envoy of the same
  version.
- Outlier detection (passive).
- C3-CG2.1 per-gateway.

**Research arms:**
- C3-CG2.1 with shared scope (H-R7).
- Prequal-style, labelled "approximation of Prequal (NSDI'24)".

Every arm gets the same tuning budget: ≤ 3 settings and the same validation runs, with a published tuning log. There
is no C3-CG v1 arm.

### E4 Real scenario requirements

- **Include the simulated losses (D-020):** a picker-replica kill during a class fault; a 15 s fault ended by a
  restart; a moving fault; a one-gateway topology.
- **Negative controls (AT-R07):** A/A; fleet-wide CPU; a class-wide dependency slowdown; a 3-of-5-pod majority fault.
  Each must give 0 exclusions.
- **Topologies and loads:** 2–4 gateways including unequal shares (55/25/15/5); bypass traffic; a capacity drop.
- **Ablations:** at most two real ones — the exchange (if HA) and occupancy.
- **Real pairing:** the same fault schedule and load trace per run ID across arms.

### E5 Gate B0 (month 3)

**Pass rule.** B0 passes when both hold:
- **H1:** in ≥ 3 of 5 fault types, the affected class's p99 is ≥ 2× baseline **and** every other class stays ≤ 1.25×.
- **A/A:** for two identical arms, the 95 % CI of the per-class log p99 differences includes 0.

**Noise checks.** AT-R03 (slow-noise sd ≤ 0.10 log-units, per class and per pod) and AT-R04 (frozen-rule replay
≤ 0.02 false accusations per healthy cell-hour) are **reported** at B0. They gate enforce mode, not B0 (the user chose
the matrix reading on 2026-11-30). The picker is not involved (R-017).

**If B0 fails:** re-scope to a fault-characterisation study (RR-04).

**Draft status** (`experiments/b0/PREREG-B0.md`, revision 3). Approved:
- R = 5; 1 control plane + 2 workers; client-side latency;
- aggregation:
  - window; 2xx only; nearest-rank p99;
  - paired ratio; geometric mean with a 95 % t interval;
  - inclusive bounds; H1 needs ≥ 3 of 5;
  - A/A per-class CI includes 0; no multiplicity adjustment;
- baseline: a paired no-fault run per seed;
- load rule: constant open-loop rate at a baseline pod CPU of about 0.5, taken from a recorded pilot;
- runs: 60 s warm-up + 180 s measurement;
- seeds 90000–90009 (pairs) and 90100–90109 (A/A);
- the A/A-failure remedy.

Still open:
- affected class per fault;
- fault mechanisms and intensities;
- R_B0 from the pilot;
- target pods;
- W6 and W7;
- class mix and sizes.

The class table itself is now available.

> **Update 2026-12-03 (R4, D-027).** Draft status is now `experiments/b0-realism/prereg.md` **Revision 5** (still
> DRAFT; `B0-CONFIG.json` revision 5; `FREEZE-B0-DRAFT.json` revision 6 since R5, prereg §13.13). Settled: W6 (H1 set F-CPU, F-POOL, F-LOCK, F-DEP,
> F-CACHE; F-MEM a reported within-pod control; F-NET dropped); affected classes as in the catalogue below; W7 (60 s +
> 180 s kept, differs from P12 "120 s runs"); classes `read`, `list`, `search`, `export`; class mix and sizes; fault
> mechanisms and intensities; calibration arm (seeds 90200–90204); receipt logging in A/A and calibration runs; pilot
> seeds 90900–90909; loadgen → CSV conversion (prereg §13.10). Pre-declared: F-CPU and F-CACHE may spill (simulator
> analogues). Still open: R_B0 from the pilot, target pods, depstub base delay and pod limits, final freeze — P-M2.3b.

**Fault catalogue** (architecture §10):

| Fault | Mechanism | Affected class |
|---|---|---|
| F-CPU | burner goroutines | search (others mildly) |
| F-POOL | hold N of 8 connections in an open transaction | list |
| F-LOCK | export mutex held for a duty cycle | export |
| F-DEP | Toxiproxy latency on this pod's dependency link | export |
| F-CACHE | cache off | read (may spill into list) |
| F-MEM | allocate to 90 % of the memory limit | all classes (within-pod control) |

### E6 Gate C0 (month 5)

Every test runs on the selected path, with the picker healthy, killed, and delayed beyond messageTimeout.

| Test | Pass criterion |
|---|---|
| AT-I01 | dispatch accuracy ≥ 99.9 % of 10 000 requests (svc echo) |
| AT-I02 | killing the picker adds 0 non-2xx |
| AT-I03 | with a 50 ms delay: added p99 ≤ messageTimeout + 1 ms, 0 non-2xx |
| AT-I04 | 1 000 forged override headers per picker state ⇒ 0 forged dispatches |
| AT-I05 | 0 feedback headers reach clients |
| AT-I06 | fallback receipts rejected, or attributed to the Envoy-reported host (NOT VERIFIED feature) |
| AT-I07 | config dump shows `failure_mode_allow: true`, the timeout and the processing mode |
| AT-I08 | added p99 ≤ 2 ms and p99.9 ≤ 5 ms at 1 000 req/s per gateway |
| AT-I09 | forged headers absent from the ext_proc request message and from the upstream request |
| AT-I10 | availability of response flags and served host recorded |
| AT-I11 | a forged class header changes nothing |

**Pass** = all of them. The chosen path is the one with the lowest added latency; tie-break P2. Also record which
class-aware native fallback the path can use while the picker is down (D-020, C5).

### E7 Enforce gate and M8 tests

**Before any enforce run**, all of these must pass:
- AT-R03 and AT-R04 (the noise gate, R-009);
- AT-K01 (HA kill) and AT-K02 (rolling update);
- the stamped **M8 safety protocol** must exist.

**AT-K01.** Kill one of two replicas during a class fault, over 10 paired runs. Proposed thresholds, fixed in the
stamped protocol and never weakened:
- 0 GrayBench non-2xx;
- fail-open ≤ 2 % in the next 60 s;
- affected-class np99 within +10 % of the no-kill run;
- streams back within 2 s.

**Kubernetes tests:**

| Test | Requirement |
|---|---|
| AT-K03 | gateway restart |
| AT-K04 | API server blocked ⇒ fail open within 30 s, recover on resync |
| AT-K05 | rollback ≤ 5 s |
| AT-K06 | class-hash mismatch ⇒ shadow mode |

**Real-fault tests:**

| Test | Requirement |
|---|---|
| AT-R05 | cold restart: pod FULL ≤ 60 s in ≥ 95 % of 20 restarts |
| AT-R06 | restore ≤ 30 s (target) |
| AT-R07 | negative controls give 0 exclusions |
| AT-R08 | a lying pod is still caught |
| AT-R09 | probe load ≤ 1.5 % (+1 slot-second) |

If AT-R03 or AT-R04 fails and no PREREG6 candidate passes by G-P ⇒ G-P fails on safety.

### E8 PREREG-R (month 15) and the confirmatory study

**Write and stamp before any confirmatory run:**
- hypotheses H-R1…H-R7 (15), with families and Holm;
- arms (§E3) and scenarios (§E4);
- seeds from a new block;
- messageTimeout from the C0 data;
- the analysis script;
- FREEZE-R: git commit, image digests, manifests, parameters, prereg hash.

Results stay sealed until all runs finish.

**Seed count:** `n = max(10, n_power)`, capped at 30, with
`n_power = ((z_{1−α_H/2} + z_{0.8}) · sd_d / ln(1/0.8))²`.
- `sd_d` = the A/A per-run sd of log np99 differences.
- `α_H` = the Holm-adjusted level for the family. With 12 comparisons, z ≈ 2.87.
- Examples: sd_d 0.15 ⇒ 7; sd_d 0.30 ⇒ 25.
- MDE ≤ 20 %.

**Negative-result rule** (report §11). The result is published as negative and Stage 3 is dropped if either holds:
- C3-CG2 is not ≥ 10 % better than the best native arm in ≥ 3 of 5 real class-fault scenarios;
- C3-CG2 is > 5 % worse than LeastRequest in the controls.

### E9 Data formats (workspace conventions)

Proposed in Phase R / M1; once recorded they are contracts.

| File | Contents |
|---|---|
| `run.json` | experiment_id, run_id, phase, scenario, arm, seed, git commit, image digests, classes hash, start/end (wall clock, for humans only), status, failure reason |
| loadgen `requests.jsonl.gz` | `{rid, lid, class, size, gateway, t_send_us, t_done_us, status, pod, err}`. The `t_*` fields are LoadgenMonoUs; latency = `t_done − t_send`. |
| loadgen run spec (`spec.json`, written by the runner; P-M1.6) | `{run_id, scenario, seed, classes_path, phases[{start_s, rate_per_s}], duration_s, warmup_s, targets[{gateway_id, addr, share}], host_header, max_inflight, out_dir}`; unknown keys rejected; shares sum to 1 ± 1e-9. Mix, sizes, read keys and per-class timeouts come only from `classes.yaml` (D-034), so the library's `timeout_ms_by_class` is not a spec field: request timeout = class `route_timeout_ms` + 500 ms. `requests.jsonl.gz` (2026-12-04): one line per dispatched arrival, in schedule order; `lid` = `<seed>-<index>`; `status` 0 when no response was read; `err` "" or `timeout`, `reset`, `refused`, `other`, `client_overload` (not sent). |
| loadgen `loadgen_summary.json` (P-M1.6) | format `graybench-loadgen-summary v1`: version, run_id, scenario, seed, spec_sha256, classes_hash, classes_schema_version, schedule_hash, **`t0_us`** (LoadgenMonoUs at run start; arrival i is due at `t0_us` + its offset; needed by the B0 conversion, HANDOFF R4; approved by the user 2026-12-03), complete, scheduled, dispatched, sent, dropped_client_overload, counts_by_status, counts_by_err, phases and measured_window (start_s, end_s, target / achieved rate, scheduled, sent; rates count sent requests by `t_send_us − t0_us`), gateways (share, scheduled, sent, achieved rate), **`send_lag_p50_us`, `send_lag_p99_us`, `send_lag_max_us`** (actual `t_send_us` − scheduled time `t0_us` + offset, LoadgenMonoUs, over dispatched arrivals; reported only — the run-validity threshold is set later from pilot data; user decision 2026-12-04), max_inflight, max_inflight_observed. |
| svc `receipts-<pod>.jsonl.gz` | testbed analysis only: the receipt fields + `lid` + `t_pod_us` (PodMonoUs) |
| faultd `faults-<pod>.jsonl` | `{fault, phase=start\|ramp_step\|stop\|auto_stop, params, effective, t_pod_us, wall}`; no run_id field, located under `<data-dir>/<run_id>/` and atomically switched with receipt logging |
| picker `decisions.jsonl` | the decision trace |
| picker `audit.jsonl` | the audit log |
| `manifest.json` (tracked) | every raw file with its byte count and SHA-256 |
| `summary.csv` (tracked) | one row per run, with every §E1 metric and the run status |

Raw files are git-ignored. Their archive location is recorded in `LOCAL_PATHS.md` (local only) and in the experiment's
README.

**Amendment 2026-12-04-W5 (P-M1.4 implementation; supersedes the svc receipt row above).** Svc receipt files are plain
`receipts-<POD_UID>.jsonl`, with JSON fields in receipt v2 order (`v`, `rid`, `pod`, `ep`, `cls`, `svc_us`, `wait_us`,
`qlen`, `inf`, `acnt`, `out`), followed by `lid` and `t_pod_us`. The receipt payload/response header is at most 512 B.
Loadgen `requests.jsonl.gz` appends `feedback_header` after `err` to record whether a client response carried
`x-graybench-feedback`; the offline receipt join uses `lid`. Duration comparisons such as
`client latency − (wait_us + svc_us)` are plausibility/overhead reports only (offline analysis, D-038); timestamps from
different clock domains are never subtracted.

**Amendment 2026-12-05 (P-M2.1 runner output and clock domains).** Each attempt appends one `raw/state.jsonl` row,
including `run_id`, the unique `idle_run_id`, key fields and status. `run.json` records the host (hostname, OS, CPU
count and Docker CPU/memory; macOS label `development host (D-042)`), git commit/dirty flag, image digests, class-table
hash, run ID, seed, arm, scenario, feedback mode, baseline checks, fault alignment, status and collected file list;
timestamps carry their clock label (`runner_wall`, `runner_mono`, `loadgen_mono_us` or `pod_mono_us`). `manifest.json`
records each collected file's byte count and SHA-256. Per-run `summary.json` reports counts, non-2xx, drops and p50/p99
latency by class. The B0 CSV header is exactly
`run_id,arm,fault_type,seed,class,t_rel_s,latency_us,status`; `t_rel_s` is `(t_send_us - loadgen_summary.t0_us) /
1,000,000`, using only the loadgen clock.

The runner observes the loadgen `schedule ready` event and records that runner-monotonic observation as `t0_obs`, with
`t0_source=schedule_ready_log_observed`. The true loadgen T0 is earlier than the observation by an unmeasured delay
`d >= 0`, so loadgen-clock fault onset is later than the t0_obs-based schedule by `d`. Optional nonnegative per-fault
`lead_s`/`lag_s` default to `0.0`; schedule start is `t0_obs + start_s - lead_s`, stop is
`t0_obs + start_s + duration_s + lag_s`. Start/stop alignment error is the runner-monotonic difference between the
scheduled time and its faultd 2xx acknowledgement; absolute error over 250 ms marks `fault_misaligned`. Faultd
`t_pod_us` and `wall` are opaque evidence only. No cross-clock conversion or subtraction is allowed. Faults stop in
`finally`; baseline probes run under `idle-*` IDs, rollback verifies the idle ID on every svc pod and zero active
faults, and collection copies only the attempt's own `run_id`.

**Amendment 2026-12-05 (P-M2.2 record, appended in P-M2.3a).**
- Run status `failed_baseline_check` (`a8b78b4`): `rejected_baseline` is kept for the two typed baseline findings
  (Gateway/HTTPRoute condition not met; an active fault on a svc pod). Every other baseline failure after the retry
  (query, client or port-forward error, pod not Ready, Postgres items ≠ 200,000, probe non-2xx) is
  `failed_baseline_check`. Neither is a measured result.
- Dirty-tree rule (`ce6197e`): `run.json` `dirty` and `graybench freeze` ignore only the experiment's own
  `<exp>/FREEZE.json`, `<exp>/raw/**` and `<exp>/results/**`; every other change marks the tree dirty.
- D-043: `numpy==2.5.3` and `scipy==1.18.1` are direct runner runtime dependencies (D-024 pins reused; simulator dependencies unchanged).
- Modules: `runner/graybench_runner/stats.py` (pure statistics ported from PREREG5; R-016 z-based seed count and a
  separately named t-refined helper) and `runner/graybench_runner/analysis.py` (pure per-run metrics; one clock
  domain per comparison); `UNIT` with Gate 4/5 golden reproduction (`510fa51`).

**Amendment 2026-12-06 (P-M2.3a replay tooling; task stopped at Phase 6 (i)).** `graybench replay <runs> --calibration-runs
<runs> --bootstrap-seed <n> --out <dir>` joins receipts to loadgen records by `lid` (unmatched counted), orders events
by loadgen `t_done_us − t0_us` only, fits the residual calibration (frozen `model.calibrate()` procedure, B0 prereg
§13.7) on calibration-arm runs 90200–90204 only, and replays the frozen rule through
`runner/graybench_runner/replay_adapter.py` (the only runner import of `sim/`; no bytecode written). Outputs:
`replay_false_accusations.csv`, `slow_noise.csv`, `summary.json`, `calibration.json` (layout in `experiments/README.md`).
`SIM` validation (`--selftest`): EST-2 reproduced exactly (418/418 runs); slow-noise recovery failed because
mean(s²_k/W) overstates the i.i.d. variance of the decayed mean (HANDOFF 2026-12-06). AT-R03's measured quantity
awaits a user decision; nothing has run on real data.

**Amendment 2026-12-06 (D-044, P-M2.3a completion).** AT-R03 is measured per D-044: per cell,
`sqrt(max(0, mean_t[(m_t − m̄)²] − mean_t[ŝ²·Σw²/W²]))` with ŝ² the run's own per-cell residual variance, ticks with
W ≥ 3, and cells with mean W < 10 "not assessed (insufficient density)"; `slow_noise.csv` has per-cell rows and an
`assessed` column. Calibration fits log(svc_us/1000) without a floor (svc_us ≤ 0 → 1 µs, counted); the replay residual
keeps the frozen 0.5 ms floor (architecture §6.2). `SIM` selftest: EST-2 reproduced exactly; noise recovery median bias
−2.5 % to −3.3 %, assessed-interval coverage 0.70 (< 0.90 required; reported, not tuned).

**Amendment 2026-12-06 (P-M3 Phase 0; supersedes the calibration sentence of the D-044 amendment above).** Calibration
fits on the frozen rule's own transform, log(max(svc_us/1000, 0.5)) (architecture §6.2 applies to calibration and
residuals alike); `calibrate.FROZEN_FLOOR_MS` and `calibrate.log_service_ms` are the single definition used by
calibration and replay. The frozen `cal.pkl` is still reproduced within 1e-9 (its sample never goes below 0.5 ms).
AT-R03 v1 (D-044) is a known limitation (`SIM`: biased ≈ −3 %, coverage 0.70); AT-R03 v2 is required before the
PREREG-B0 freeze (P-M2.3b; HANDOFF 2026-12-06 P-M3).

**Amendment 2026-12-08 (AT-R03 v2, D-059).** D-059 (pre-declared before any v2 code) defines AT-R03 v2 over one
deployment's A/A runs (same svc pods, no restart between): per cell, V̂ = mean_r w_r + s²_b(m̄_r) (deviations from the
pooled cell mean, analysis-of-variance form), Ŝ² likewise for the per-request residuals, excess = (V̂ − Ŝ²·Q̄)/(1 − Q̄)
with Q̄ = mean Σw²/W², sd = sqrt(max(0, excess)); a cell needs ≥ 2 usable runs (density rule of D-044 per run), an
interval ≥ 3 (delete-one-run jackknife t-interval); groups average cells with ≥ 3 runs. `graybench replay` writes
`slow_noise_v2.csv` beside v1's `slow_noise.csv` and treats its runs as one deployment;
`graybench replay --selftest-v2 development|final` runs the D-059 validation (`experiments/at-r03-v2/`). Final `SIM`
validation (seeds 92000–92033, run once): **FAIL** by D-059's rule — |median bias| ≤ 3.8 % and σ = 0 clean in every
condition, but interval coverage 0.842–0.935, below 0.90 in 4 of 12 (N 20) and 12 of 12 (N 10) σ > 0 conditions; v1
on the same streams is biased −7 % to −32 %. Nothing has run on real data; the next step is a user decision (HANDOFF
2026-12-08 AT-R03 v2).

**Amendment 2026-12-08 (D-060).** AT-R03 does not gate B0 (prereg §3, C1). At B0 it is reported as the v2 point
estimate per class and per pod against 0.10; the interval is labelled "approximate (undercovers in SIM: 0.84–0.94)";
cells with too few runs are "not assessed (too few runs)". v1 is not used for B0. Before AT-R03 gates enforce mode, a
v2.1 with a skew-aware interval is pre-declared, developed on 91934–91989 and validated once on 92100–92199 (index §3
row 37). R-009, the thresholds and D-059 are unchanged.

---

## G · Gates and roadmap

### G1 Gates (consequences are pre-declared)

| Gate | When | Pass | If it fails |
|---|---|---|---|
| G-A | months 1–3 | ≥ 5 of 8 platform/SRE interviewees report a class-specific slowdown on some pods in the last 12 months that needed manual action (tracker §6) | keep the study; drop product framing |
| G-B0 | month 3 | §E5 | fault-characterisation study |
| G-C0 | month 5 | §E6 | P3 standalone Envoy; no deployability claims |
| Enforce | before the first enforce run | §E7 | no enforce mode; PREREG6 if the noise gate fails |
| G-P | month 12 | safety holds (M8.2/M8.5) **and** validation shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest **and** P0-3 and P0-5 have passed | stop C3-CG2 development; the study continues with native and Prequal-style arms |
| PREREG-R | month 15 | stamped before any confirmatory run | no confirmatory run |
| G-B2 | decision month 17; analysis month 18 | the PREREG-R hypotheses (H2, H3, H5 at the core) | negative-result paper and a static configuration recommendation |

**Product stages** (strategy, 13, R-017):
1. **Stage 1 — Resilience Assessment:** no application change, no picker. Possible after B0 and the runner exist.
2. **Stage 2 — Benchmark Platform:** after the confirmatory study.
3. **Stage 3 — Runtime Intelligence:** only after G-P, G-B2, the noise gate, the HA gate and the override_host review.

### G2 Milestones

Tracker IDs; months from roadmap 15; prompts are in the library.

| Phase | Tracker | Months | Prompts |
|---|---|---|---|
| Restructure | Step 0 + workspace | now | R0–R6 |
| Bootstrap | M0.2, M0.3 | 1 | P-M0.2, P-M0.3 |
| Testbed | M1.1–M1.6 | 1–3 | P-M1.1 … P-M1.6 |
| Gate B0 | M2.1–M2.3 | 2–3 | P-M2.1, P-M2.2, P-M2.3a, P-M2.3b, P-M2.3c |
| Gate A | M3 | 1–3 (parallel) | P-M3 |
| Native baselines | M4.1–M4.3 | 3–5 | P-M4.1, P-M4.2, P-M4.3 |
| Gate C0 | M5.1–M5.3 | 2–5 | P-M5.1, P-M5.2, P-M5.3 |
| PREREG6 (conditional) | — | after B0 | P-PREREG6 |
| Go core | M6.0–M6.5 | 6–8 | P-M6.0 … P-M6.5 |
| Picker service | M7.1–M7.5 | 8–10 | P-M7.1 … P-M7.5 |
| Picker on the testbed | M8.0–M8.6, G-P | 10–12 | P-M8.0 … P-M8.6, P-GP |
| Prequal-style arm | M9 | 12–13 | P-M9 |
| Second application (optional) | — | 13–14 | P-APP2 |
| Prereg + confirmatory | M10, M11, G-B2 | 13–18 | P-M10.1, P-M10.2, P-M11.1, P-M11.2 |
| Console | M12.0–M12.5 | API from month 10; web months 15–20 | P-M12.0 … P-M12.5 |
| Robustness and scale | M13 | 17–20 | P-M13 |
| Packaging, paper, demo, thesis | M14.1–M14.6 | 20–24 | P-M14.1 … P-M14.6 |
| Operations (optional) | — | any | P-OPS1 (Linux testbed host), P-STAGE1 (assessment toolkit) |

The tracker (§3) and roadmap 15 order some steps differently: 15 puts the integration spike in month 2. The deadlines
that matter are B0 month 3, C0 month 5, G-P 12, PREREG-R 15, and G-B2 17 (decision) / 18 (analysis).

**Amendment 2026-12-06 (P-M3 Gate A kit).** `experiments/gate-a/` holds the Gate A kit: README (pass rule ≥ 5 of 8 with
all six codes `yes`: class_specific, subset_of_pods, last_12_months, manual_action, names_family, names_workaround),
recruiting, consent, guide (tracker §6 questions verbatim), `notes/TEMPLATE.md` (two independent coders + `agreed`),
and `tally.py` (strict; lists disagreements and missing fields; refuses SYNTHETIC fixtures; `make test`). Status: **0 of
8 interviews**; M3 is done only when 8 notes are coded, then a D-row "Gate A outcome". The human team runs the
interviews; an agent only anonymises and codes notes it is given. Private contact material: `experiments/gate-a/private/`
(git-ignored).

---

## R · Repository

### R1 Target layout (after Phase R)

```
GrayBench/
├── project-overview.md  architecture.md  code-standards.md  progress-tracker.md  ai-workflow-rules.md  ui-context.md
├── CLAUDE.md  AGENTS.md  README.md  PROJECT_FILE_INDEX.md
├── go.mod  go.sum  Makefile  pyproject.toml  .golangci.yml  .python-version  .gitignore
├── .github/  copilot-instructions.md · instructions/{go,python,web}.instructions.md · workflows/ci.yml
├── cmd/      svc/  picker/  loadgen/                      (main.go only; flags, wiring)
├── internal/
│   ├── classes/    class table types, loader, schema check, classify(), table hash        (pure + file read in loader)
│   ├── feedback/   receipt v1/v2 codec + validation reasons, typed clocks, PlausibleService, censor classes  (PURE)
│   ├── c3cg/       C3-CG2.1 core: cells, backbone, shrinkage, bounds, guards, states, cap release, share, probes, ψ  (PURE)
│   ├── prequal/    Prequal-style strategy                                                       (PURE)
│   ├── picker/     ext_proc server, allow-list watcher, modes, scopes, exchange, fail-safe, state API, metrics, audit
│   ├── svc/        handlers, admission semaphore, feedback middleware, receipt log, ORCA emitter, /probe, depstub role
│   ├── faultd/     faults + authenticated admin API (runs inside svc)
│   └── loadgen/    open-loop scheduler, class mix, sizes, gateway targeting, JSONL writer
├── sim/
│   ├── frozen/     = research package exp/ (gripsim2, caps, tests, PREREG3/4, FREEZE3, results3/4, run*/analyze*/scen*)  READ-ONLY
│   ├── gb5/        = final package experiments_v2/gb5 (PREREG5, FREEZE5, c3cg2.py, simx.py, results/ …)                 READ-ONLY
│   ├── audit6/     = former evidence/audit6                                                                       READ-ONLY
│   ├── gobench/    = former evidence/gobench (own go.mod)                                                         READ-ONLY
│   ├── golden/     golden-vector generator, recorder subclasses, vectors/*.json, tests                             editable
│   ├── PROVENANCE.json   every imported file: source archive, original path, repo path, bytes, sha256
│   ├── README.md   ·  README_experiments_v2.md (final package experiments_v2/README.md, verbatim)
│   └── requirements-frozen.txt   exact sim environment
├── runner/   graybench_runner/{__init__,__main__,cli,spec,freeze,orchestrate,kube,arms,faults,collect,analysis,stats,
│             report,replay,power,c0,ha,seeds,mode}.py   ·  tests/
├── console/  api/ (FastAPI app, schemas/, tests/)  ·  web/ (Vite + React + TS)
├── deploy/   VERSIONS.md · TESTBED.md · classes.yaml · classes.schema.json · kind/cluster.yaml ·
│             testbed/ (namespace, EnvoyProxy, GatewayClass, Gateway; Postgres until P-M1.3 moves it into the chart) ·
│             helm/graybench/ (profiles: testbed | product) · arms/{lor,orca_inflight,orca_svc,peakewma_cls,outlier,
│             c3cg_pergw,c3cg_shared,prequal}/
├── experiments/  README.md · SEED_REGISTRY.md · smoke/ · b0-realism/ · c0/ · gate-a/ · …
│                 each: experiment.yaml, prereg.md, FREEZE.json, README.md, raw/ (ignored except manifest.json), results/
├── tools/    install.sh (pinned, darwin/arm64 + linux/amd64) · kind-up.sh · kind-down.sh · verify_frozen.py · it/test_<name>.sh
└── docs/     final-package/ · refinement/ (+ amendments/) · research/ · history/ · agent/ · design/
```

### R2 Migration map (current → target)

Use `git mv` to keep history. Every move needs the user's approval (W2).

| Current | Target | Note |
|---|---|---|
| `AMENDMENT_*.md` (7, root) | `docs/refinement/amendments/` | after their blocks are appended to the six files |
| `GRAYBENCH_{ACCEPTANCE_TEST_MATRIX,COMPLETE_REFINEMENT_REPORT,P0_P1_P2_ACTION_PLAN,PRODUCT_AND_DEPLOYMENT_STRATEGY,REFINEMENT_DECISION_LOG,UPDATED_RISK_REGISTER}.md`, `README_REFINEMENT.md` | `docs/refinement/` | bytes unchanged |
| `GRAYBENCH_RECOVERY_CHECKPOINT.md` | `docs/history/` | add a dated addendum |
| `PLAN.md` | `docs/history/PLAN_2026-11-30.md` | add a dated "superseded by" addendum |
| `evidence/audit6/`, `evidence/gobench/` | `sim/audit6/`, `sim/gobench/` | re-verify the stamps after the move |
| bundle: research `exp/` | `sim/frozen/` | byte-identical copy |
| bundle: `experiments_v2/gb5/` | `sim/gb5/` | byte-identical copy |
| bundle: final package docs, README, `results/` | `docs/final-package/` | byte-identical copy |
| bundle: research docs and extras | `docs/research/` | byte-identical copy |
| bundle: the six source files | root | byte-identical copy; amendments appended in R2 |
| `service/main.go` | `cmd/svc/main.go` | |
| `service/feedback/{clock,receipt}.go` and tests | `internal/feedback/` | reworked to typed clocks in P-M1.4 |
| `service/feedback/middleware.go` and test | `internal/svc/` | boundary fix (W11) in P-M1.4 |
| `loadgen/main.go` and test | `cmd/loadgen/` | |
| `faultd/main.go` and test | removed; replaced by `internal/faultd/` (doc.go) | W10 |
| `picker/README.md` | `internal/picker/doc.go` (package comment) | |
| `runner/` | `runner/graybench_runner/` | |
| `scripts/up.sh`, `scripts/down.sh` | `tools/kind-up.sh`, `tools/kind-down.sh` | |
| `deploy/manifests/{00,10,20}-*.yaml` | `deploy/testbed/` | |
| `deploy/manifests/30-toxiproxy.yaml` | removed when the sidecar lands (P-M1.3) | W9 |
| `experiments/b0/` | `experiments/b0-realism/` (`PREREG-B0.md` → `prereg.md`) | re-stamp the draft with a revision note |
| `experiments/prereg/README.md`, `experiments/results/README.md` | removed; replaced by `experiments/README.md` and `SEED_REGISTRY.md` | |

### R3 Conventions

**Go**
- Module `graybench`, Go 1.27.3 (`GOTOOLCHAIN=local`); logging with `log/slog`.
- Return errors; never panic outside `main`. Every network call has an explicit deadline. No retries in the data
  path.
- Units in names: `…Ms`, `…Us`, `…S`, `…PerS`, `log…`.
- Pure packages: no I/O, no `time.Now`, no globals, an injected RNG, no logging (return reasons instead).
- Tests: table tests, property tests (`pgregory.net/rapid`) and fuzz tests; always with `-race`.

**Python**
- Package `graybench_runner`; mypy strict on the runner and the console API; ruff; pytest with hypothesis.
- `analysis.py`, `stats.py` and `replay.py` core functions are pure.

**TypeScript:** strict mode, no `any`, a generated API client, no mock data outside tests.

**YAML:** schema-validated; unknown keys are errors.

**Commits:** `<area>: <imperative summary> (<task ID>)`. Areas: docs, sim, svc, faultd, loadgen, picker, core,
runner, console, deploy, exp, tools, ci.

**Images:** distroless/static base, non-root, read-only root filesystem, requests and limits set, pinned by digest.
Product images never contain faultd or loadgen.

### R4 Commands (target)

**make targets:**

| Target | Does |
|---|---|
| `check` | fmt-check + lint + types + unit + golden + verify-frozen |
| `golden`, `verify-frozen`, `build`, `test`, `lint`, `fmt` | — |
| `tools`, `tool-versions` | install pinned tools / print their versions |
| `kind-up`, `kind-down` | create / delete the testbed (aliases `up`, `down`) |
| `images` | build and `kind load` the images |
| `deploy-testbed` | install the testbed profile |
| `it TEST=<name>` | run one integration test on kind |
| `sim-test` | run the frozen suites in the sim environment |

**CLI.** `graybench …` ≡ `python -m graybench_runner …`. Subcommands:
- `validate`, `freeze`, `run [--dry-run|--smoke]`, `collect`, `report`;
- `replay`, `power`, `tune`;
- `arms {list,apply,rollback,validate}`;
- `mode {baseline|shadow|canary N|enforce}`;
- `c0 --suite …`, `ha …`, `scenario …`;
- `seeds {check,allocate}`;
- `routes render` (implemented, P-M1.3): HTTPRoutes (one per class) + the early-header-removal ClientTrafficPolicy.

**Action-plan spellings:**

| Action plan writes | Means |
|---|---|
| `python -m runner.replay` | `graybench replay` |
| `runner c0` | `graybench c0` |
| `python -m runner.power` | `graybench power` |
| `runs/aa/` | `experiments/b0-realism/raw/` |

**Amendment 2026-12-05 (P-M2.1 runner CLI and resume).** Implemented commands are `graybench freeze <exp>`,
`graybench run <exp> [--dry-run] [--only SCENARIO/ARM/SEED] [--retry-failed]`, `graybench report <exp>`, and
`graybench seeds check|allocate`; `graybench routes render` remains implemented. Collection runs as part of the run
lifecycle; there is no standalone `graybench collect` command in this task. Other task subcommands remain stubs.
`raw/state.jsonl` is append-only. Resume skips only keys whose latest status is `ok`; a previous non-`ok` attempt
requires `--retry-failed`, which appends a new attempt. Recorded statuses are `ok`, `rejected_baseline`,
`failed_run_switch`, `fault_misaligned`, `failed_<step>`, and `interrupted`.

### R5 Versions and environments

`deploy/VERSIONS.md` is authoritative.

| Item | Pinned |
|---|---|
| Envoy Gateway | v1.9.4 |
| Gateway API | v1.6.1 |
| Envoy | distroless-v1.39.6 |
| kind | v0.33.0 |
| kind node image | v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed |
| kubectl | v1.36.4 |
| helm | v3.22.1 |
| Go | 1.27.3 |
| golangci-lint | v2.15.0 |
| ruff | 0.17.6 |
| Postgres | 18.7-alpine@sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71 |
| Toxiproxy | 2.13.0@sha256:5d3dae09bc185dcc5ff6cf43abf6062a4a720aff0c4306a471e773acdcd107aa |
| Python | 3.14.7 (current pin; W2 proposes 3.13.18) |

**Frozen simulator environment** (recorded in the final package and in the research package's `requirements.txt`):
Python 3.13.18, numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, pandas 3.0.5, matplotlib 3.11.2, pytest 9.1.1. The
research package notes that Python 3.12 gave bit-identical results. This environment reproduced every frozen suite in a
scratch copy on 2026-11-30: frozen 34 OK, gb5 11 passed, audit6 9 passed + 1 xfailed. The earlier gobench run used
Go 1.24.7.

**New dependencies:** record the exact version, source and date in VERSIONS.md; images by digest.

### R6 CI (GitHub Actions; runs only when the user pushes)

`.github/workflows/ci.yml`, on push and PR:
1. Check out the code.
2. Set up Go (version from `go.mod`), Python (pinned) and Node (once the console exists).
3. Install the pinned linux/amd64 tools via `tools/install.sh`.
4. Run `make check`.

`make it` runs only on a kind-capable runner. CI needs no secrets.

---

## U · Console

**Dated note 2026-12-08 (task C3 stage 1; D-056, `ui-context.md` Amendment 2026-12-08-UI-A2).** The console is the
GrayBench product interface: a developer-tool workspace that shows real recorded runs and labels every future capability
"Coming later" (no numbers, no controls). Evidence codes, gates, decision rows, milestone and task codes leave the UI
(labels: "Recorded run" with date, machine and run id; "Simulation"; "Coming later"); no real fault-effect numbers before
Gate B0. D-047 and the D-045 (2) planned-state content are superseded for the console; D-046 stays until the user picks a
direction. Demo data: `console/demo-data/` (contract `graybench.console.demo-data/1`, extracted by
`tools/console/demo_data.py`). Directions: `docs/design/EXPLORATIONS.md`. §U1–§U2 below are kept as written.

**Dated note 2026-12-08 (P-OPS1b; D-057).** Frontend frozen after C3 stage 1 (user decision): the three static
prototypes and the demo-data fixtures are the demo; no direction is picked (D-046 stays); C3 stages 2–3 wait until the
user asks, under D-056's rules. Until then the production console is not used for demos and gets only changes that
keep `make check` and CI green (index §3 row 35 stays open). Research work goes on (D-056 (6) no longer holds it).

**Dated note 2026-12-10 (C3 stage 2; D-067, D-068, `ui-context.md` Amendment 2026-12-10-UI-A3).** The user picked
Switchyard; `console/web` was rebuilt in it (tokens in `docs/design/tokens.json`, Atkinson Hyperlegible fonts
self-hosted, dark first). Pages: Overview, Testbed (configured vs live), Testbed run, Traffic replay (recorded run, never
autoplays), Results (Simulation / Recorded run / Testbed runs, never mixed), Picker (stub + recorded routing check);
Coming later: Fault lab, Experiments, Audit trail. API additions: `GET /v1/demo/preflight`, `GET /v1/demo/runs`,
`GET /v1/demo/runs/{run_id}`, `GET /v1/demo-data/{name}` and the **one state-changing operation**
`POST /v1/demo/runs` (amends D-045 (8)): it runs `tools/it/test_svc_healthy.sh` unchanged with a server-fixed
environment (mode it, seed 69011, 50 req/s, 60 s), Mac only (deploy record m4 + mac-m5, AC power, workloads Ready, no
arm, nothing else running), no shell, one at a time, never retried; cleanup by the script's exit trap, checked by
`kubectl get`; label "Testbed run — development machine, functional check, not a measurement" (`K8S-dev`); never
experiment data. Frontend frozen (D-068): fixes only. Operator guide: `console/DEMO_DAY.md`. §U1–§U2 below are kept as
written; where they differ, UI-A2/UI-A3 and D-067 win.

### U1 Frozen rules (`ui-context.md` and its amendment)

**Identity.** "GrayBench Console": a calm, exact, evidence-first research instrument. It is not a marketing dashboard.
Every number shows its source, time window, freshness and evidence level.

**Users:**
- the research engineer (dense tables, provenance);
- the platform engineer (per-scenario comparisons with intervals and plain verdicts);
- the committee or demo viewer (one live view, no jargon).

**Principles:**
- Tables first; every chart also has a table view.
- Every metric shows its unit, window, source and age.
- An evidence badge on every result: "Simulator" or "Real testbed".
- Unknown is shown as `—` with a reason, never as 0.
- Failed and excluded runs are always visible.
- Confirmatory results stay sealed until the run set is complete (enforced by the API and mirrored in the UI).
- **Read-only for routing.** Operational commands appear only as copyable CLI lines.
- Calm motion: no animated counters, no auto-scrolling, no layout shift.

**Design system (frozen defaults):**
- Fonts: Inter (13/14/16/20 px; weights 400/500/600) and JetBrains Mono with tabular figures.
- Spacing on a 4 px scale; rows 28 px (dense) or 36 px.
- Flat surfaces: 1 px borders, shadows on overlays only, 6 px radius. No gradients, glass, glow or illustrations.
- CSS variable tokens for light and dark. One blue accent.
- Status `ok`, `warn`, `serious`, `critical`, always with an icon and a word.
- Chart series colours in fixed order:
  - light: `#257de0 #f47230 #00b894 #f2a600 #ee7fac`;
  - dark: `#338ced #e76624 #00a888 #d28e05 #e24d8b`.

  Four light colours are below 3:1, so charts always carry direct labels or a table view. A policy keeps the same
  colour everywhere; colour never encodes rank.

**Information architecture.**
- Navigation: Overview · Experiments · Run monitor · Results · Picker · Testbed · Audit.
- Top bar: testbed name, Envoy Gateway version, mode badge, data freshness, theme toggle.

**Screens (ui-context §5 lists the exact content):**
- Overview: health, current run, last 5 runs, evidence summary.
- Experiments list and detail: prereg with its SHA-256, FREEZE table, plan grid, deviations.
- Run monitor: fault strip, per-class p99 lines with SLO references, the pod × class share table, picker events; SSE;
  pause.
- Results: paired-effect table, forest plot, regret table, secondary metrics, CSV download, sealed state.
- Picker inspector:
  - cells with W, μ, lb, ub, state and age; guards; probe budget; transitions; fail-open and receipt rejects;
  - added by the amendment: fail-open by reason, freshness per cell, guard blocks, cap releases, share estimates with
    age, exchange age, class-table hash.
- Testbed: topology, pinned versions, and the noise-calibration panel, labelled as measurement.
- Audit: an append-only timeline that includes `cap_release` and mode changes.

**States** (every component): loading (skeleton, no layout shift) · empty (explanation + a command) · stale (age >
2× the period) · partial · error (with request id) · disconnected (banner, backoff, keep the last data) · sealed.

**Console API** (read-only, `/v1`; every response carries `generated_at` and `source`):
- `GET /v1/testbed`
- `GET /v1/experiments`
- `GET /v1/experiments/{id}`
- `GET /v1/experiments/{id}/results`
- `GET /v1/runs/current`
- `GET /v1/runs/{run_id}/series?metric=p99&bin=1s`
- `GET /v1/runs/{run_id}/share?window=5s`
- `GET /v1/picker/state`
- `GET /v1/audit`
- `SSE /v1/stream/run`, with events `bin`, `share`, `picker_transition`, `fault`, `run_state`.

**Amendment 2026-12-06 (task C1: P-M12.1 adapted by D-045; contract `ui-context.md` Amendment 2026-12-06-UI-A1).**
Built in `console/api` (FastAPI; `make console-api` → 127.0.0.1:8787; GET only; OpenAPI committed as
`console/api/openapi.json`, drift fails `make check`). Every response carries `generated_at` (API host wall clock) and
`sources[]` (repo-relative path, SHA-256 or commit, evidence, observed_at); unknown = null + reason. Added to the list
above: `GET /v1/overview`, `GET /v1/acceptance`, `GET /v1/seeds`, `GET /v1/testbed/noise` (not measured, D-042).
`GET /v1/picker/state` answers `planned` (M7.4) with the report §8 catalog. Results are sealed while a pre-registered or
confirmatory/realism set is incomplete (B0 now). Run series/share come from `requests.jsonl.gz` verified against
`raw/manifest.json`, on the loadgen clock, nearest rank as `collect.py` (whole-run values equal `summary.json` exactly);
fault windows are "scheduled" (scenario seconds) plus `run.json` alignment on the runner clock. The SSE stream carries
`run_state`, `fault` and a `heartbeat` every 2 s (monotonic ids, Last-Event-ID resume); `bin`, `share`,
`picker_transition` are planned (loadgen `--live-bins` deferred to M12.5, D-045 (5)). TypeScript client generation
moved to P-M12.2 (D-045 (7)). Fixtures: `console/api/tests/fixtures/` (real, derived; each with `SOURCE.json`).

**Charts.** Only: lines over time, forest plots and table-heatmaps.
- Lines 2 px; markers ≥ 8 px; one y-axis; log scale only when labelled.
- Thin grey reference lines; crosshair tooltips.
- Legend at ≥ 2 series; direct labels at ≤ 4.

**Tables.** Sticky header, sortable, filter row, pagination above 50 rows, monospace right-aligned numbers, units in
the header.

**Responsive, accessibility and performance.**
- Breakpoints at 1280 and 768 px.
- WCAG 2.2 AA; polite live regions.
- Budgets: initial JS ≤ 300 KB gzipped; a 1 000-row table renders in ≤ 100 ms; SSE handling never blocks input for
  more than 50 ms.

**Stack.** TypeScript strict, React, Vite, TanStack Table, Observable Plot, CSS variables, a generated client, vitest,
Playwright with axe.

**Strict rules:**
- No fake, sample or placeholder data in the app.
- No metric without its unit, window, source and freshness.
- No button that does nothing.
- Simulator and real results are never mixed in one table without a per-row badge.
- No secrets or fault endpoints are ever exposed.

**Timing.** The console is built after the APIs exist (M12; the console API from month 10). Before that, the only UI is
the runner's Markdown report.

**Amendment 2026-12-06 (D-045, D-046; task C1).** The console is built now, ahead of M4–M11 (D-045): the M7.4
prerequisite and the timing above are waived for sources that already exist; anything without a source yet is shown
in the new state `planned` (building milestone, prerequisite chain, what will appear), never as sample data. Fonts are
IBM Plex Sans / Plex Mono and icons Octicons (D-046), superseding the Inter / JetBrains Mono line above. Contract:
`ui-context.md` Amendment 2026-12-06-UI-A1; panel-by-panel sources: `docs/design/CONSOLE_DESIGN_LANGUAGE.md` §10.

**Amendment 2026-12-06 (task C2; P-M12.2 and the Overview and Picker parts of P-M12.4).** API corrections from the
C1 review: `/v1/experiments/sim-gb5/results` serves every PREREG5 §6 hypothesis H1–H9 (label, kind, line; H8 rows; H9
`retention[]` as stored); `/v1/overview` serves the seven gates of §G1 in order (G-A, G-B0, G-C0, Enforce, G-P,
PREREG-R, G-B2) with timing, pass rule and consequence quoted verbatim from their records (tracker §2/§4; R-009, R-012,
acceptance matrix §8; 00 §5, final package 02 §3, tracker M10, action plan) and a short `reason`; `GET /` is a JSON
index; added for the web: `GET /v1/milestones/{task_id}/chain` (planned sections), SSE resume via `?last_event_id=`
(EventSource cannot set headers; the header wins), `dirty`/`git_commit` on run attempts. Web: `console/web` (Node.js
26.14.0, exact pins in `deploy/VERSIONS.md`; `make console-web`, `make console`, `make console-e2e`,
`make console-screens`); Overview and Picker are built (Picker planned until M7.4); Experiments, Results, Run monitor
and Testbed (task C3) and Audit (task C4) show the planned state. Test fixtures are real API responses
(`console/web/test/fixtures/`, each with `SOURCE.json`).

### U2 Design language "Instrument" — PROPOSED amendment UI-A1 (needs user approval in P-M12.0)

**Status 2026-12-06 (task C1, D-046): approved.** UI-A1 is recorded as `ui-context.md` "Amendment 2026-12-06-UI-A1";
the final design language is `docs/design/CONSOLE_DESIGN_LANGUAGE.md` (FINAL), tokens in `docs/design/tokens.json`
(re-verified by `tools/design/contrast.py`, `make design-check`: 60 gated pairs, 0 failures). Choices: typography option A
(IBM Plex Sans + IBM Plex Mono via @fontsource), icons `@primer/octicons-react` (not Phosphor), the dependencies listed
below plus eslint (typescript-eslint, react-hooks, jsx-a11y), prettier, @vitejs/plugin-react, jsdom and the Node.js
Active LTS (pinned in P-M12.2). The "PROPOSED" wording of this heading is kept as history.

**Goal.** A console that looks like a precise professional instrument, not an AI-generated dashboard. It borrows
interaction **patterns** from mature developer tools; it never copies their branding, logos, colours or trade dress.

| Borrowed pattern | GrayBench use |
|---|---|
| Postman: collection tree, multi-tab workspace, request/response split, bottom console | experiment → run-set → run tree in the left rail; up to 8 open tabs (experiments, runs, pods); **Evidence ⇄ Verdict** split panes; a collapsible **Event console** drawer (SSE events, filter, pause) |
| GitHub (Primer): breadcrumb path, Checks list, short SHAs with copy, label pills, neutral greys | breadcrumb `experiments / b0-realism / 90003 · F-CPU`; a **Gate rail** (G-A … G-B2) shown as a checks list with expandable evidence; copyable short hashes; evidence-level pills |
| Linear: ⌘K palette, keyboard-first | a read-only command palette (navigate; copy CLI lines); `g o`/`g e`/`g r`/`g p`/`g t`/`g a` to jump; `/` filter; `?` help; `[` `]` tabs; `.` inspector; `` ` `` console |
| Grafana / Honeycomb: shared crosshair, compare | small multiples with a synchronised crosshair; arm vs comparator compare view |

**Tokens.** All values were checked against WCAG; re-verify with a script.

| Token | Light | Dark |
|---|---|---|
| `--bg` | `#F6F6F3` (paper) | `#0F1012` (graphite) |
| `--surface` | `#FFFFFF` | `#16181B` |
| `--surface-2` | `#EFEFEB` | `#1D2024` |
| `--border` (decorative) | `#DEDED8` | `#2A2D33` |
| `--border-control` (≥ 3:1) | `#85888E` | `#6B7079` |
| `--text-1` | `#18191B` | `#E7E8EA` |
| `--text-2` | `#55595F` | `#A3A7AE` |
| `--text-3` (≥ 4.5:1) | `#63676E` | `#8A8F97` |
| `--accent` (focus, primary only) | `#2B57D1` | `#7C9DFF` |
| `--ok` / `--warn` / `--serious` / `--critical` | `#1D7A46` / `#8A6100` / `#B04A0B` / `#C0262D` | `#45B97C` / `#D9A62E` / `#EE8A45` / `#F2727A` |

The chart series colours stay exactly as in ui-context §3.

**Typography.** Option A (recommended, needs UI-A1): IBM Plex Sans (UI) and IBM Plex Mono (data, IDs, code),
self-hosted via `@fontsource`, OFL licence. Option B: the frozen Inter and JetBrains Mono. Either way: tabular figures
for numbers, 600 weight for headings, no letter-spacing tricks.

**Signature components:**
- **Provenance chip** on every number, e.g. `loadgen · run 90003 · 12 s ago`. Clicking it opens the Inspector with the
  file path, SHA-256 and `generated_at`.
- **Evidence pill**: "Simulator" with a dashed outline; "Real testbed" with a solid outline. Shape differs, not only
  colour.
- **Cell matrix**: pods × classes with state glyphs (FULL ●, STAGE ◐, EXCLUDED ○) plus text.
- **Fault timeline strip.**
- **Sealed panel**: lock icon, SVG hatch, and "k of N runs remaining".
- **Inspector drawer** (360 px).
- **Event console drawer.**

**Wordmark.** "GrayBench" in Plex Mono 500 with a 2 × 2 grid glyph whose one grey cell stands for the slow pod-class
cell. Original SVG; no third-party marks.

**Never:** gradients, glassmorphism, glow, emoji, sparkle or "AI" iconography, purple-on-dark themes, hero banners,
rounded-2xl card grids, decorative illustrations, animated numbers, chat widgets.

**Dependencies to approve together with UI-A1** (pin exact versions when added):
- `@tanstack/react-router`
- `@tanstack/react-query`
- Radix UI primitives: dialog, dropdown-menu, tabs, tooltip, popover, scroll-area
- `@primer/octicons-react` (MIT; never the GitHub mark), or Phosphor
- `@fontsource/ibm-plex-sans` and `@fontsource/ibm-plex-mono`
- `openapi-typescript` and `openapi-fetch`
- dev: Testing Library, `@axe-core/playwright`

---

## X · Glossary

| Term | Meaning |
|---|---|
| ext_proc | Envoy external processing filter: one gRPC stream per HTTP request to an external service |
| Endpoint Override | Envoy Gateway feature: route to the endpoint named in a header, with fallback to the configured LB |
| override_host | the Envoy LB policy behind Endpoint Override |
| ORCA | Open Request Cost Aggregation; backend load reports used by Envoy's client-side WRR / EG BackendUtilization |
| Peak-EWMA | Envoy contrib latency-aware LB (not exposed by EG) |
| Prequal | probing-based load balancer (NSDI'24); our arm is an approximation |
| C3 | replica ranking with server feedback (NSDI'15) |
| cell | (pod, class) pair |
| receipt | per-response feedback record from svc |
| acnt | per-epoch admission counter in the receipt |
| epoch | identity of a pod process lifetime |
| allow-list | Ready endpoints of the target Service's EndpointSlices |
| util_high | overload flag that blocks exclusions and probes |
| np99_aff | primary metric (§E1) |
| regret / WCR | relative cost vs the best arm / worst case over scenarios |
| A/A | two identical arms; must not differ |
| PREREG / FREEZE | pre-registration (stamped before validation) / freeze manifest (before confirmatory runs) |
| PREREG-R / FREEZE-R | real-study versions (month 15) |
| PREREG6 | conditional study if the noise gate fails |
| EST-1 / EST-2 / EST-2b / AUD-1 | estimator benchmarks and audit edge-case sets (`SIM`, exploratory) |
| G-A, G-B0, G-C0, G-P, G-B2 | gates (§G1) |
| P1 / P2 / P3 | integration paths (§S6) |
| AT-U/S/I/K/R/O/X/P | acceptance tests (matrix): unit, simulation, integration, Kubernetes, real-fault, observability, security, product |
| RR-nn, T-nn | risk-register risks, threats |
| D-nnn, R-nnn | decisions (final package / refinement / continuation) |
| RL, EL, SV | research lead, engineering lead, supervisor |
