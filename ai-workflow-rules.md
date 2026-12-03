# GrayBench — AI Workflow Rules and Copilot Prompt Sequence

> Source of truth #5 of 6. Mandatory for GitHub Copilot (Agent/Auto), Codex, Claude, Cursor or any coding agent. These rules exist because small models drift: they invent architecture, claim tests passed without running them, and "improve" frozen decisions. Every rule below prevents a failure that already happened in this project's history.

## 1. Read before you code (mandatory)

Before any change, read all six files: `project-overview.md`, `architecture.md`, `code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md`. If the task conflicts with any of them, stop and report the conflict instead of choosing for yourself.

## 2. Invariants you must never break

1. No capacity certificates, leases, global coordinators or ML models (decision log D-002, D-003).
2. Never subtract timestamps from different hosts; use the typed clocks (`code-standards.md` §4.3).
3. Request class comes only from `deploy/classes.yaml` matched on method + path; client headers never set class or endpoint.
4. The picker never returns an endpoint outside the allow-list and fails open (no destination header) on any error or timeout.
5. Pure packages (`internal/c3cg`, `internal/prequal`, `internal/feedback`, `runner/graybench_runner/analysis.py`) do no I/O, read no clock and use injected randomness.
6. Confirmatory seeds and results are never used for tuning; FREEZE must match before a confirmatory run.
7. Every number in a document comes from a script over raw files.
8. The UI never shows invented data, never mutates routing directly, never hides failed runs.

## 3. Non-goals (refuse them, even if asked casually in a prompt)

Chaos platform for arbitrary services · autoscaling · admission control in the default path · multi-cluster · gRPC streaming · dashboards before the API exists · "smart" ML add-ons · rewriting the simulator · changing thresholds after seeing confirmatory data.

## 4. Rules for small models (Copilot Auto and cheaper models)

1. **One bounded task per prompt.** Never "build the whole product". If a prompt seems to need more than ~400 changed lines, stop and propose a split.
2. **Inspect before editing:** list the files you will read and change, and the invariants affected, before writing code.
3. **No speculative refactors.** Do not rename, move or reformat code outside the task.
4. **Run the commands.** Paste the actual output (trimmed). If you could not run a command, say "NOT RUN" and why. Never write "tests pass" without output.
5. **Preserve failures.** If a test fails, keep the failing output in your report; do not delete or weaken the test to make it pass.
6. **Update `progress-tracker.md` only after every acceptance criterion passed**, with the evidence level and date.
7. **State the evidence level** reached (Unit-tested, Separate-process-tested, Real-proxy-integrated, Kubernetes-tested, Real-resource-fault-tested). Never claim a higher one.
8. **Ask, do not guess,** when a field name, API or version is marked [UNVERIFIED] in `architecture.md`: verify it against the pinned official documentation or a running cluster, and record what you found in the decision log.

## 5. Copilot setup (verified 28 Nov 2026 against VS Code and GitHub docs)

VS Code Copilot reads project-wide instructions from `.github/copilot-instructions.md`, path-scoped instructions from `.github/instructions/*.instructions.md` (front-matter `applyTo` glob, relative to the repository root), and also supports `AGENTS.md`. Task M0.1 creates all three. Content of `.github/copilot-instructions.md` (copy exactly):

```markdown
# GrayBench repository instructions
- Before any change, read the six source-of-truth files at the repository root: project-overview.md, architecture.md, code-standards.md, progress-tracker.md, ai-workflow-rules.md, ui-context.md.
- Work on exactly one task ID from progress-tracker.md per request. Inspect existing code first and list files you will change.
- Never introduce leases, capacity certificates, ML models, global coordinators or new top-level folders.
- Never compare timestamps from different hosts; use the typed clocks in internal/.
- Request class comes only from deploy/classes.yaml; never from client headers.
- The picker must fail open (no destination header) on any error and must never pick outside the allow-list.
- Pure packages (internal/c3cg, internal/prequal, internal/feedback, runner/graybench_runner/analysis.py) do no I/O and read no clock.
- Run `make check` (and `make it` when the task says so) and paste real output. Never claim a command passed without output.
- Update progress-tracker.md only after all acceptance criteria pass; state the evidence level.
```
Path-scoped files: `go.instructions.md` (`applyTo: "**/*.go"`: Go rules from `code-standards.md` §4–§7), `python.instructions.md` (`applyTo: "{runner,sim,console/api}/**/*.py"`), `web.instructions.md` (`applyTo: "console/web/**"`: `ui-context.md` §2, §6, §8).

## 6. Standard task template (every prompt below already contains it)

> Read project-overview.md, architecture.md, code-standards.md, progress-tracker.md, ai-workflow-rules.md and ui-context.md. Implement only task **<ID>**. Before editing, inspect existing code and report the exact files you will change and the invariants affected. Do not change unrelated files or architecture decisions. Implement the smallest complete behaviour, add the specified tests, run the exact commands, and paste the actual output. Update progress-tracker.md only after all acceptance criteria pass. Finish with the task report template from progress-tracker.md §7.

## 7. Prompt sequence (paste one at a time, in order; each references its tracker ID)

---
### P01 — M0.1 Repository bootstrap
> Read project-overview.md, architecture.md, code-standards.md, progress-tracker.md, ai-workflow-rules.md and ui-context.md. Implement only task **M0.1**. Inspect the empty repository first and list the files you will create.
**Goal:** create the layout of `code-standards.md` §2 with empty, compiling packages; `AGENTS.md` (≤ 10 lines pointing to the six files); `.github/copilot-instructions.md` with the exact content of `ai-workflow-rules.md` §5; the three path-scoped instruction files; `Makefile` targets `check`, `golden`, `kind-up`, `kind-down`, `it`; `.github/workflows/ci.yml` running `make check`; tool config (`golangci.yml`, `pyproject.toml` with ruff/mypy/pytest, `console/web` Vite+TS strict skeleton).
**Files allowed:** new files only. **Prerequisites:** none.
**Invariants:** no code beyond skeletons; no extra top-level folders.
**Tests:** one trivial test per language proving the harness runs.
**Commands:** `make check`.
**Acceptance:** `make check` exits 0; `tree -L 2` matches §2; Go toolchain version recorded in progress-tracker.md §1.
**Non-goals:** any feature code. **Report:** template §7 of progress-tracker.md.

---
### P02 — M0.2 Import the simulator
> Read the six source-of-truth files. Implement only task **M0.2**. Inspect `sim/` (empty) and the research package's `exp/` folder first.
**Goal:** copy `gripsim2/`, `tests/`, `scen.py`, `scen3.py`, `run3.py`, `run4.py`, `analyze3.py`, `analyze4.py`, `results3/frozen3.json`, `results4/test4_by_seed.csv` and `results4/gate4_eval.json` (golden inputs for M2.2) into `sim/` unchanged except import paths; add `sim/README.md` stating it is the frozen reference (do not "improve" it).
**Files allowed:** `sim/**`, `pyproject.toml` (test paths only).
**Invariants:** algorithm code byte-identical apart from import lines (show the diff).
**Tests:** existing simulator tests; add `sim/tests/test_repro_cell.py` asserting scenario `cell2`, arm `c3caps`, seed 50003 gives `np99_aff == 0.595726` (6 d.p.).
**Commands:** `pytest -q sim`.
**Acceptance:** all simulator tests pass; repro cell matches. **Non-goals:** refactoring, typing, formatting the simulator.

---
### P03 — M0.3 Golden vectors for C3-CG
> Read the six source-of-truth files. Implement only task **M0.3**. Inspect `sim/gripsim2/caps_policies.py` (class `C3Caps`) and `sim/gripsim2/estimators.py` first.
**Goal:** `sim/golden/generate.py` that drives the reference C3-CG on scripted receipt streams (no queueing simulation needed) and writes `sim/golden/vectors/*.json`: inputs (receipts with class, pod, size, residual, time; ticks; arrivals with in-flight vectors), outputs (μ, V, lb, ub per cell per tick; state per cell; chosen pod per arrival; exclusion events with reason).
**Cases (≥ 200 vectors):** single cell fault (abrupt, gradual), fleet-wide slowdown (must give no exclusion), class-wide slowdown (no exclusion), two pods faulty for one class with R=3 (shared-failure guard), recovery through STAGE, pod epoch change reset, sparse evidence (W < 3), occupancy > 0.7 (no exclusion).
**Files allowed:** `sim/golden/**`. **Invariants:** generator reuses the reference code; no new algorithm logic.
**Tests:** `sim/golden/test_generate.py` checks determinism (same seed ⇒ identical files) and that each named case exhibits its expected property.
**Commands:** `pytest -q sim/golden && make golden` (Go side may skip until M6). **Acceptance:** vectors committed; properties asserted. **Non-goals:** Go code.

---
### P04 — M1.2 Class table
> Read the six source-of-truth files. Implement only task **M1.2**. Inspect `internal/classes` and `runner/` skeletons first.
**Goal:** `deploy/classes.yaml` with the four classes of `architecture.md` §4 (name, method, path, SLO ms, idempotent, probe template, size distribution), a JSON Schema, a Go loader (`internal/classes`) and a Python loader (`runner/graybench_runner/spec.py`) that both validate and expose `classify(method, path) -> class | unknown`.
**Invariants:** class derivation depends only on method + path; unknown keys are errors; schema version field required.
**Tests:** valid file loads in both languages identically (shared fixture); duplicate path, missing SLO, unknown key, bad version are rejected; `classify` ignores query string and headers.
**Commands:** `make check`. **Acceptance:** both loaders agree on 50 generated paths. **Non-goals:** HTTPRoute generation (later).

---
### P05 — M1.1 kind + Envoy Gateway (pinned)
> Read the six source-of-truth files. Implement only task **M1.1**. Inspect `deploy/kind/` and the Makefile first. Verify every version against official release pages before writing it down.
**Goal:** `make kind-up` creates a kind cluster (pinned node image) and installs Envoy Gateway v1.9.x (exact patch pinned) with an `EnvoyProxy` resource giving 2 Envoy replicas; a `Gateway` with one HTTP listener; `deploy/VERSIONS.md` recording kind, node image digest, EG version, Envoy image digest, Gateway API CRD version.
**Invariants:** no `latest` tags anywhere; everything idempotent; `make kind-down` removes everything.
**Tests:** `tools/it/test_kind_up.sh` checks Gateway `Programmed=True` and 2 ready Envoy pods.
**Commands:** `make kind-up && make it TEST=kind_up`. **Acceptance:** works twice in a row from clean; times recorded. **Evidence:** Kubernetes-tested (cluster only). **Non-goals:** services, routes.

---
### P06 — M1.3 `svc` skeleton (four real resource paths)
> Read the six source-of-truth files. Implement only task **M1.3**. Inspect `cmd/svc`, `internal/svc`, the Helm chart and `deploy/classes.yaml` first.
**Goal:** Go HTTP service with handlers for `read` (pod-local cache; DB on miss), `list` (Postgres query through a pool of 8 connections), `search` (deterministic CPU scoring loop sized by request `size`), `export` (call to the dependency stub through a Toxiproxy sidecar); admission semaphore C = 8 per pod; response header `x-graybench-pod` with pod UID; Helm templates for `svc` (5 replicas, CPU/memory limits), Postgres (pinned digest), dependency stub, Toxiproxy sidecar; generated HTTPRoutes (one per class) pointing to the plain Service.
**Invariants:** no feedback header yet; handlers deterministic given inputs; no global mutable state except the semaphore and cache.
**Tests:** unit tests per handler with fakes; integration: 300 req/s for 60 s through the gateway, each family p99 within SLO.
**Commands:** `make check && make it TEST=svc_healthy`. **Acceptance:** integration p99 table pasted. **Evidence:** Kubernetes-tested. **Non-goals:** faults, feedback, picker.

---
### P07 — M1.4 Feedback middleware
> Read the six source-of-truth files. Implement only task **M1.4**. Inspect `internal/svc` and `architecture.md` §5 first.
**Goal:** middleware writing `x-graybench-feedback` exactly as specified (fields `v,rid,pod,ep,cls,svc_us,wait_us,qlen,out`), measuring `wait_us` and `svc_us` with the pod's monotonic clock via the typed `PodMonoUs`; `cls` from `classify(method, path)`; feature flag to disable.
**Invariants:** no wall-clock time in durations; header absent when disabled; `out=cancel` when the request context is cancelled.
**Tests:** boundary tests with an injected clock (admission wait counted only before handler start; DB/lock wait counted inside `svc_us`); cancellation; encoding round-trip with the codec stub.
**Commands:** `make check`. **Acceptance:** all boundary tests pass. **Non-goals:** picker-side parsing (M6.1).

---
### P08 — M1.5 `faultd` real faults
> Read the six source-of-truth files. Implement only task **M1.5**. Inspect `internal/faultd`, `internal/svc` and `architecture.md` §10 first.
**Goal:** F-CPU (burner goroutines), F-POOL (hold N pool connections in an open transaction), F-LOCK (hold export mutex for a duty cycle), F-DEP (configure the local Toxiproxy latency toxic), F-CACHE (disable cache), F-MEM (allocate to a % of limit); admin API on a separate port with bearer token from a mounted Secret; NetworkPolicy allowing only the runner; JSONL fault log with pod monotonic and wall time.
**Invariants:** a fault never crashes the pod; stop always restores the healthy state; admin port never routed by any HTTPRoute.
**Tests:** unit tests per fault (start/stop/ramp/idempotent stop); unauthenticated request → 401; integration: each fault on one pod raises its family's p99 (report numbers, no threshold yet).
**Commands:** `make check && make it TEST=faults_smoke`. **Acceptance:** all faults start/stop cleanly in integration; log entries present. **Non-goals:** deciding H1 (that is M2.3).

---
### P09 — M1.6 `loadgen`
> Read the six source-of-truth files. Implement only task **M1.6**. Inspect `internal/loadgen` and `deploy/classes.yaml` first.
**Goal:** open-loop Poisson arrivals at a scheduled rate (piecewise phases), class mix and size distribution from the class table, per-gateway targeting by Envoy pod address with configured shares, per-request JSONL (`rid, class, size, gateway, t_send_us, t_done_us, status, pod`), all randomness from `(seed, scenario)`.
**Invariants:** open loop (sending never waits for responses); client latency measured on the loadgen monotonic clock only.
**Tests:** same seed ⇒ identical schedule; shares within 1 % over 100 000 requests; rate accuracy test against a fake server.
**Commands:** `make check && make it TEST=loadgen_rate`. **Acceptance:** achieved rate within 2 % at 1 000 req/s. **Non-goals:** analysis.

---
### P10 — M2.1 Runner skeleton
> Read the six source-of-truth files. Implement only task **M2.1**. Inspect `runner/` and `sim/run3.py` (for the resumable pattern) first.
**Goal:** `python -m graybench_runner {validate,freeze,run,collect}` for `experiments/<id>/experiment.yaml`: validate spec; freeze writes `FREEZE.json` (git commit, image digests, manifests, params, prereg SHA-256); run executes (scenario × arm × seed) resumably: apply arm manifests, wait for readiness, start fault schedule and loadgen, collect logs, roll back to baseline, verify baseline; collect writes per-run summary rows (status included).
**Invariants:** refuses a confirmatory run if the tree differs from FREEZE; never deletes failed runs; idempotent steps.
**Tests:** unit tests with a fake kube client; dry-run on `experiments/smoke`.
**Commands:** `make check && python -m graybench_runner run experiments/smoke --dry-run`. **Acceptance:** dry-run plan printed; resume after interruption tested. **Non-goals:** statistics.

---
### P11 — M2.2 Analysis port
> Read the six source-of-truth files. Implement only task **M2.2**. Inspect `sim/analyze3.py`, `sim/analyze4.py` and `architecture.md` §9 first.
**Goal:** `runner/graybench_runner/analysis.py` (pure): metric computation from per-request logs (np99_aff, good_aff, np99_unaff, time-to-steer/restore, false exclusions), paired log-ratio Student-t intervals, bootstrap worst-case regret, regret tables.
**Invariants:** pure; df = seeds − 1; no 1.96 multiplier.
**Tests:** reproduce `sim` stored outputs: from `results4/test4_by_seed.csv` recompute `gate4_eval.json` fields to 1e-9; property test (hypothesis) for CI coverage ≥ 93 % on synthetic normal data.
**Commands:** `pytest -q runner`. **Acceptance:** golden reproduction passes. **Non-goals:** plots.

---
### P12 — M2.3 Gate B0: fault realism + A/A
> Read the six source-of-truth files. Implement only task **M2.3**. Write the prereg file BEFORE running anything.
**Goal:** `experiments/b0-realism/` with prereg (H1 thresholds from `project-overview.md` §5), experiment spec (baseline arm, each fault type on one pod, 10 seeds, 120 s runs), A/A spec (two identical baseline arms), freeze, run, report.
**Invariants:** prereg hash recorded before the first run; report generated by script.
**Commands:** `python -m graybench_runner freeze experiments/b0-realism && python -m graybench_runner run experiments/b0-realism && python -m graybench_runner report experiments/b0-realism`.
**Acceptance:** report states H1 pass/fail per fault type and A/A result with intervals; gate decision recorded in the decision log. **Evidence:** Real-resource-fault-tested. **Non-goals:** policies other than baseline.

---
### P13 — M4.1 Native baselines: least-request and Backend Utilization
> Read the six source-of-truth files. Implement only task **M4.1**. Open the pinned Envoy Gateway API reference and verify every field name used in `architecture.md` §11 before writing manifests.
**Goal:** `deploy/arms/lor/` and `deploy/arms/orca_cls/` (per-class `BackendTrafficPolicy` targeting each HTTPRoute); runner applies/rolls back them; record verified field names in the decision log.
**Tests:** integration: policies Accepted; under F-CPU on one pod with the ORCA arm, that pod's share of `search` drops (with M4.2 emitter).
**Commands:** `make it TEST=arms_native`. **Acceptance:** both arms apply/rollback cleanly 5 times. **Evidence:** Kubernetes-tested. **Non-goals:** Peak-EWMA.

---
### P14 — M4.2 ORCA emitter in `svc`
> Read the six source-of-truth files. Implement only task **M4.2**. Verify the ORCA per-request header name and text format against the pinned Envoy documentation first and record it.
**Goal:** per-request ORCA report with named metric `<class>_util` (in-flight of that class / C) emitted only when the ORCA arm is enabled.
**Tests:** unit format test; integration with M4.1 showing weight change in Envoy admin stats.
**Commands:** `make check && make it TEST=orca_weights`. **Acceptance:** weights observed to move. **Non-goals:** using ORCA in the picker.

---
### P15 — M4.3 Per-class Peak-EWMA arm
> Read the six source-of-truth files. Implement only task **M4.3**. Verify on the pinned versions whether Envoy Gateway can run the Envoy contrib image and install the contrib Peak-EWMA policy via a patch policy.
**Goal:** `deploy/arms/peakewma_cls/` working end to end, or a decision-log entry proving it is impossible and a P3 (standalone Envoy) configuration for this arm only.
**Commands:** `make it TEST=arm_peakewma`. **Acceptance:** arm routes away from a slow pod under F-CPU, or documented fallback. **Non-goals:** modifying EG source.

---
### P16 — M5.1 Integration spike: picker stub through P1/P2/P3
> Read the six source-of-truth files. Implement only task **M5.1**. Try P1 (InferencePool + endpoint picker), then P2, then P3, in that order; stop at the first that meets the acceptance criteria and record why earlier ones failed.
**Goal:** minimal `cmd/picker` that answers ext_proc with a random allow-listed endpoint (`x-gateway-destination-endpoint`), allow-list from EndpointSlices (read-only RBAC), arm manifests `deploy/arms/c3cg_pergw/` using the chosen option.
**Invariants:** I1, I2, I9 (`architecture.md` §6.7).
**Tests:** integration: 10 000 requests, `x-graybench-pod` equals the picked endpoint ≥ 99.9 %.
**Commands:** `make it TEST=picker_echo`. **Acceptance:** criterion met; option recorded in the decision log. **Evidence:** Real-proxy-integrated + Kubernetes-tested. **Non-goals:** C3-CG logic.

---
### P17 — M5.2 + M5.3 Feedback transport, fail-open, spoofing, overhead
> Read the six source-of-truth files. Implement only tasks **M5.2 and M5.3**.
**Goal:** determine whether the picker receives response headers on the chosen path (else implement the out-of-band stream keyed by `rid`); measure fail-open (kill picker mid-run), spoofing (client sends `x-gateway-destination-endpoint`, `x-graybench-class`, `x-graybench-feedback`), overhead (shadow vs baseline, same seed, 1 000 req/s per gateway).
**Commands:** `make it TEST=gate_c0`. **Acceptance:** `architecture.md` §7 Gate C0 numbers met; decision-log entries for transport and Gate C0. **Non-goals:** C3-CG.

---
### P18 — M6.1 Feedback codec and validation (pure)
> Read the six source-of-truth files. Implement only task **M6.1**. Inspect `internal/feedback` first.
**Goal:** `Receipt` type, parser/encoder for `v=1`, every validation rule of `architecture.md` §5.2 with a reason code, censored-receipt constructor.
**Tests:** table tests per rule; fuzz test (`go test -fuzz`) 60 s never panics; round-trip property.
**Commands:** `go test ./internal/feedback -race && go test ./internal/feedback -fuzz=FuzzParse -fuzztime=60s`. **Acceptance:** all pass. **Non-goals:** network code.

---
### P19 — M6.2 C3-CG cells and inference
> Read the six source-of-truth files. Implement only task **M6.2**. Inspect `sim/gripsim2/estimators.py` and the golden vectors first.
**Goal:** pure Go `Cells` (time-decayed W, M), residual computation and clip, weighted medians, two-way backbone, shrinkage, posterior variance (`architecture.md` §6.2–6.3).
**Invariants:** pure; time passed in; float64 throughout.
**Tests:** golden parity on inference vectors (tolerance 1e-9); unit tests for medians with ties and sparse cells.
**Commands:** `make golden`. **Acceptance:** parity green. **Non-goals:** actions, scoring.

---
### P20 — M6.3 Attribution and state machine
> Read the six source-of-truth files. Implement only task **M6.3**.
**Goal:** per-class attribution, FULL/EXCLUDED/STAGE transitions with all guards (`architecture.md` §6.4), fresh-evidence rule I6, epoch reset I8, reason codes for every transition.
**Tests:** golden parity on state vectors; property tests: I3 (≤ floor(R/2) excluded per class), I4 (no exclusion when util_high), I5 (no exclusion when accused ≥ ceil(R/2)), I6 (repeated ticks without new evidence never exclude — CAPS defect #2 regression).
**Commands:** `make golden && go test ./internal/c3cg -race`. **Acceptance:** all green. **Non-goals:** probes.

---
### P21 — M6.4 Probe budget, scoring, censoring
> Read the six source-of-truth files. Implement only task **M6.4**.
**Goal:** token allocation ∝ V, slot-second bucket, util_high blocking, ψ scoring with `G_eff`, candidate set with STAGE probability, seeded tie-breaks, censored observations (`architecture.md` §5.3, §6.5–6.6).
**Tests:** golden parity on decisions (exact); property I7 (probe load ≤ 1.5 % per rolling 10 s); worked example of `architecture.md` §6.8 as a unit test with the exact numbers.
**Commands:** `make golden`. **Acceptance:** parity + worked example pass. **Non-goals:** ext_proc.

---
### P22 — M6.5 Golden suite in CI
> Read the six source-of-truth files. Implement only task **M6.5**.
**Goal:** `make golden` regenerates vectors from `sim/` and runs Go parity tests; CI runs it; any drift fails the build with a readable diff.
**Commands:** `make check`. **Acceptance:** CI green; a deliberately perturbed constant makes it fail (show output, then revert). **Non-goals:** new vectors beyond M0.3.

---
### P23 — M7.1 Picker ext_proc server
> Read the six source-of-truth files. Implement only task **M7.1**. Inspect `cmd/picker` (stub from M5.1) and `internal/c3cg` first.
**Goal:** replace the random stub with C3-CG decisions; 5 ms processing budget with a fail-safe wrapper (any panic/error/timeout ⇒ no header + counter); allow-list refresh from EndpointSlices; receipt ingestion on the chosen transport; removal of `x-graybench-feedback` from client responses.
**Tests:** unit tests with a fake ext_proc stream; integration I1, I2, I9.
**Commands:** `make check && make it TEST=picker_c3cg_basic`. **Acceptance:** invariants hold; decision latency histogram exported. **Non-goals:** modes beyond enforce (M7.2).

---
### P24 — M7.2 + M7.3 Modes and state scopes
> Read the six source-of-truth files. Implement only tasks **M7.2 and M7.3**.
**Goal:** modes baseline/shadow/canary(p)/enforce from a ConfigMap with hot reload and audit record; canary by `hash(rid) mod 100 < p`; state scopes `perGateway` (gateway id from stream peer address) and `shared` (`G_eff = 1`).
**Tests:** unit tests per mode; kind test with 2 Envoy replicas showing per-gateway state separation.
**Commands:** `make it TEST=picker_modes`. **Acceptance:** mode switch effective within one config push; audit entries present. **Non-goals:** UI.

---
### P25 — M7.4 Decision log, audit log, state API, metrics
> Read the six source-of-truth files. Implement only task **M7.4**.
**Goal:** rate-limited decision log file, audit log, read-only `/v1/state` (cells with μ, lb, ub, W, state; budgets; mode; scope) and `/v1/decisions?since=` endpoints, Prometheus metrics of `code-standards.md` §6.
**Tests:** JSON schema tests; rate-limit test; no secrets in output.
**Commands:** `make check`. **Acceptance:** schemas committed under `console/api/schemas/`. **Non-goals:** console.

---
### P26 — M8.1 + M8.2 Shadow, canary, enforce on the testbed
> Read the six source-of-truth files. Implement only tasks **M8.1 and M8.2**. Write the validation-run spec before running.
**Goal:** run the picker in shadow on all scenarios (validation seeds only), report agreement and would-be false actions; then canary 10 % and enforce; record safety outcomes.
**Commands:** `python -m graybench_runner run experiments/validation-picker`. **Acceptance:** no safety violation in 10 runs per scenario; report generated by script. **Evidence:** Real-resource-fault-tested. **Non-goals:** confirmatory claims.

---
### P27 — M8.3–M8.6 Probes, rollback, chaos/spoof, censoring
> Read the six source-of-truth files. Implement only tasks **M8.3, M8.4, M8.5 and M8.6**, in that order, one commit each.
**Goal:** probe path (mirroring if available, else direct synthetic probes to pod IPs), measured probe load; rollback and uninstall timing; chaos/spoof suite (kill, slow, malformed feedback, unknown class, pod restart, forged headers); censoring on vs off comparison.
**Commands:** `make it TEST=m8_suite`. **Acceptance:** tracker criteria for each sub-task. **Non-goals:** tuning.

---
### P28 — M9 Prequal-style comparator
> Read the six source-of-truth files. Implement only task **M9**.
**Goal:** `internal/prequal` (pure: hot-cold lexicographic rule over probed requests-in-flight and RIF-conditioned latency), `svc GET /probe`, picker strategy switch; label everywhere as "approximation of Prequal (NSDI'24)".
**Tests:** parity with `sim/gripsim2/policies.py:Prequal` on generated vectors.
**Commands:** `make golden && make it TEST=prequal_basic`. **Acceptance:** parity + integration. **Non-goals:** claiming fidelity to the paper.

---
### P29 — M10 Validation tuning, pre-registration, freeze
> Read the six source-of-truth files. Implement only task **M10**. Use validation seeds only. Never open confirmatory results.
**Goal:** equal-budget tuning grids for every arm (documented), prereg for the confirmatory study (H2–H6 with thresholds copied from `project-overview.md` §5), FREEZE.
**Commands:** `python -m graybench_runner tune experiments/confirmatory && python -m graybench_runner freeze experiments/confirmatory`. **Acceptance:** prereg hash recorded in the decision log before any confirmatory run. **Non-goals:** running confirmatory seeds.

---
### P30 — M11 Confirmatory study
> Read the six source-of-truth files. Implement only task **M11**. Verify FREEZE matches before starting.
**Goal:** run all confirmatory cells (≥ 10 paired seeds), analyse with the frozen script, compute H6 (Spearman ρ vs simulator ranks), write the report with every number generated by script, record gate G-B2 outcome whatever it is.
**Commands:** `python -m graybench_runner run experiments/confirmatory && python -m graybench_runner report experiments/confirmatory`. **Acceptance:** report complete; failed runs listed. **Non-goals:** re-tuning after seeing results.

---
### P31 — M12.1 Console API
> Read the six source-of-truth files, especially `ui-context.md` §7. Implement only task **M12.1**.
**Goal:** FastAPI read-only endpoints and SSE streams exactly as `ui-context.md` §7; typed OpenAPI; generated TS client.
**Tests:** contract tests against fixtures from real runs; confirmatory results hidden until the experiment is complete.
**Commands:** `pytest -q console/api`. **Acceptance:** OpenAPI committed; client generated. **Non-goals:** web UI.

---
### P32 — M12.2 Console web skeleton
> Read the six source-of-truth files, especially `ui-context.md`. Implement only task **M12.2**.
**Goal:** tokens (light/dark), typography, layout, navigation, the shared state components (loading, empty, stale, partial, error, disconnected), table component, freshness badge.
**Tests:** vitest for components; Playwright + axe smoke. **Commands:** `npm --prefix console/web test -- --run && npm --prefix console/web run e2e:smoke`. **Acceptance:** axe 0 serious issues. **Non-goals:** screens.

---
### P33 — M12.3 + M12.4 Screens
> Read the six source-of-truth files, especially `ui-context.md` §4–§8. Implement only tasks **M12.3 and M12.4**, one screen per commit.
**Goal:** Experiments, Experiment detail, Results, Run monitor, Picker inspector, Testbed, Audit — with exactly the data contracts listed.
**Tests:** each screen renders every state from fixtures; no hard-coded numbers. **Acceptance:** screenshots attached to the report. **Non-goals:** new metrics.

---
### P34 — M12.5 Console polish
> Read the six source-of-truth files. Implement only task **M12.5**.
**Goal:** keyboard navigation, focus management on live updates, responsive breakpoints, performance budget (`ui-context.md` §9).
**Acceptance:** budget met; axe clean. **Non-goals:** visual redesign.

---
### P35 — M13 Robustness and scale
> Read the six source-of-truth files. Implement only task **M13** (one sub-task per commit).
**Goal:** 4 unequal gateways with both state scopes; bypass traffic and capacity change; R = 30 synthetic pods and K = 20 classes picker benchmark.
**Acceptance:** reports generated by script; limitations recorded. **Non-goals:** changing frozen confirmatory claims.

---
### P36 — M14.1 Packaging and fresh-clone reproduction
> Read the six source-of-truth files. Implement only task **M14.1**.
**Goal:** `helm install`/`uninstall` documented and tested; README quick-start; a fresh clone on a second machine reproduces the smoke experiment and one confirmatory cell.
**Commands:** documented in README; output pasted. **Acceptance:** second-machine log attached. **Non-goals:** new features.

## 8. When a prompt fails

Paste the failing output, stop, and propose the smallest fix as a new task. Never skip ahead to a later prompt to "work around" a failing gate.

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**Applies to every prompt below that says "C3-CG".** Read it as **C3-CG2.1** (`00_GRAYBENCH_FINAL_DECISION.md`;
R-004). The reference implementation is `sim/gb5/c3cg2.py` with the options `COMMON_V2 + load="share"` of
`sim/gb5/prereg5_config.py`, plus the re-base fix in `sim/audit6/c3cg2_1_candidate.py:C3CG2_1`. Do not implement the v1
mechanisms named in the old text: `G_eff·inf`, VOI probes, 3-tick I6.

**P02 (M0.2):** also copy `gb5/` and `audit6/` unchanged and record their SHA-256 values (PREREG5_STAMP, FREEZE5,
AUDIT6_STAMP).

**P03 (M0.3):** generate golden vectors from `C3CG2_1`, including ≥ 3 vectors with a pod epoch change. Check parity
against all 540 stored `c3cg2_pg` confirmatory rows.

**P05 (M1.1):** besides pinning versions, re-verify every row of the refinement report §9 against the pinned Envoy
Gateway version's own documentation, and record each result.

**P12 (M2.3):** add receipt logging in A/A runs and the replay command `python -m runner.replay` (AT-R03/R04).

**P16–P17 (M5):** configure `failOpen: true`, an explicit `messageTimeout` and `processingMode`, and the early header removal
(`ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`). Implement tests AT-I01…AT-I11; the spoof test runs with the
picker healthy, killed and delayed.

**P20 (M6.3):** guards use the current allow-listed pod count; add the cap-release rule and property test AT-U03.

**P21 (M6.4):** censor only on upstream-attributable response flags (UT, UR/UC, UF); never on downstream cancellation.

**P24 (M7.2–M7.3):** evidence-exchange message schema and tests AT-U11, AT-U16.

**P26–P27 (M8):** tests AT-K01…AT-K06, AT-R05. Do not run enforce mode until AT-R03/R04 have passed.

**Never:** tune any PREREG5 or audit parameter, adopt a PREREG6 candidate without a recorded decision, or weaken a test to make it pass.
