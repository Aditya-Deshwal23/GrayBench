# GrayBench

Research project on class-specific gray failures behind Envoy Gateway: whether class-aware, latency-evidence routing
beats native load balancing when one request class is slow on some pods. Verdict **SELECT WITH CONDITIONS** (C1–C5,
`docs/final-package/00_GRAYBENCH_FINAL_DECISION.md`); system under test **C3-CG2**, implemented as **C3-CG2.1**.

**Status (2026-12-05): Phase R complete; M0.1–M0.3 and M1.1–M1.6 done; P-M2.1 runner core done; next P-M2.2.** P-M1.7
testbed stabilisation remains not accepted. The P-M2.1 smoke is functional-only on the D-042 development host
(`K8S-dev`), not a measured result. Evidence so far is `SRC`, `UNIT` and `SIM`,
plus `K8S` for the testbed infrastructure (kind + Envoy Gateway v1.9.4 + 2 Envoy replicas; `deploy/TESTBED.md`), loadgen
sending 1 000 req/s to the two Envoy pods (M1.6), svc behind Envoy Gateway (M1.3: four classes on real resources and
healthy p99 within SLO at 80 req/s (D-036: 300 req/s is not feasible on this 8-CPU VM), and receipt logging on kind
(M1.4: 80 req/s for 60 s; all 4,884 2xx
responses joined, 0 duration exceptions, 0 client feedback headers, 0 dropped records; §8.7). `cmd/picker` and remaining
runner subcommands remain skeletons; P-M2.1 implements the runner specification, freeze, resumable execution, Kubernetes
backend, collection/reporting and seed CLI (`UNIT`). `internal/feedback` provides pure typed clocks and
receipt v2 encoding, with middleware/logging in `internal/svc`; the class table (`deploy/classes.yaml`) has Go and Python
loaders that agree on 50 paths and the table hash (`UNIT`); `sim/golden/` holds 234 C3-CG2.1 golden vectors (`SIM`) for the
future Go core; the Gate B0 pre-registration is a DRAFT with no B0 data. No picker has run. The P-M2.1 smoke injected
F-CPU on kind, but is a functional check only (`K8S-dev`, D-042); no measured study data exists.
**2026-12-06 (task C1):** the console was moved ahead of M4–M11 (D-045); its design language "Instrument" is FINAL
(D-046, `docs/design/`), and the read-only console API runs over real project records and the two development-host
smoke runs (`console/api`, `UNIT` + `K8S-dev`); anything without a source yet is shown as `planned`.
**2026-12-06 (task C2):** the web console (`console/web`) is built with the shell, every state and the Overview and Picker
screens (Picker planned until M7.4); the other sections show the planned state. Next: task C3 (Experiments, Results,
Run monitor, Testbed).
**2026-12-07 (P-M5.1):** the picker stub ran behind Envoy Gateway v1.9.4 on P2 (ext_proc + Endpoint Override, arm
`c3cg_pergw`) on the D-042 development host — functional only (`PROXY` + `K8S-dev`): AT-I01 9 990 / 10 000 = 99.90 %,
AT-I07 and AT-I09 passed (`deploy/TESTBED.md` §11.2; D-049). This supersedes "No picker has run" above; no latency or
overhead number exists (Gate C0, P-M5.3). The console is paused after task C2 (D-047).
**2026-12-08 (task C3 stage 1, D-056):** the console becomes the GrayBench product interface (ui-context Amendment
UI-A2); real demo data extracted from a recorded run and the frozen simulator (`console/demo-data/`), and three design
directions to choose from (`docs/design/EXPLORATIONS.md`, prototypes in `docs/design/explorations/2026-12-08/`).
Research work is paused until the console stages are done.
**2026-12-08 (P-M1.7c):** the Mac qualification trial under the 4-CPU profile M4 (D-053; overlay
`values-testbed-m4.yaml`, `make deploy-testbed TESTBED_PROFILE=m4`) stopped before its series: the svc-only load rule
gave R_q = 90 req/s, where Postgres saturates (`deploy/TESTBED.md` §12.3). The Mac stays a development host (D-042);
a user decision is pending.
**2026-12-08 (P-OPS1b, D-057, D-058):** the frontend is frozen after C3 stage 1 (prototypes and demo data are the
demo; stages 2–3 wait until the user asks) and research work goes on. Campaign protocol for the qualified codespace
(`deploy/TESTBED.md` §13.8): profile M4 deploys need a host overlay
(`make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763`), every deploy writes a record, and each codespace
session is admitted by `tools/it/host_admission.py` before any measured run.
**2026-12-08 (AT-R03 v2, D-059):** the slow-noise estimator v2 (pooled centring over a deployment's A/A runs,
`slow_noise_v2.csv`) was validated on synthetic B0-shaped streams (`SIM`): bias within 3.8 % and σ = 0 clean, but
interval coverage below the pre-declared 0.90 in 16 of 24 σ > 0 conditions, so the final validation FAILS by D-059's rule
(`experiments/at-r03-v2/`). A user decision is pending before the B0 freeze; nothing has run on real data.
**2026-12-08 (D-060):** at B0, AT-R03 is reported as the v2 point estimate against 0.10 with an approximate interval
(it does not gate B0); a v2.1 interval is required before AT-R03 gates enforce mode. Next: P-M2.3b (B0 pilot and freeze).
**2026-12-10 (task C3 stage 2, D-067, D-068):** the console is rebuilt in the Switchyard direction (Overview, Testbed,
Testbed run, Traffic replay, Results, Picker; Fault lab, Experiments and Audit trail as Coming later) and its design is
frozen. From **Testbed run** the console can start one fresh healthy functional check on the Mac's kind testbed (the
unchanged `svc_healthy` check at 50 req/s for 60 s, seed 69011; refused unless the preflight passes); it is a
development-machine functional check, never a measurement. Tested at `UNIT` level only; no real console run has happened
yet. Demo-day steps: `console/DEMO_DAY.md`. **2026-12-10 (evening):** the first two real console runs on the Mac, started
by the user, both passed (PASS 6/6, cleaned up; `K8S-dev`, functional only); `make deploy-testbed` now repairs a stuck
helm lock and leftover volumes of a failed upgrade by itself.

Live status: `progress-tracker.md` Status log (D-029) and `docs/agent/HANDOFF.md`.

## Starting a session

1. Read `CLAUDE.md` (rules), then `docs/agent/GRAYBENCH_AGENT_BRIEF.md` §0 and §W, then the newest
   `docs/agent/HANDOFF.md` entry. Other agents: `AGENTS.md`; Copilot: `.github/copilot-instructions.md`.
2. Paste prompt **S0** from `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md` (read-only bootstrap), then one task prompt; end
   with **S1**.
3. Find any file in `PROJECT_FILE_INDEX.md` (path, authority, status, relationships).

## Folders (layout: brief §R1, D-023)

| Folder | Language | What it is | Status |
|---|---|---|---|
| `cmd/` | Go | `svc/`, `picker/`, `loadgen/`: `main.go` only (flags, wiring) | loadgen (P-M1.6) and svc (P-M1.3: service + depstub roles) working; picker stub (P-M5.1: random Ready endpoint over ext_proc; testbed-only flags behind build tag `graybench_testbed`) |
| `internal/feedback/` | Go | pure typed clocks and receipt v2 codec; `PlausibleService` is the only cross-domain duration function; AT-U09 AST guard | `UNIT` |
| `internal/loadgen/` | Go | open-loop generator: run spec, CRN schedule, exact Zipf, own HTTP/1.1 client (no retries), JSONL + summary; records client `x-graybench-feedback` presence (P-M1.4) | `UNIT`; `K8S` via loadgen and receipt ITs |
| `internal/svc/` | Go | test backend plus receipt middleware: `wait_us`/`svc_us`, admission counters, header/log/both modes, non-blocking JSONL writer; log mode is testbed-only | `UNIT`; `K8S` (`receipts_log`, `svc_healthy`) |
| `internal/{c3cg,prequal,picker,faultd}/` | Go | c3cg/prequal package comments only; picker = the P-M5.1 stub (ext_proc server, EndpointSlice allow-list, 5 ms fail-safe wrapper, `graybench_failopen_total`, HMAC decision log; `UNIT`, functional on kind `K8S-dev`); faultd implements six real-fault lifecycle controls, an authenticated loopback admin API and run switching inside svc (W10) | faultd `UNIT`; `K8S` smoke |
| `console/` | Python, TypeScript | `demo-data/`: demo-data contract and fixtures from real runs (task C3); `api/`: console API (FastAPI; GET endpoints plus one POST that starts the allow-listed healthy check, D-067; bound to 127.0.0.1 by `make console-api`; OpenAPI in `api/openapi.json`; fixtures from real runs in `api/tests/fixtures/`); `web/`: the Switchyard web console (Vite, React, TypeScript strict; generated API client; `make console`; C3 stage 2, frozen by D-068); `DEMO_DAY.md`: operator guide | `UNIT` + `K8S-dev` (tasks C1, C2, C3; D-045, D-067) |
| `runner/` | Python | `graybench_runner/` package, console script `graybench` (≡ `python -m graybench_runner`); `routes render` (P-M1.3: HTTPRoutes + early-header-removal ClientTrafficPolicy from the class table); other subcommands print "not implemented" | routes working; rest skeleton |
| `sim/` | Python, Go | **read-only** frozen code and evidence: `frozen/`, `gb5/`, `audit6/`, `gobench/`; `PROVENANCE.json`; `requirements-frozen.txt`; editable `golden/` (P-M0.2+); guide `sim/README.md` | frozen (except `golden/`) |
| `deploy/` | YAML, Markdown | `kind/cluster.yaml` (template; run-data mount), `testbed/` (namespace, EnvoyProxy with 2 Envoy replicas, GatewayClass, Gateway), `helm/graybench/` (profile testbed: svc + Toxiproxy sidecar, depstub, PostgreSQL, migration Job; P-M1.3), `VERSIONS.md`, `TESTBED.md` (machine, C1, settings, timings), `EG_V1_9_4_DOC_CHECK.md` (report §9 vs EG v1.9.4 docs, `SRC`) | svc and generated HTTPRoutes exercised behind Envoy (`K8S`, M1.3–M1.4); no picker yet |
| `experiments/` | — | `README.md`, `SEED_REGISTRY.md`, `b0-realism/` (Gate B0 DRAFT prereg; analysis tested on SYNTHETIC data) | draft |
| `tools/` | bash, Python | `install.sh` (incl. Node.js 26.14.0 since task C2), kind lifecycle, frozen verification, deploy script, ITs `kind_up`, `loadgen_rate`, `svc_healthy`, and `receipts_log` (P-M1.4); `design/contrast.py` (`make design-check`); `console/capture_fixtures.py`, `console/capture_web_fixtures.py` (console fixtures from real responses), `console/serve.sh` (`make console`), `console/demo_data.py` (`make demo-data`), `design/shoot_explorations.mjs` (`make design-explorations`) | working |
| `docs/` | — | `final-package/`, `refinement/` (+ `refinement/amendments/`), `research/`, `history/` (read-only); `agent/` (brief, prompt library, HANDOFF); `design/` (console design language of D-046, superseded for the console by Switchyard, D-067; `tokens.json` (Switchyard values), `brand/`; stage-1 design explorations, `EXPLORATIONS.md`; D-056; `screens/`) | — |
| `.github/` | — | `copilot-instructions.md`, `instructions/` (Go, Python, web path-scoped rules), `workflows/ci.yml` (CI: `make check`, `make sim-test` on linux/amd64), `workflows/sim-parity.yml` (540-row parity on demand and on `sim/` changes) | CI live (R6) |
| root | — | the six source-of-truth files (append-only), `CLAUDE.md`, `AGENTS.md`, `PROJECT_FILE_INDEX.md`, this README | — |

Planned by brief §R1 and not yet in the repo: deploy/arms/.

## Make targets (brief §R4)

```
make tools / tool-versions   # pinned golangci-lint, ruff, kind, kubectl, helm in .tools/bin (SHA-256 checked; darwin/arm64, linux/amd64)
make build                   # go build cmd/{svc,picker,loadgen} into bin/; byte-compile the runner
make test                    # go test ./... -race -count=1; pytest runner, tools, console/api, B0 and Gate A tests
make lint                    # golangci-lint, ruff, mypy --strict (graybench_runner), helm lint/template (testbed profile)
make fmt / fmt-check         # own code only (cmd, internal, ruff include list); never sim/ or docs/
make golden                  # regenerate the C3-CG2.1 golden vectors in a temp dir; fail on drift (P-M0.3)
make verify-frozen           # every frozen file against its recorded SHA-256
make sim-test                # frozen suites in .venv: sim/frozen, sim/gb5, sim/audit6; sim/golden tests
make sim-parity              # 540-row C3-CG2.1 stored-row parity (slow; JOBS=8; not in check)
make check                   # fmt-check lint test golden verify-frozen design-check
make design-check            # WCAG 2.2 contrast of docs/design/tokens.json (D-046)
make console-api             # console API on http://127.0.0.1:8787 (GET + the Testbed run start; docs at /docs)
make console-openapi         # export console/api/openapi.json and check it matches the app
make console                 # build console/web, then API + vite preview on http://127.0.0.1:4173 (Ctrl+C stops both)
make console-web             # API + Vite dev server on http://127.0.0.1:5173 (WEB_PORT=… if the port is taken)
make console-e2e             # Playwright (chromium) + axe against API + preview
make console-screens         # screenshots of five console pages, both themes, into docs/design/screens/
make kind-up / kind-down     # testbed up / down (aliases: make up / make down; need Docker)
make images                  # build the loadgen and svc images (distroless/static) and load them into kind (P-M1.6, P-M1.3)
make deploy-testbed          # images + helm upgrade --install (profile testbed) + generated routes (P-M1.3)
make it TEST=<name>          # tools/it/test_<name>.sh, e.g. make it TEST=kind_up (P-M1.1; local only, D-031)
```

Pre-push guard (once per clone): `git config core.hooksPath tools/git-hooks`. `tools/git-hooks/pre-push` runs
`make check` (which includes `make verify-frozen`) with `set -euo pipefail`; any failure blocks the push.

Python targets need the project virtualenv (Python 3.13.18, D-024):
`python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev,console]' -r sim/requirements-frozen.txt`.
The testbed targets need Docker. The PostgreSQL password is generated by `tools/kind-up.sh` into a Kubernetes Secret
and never written to the repository. `make kind-up` also creates the git-ignored run-data folder `.graybench-data/`,
mounted at `/graybench-data` on both kind workers (`deploy/TESTBED.md` §3.1); `make kind-down` leaves it alone.

## Versions

Authoritative: `deploy/VERSIONS.md` (Envoy Gateway v1.9.4, Gateway API v1.6.1, kind v0.33.0 with node image
Kubernetes v1.36.4 by digest, Go 1.27.3, Python 3.13.18, golangci-lint v2.15.0, ruff 0.17.6, kubectl v1.36.4,
helm v3.22.1).

## Rules

Full rules: `CLAUDE.md` §2. In short: never invent results; label every claim with its evidence level (`SRC`, `UNIT`,
`SIM`, `SEP`, `PROXY`, `K8S`, `RFAULT`); never change a frozen value or a recorded decision without the user's
approval; the frozen trees under `sim/` and `docs/` are read-only; pushing follows `CLAUDE.md` §2 rule 1 (D-022).
