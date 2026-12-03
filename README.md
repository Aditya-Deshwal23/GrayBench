# GrayBench

Research project on class-specific gray failures behind Envoy Gateway. Approved verdict: **SELECT WITH CONDITIONS**;
system under test: **C3-CG2**, implemented as **C3-CG2.1**. Read `CLAUDE.md` and `PROJECT_FILE_INDEX.md` first; the plan
to Gate B0 is `docs/history/PLAN_2026-11-30.md` (2026-11-30; history).

**Status (2026-11-30): skeleton only.** The Go commands and the runner print "skeleton, not implemented" and exit.
No component is built, no experiment has been run, and no result exists. Nothing has run on Envoy, Envoy Gateway or
Kubernetes.

## Folders (layout: brief §R1, decision D-023; since R3, 2026-12-03)

| Folder | Language | What it is | Status |
|---|---|---|---|
| `cmd/` | Go | `svc/`, `picker/`, `loadgen/`: `main.go` only (flags, wiring) | skeleton banners |
| `internal/feedback/` | Go | receipt, clock-domain rule and the feedback middleware (monotonic service time, per-epoch `acnt`, receipt field set). The middleware moves to `internal/svc/` in P-M1.4 with the W11 boundary fix | documented parts only |
| `internal/{classes,c3cg,prequal,picker,svc,faultd,loadgen}/` | Go | package comments only (`doc.go`): purpose and purity rules. faultd runs inside svc; no faultd binary (W10) | not started |
| `runner/` | Python | `graybench_runner/` package, console script `graybench` (≡ `python -m graybench_runner`); every subcommand prints "not implemented (task …)" | skeleton |
| `sim/` | Python, Go | **read-only** frozen code and evidence: `frozen/`, `gb5/`, `audit6/`, `gobench/`; `PROVENANCE.json`; `requirements-frozen.txt` | frozen |
| `deploy/` | YAML | `kind/cluster.yaml`, `testbed/` (namespace; EnvoyProxy, GatewayClass, Gateway; PostgreSQL; Toxiproxy until P-M1.3), `VERSIONS.md` (all pins) | brought up on kind 2026-11-30; no service, no HTTPRoutes yet |
| `experiments/` | — | `README.md` (folder layout), `SEED_REGISTRY.md`, `b0-realism/` (Gate B0 draft prereg; no B0 data) | draft |
| `tools/` | bash, Python | `install.sh`, `kind-up.sh`, `kind-down.sh`, `verify_frozen.py` | working |
| `docs/` | — | `final-package/`, `refinement/` (+ `amendments/`), `research/`, `history/`, `agent/` (brief, prompt library, HANDOFF) — imported/frozen documents are append-only | — |
| root `*.md` | — | the six source-of-truth files (append-only), `CLAUDE.md`, `PROJECT_FILE_INDEX.md`, this README | — |

## Make targets (brief §R4)

```
make tools / tool-versions   # pinned golangci-lint, ruff, kind, kubectl, helm in .tools/bin (SHA-256 checked; darwin/arm64)
make build                   # go build cmd/{svc,picker,loadgen} into bin/; byte-compile the runner
make test                    # go test ./... -race -count=1; pytest runner/tests; pytest experiments/b0-realism/tests
make lint                    # golangci-lint v2.15.0, ruff 0.17.6, mypy --strict (graybench_runner)
make fmt / fmt-check         # own code only (cmd, internal, ruff include list); never sim/ or docs/
make golden                  # SKIPPED until P-M0.3
make verify-frozen           # every frozen file against its recorded SHA-256
make sim-test                # frozen suites in .venv: sim/frozen, sim/gb5, sim/audit6
make check                   # fmt-check lint test golden verify-frozen
make kind-up / kind-down     # tools/kind-up.sh / kind-down.sh (aliases: make up / make down; need Docker)
make it TEST=<name>          # tools/it/test_<name>.sh (no tests yet, P-M1.1)
```

Python targets need the project virtualenv (Python 3.13.18, D-024):
`python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev]' -r sim/requirements-frozen.txt`.

The testbed targets need Docker running and use kind v0.33.0, helm v3.22.1 and kubectl v1.36.4 from `.tools/bin`. The
PostgreSQL password is generated once by `kind-up.sh` into Secret `graybench/postgres-auth`; it is never written to the
repository. The service Deployment and per-class HTTPRoutes are not deployed: the class table and routes are not in
the workspace yet, so the gateway currently answers every request with Envoy's `404 Not Found`.

## Versions

Pinned in `deploy/VERSIONS.md`: Envoy Gateway **v1.9.4**, Gateway API v1.6.1, kind v0.33.0 with node image
Kubernetes v1.36.4 (by digest), Go 1.27.3, Python 3.13.18 (D-024), golangci-lint v2.15.0, ruff 0.17.6, kubectl v1.36.4,
helm v3.22.1.

## Rules

Never push to a remote. Never invent results. Label every result `SIM`, `UNIT` or real-testbed. Never change a frozen
value without asking. Full rules: `CLAUDE.md`.
