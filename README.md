# GrayBench

Research project on class-specific gray failures behind Envoy Gateway. Approved verdict: **SELECT WITH CONDITIONS**;
system under test: **C3-CG2**, implemented as **C3-CG2.1**. Read `CLAUDE.md` and `PROJECT_FILE_INDEX.md` first; the plan
to Gate B0 is `PLAN.md`.

**Status (2026-11-30): skeleton only.** The Go commands and the runner print "skeleton, not implemented" and exit.
No component is built, no experiment has been run, and no result exists. Nothing has run on Envoy, Envoy Gateway or
Kubernetes.

## Folders

| Folder | Language | What it is | Status |
|---|---|---|---|
| `service/` | Go | svc: the test backend with request classes and the feedback (receipt) middleware | skeleton; `service/feedback/` implements the documented parts only (monotonic service time, per-epoch `acnt`, receipt field set, clock-domain rule) — class handlers, routes, SLOs and the header encoding await the missing architecture documents |
| `loadgen/` | Go | workload generator; latency measured at the client | skeleton |
| `faultd/` | Go | fault injector for the testbed (testbed only, never in a product chart) | skeleton |
| `runner/` | Python | scenario runs, A/A runs, replay (`python -m runner.replay`, planned), statistics | skeleton |
| `picker/` | Go | C3-CG2.1 endpoint picker behind ext_proc — **empty placeholder**; not needed for Gate B0 (R-017) | not started |
| `deploy/` | YAML | `kind/cluster.yaml`, `manifests/` (namespace; EnvoyProxy (NodePort), GatewayClass, Gateway; PostgreSQL; Toxiproxy), `VERSIONS.md` (all pins) | brought up on kind 2026-11-30; no service, no HTTPRoutes yet |
| `scripts/` | bash | `up.sh` / `down.sh` — idempotent testbed bring-up and tear-down (`make up`, `make down`) | working |
| `experiments/` | — | `prereg/` (pre-registrations, hashed before runs) and `results/` (git-ignored except `manifest.json` files) | empty |
| `evidence/` | — | frozen AUDIT6 and gobench evidence from the 29 Nov 2026 refinement — **read-only** | frozen |
| root `*.md` | — | refinement package, amendments, plan and project instructions — **frozen** except `CLAUDE.md`, `PROJECT_FILE_INDEX.md`, `PLAN.md`, this README | — |

## Make targets

```
make tools          # install pinned golangci-lint, ruff, kind, kubectl, helm into .tools/bin (SHA-256 checked; darwin/arm64)
make tool-versions  # print installed tool versions
make build          # go build service, loadgen, faultd into bin/; byte-compile runner/
make test           # go test ./... ; python3 -m unittest (standard library only)
make lint           # golangci-lint v2.15.0 + ruff 0.17.6
make fmt            # golangci-lint fmt (gofmt, goimports) on service/loadgen/faultd + ruff format; never touches evidence/
```

```
make up             # scripts/up.sh: kind cluster, Envoy Gateway v1.9.4, namespace, Gateway, PostgreSQL, Toxiproxy (idempotent)
make down           # scripts/down.sh: delete the kind cluster (idempotent)
```

They need Docker running and use kind v0.33.0, helm v3.22.1 and kubectl v1.36.4 from `.tools/bin`. The PostgreSQL
password is generated once by `up.sh` into Secret `graybench/postgres-auth`; it is never written to the repository. The
service Deployment and per-class HTTPRoutes are not deployed: the class table and routes are not in the workspace yet,
so the gateway currently answers every request with Envoy's `404 Not Found`.

## Versions

Pinned in `deploy/VERSIONS.md`: Envoy Gateway **v1.9.4**, Gateway API v1.6.1, kind v0.33.0 with node image
Kubernetes v1.36.4 (by digest), Go 1.27.3, Python 3.14.7, golangci-lint v2.15.0, ruff 0.17.6, kubectl v1.36.4,
helm v3.22.1.

## Rules

Never push to a remote. Never invent results. Label every result `SIM`, `UNIT` or real-testbed. Never change a frozen
value without asking. Full rules: `CLAUDE.md`.
