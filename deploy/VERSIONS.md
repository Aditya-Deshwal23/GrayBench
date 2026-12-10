# Pinned versions (M1.1)

Pinned on 2026-11-30. Sources were read on 2026-11-30; each row names its source. Change a pin only on the user's
instruction, and re-verify every row of the refinement report §9 against the pinned Envoy Gateway version
(`AMENDMENT_ai-workflow-rules.md` P05) — **that re-verification has NOT been done yet**.

## Gateway and cluster

| Component | Pinned | Source |
|---|---|---|
| Envoy Gateway | **v1.9.4** (newest patch on the 1.9 line; v1.10.0 is the newest release overall and is deliberately not used) | https://github.com/envoyproxy/gateway/releases — v1.9.4 released 17 Nov |
| Envoy Proxy (bundled by EG v1.9) | distroless-v1.39.x | https://gateway.envoyproxy.io/news/releases/matrix/ (v1.9 row) |
| Gateway API | v1.6.1 | same matrix, v1.9 row |
| Kubernetes versions supported by EG v1.9 | v1.33, v1.34, v1.35, v1.36 (EG v1.9 end of life: 2027/02/14) | same matrix, v1.9 row |
| kind | v0.33.0 | https://github.com/kubernetes-sigs/kind/releases |
| kind node image | `kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed` | v0.33.0 release notes. kind's default image is v1.37.0, which EG v1.9 does **not** support, so the image is pinned explicitly |

Why the 1.9 line: the architecture pins v1.9.x (refinement report §9, "The architecture pins v1.9.x"); the user confirmed
this on 2026-11-30, settling `PLAN.md` conflict C2 / question 4.

## Languages and tools

| Tool | Pinned | Source / note |
|---|---|---|
| Go | 1.27.3 (`go.mod`; `GOTOOLCHAIN=local` in the Makefile) | Installed locally. go1.27.4 is the newest 1.27 patch (https://go.dev/dl/?mode=json) — not adopted without the user's approval |
| Python | 3.14.7 (`.python-version`; `requires-python >=3.14,<3.15`) | Installed locally. **Superseded 2026-12-03 by D-024: 3.13.18** (section "Python environment" below) |
| golangci-lint | v2.15.0 | https://github.com/golangci/golangci-lint/releases |
| golang.org/x/tools (test-only AT-U09) | v0.53.0 | https://pkg.go.dev/golang.org/x/tools?tab=versions — pinned in `go.mod`; source date 2026-12-04 |
| ruff | 0.17.6 (`required-version` in `pyproject.toml`) | https://github.com/astral-sh/ruff/releases |
| kubectl | v1.36.4 | Matches the kind node image (Kubernetes v1.36.4). https://dl.k8s.io/release/v1.36.4/ |
| helm | v3.22.1 | Newest Helm 3 release (15 Oct 2026, GitHub releases API). Helm v4.3.2 is newer; Helm 3 was chosen because Envoy Gateway's `helm install … oci://` flow is documented for Helm 3 and Helm 4 compatibility with the EG v1.9.4 chart is NOT VERIFIED |

## Installed tools (2026-11-30)

`make tools` (= `tools/install.sh`) downloads golangci-lint, ruff, kind, kubectl and helm for darwin/arm64 into the
project-local, git-ignored `.tools/bin/`, and refuses to install any file whose SHA-256 differs from the value pinned in
the script. The pinned values were taken from each project's published checksum file on 2026-11-30:

| File | SHA-256 |
|---|---|
| `golangci-lint-2.15.0-darwin-arm64.tar.gz` | `d1e409481a8ca846c4bc97e781eb5cb1bd5c23353a0b3977a1cbda1b1b6447d5` |
| `ruff-aarch64-apple-darwin.tar.gz` (0.17.6) | `72a886253072cd1bb6a5978a33a5a7add848ee315a8b0f1589f164a11c26328d` |
| `kind-darwin-arm64` (v0.33.0) | `0c8c7dbe5e23594a198b786c4bc13dacc101fa6196b0cb0b23a1ca44e61f4b4f` |
| `kubectl` darwin/arm64 (v1.36.4) | `c9e4f713d6fee0043a3d835cca13077cda2bc0973840eb9779360df0b5bdfc69` |
| `helm-v3.22.1-darwin-arm64.tar.gz` | `e73da8a0b0d5193774fdff17ce6319c7436bb22ee229b45fd64f3c40368c753a` |

The checksums come from the same release pages as the binaries, so they prove integrity of the download, not
authenticity (signatures were not checked). `make tool-versions` printed on 2026-11-30: golangci-lint 2.15.0, ruff
0.17.6, kind v0.33.0, kubectl Client v1.36.4, helm v3.22.1. No cluster has been created.

## Testbed images (pinned 2026-11-30)

| Image | Pinned | Source / note |
|---|---|---|
| PostgreSQL | `docker.io/library/postgres:18.7-alpine@sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71` | Docker Hub official image; digest from the registry manifest (OCI index, multi-arch). 18.7 = newest patch of the 18 line; 19.0 exists but is a fresh .0 release. No document specifies a PostgreSQL version |
| Toxiproxy | `ghcr.io/shopify/toxiproxy:2.13.0@sha256:5d3dae09bc185dcc5ff6cf43abf6062a4a720aff0c4306a471e773acdcd107aa` | Newest release v2.13.0 (14 Oct 2026, GitHub releases API); digest from GHCR (manifest list, multi-arch) |

**Toxiproxy F-DEP API fact (2026-12-05).** API documentation: https://github.com/Shopify/toxiproxy/blob/v2.13.0/README.md
(latency toxic fields `latency`, `jitter`; toxic fields `stream`, `toxicity`, `attributes`; endpoint
`POST /proxies/{proxy}/toxics` and `DELETE /proxies/{proxy}/toxics/{toxic}`). GrayBench chooses `stream=upstream`
because the svc-to-depstub request is delayed on the client-to-server link. Jitter is frozen at 0 ms.
| Envoy Gateway Helm chart | `oci://docker.io/envoyproxy/gateway-helm:v1.9.4`, digest `sha256:34ea35e4e79924115ed18f454caaa26d0d416cd5536de53f10a2b1f419776e44` | Digest as reported by `helm` on install, 2026-11-30 |
| Envoy proxy (deployed by EG v1.9.4) | `docker.io/envoyproxy/envoy:distroless-v1.39.6@sha256:1cac8b3a2f72d5a0918f54d7b49e68aae0b0ba325c2d50c8a9a3fff7a4d1f994` | Observed on the running cluster, not pinned by us (chosen by the chart). Consistent with the matrix row "distroless-v1.39.x" |
| Envoy Gateway controller | `docker.io/envoyproxy/gateway:v1.9.4@sha256:defcc385af0998a5e879d56c2760825cd6f107b2ddd62002166c3731f8173164` | Observed on the running cluster (chosen by the chart) |

## Not pinned yet

- Container image digests for svc, picker and loadgen — no images exist yet (faultd runs inside svc, D-023).

## Python environment (decision D-024, 2026-12-03)

Python **3.13.18** everywhere: runner, console API and the frozen simulator (supersedes the 3.14.7 pin above).
Interpreter: `python3.13` = Python 3.13.18 (installed locally; the venv was created from `~/.local/bin/python3.13`, `--version` 3.13.18 on 2026-12-03).
`.python-version` = `3.13.18`; `pyproject.toml` `requires-python = ">=3.13,<3.14"`; ruff `target-version = "py313"`;
mypy `python_version = "3.13"`. Project virtualenv `.venv/` (git-ignored), created on 2026-12-03 with:

    python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev]' -r sim/requirements-frozen.txt

| Group | Pins | Where |
|---|---|---|
| Frozen simulator (D-024) | numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, pandas 3.0.5, matplotlib 3.11.2, pytest 9.1.1 | `sim/requirements-frozen.txt` |
| Dev (`[project.optional-dependencies] dev`) | pytest 9.1.1, hypothesis 6.170.27, mypy 2.4.1, ruff 0.17.6, PyYAML 6.0.4, jsonschema 4.26.0 | `pyproject.toml` |
| Build backend | setuptools 84.2.1 | `pyproject.toml` `[build-system]` |
| Installer | pip 26.3 (bundled with the venv) | — |

Source: PyPI, 2026-12-03. The dev pins are the newest versions pip resolved on 2026-12-03 (ruff kept at the existing
0.17.6 pin); the frozen pins are the recorded frozen environment. Exact installed set (`.venv/bin/pip freeze
--exclude-editable`, 2026-12-03; plus the editable project `graybench` 0.0.0):

```
ast_serialize==0.13.1
attrs==26.1.0
cloudpickle==3.1.3
contourpy==1.4.0
cycler==0.12.1
fonttools==4.69.1
hypothesis==6.170.27
iniconfig==2.3.1
joblib==1.6.0
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
kiwisolver==1.5.1
librt==0.17.0
matplotlib==3.11.2
mypy==2.4.1
mypy_extensions==1.2.0
narwhals==2.30.0
numpy==2.5.3
packaging==26.4
pandas==3.0.5
pathspec==1.1.1
pillow==13.0.0
pluggy==1.7.0
Pygments==2.21.0
pyparsing==3.3.3
pytest==9.1.1
python-dateutil==4.0.0
PyYAML==6.0.4
referencing==0.37.0
rpds-py==2026.9.1
ruff==0.17.6
scikit-learn==1.9.1
scipy==1.18.1
setuptools==84.2.1
sortedcontainers==2.4.0
threadpoolctl==3.8.0
typing_extensions==4.16.0
tzdata==2026.6
```

## linux/amd64 tool pins and CI (2026-12-03, R6)

`tools/install.sh` now selects the pins by `uname`: `Darwin/arm64` or `Linux/x86_64` (= linux/amd64); any other
platform is refused. **Same versions on both platforms** (golangci-lint 2.15.0, ruff 0.17.6, kind v0.33.0, kubectl
v1.36.4, helm v3.22.1); the darwin/arm64 values above are unchanged. Each linux/amd64 SHA-256 was copied from the
project's official checksum file on 2026-12-03 (11:02 UTC), and the downloaded file was re-hashed locally on the same
day and matched:

| File (linux/amd64) | SHA-256 | Checksum file (accessed 2026-12-03) |
|---|---|---|
| `golangci-lint-2.15.0-linux-amd64.tar.gz` | `9b7fe6a6bf6334b98decf8d86b11415ea7889afdabdd1959fdce23af2a9ebcea` | https://github.com/golangci/golangci-lint/releases/download/v2.15.0/golangci-lint-2.15.0-checksums.txt |
| `ruff-x86_64-unknown-linux-gnu.tar.gz` (0.17.6) | `94b33791f48cd54ab35ad673a443a5c001d3e6d87effeaba9899070b700d45f3` | https://github.com/astral-sh/ruff/releases/download/0.17.6/ruff-x86_64-unknown-linux-gnu.tar.gz.sha256 |
| `kind-linux-amd64` (v0.33.0) | `aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d` | https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64.sha256sum |
| `kubectl` linux/amd64 (v1.36.4) | `8b8f088da2dab964f853b38464033b1be15ede2839eca751482357c45abdd05a` | https://dl.k8s.io/release/v1.36.4/bin/linux/amd64/kubectl.sha256 |
| `helm-v3.22.1-linux-amd64.tar.gz` | `896cf63684a42a723d61c980369d6e588330927deb13676ca0d85006dd6da0ea` | https://get.helm.sh/helm-v3.22.1-linux-amd64.tar.gz.sha256sum |

As above, these checksums prove download integrity, not authenticity (signatures not checked). The checksum is computed
with `sha256sum` where present (Linux), else `shasum -a 256` (macOS).

### CI (`.github/workflows/ci.yml`)

Runner `ubuntu-24.04` (linux/amd64). Every action is pinned by full commit SHA; each SHA is the commit the release tag
points to, looked up with `gh api repos/<owner>/<repo>/git/ref/tags/<tag>` on 2026-12-03 (tag = the repository's
latest release that day, `gh api repos/<owner>/<repo>/releases/latest`):

| Action | Version | Commit SHA |
|---|---|---|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-go` | v7.1.0 | `d8cbb8045d7f43706b9177cceb36c1f91a6644d5` |
| `actions/setup-python` | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |

Go comes from `go.mod` (`go-version-file`, 1.27.3; module cache off, no `go.sum` yet); Python 3.13.18 (D-024; listed for
ubuntu 24.04 x64 in https://raw.githubusercontent.com/actions/python-versions/main/versions-manifest.json, accessed
2026-12-03). The job creates `.venv` exactly as above, runs `./tools/install.sh`, `make tool-versions`, `make check`
and `make sim-test`. No secrets; `permissions: contents: read`. The nightly kind `it` job is not added (P-M1.1 decides).

## M1.1 (P-M1.1) — 2026-12-03

The sentence at the top of this file ("that re-verification has NOT been done yet") is kept as history: the refinement
report §9 re-verification against EG v1.9.4 is now recorded in `deploy/EG_V1_9_4_DOC_CHECK.md` (documentation evidence,
`SRC`; 15 rows + 5 P2 checklist items; no row DIFFERENT). Machine, C1 and testbed settings: `deploy/TESTBED.md`.

**Documentation sources (accessed 2026-12-03):**

| What | URL | Used for |
|---|---|---|
| EG v1.9 API reference | https://gateway.envoyproxy.io/v1.9/api/extension_types/ | every EnvoyProxy field written in P-M1.1 (`spec.concurrency`; `envoyDeployment.replicas`, `.container.resources`, `.pod.topologySpreadConstraints`, `.patch`) and the doc check |
| EG v1.9 task "Customize EnvoyProxy" | https://gateway.envoyproxy.io/v1.9/tasks/operations/customize-envoyproxy/ | replicas, resources, and the StrategicMerge patch of the `shutdown-manager` container |
| kind configuration docs (site, unversioned; front page names v0.33.0) | https://kind.sigs.k8s.io/docs/user/configuration/ | `extraMounts` (`hostPath`, `containerPath`) and the Docker Desktop file-sharing note |
| kind v0.33.0 docs source and config types | https://raw.githubusercontent.com/kubernetes-sigs/kind/v0.33.0/site/content/docs/user/configuration.md , https://raw.githubusercontent.com/kubernetes-sigs/kind/v0.33.0/pkg/apis/config/v1alpha4/types.go | the same, at the pinned tag (`ExtraMounts []Mount` `yaml:"extraMounts"`) |

Field names were checked two ways before they were written: (a) the v1.9 API reference above; (b) the installed v1.9.4
CRD schema — `kubectl explain envoyproxy.spec.provider.kubernetes.envoyDeployment --recursive` (fields `replicas`,
`container.resources`, `pod.topologySpreadConstraints.{maxSkew,topologyKey,whenUnsatisfiable,nodeTaintsPolicy,matchLabelKeys,labelSelector}`,
`patch.{type,value}`), `kubectl explain envoyproxy.spec.concurrency`, and
`kubectl apply --dry-run=server --validate=strict -f deploy/testbed/10-gateway.yaml` → "configured (server dry run)"
(a misspelled `concurency` was rejected: `strict decoding error: unknown field "spec.concurency"`). (a) and (b) agree.

**Digests re-observed on the new cluster (2026-12-03, `make it TEST=kind_up`, after each of two clean bring-ups)** — all
equal to the values above, nothing re-pinned: EG chart `sha256:34ea35e4e79924115ed18f454caaa26d0d416cd5536de53f10a2b1f419776e44`
(helm "Digest:" on both installs); controller and shutdown-manager `docker.io/envoyproxy/gateway:v1.9.4@sha256:defcc385af0998a5e879d56c2760825cd6f107b2ddd62002166c3731f8173164`;
Envoy `docker.io/envoyproxy/envoy:distroless-v1.39.6@sha256:1cac8b3a2f72d5a0918f54d7b49e68aae0b0ba325c2d50c8a9a3fff7a4d1f994`;
Postgres `…postgres:18.7-alpine@sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71`;
Toxiproxy `…toxiproxy:2.13.0@sha256:5d3dae09bc185dcc5ff6cf43abf6062a4a720aff0c4306a471e773acdcd107aa`; kind node containers
`kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed` (`docker inspect`). The
release matrix (https://gateway.envoyproxy.io/news/releases/matrix/, accessed 2026-12-03) still lists v1.9 with
distroless-v1.39.x, Gateway API v1.6.1, Kubernetes v1.33–v1.36, end of life 2027/02/14.

**CI kind `it` job (decision D-031):** not added at M1.1 — the testbed is the local C1 machine and hosted-runner timings
and resources are not comparable; revisit at P-M5.1 / Gate C0. The CI section above ("P-M1.1 decides") stays as history.

## M1.2 (P-M1.2) — 2026-12-03: class-table dependencies (decision D-034)

| Dependency | Pinned | Where | Source (accessed 2026-12-03) |
|---|---|---|---|
| go.yaml.in/yaml/v3 (first Go dependency; `go.sum` created, D-030) | **v3.0.6** — `h1:zcDfvjXEqTQmpjniUBLc91xYJMB2c4QOFxEF/LCEckM=`, go.mod `h1:HVTZu1O7/Vkt2N+BFy8Zza+lnLsABggaTM2ZpNIGuKg=` (checked against sum.golang.org by `go get`) | `go.mod` `require`, `go.sum` | https://proxy.golang.org/go.yaml.in/yaml/v3/@v/v3.0.6.info — tag v3.0.6 of https://github.com/yaml/go-yaml, commit `5a62aba63b773192cd10ab954e21e143d7b00c7a`, 2026-10-13; newest version on the proxy (`@latest`). The YAML organisation's maintained successor of `gopkg.in/yaml.v3` |
| PyYAML | **6.0.4** | `pyproject.toml` `[project] dependencies` (runtime; was a dev pin since R6) | https://pypi.org/project/PyYAML/6.0.4/ (uploaded 2026-11-20) |
| jsonschema | **4.26.0** | `pyproject.toml` `[project] dependencies` (runtime; was a dev pin since R6) | https://pypi.org/project/jsonschema/4.26.0/ (uploaded 2026-01-07) |

jsonschema's own dependencies come in with it (installed set in `.venv`, `pip freeze`, 2026-12-03, unchanged from the
D-024 list above): attrs 26.1.0, jsonschema-specifications 2025.9.1, referencing 0.37.0, rpds-py 2026.9.1. The "Dev"
row of the Python table above is history: PyYAML and jsonschema moved from `dev` to the runtime dependencies with the
same pins; `pip install -e '.[dev]'` was re-run on 2026-12-03 and the installed versions did not change.

No new tool: the JCS (RFC 8785) canonicaliser is implemented in the repo in both languages (`internal/classes/jcs.go`,
`runner/graybench_runner/jcs.py`); Node.js v26.13.0 (local, not pinned, not a project dependency) was used once to
compute the expected outputs in `internal/classes/testdata/jcs_expected.tsv`.

## M1.6 (P-M1.6) — 2026-12-04: loadgen dependency and image base

| Item | Pinned | Where | Source (accessed 2026-12-03) |
|---|---|---|---|
| pgregory.net/rapid (test-only Go dependency: schedule property tests; approved by the user 2026-12-03) | **v1.3.0** — `h1:vBvO0VSqti75J1jjYqpgPNBLKMd1+gxa9fYo7vk/Exc=`, go.mod `h1:dPlE4OBBxgXPqkP79flB6sJL1dx5azpI7HQ9MY9Z7uk=` (checked against sum.golang.org by `go get`) | `go.mod` `require`, `go.sum`; imported only by `internal/loadgen/*_test.go` | https://proxy.golang.org/pgregory.net/rapid/@latest — v1.3.0, tag of https://github.com/flyingmutant/rapid, commit `9bafe07343742c860ff53bf66075648f8ebb54a5`, 2026-03-30 (newest on the proxy) |
| Image base for GrayBench Go binaries | `gcr.io/distroless/static-debian13:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5` (OCI index; linux/arm64/v8 manifest `sha256:1bc76f0b74a48a40fc9856f2d412d6dded9c796c5bd36d7a3f4381f24b5f6bd3`, linux/amd64 `sha256:89e00a7e78df216bcbf495e7f43135f03ddbd3e98024a4104731872d6c8cf3c6`) | `deploy/images/go-static.Dockerfile` `FROM` | `docker buildx imagetools inspect gcr.io/distroless/static-debian13:nonroot`. Debian 13 = current Debian stable; static-debian12 also exists (index `sha256:afa5c872…`) and is not used |

**loadgen image** (`make images`): built locally, not pushed to any registry, so it has no registry digest to pin. Tag =
`git describe --always --dirty --abbrev=12` (also the binary's `-version`); the binary is cross-compiled with the pinned
Go 1.27.3 (`CGO_ENABLED=0`, `-trimpath`) for the Docker server's architecture (linux/arm64 here) and loaded into kind
with `kind load docker-image`. `bin/image/loadgen.ref` records the reference and the Docker image ID. On the kind node
`kind load` re-imports the image under its own repo digest (`docker.io/library/import-<date>@sha256:…`), so the IT
identifies it by tag, node repo digest and logged version (deploy/TESTBED.md §7). This supersedes the line "Container
image digests for svc, picker and loadgen — no images exist yet" in "Not pinned yet" for loadgen only.

No other new dependency: loadgen's HTTP/1.1 client is in the repo (`internal/loadgen/httpclient.go`, standard library
only) because `net/http`'s Transport re-sends idempotent requests that fail on a reused connection
(`$GOROOT/src/net/http/transport.go`, `(*persistConn).shouldRetryRequest`, Go 1.27.3), and loadgen never retries.

## M1.3 (P-M1.3) — 2026-12-04: pgx, svc image, Toxiproxy sidecar

| Item | Pinned | Where | Source (accessed 2026-12-04) |
|---|---|---|---|
| github.com/jackc/pgx/v5 (Postgres driver + pool for svc; library P-M1.3 "pinned pgx/v5") | **v5.13.0** (newest; published 2026-11-11) — `h1:Hl08k64maU0nrRyVUEbwCnK6/gT0EhMrtAqBHz9/gA4=`, go.mod `h1:u2Fi6no03HCSBYE+ZVdLxbwdu3xyi2vU+K/YNJioSds=` (equal to https://sum.golang.org/lookup/github.com/jackc/pgx/v5@v5.13.0) | `go.mod`, `go.sum` | `go list -m -versions` via proxy.golang.org; `go mod verify`: all modules verified |
| pgx indirect dependencies | github.com/jackc/puddle/v2 **v2.2.3** (`h1:f8HoREISb3l5eO9coPgK7U3hKLhWGokOFVcThl5jrao=`), github.com/jackc/pgpassfile **v1.0.0**, github.com/jackc/pgservicefile **v0.0.0-20240606120523-5a60cdf6a761**, golang.org/x/text **v0.41.0**, golang.org/x/sync **v0.22.0** (versions selected by `go get` / `go mod tidy` for pgx v5.13.0; hashes in `go.sum`) | `go.mod` (indirect), `go.sum` | same |
| Toxiproxy sidecar (one per svc pod; W9) | the pinned `ghcr.io/shopify/toxiproxy:2.13.0@sha256:5d3dae09bc185dcc5ff6cf43abf6062a4a720aff0c4306a471e773acdcd107aa` (table "Testbed images"; unchanged) — now a native sidecar of every svc pod instead of the shared Deployment; flags `-host`, `-port`, `-config` read from the image's own `-help` (2026-12-04) | `deploy/helm/graybench/values-testbed.yaml` `images.toxiproxy` | `kind_up` IT `image_digests` checks the 5 sidecars against this digest |
| PostgreSQL (now from the Helm chart; also the migration Job) | the pinned `docker.io/library/postgres:18.7-alpine@sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71` (unchanged) | `values-testbed.yaml` `images.postgres` | — |
| Helm chart `deploy/helm/graybench` | chart version 0.1.0 (own chart; profile testbed only) | `Chart.yaml` | — |

**svc image** (`make images`, `IMAGES := loadgen svc`): as the loadgen image — built locally on the pinned distroless base,
not pushed, tag = `git describe --always --dirty --abbrev=12`, `bin/image/svc.ref` holds the reference and Docker image ID; the
same image runs the svc and depstub roles. The `kind_up` IT now checks own images (`graybench/<name>`) by the `.ref` tag and
the node repo digest instead of VERSIONS.md. This supersedes "Container image digests for svc … — no images exist yet" in
"Not pinned yet" for svc (picker still has no image).

## Runner analysis runtime dependencies (D-043, 2026-12-05)

`pyproject.toml` directly pins NumPy 2.5.3 and SciPy 1.18.1 for the pure runner statistics and analysis modules. These
reuse the exact frozen-simulator pins from D-024 and `sim/requirements-frozen.txt`; no simulator dependency changed.

## Console API extra `console` (task C1, D-046) — 2026-12-06

Approved by D-046 ("newest stable on PyPI today; exact pins in pyproject.toml and VERSIONS.md with source and date").
Installed by `.venv/bin/pip install -e '.[dev,console]' -r sim/requirements-frozen.txt` (Makefile hint, CI). Source:
the PyPI JSON API (`https://pypi.org/pypi/<name>/<version>/json`) and `pip index versions <name>` (newest
non-pre-release), accessed 2026-12-06; none of the four files is yanked.

| Package | Pinned | Uploaded to PyPI (UTC) | Requires-Python | Use |
|---|---|---|---|---|
| fastapi | **0.165.2** | 2026-12-05T12:53:14Z | >=3.11 | read-only HTTP API, typed response models, OpenAPI (`console/api/openapi.json`) |
| uvicorn | **0.55.0** | 2026-11-28T13:03:49Z | >=3.11 | local ASGI server (`make console-api`, 127.0.0.1:8787) |
| pydantic | **2.14.4** | 2026-11-19T12:57:37Z | >=3.10 | response models; mypy plugin `pydantic.mypy` (`pyproject.toml`) |
| httpx | **0.29.0** | 2026-11-26T15:58:35Z | >=3.10 | FastAPI's test client only (pytest) |

Transitive packages resolved by pip on 2026-12-06 (new in `.venv` compared with the D-024 list above):
annotated-doc 0.0.7, annotated-types 0.8.0, anyio 4.16.0, certifi 2026.11.20, click 8.5.1, h11 0.16.0, httpcore 1.0.9,
idna 3.21, opentelemetry-api 1.46.1, pydantic_core 2.50.5, starlette 1.10.0, typing-inspection 0.4.5 (typing_extensions
4.16.0 was already installed). Nothing was removed or changed.

Observation (recorded in D-046): fastapi 0.165.2 requires `opentelemetry-api` (required only by fastapi; itself
requiring only typing-extensions). It is the API package alone: no OpenTelemetry SDK, exporter or collector is installed
or configured, so it is not the rejected "OpenTelemetry collector stack" (refinement report §12; brief §F2). Starlette
1.10.0 prints a notice that its test client will move from httpx to `httpx2`; httpx stays the approved pin and the tests
silence that notice (`console/api/tests/conftest.py`).

The web dependencies approved by D-046 (React, Vite, TanStack, Observable Plot, Radix, Octicons, IBM Plex via
@fontsource, openapi-typescript/openapi-fetch, test tooling) and the Node.js Active LTS are pinned when `console/web` is
created (P-M12.2, task C2).

Fence (task C2 Phase 1, 2026-12-06; supervisor answer to C1): `console/api/tests/test_dependency_fence.py` fails if any
OpenTelemetry SDK, exporter, instrumentation or distro distribution is installed or importable, and checks that
`opentelemetry-api` is present only because fastapi requires it as a core dependency (verified on PyPI: fastapi 0.165.2
requires `opentelemetry-api>=1.44.0`; the SDK and the OTLP exporter sit behind fastapi's optional extras, which are not
installed).

## Console web `console/web` (task C2, P-M12.2; D-046) — 2026-12-06

**Node.js 26.14.0** (Active LTS line v26 "Lithium": LTS since 2026-10-28, maintenance from 2027-10-20; newest v26
release on 2026-12-06, published 2026-11-30), bundled **npm 11.21.3**. Installed by `tools/install.sh` into
`.tools/node` (links in `.tools/bin`), the same way as the other tools; CI runs the same binary. Source:
`https://nodejs.org/dist/index.json` and `https://raw.githubusercontent.com/nodejs/Release/main/schedule.json`
(accessed 2026-12-06); SHA-256 from the official `https://nodejs.org/dist/v26.14.0/SHASUMS256.txt`:

| Platform | File | SHA-256 |
|---|---|---|
| darwin/arm64 | `node-v26.14.0-darwin-arm64.tar.gz` | `1c65aaa7d4f1a86e3448f09c536ea45f6e23e2ef472390eee080e9a8deb9a1fe` |
| linux/amd64 | `node-v26.14.0-linux-x64.tar.gz` | `a7fa9204c3f21869de0e3e6658ad8fbd119ade99de373d5791c3b72a7f34341c` |

npm packages: exact versions (no `^` or `~`; `.npmrc` `save-exact=true`), the newest stable release on the npm registry
on 2026-12-06 unless a peer range forces an older line (noted). `console/web/package-lock.json` (493 packages) holds
the resolved tree and SHA-512 integrity of every package. `npm ci --ignore-scripts` is the install command
(`.npmrc` `ignore-scripts=true`); the only package in the tree that declares an install script is `fsevents` 2.3.3
(optional, macOS file watching for Vite), which ships a prebuilt binary and works without it.

| Package | Pinned | Kind | Note |
|---|---|---|---|
| react, react-dom | **19.3.1** | runtime | |
| @tanstack/react-query | **5.108.5** | runtime | |
| @tanstack/react-router | **1.171.0** | runtime | code-based route tree; no router plugin or codegen |
| @tanstack/react-table | **9.3.1** | runtime | v9 API (`useTable`, `tableFeatures`) |
| @observablehq/plot | **0.6.19** | runtime | loaded lazily (own chunk) |
| @radix-ui/react-dialog / -dropdown-menu / -popover / -scroll-area / -tabs / -tooltip | **1.3.2 / 2.2.2 / 1.3.2 / 1.4.1 / 1.2.2 / 1.4.2** | runtime | |
| @primer/octicons-react | **19.43.0** | runtime | brand / Copilot / sparkle icons banned by ESLint |
| @fontsource/ibm-plex-sans, @fontsource/ibm-plex-mono | **5.3.0**, **5.3.0** | runtime | latin; sans 400/500/600, mono 400/500 |
| openapi-fetch | **0.17.0** | runtime | |
| openapi-typescript | **7.13.0** | dev | generates `src/api/schema.d.ts` |
| typescript | **5.9.3** | dev | not 7.0.2 (latest): typescript-eslint 8.74.0 requires `>=4.8.4 <6.1.0` and openapi-typescript 7.13.0 `^5.x` |
| vite, @vitejs/plugin-react | **8.4.1**, **6.3.1** | dev | |
| vitest, jsdom | **5.1.2**, **31.0.1** | dev | |
| @testing-library/react, @testing-library/dom | **16.3.3**, **10.4.2** | dev | `@testing-library/dom` is the required peer of `@testing-library/react` |
| @playwright/test | **1.65.2** | dev | the Playwright test runner package (D-046 "playwright"); Chromium build 1255 via `playwright install chromium` |
| @axe-core/playwright | **4.14.1** | dev | |
| eslint, @eslint/js | **9.39.5**, **9.39.5** | dev | not 10.x: eslint-plugin-jsx-a11y 6.10.2 supports ESLint ≤ 9; npm marks 9.39.5 "no longer supported" (deprecation notice, 2026-12-06) — revisit when jsx-a11y supports 10 |
| typescript-eslint, eslint-plugin-react-hooks, eslint-plugin-jsx-a11y | **8.74.0**, **7.1.1**, **6.10.2** | dev | |
| prettier | **3.10.2** | dev | |
| @types/react, @types/react-dom | **19.3.3**, **19.3.0** | dev | type definitions of react / react-dom (needed by TypeScript strict; not named in D-046's list) |

Not installed: `@types/node` (scripts and Node-API tests are plain `.mjs`), `@testing-library/jest-dom` (three DOM
matchers are written in `test/setup.ts`), any router plugin or codegen.

## M5.1 (P-M5.1) — 2026-12-07: picker Go dependencies (exact pins; `go.mod`, `go.sum`)

Pinned on the user's instruction (P-M5.1 task prompt, Phase 1). Hashes are the `go.sum` `h1:` lines (checked against
sum.golang.org by `go get`; `go mod verify`: all modules verified). Publication dates from `https://proxy.golang.org/<module>/@v/<version>.info`
(read 2026-12-07).

| Module | Pinned | Why this version | Source |
|---|---|---|---|
| github.com/envoyproxy/go-control-plane/envoy (ext_proc v3 API) | **v1.39.0** — `h1:1uwRDYPYG8BIBU9Mj1sUAebNmlM6beu/ZKKweSLDxk8=` | Matches Envoy **distroless-v1.39.6** (the image EG v1.9.4 runs here). Mapping evidence below | tag `envoy/v1.39.0` → commit `ca8ce173c36fedaaf7549d780273423c125aa360` (2026-07-13) |
| google.golang.org/grpc | **v1.84.0** — `h1:soMyaPJ8pAak5PIQ0DGBUir0XRo2fRoMqhNWMLlLxO0=` | Newest grpc whose go.mod does not raise the envoy module: v1.85.0 (newest, 2026-10-27) requires `go-control-plane/envoy v1.39.1-0.20260819172001-e6e3fd93e4be`, which minimal version selection would pick over v1.39.0; v1.84.0 requires `envoy v1.37.0` (≤ v1.39.0) | https://proxy.golang.org/google.golang.org/grpc/@v/v1.85.0.mod and `…/v1.84.0.mod`; v1.84.0 published 2026-09-17, commit `e84aa5ab15d1d2b29d54f838312ad490cb7551a8` |
| k8s.io/client-go | **v0.36.7** — `h1:i87+d8e/n2xmVmubZyAYB9pjcZ0L5XN5RRp5cWrdzMU=` | Kubernetes v1.36 line (cluster v1.36.4); newest v0.36 patch | published 2026-11-25, commit `a2f1cfd0bca4af916d1655c905b82e072d48dd88` |
| k8s.io/api | **v0.36.7** — `h1:+ZPy2w9l9UrWzxbGhgEuRQveUhVVvExZmMUHaomUFPg=` | same line as client-go | proxy.golang.org |
| k8s.io/apimachinery | **v0.36.7** — `h1:zY/GXgXZmsFCm8+KWaiVjc0UDNbZq5Pjw4triyWASzI=` | same line as client-go | proxy.golang.org |
| github.com/prometheus/client_golang | **v1.25.0** — `h1:cDtW1TcFsMi1RJc8khwCKB4VhzwV04aKqbYtNOXuiK0=` | newest; the picker registers only `graybench_failopen_total{reason}` on a private registry (no Go runtime or process collectors; R-021) | published 2026-10-08, commit `0d88875bc7494ed8414e067756ff3399e3068c64` |

Indirect modules (versions selected by `go mod tidy`; hashes in `go.sum`): protobuf v1.36.12, genproto googleapis/rpc
and /api v0.0.0-20260706201446-f0a921348800, cncf/xds/go v0.0.0-20260202195803-dba9d589def2, protoc-gen-validate
v1.3.3, vtprotobuf, klog/v2 v2.140.0, kube-openapi, k8s.io/utils, sigs.k8s.io/{json,randfill,structured-merge-diff/v6,yaml},
prometheus client_model v0.6.3 / common v0.72.0 / procfs v0.22.0, golang.org/x/{net v0.63.0, oauth2 v0.37.0, sys v0.50.0,
term v0.48.0, time v0.14.0}, and others listed in `go.mod`. **golang.org/x/text moved from v0.41.0 to v0.44.0** (an
indirect dependency of pgx, raised by the new modules' requirements). Test-only: `k8s.io/client-go/kubernetes/fake` and
`google.golang.org/grpc/test/bufconn` (same modules).

**ext_proc API mapping evidence (`SRC`, GitHub API, 2026-12-07).** The go-control-plane `envoy/` module is mirrored from
the Envoy repository's `api/` tree. The commit behind tag `envoy/v1.39.0` says "Mirrored from envoyproxy/envoy @
c7c7b0d009e6006844a31715ddeef62ed5c79c0a"; Envoy tag `v1.39.0` (`8eea3285d6bd…`) is 11 commits ahead of that commit, 0
behind. The ext_proc API trees are byte-identical at c7c7b0d and at Envoy tag **v1.39.6** (`aacd0340210b…`):
`api/envoy/service/ext_proc` tree `cc71995c5fec15e1d8ecbda5015488540c99f70c` at both, `api/envoy/extensions/filters/http/ext_proc`
tree `fc0022ff31f08522e5e84f0f74a995e8a13c80e1` at both; the imported `config/core/v3/base.proto`
(`8d2ede9e65e0…`) and `type/v3/http_status.proto` (`40d697beefc4…`) blobs are also identical. So the picker's
generated types equal the API of the Envoy it talks to. (`gh api repos/envoyproxy/envoy/contents/<path>?ref=<ref>` and
`repos/envoyproxy/go-control-plane/git/tags/…`.)


**Picker image.** `make images` builds `graybench/picker:<git describe>` with the build tag `graybench_testbed` (the
testbed-only flags `--inject-delay-ms` and `--debug-received-headers`) on the existing distroless/static base
(`deploy/images/go-static.Dockerfile`). The default `go build ./cmd/picker` (`make build`) has neither flag; a test
builds that binary and checks it (D-037).

## Codespace host (P-OPS1a, D-054) — 2026-12-08: Go and Python archives for `tools/codespace-setup.sh`

Same versions as above (Go 1.27.3 from `go.mod`; Python 3.13.18, D-024); nothing re-pinned. The GitHub Codespace
default image ships `/usr/local/go` go1.27.3 and Python 3.13.8 / 3.14.2, so the setup script installs the pins
project-local (git-ignored `.tools/`) from official archives checked against these SHA-256 values:

| File (linux/amd64) | SHA-256 | Source (accessed 2026-12-08) |
|---|---|---|
| `go1.27.3.linux-amd64.tar.gz` (70 588 678 bytes) | `65efbc80fdc1fa2cd2631cad5b481777a68e8725f34e89f50fc6ac714e379b40` | https://go.dev/dl/?mode=json&include=all (`sha256` field); download https://go.dev/dl/go1.27.3.linux-amd64.tar.gz |
| `Python-3.13.18.tar.xz` (23 243 936 bytes; built with `./configure --prefix=.tools/python --with-ensurepip=install`) | `abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68` | https://www.python.org/api/v2/downloads/release_file/?release=1169 (`sha256_sum` of "XZ compressed source tarball"); download https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz |

Docker on the codespace is the image's own Docker-in-Docker (Engine 29.9.2-2, `docker version`, 2026-12-08); it is
recorded, not pinned (`deploy/TESTBED.md` §13.1).

## Console web — Switchyard (C3 stage 2, D-067) — 2026-12-10

Changes to the `console/web` dependencies of the section "Console web `console/web` (task C2, P-M12.2; D-046)" above;
that table stays as the record of what was pinned then. Removed with the user's approval (2026-12-10, answer "Remove
unused" in the C3 stage 2 task), with the pinned npm (`npm uninstall --ignore-scripts`, 44 packages removed from the
lockfile, Observable Plot's d3 dependencies included):

| Package | Was | Why removed |
|---|---|---|
| @fontsource/ibm-plex-sans, @fontsource/ibm-plex-mono | 5.3.0, 5.3.0 | D-067: the console's fonts are Atkinson Hyperlegible (below) |
| @observablehq/plot | 0.6.19 | the Switchyard charts are plain SVG and canvas; `scripts/check-bundle.mjs` now fails if a chart library is bundled |

Added (no npm package): the Switchyard fonts, self-hosted woff2 files copied 2026-12-10 from
`docs/design/explorations/2026-12-08/switchyard/fonts/` (downloaded there 2026-12-08) into
`console/web/src/design/fonts/`, each SHA-256 re-checked equal to `fonts/SOURCES.txt`; SIL Open Font License 1.1
(`*-OFL.txt` beside them).

| File | Source (version 5.3.1 of the @fontsource package) | SHA-256 |
|---|---|---|
| `atkinson-hyperlegible-next-latin-400-normal.woff2` | https://cdn.jsdelivr.net/npm/@fontsource/atkinson-hyperlegible-next@5.3.1/files/atkinson-hyperlegible-next-latin-400-normal.woff2 | `5cb240a4d99ab7e6fc3a4d4e6d11d89789fdffe9c86a8384000d662c53283f6f` |
| `atkinson-hyperlegible-next-latin-600-normal.woff2` | …/atkinson-hyperlegible-next@5.3.1/files/atkinson-hyperlegible-next-latin-600-normal.woff2 | `828f4525c741b6864718e41aa23a4acbc049b35e6271317c0fd86e0702dd5d2e` |
| `atkinson-hyperlegible-next-latin-700-normal.woff2` | …/atkinson-hyperlegible-next@5.3.1/files/atkinson-hyperlegible-next-latin-700-normal.woff2 | `0dbe07ed7679407db9d90f747d5ca3bd1b2bb7ccbcbe41c8246cfc6d2c7bc3bc` |
| `atkinson-hyperlegible-mono-latin-400-normal.woff2` | https://cdn.jsdelivr.net/npm/@fontsource/atkinson-hyperlegible-mono@5.3.1/files/atkinson-hyperlegible-mono-latin-400-normal.woff2 | `87b5b94c18025729fc6ed4e8c25221ade3746dc87213943fa4de49f1f0f26787` |
| `atkinson-hyperlegible-mono-latin-500-normal.woff2` | …/atkinson-hyperlegible-mono@5.3.1/files/atkinson-hyperlegible-mono-latin-500-normal.woff2 | `49efe8526ea1da079582132fcb83555b975ef79129bbf0ff669e103ed162f81f` |
