# GrayBench — Code Standards

> Source of truth #3 of 6. Applies to every human and AI contribution. If a rule blocks you, stop and record the conflict in `progress-tracker.md` §8 (decision log); do not work around it.

## 1. Stack (and why)

| Area | Choice | Reason |
|---|---|---|
| Data-path components (`svc`, `faultd`, `picker`, `loadgen`) | **Go** (toolchain pinned in `go.mod` at bootstrap; record the exact version in `progress-tracker.md`) | Envoy ext_proc and Kubernetes client libraries are first-class in Go; static binaries; predictable latency |
| Experiment `runner`, statistics, simulator (`sim/`) | **Python 3.12** (3.13 also tested), `numpy`, `pandas`, `scipy`, `pyyaml`; `pytest`, `hypothesis` | The existing simulator and pre-registered analysis code are Python; reuse beats rewrite |
| Console API | Python **FastAPI** (read-only over runner files and picker state API) | Same language as the analysis it serves |
| Console web | **TypeScript**, React, Vite, TanStack Table, a single charting library (Observable Plot), CSS variables for tokens; `vitest`, Playwright for smoke | Data-dense tables first; minimal dependencies |
| Cluster | kind + Envoy Gateway **v1.9.x** (patch pinned in M1) + Gateway API CRDs bundled with it; Helm 3 chart for GrayBench | Free, local, reproducible |
| Upstream services | Postgres (pinned image digest), Toxiproxy (pinned) | Real DB pool and dependency faults |

No other languages, frameworks, message brokers, databases, service meshes or ML libraries without a decision-log entry.

## 2. Repository layout (create exactly this; do not add top-level folders)

```
graybench/
  project-overview.md  architecture.md  code-standards.md  progress-tracker.md  ai-workflow-rules.md  ui-context.md
  AGENTS.md                         # 10 lines: "read the six files first", points to them
  .github/copilot-instructions.md   # generated in task M0.1 from ai-workflow-rules.md §1–§4
  .github/instructions/{go,python,web}.instructions.md   # path-scoped rules (applyTo globs)
  .github/workflows/ci.yml
  go.mod  go.sum
  cmd/{svc,picker,loadgen}/main.go
  internal/
    classes/       # class table types + loader (shared by svc, picker, loadgen)
    feedback/      # receipt type, header codec, validation (pure)
    c3cg/          # the algorithm core: cells, inference, attribution, state machine, probes, scoring (PURE: no I/O, no time.Now, no globals)
    prequal/       # Prequal-style strategy (pure)
    picker/        # ext_proc server, allow-list, modes, state scopes, fail-safe wrapper (I/O lives here)
    svc/           # handlers for read/list/search/export, admission semaphore, feedback middleware
    faultd/        # fault implementations + authenticated admin API
    loadgen/       # open-loop scheduler, class mix, per-gateway targeting, JSONL writer
  sim/                              # copied from the research package: gripsim2/, tests; golden-vector generator
  runner/
    graybench_runner/{spec.py,freeze.py,orchestrate.py,collect.py,analysis.py,report.py}
    tests/
  console/
    api/  (FastAPI app, tests)
    web/  (Vite app, tests)
  deploy/
    kind/cluster.yaml
    classes.yaml                    # THE class table (single source for routes + picker + loadgen)
    helm/graybench/                 # chart: svc, picker, loadgen, postgres, toxiproxy, RBAC, NetworkPolicies
    arms/{lor,orca_cls,peakewma_cls,c3cg_pergw,c3cg_shared,prequal}/   # per-arm manifests
  experiments/<experiment-id>/{experiment.yaml,prereg.md,FREEZE.json,raw/,results/}
  tools/                            # Makefile helpers only
  Makefile
```

## 3. Commands (CI runs exactly these; never claim one passed unless you ran it and saw the output)

| Purpose | Command |
|---|---|
| Format | `gofmt -l . && ruff format --check runner sim console/api && npm --prefix console/web run format:check` |
| Lint | `golangci-lint run ./... && ruff check runner sim console/api && npm --prefix console/web run lint` |
| Types | `go vet ./... && mypy runner/graybench_runner console/api && npm --prefix console/web run typecheck` |
| Unit tests | `go test ./... -race -count=1 && pytest -q sim runner console/api && npm --prefix console/web test -- --run` |
| Golden parity | `make golden` (regenerates vectors from `sim/` and runs `go test ./internal/c3cg -run Golden`) |
| Cluster up/down | `make kind-up` / `make kind-down` |
| Integration (needs kind) | `make it` |
| Smoke experiment | `python -m graybench_runner run experiments/smoke --dry-run` then without `--dry-run` |

`make check` = format + lint + types + unit + golden. Every PR must pass `make check`.

## 4. Core coding rules

1. **Purity boundary:** `internal/c3cg`, `internal/prequal`, `internal/feedback` and `runner/.../analysis.py` are pure: inputs in, outputs out. Time is passed in as an argument (`nowMs int64` from a monotonic clock owned by the caller). Randomness comes from an injected seeded source. No logging inside pure packages; return reasons instead.
2. **Units in names:** every duration variable ends in `Ms`, `Us` or `S`; every rate in `PerS`; log-space values start with `log`.
3. **No cross-host time arithmetic:** a function may subtract two timestamps only if both came from the same clock source on the same host. Types enforce this in Go: `type PodMonoUs int64`, `type PickerMonoMs int64`, `type LoadgenMonoUs int64`; no conversions between them.
4. **Errors:** Go functions return `error`; never panic outside `main`. In the request path, any error in the picker results in "no destination header" (fail-open) plus a counter increment; it never results in a 5xx generated by GrayBench.
5. **Timeouts:** every network call has an explicit deadline. Picker ext_proc processing budget 5 ms (configurable); Envoy's ext_proc message timeout ≥ budget + 1 ms; `faultd` admin calls 2 s; runner kubectl operations 60 s with readiness checks.
6. **Retries:** none in the data path. Runner retries idempotent kubectl reads up to 3 times with backoff; never retries a fault injection without first reading fault state.
7. **Idempotency:** runner steps are idempotent and resumable (keyed by `(experiment, scenario, arm, seed)`), like the simulator's `run3.py`.
8. **Configuration:** YAML files validated against a schema at load time; unknown keys are errors.
9. **Determinism:** loadgen arrival times, class draws, sizes and fault schedules are a pure function of `(seed, scenario)`; two arms with the same seed see the same workload (common random numbers).

## 5. Protocol and API compatibility

- Feedback header carries `v=1`; a new field means `v=2` and a parser that accepts both for one release.
- Picker state API (`/v1/state`, `/v1/decisions`) and console API are versioned under `/v1`; breaking changes require `/v2`.
- Protobuf/gRPC: the ext_proc API version is the one bundled with the pinned Envoy; record it in `deploy/VERSIONS.md`.
- `deploy/classes.yaml` schema version is checked by `svc`, `picker`, `loadgen` and `runner` at start-up; mismatch = refuse to start.

## 6. Observability

- Structured JSON logs (Go `log/slog`, Python `structlog` or stdlib JSON formatter) with `component`, `experiment_id`, `run_id`, `rid` where applicable. Rate-limited to 100 lines/s per component; per-request decision records go to a decision log file, not stdout.
- Prometheus metrics (Go `prometheus/client_golang`): picker decisions by mode/outcome, fail-open count, receipt rejects by reason, exclusions by class, probe slot-seconds, decision latency histogram. Metric names prefixed `graybench_`.
- Every picker action (exclude, stage, restore, mode change) writes an audit record: time, gateway id, pod, class, evidence (μ, lb, ub, W), guard values, reason code.

## 7. Security

No secrets in the repo, logs, console or test fixtures. Fault admin token from a Kubernetes Secret, readable only by the runner's ServiceAccount. Picker RBAC is read-only (EndpointSlices, Services). Strip internal headers at the route; never trust client headers. Dependency versions pinned; `govulncheck ./...` and `pip-audit` in CI (warn → fix within the milestone).

## 8. Testing standards

| Kind | Where | Required for |
|---|---|---|
| Unit | next to code | every exported function |
| Property | Go `testing/quick` or `pgregory.net/rapid`; Python `hypothesis` | invariants I1–I10 (`architecture.md` §6.7); feedback parser never panics; analysis CI covers true mean in synthetic data ≥ 93 % of 1 000 trials |
| **Golden parity** | `internal/c3cg` vs `sim/` | the Go core must reproduce the Python reference decisions and estimates on generated vectors (tolerance 1e-9 for estimates, exact for decisions) |
| Integration | `make it` on kind | picker fail-open, spoof suite, endpoint echo, mode switching, rollback time |
| Scenario smoke | runner `--smoke` | every arm on 1 seed of every scenario before any experiment |
| A/A | runner | two identical baseline arms must not differ (CI includes 0) before an experiment is trusted |

A test that only checks "a function returns a value" does not count. Each test must assert a behaviour or an invariant. Failed runs are kept and reported, never deleted.

## 9. Experiment reproducibility and data handling

- `experiments/<id>/experiment.yaml` declares scenarios, arms, seeds, metrics; `prereg.md` declares hypotheses, thresholds, decision rules. `runner freeze` writes `FREEZE.json` with SHA-256 of code tree (git commit), images (digests), manifests, parameters and prereg; `runner run` refuses to start a confirmatory run if the tree differs from `FREEZE.json`.
- Validation seeds and confirmatory seeds are disjoint ranges declared in the prereg; confirmatory results may not be opened (the console hides them) until the run set is complete.
- Raw per-request logs are kept as compressed JSONL; per-run summary CSV rows include every metric in `architecture.md` §9 and the run status; failed or excluded runs stay in the CSV with a reason.
- Every reported number in documents is produced by a script in `runner/` from raw files (no hand-typed results).

## 10. Containers, Helm and CI

Distroless/static base images for Go binaries; non-root; read-only root filesystem; resource requests and limits set for every container (testbed noise control). One Helm chart with values for arms; `helm lint` and `helm template` in CI. GitHub Actions: `make check` on every push; `make it` nightly on a kind runner (if the runner has Docker) — results attached as artifacts.

## 11. Frontend standards (console)

TypeScript strict mode; no `any`; components receive typed data from a generated API client; every screen implements loading, empty, stale, partial, error and disconnected states (`ui-context.md` §6); no mock data outside tests and Storybook-free fixtures under `console/web/test/fixtures`; accessibility checks (`@axe-core/playwright`) in the smoke test.

## 12. Definition of done (every task)

Code + tests + `make check` output pasted in the task report + evidence level stated + `progress-tracker.md` updated (status, date, evidence) + no unrelated files changed.

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**§4 rule 3 (clarification).** The rule covers timestamps and stays as written. Add: a duration measured on a pod clock
(`PodDurUs`) and one measured on the picker clock (`PickerDurUs`) may be compared only inside
`feedback.PlausibleService(l PickerDurUs, w, s PodDurUs) PodDurUs`, with tolerance `max(1 ms, 0.1 %·l)`. A lint check
forbids every other arithmetic between the two types (AT-U09).

**§4 rule 5 (clarification).** The Envoy ext_proc `messageTimeout` must be set explicitly in the EnvoyExtensionPolicy (Envoy
Gateway's default is 200 ms), and so must `failOpen: true` and `processingMode`.

**§4 new rule 10 (capacity guard).** Every guard reads the current allow-listed, Ready pod count of the class; a cap-release
step keeps `excluded ≤ ⌊R_now/2⌋` after every allow-list event (property test AT-U03).

**§4 new rule 11 (counters).** Receipt counters (`acnt`) are uint64 with modular deltas; on a pod epoch change, every snapshot
derived from that pod's counters is re-based.

**§6 additions.** Export exactly the metric catalog in the refinement report §8, each with a unit and an age or per-tick
update. Decision traces hash request IDs and never contain query strings, auth or cookie headers, or client IPs.

**§7 correction.** "Strip internal headers at the route" becomes: strip client-supplied override and `x-graybench-*`
headers **before routing** with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`; keep the route filter as a
second layer.

**§8 additions.** Property tests AT-U03 (churn), AT-U11 (exchange idempotency); fuzz AT-U10 (10 min); golden vectors from
C3-CG2.1 including ≥ 3 epoch-change vectors (AT-U01).

## Amendment 2026-12-03-W1 (workspace layout; append-only)

Decisions D-023 (layout) and D-025 (names), recorded in `progress-tracker.md` "Decision log continuation". The layout
in brief §R1 (`docs/agent/GRAYBENCH_AGENT_BRIEF.md`) applies. **§2 is superseded only where it differs:**

- **New top-level folder `docs/`** (the only addition; §2 heading "do not add top-level folders" otherwise stands):
  `docs/final-package/`, `docs/refinement/` (+ `amendments/`), `docs/research/`, `docs/history/`, `docs/agent/`,
  `docs/design/`.
- **`sim/`** holds read-only frozen code and evidence in `sim/frozen/` (research package `exp/`), `sim/gb5/`,
  `sim/audit6/` and `sim/gobench/` (own `go.mod`), plus `PROVENANCE.json` and `requirements-frozen.txt`; only
  `sim/golden/` is editable. §3 commands never format, lint or write into the frozen folders; their tests run with
  `make sim-test`.
- **`internal/feedback/`** also holds the feedback middleware until P-M1.4, when it moves to `internal/svc/` with the
  W11 measurement-boundary fix (D-023).
- **`internal/faultd/`** runs inside svc on a separate admin port; there is **no** `cmd/faultd` binary (W10).
- **Toxiproxy** is a sidecar per svc pod from P-M1.3 (W9); until then `deploy/testbed/30-toxiproxy.yaml` keeps the
  shared Deployment.
- **`runner/graybench_runner/`** is the Python package, with console script `graybench` (≡ `python -m
  graybench_runner`), as §2 already names it (D-025).
- **`deploy/testbed/`** holds the testbed manifests (namespace, Gateway, Postgres; Toxiproxy until P-M1.3), next to
  `deploy/kind/`, `deploy/helm/graybench/` and `deploy/arms/`; `deploy/VERSIONS.md` is authoritative for pins.
- **`experiments/`** has `README.md`, `SEED_REGISTRY.md` and one folder per experiment (`experiments/<id>/`, e.g.
  `experiments/b0-realism/` with `prereg.md`).
- **`tools/`** also holds `kind-up.sh`, `kind-down.sh`, `install.sh`, `verify_frozen.py` and `it/test_<name>.sh`.
- **Root** also holds `README.md`, `CLAUDE.md`, `PROJECT_FILE_INDEX.md`, `pyproject.toml`, `.python-version`,
  `.golangci.yml`.

## Amendment 2026-12-04-W2 (workspace; append-only)

**Clock-rule scope (D-038).** Runtime clock-domain enforcement applies to every Go package under `cmd/` and `internal/`:
cross-domain durations meet only in `feedback.PlausibleService`, as checked by AT-U09. Offline analysis and reports may
compare durations from different monotonic domains on the same host for plausibility and overhead reporting; timestamps
from different clock domains are never subtracted.
