# GrayBench testbed — machine, C1, settings, run-data path (P-M1.1)

Created 2026-12-03 (P-M1.1, tracker M1.1). Evidence: the machine and Docker figures are measurements taken on
2026-12-03 with the commands shown; the cluster facts are `K8S` for the **testbed infrastructure only** (kind +
Envoy Gateway v1.9.4 + 2 Envoy replicas). No GrayBench component (svc, picker, loadgen, faultd) has run on this
testbed. Versions and digests: `deploy/VERSIONS.md`. A second host (P-OPS1) would get its own section here.

## 1. Machine record (2026-12-03, 21:44 IST)

| Item | Value | Command |
|---|---|---|
| Model | `Mac17,3` | `sysctl -n hw.model` |
| Chip | Apple M5 | `sysctl -n machdep.cpu.brand_string` |
| CPU cores | **10** (`hw.ncpu`; `hw.physicalcpu` 10, `hw.logicalcpu` 10) | `sysctl -n hw.ncpu hw.physicalcpu hw.logicalcpu` |
| Core split | 2 performance levels: level 0 "Super" 4 cores, level 1 "Efficiency" 6 cores | `sysctl -n hw.nperflevels hw.perflevel0.name hw.perflevel0.physicalcpu hw.perflevel1.name hw.perflevel1.physicalcpu` |
| Memory | **17179869184 bytes** = 16.0 GiB exactly (= 17.18 GB decimal) | `sysctl -n hw.memsize` |
| OS | macOS 27.0.1 (build 26A434) | `sw_vers` |
| Docker Desktop | 4.82.0 (233772); Docker Engine client and server 29.6.1 | `docker version --format '{{.Server.Platform.Name}} {{.Server.Version}}'` |
| Docker VM CPUs | **NCPU 10** (see the note below) | `docker info --format '{{.NCPU}}'` |
| Docker VM memory | **MemTotal 12528381952 bytes** = 11.668 GiB | `docker info --format '{{.MemTotal}}'` |
| Docker VM kernel | 6.12.76-linuxkit | `docker info --format '{{.KernelVersion}}'` |
| View inside a kind node | `nproc` 10; `MemTotal: 12234748 kB` (= 11.668 GiB) — same on `graybench-worker` and `graybench-control-plane` (22:00 IST, new cluster) | `docker exec graybench-worker sh -c 'nproc; grep MemTotal /proc/meminfo'` |

**Docker CPU setting vs measurement.** The user reports that Docker Desktop is set to **8 CPUs / 12 GB** and was
restarted before this task (user statement, 2026-12-03; not a measurement). `docker info` reported **NCPU 10** at
21:44 IST and again at 22:00 IST, after the node containers had restarted (they were "Up 17 minutes" at 21:44). Both
figures are recorded; the difference is NOT resolved — the Docker Desktop settings file was not read (that read was
refused in this session). The memory figure (12528381952 bytes ≈ 11.7 GiB) is consistent with a 12 GB setting minus VM
overhead, but that is an inference, NOT VERIFIED.

## 2. C1 verdict

00 §1, verbatim: "(C1) a machine with Docker and ≥ 8 cores / 16 GB by month 1".

Interpretation decided by the user on 2026-12-03 (decision D-032 "C1 interpretation", `progress-tracker.md`): C1 binds
the **machine**, as 00 §1 says literally.

- **C1 machine: met** — a machine with Docker (Docker Desktop 4.82.0, Engine 29.6.1), **10 cores** (`hw.ncpu`) ≥ 8 and
  **17179869184 bytes** (16.0 GiB) ≥ 16 GB, measured 2026-12-03 (month 1 = December 2026).
- **Docker VM (the testbed's effective resources, not C1):** `docker info` NCPU **10** (user-set value: 8, see §1),
  MemTotal **12528381952 bytes = 11.668 GiB**. All three kind nodes are containers in this one VM and share it; each
  node sees 10 CPUs and 12234748 kB. The VM memory is **below 16 GB**; the VM CPU count is not below 8 (10 reported;
  8 if the user's setting applies).
- If testbed runs later show CPU throttling or memory pressure, revisit through P-OPS1 (D-032).

## 3. Testbed settings chosen in P-M1.1 (testbed settings, not frozen values)

D-027 lists pod limits as still open; these values are testbed settings recorded here, not frozen values. Field names
were verified against the EG v1.9 API reference and the installed v1.9.4 CRD schema (`deploy/VERSIONS.md`, section
"M1.1 (P-M1.1)").

| Setting | Value | Where | Why |
|---|---|---|---|
| Envoy replicas | **2** | EnvoyProxy `graybench-proxy` `spec.provider.kubernetes.envoyDeployment.replicas` | brief §S2, architecture §2 (2–4 Envoy pods) |
| Envoy container resources | requests = limits: **cpu "1", memory 512Mi** | `envoyDeployment.container.resources` | noise control; no documented project value exists (searched 2026-12-03) |
| shutdown-manager resources | requests = limits: **cpu 100m, memory 128Mi** | `envoyDeployment.patch` (StrategicMerge, documented in the v1.9 task "Customize EnvoyProxy") | EG adds this container with requests 10m/32Mi and no limits, which makes the pod Burstable. It used ≈ 57 MB on 2026-12-03 (`crictl stats`), so 32Mi as a limit would be OOM-killed; 128Mi ≈ 2× headroom, 100m avoids start-up throttling. Result: pod QoS **Guaranteed** (IT `envoy_settings`) |
| Envoy worker threads | **`concurrency: 1`** (`spec.concurrency`; Envoy started with `--concurrency 1`) | EnvoyProxy `spec.concurrency` | matches the 1-CPU limit; EG default "the number of cpuset threads on the platform" would be 10 here |
| Spread | `topologySpreadConstraints`: `kubernetes.io/hostname`, maxSkew 1, `DoNotSchedule`, `nodeTaintsPolicy: Honor`, `matchLabelKeys: [pod-template-hash]`, labelSelector = the Gateway's Envoy pod labels | `envoyDeployment.pod.topologySpreadConstraints` | Honor: the tainted control plane is not an empty domain; pod-template-hash: a rolling update spreads the new revision's pods. No required pod anti-affinity (with 2 workers it blocks the surge pod) |
| Envoy budget | 2 × (1.1 CPU, 640 MiB), requests = limits | — | 2.2 of 10 VM CPUs; 1280 MiB of 11.7 GiB |
| Envoy Service | NodePort (unchanged since 2026-11-30); server-filled `externalTrafficPolicy: Local` | `envoyService.type` | kind has no load balancer |
| Run-data path | host `<repo>/.graybench-data` (git-ignored) → `/graybench-data` on **both workers only** (kind `extraMounts`); pods use a `hostPath` volume `/graybench-data`, `type: Directory` | `deploy/kind/cluster.yaml` (template) + `tools/kind-up.sh` | brief §S2 "Run data"; the runner moves files into `experiments/<id>/raw/<run_id>/` (library P-M2.1 step g) |

Other workloads are unchanged from 2026-11-30 (Postgres 18.7, shared Toxiproxy until P-M1.3, W9).

### 3.1 Run-data mount (verified 2026-12-03)

- `tools/kind-up.sh` creates `<repo>/.graybench-data` (`mkdir -p`), renders `deploy/kind/cluster.yaml` (placeholder
  `__GRAYBENCH_DATA_HOSTPATH__`, twice) into a `mktemp` file removed by `trap`, and creates the cluster from it. On an
  existing cluster it checks each worker's mounts with `docker inspect` and stops with
  "recreate: make kind-down && make kind-up" if the mount is missing (shown on 2026-12-03 against the 2026-11-30
  cluster: "worker graybench-worker has no run-data mount … (found: 'none')"). `make kind-down` never touches
  `.graybench-data`.
- Docker Desktop reports the bind source sometimes as `/host_mnt/Users/…/GrayBench/.graybench-data` and sometimes as
  `/Users/…/GrayBench/.graybench-data` (both workers showed `/host_mnt/…` after creation; a later re-run saw `/Users/…`
  on graybench-worker2); RW, propagation `rprivate`. `kind-up.sh` accepts both spellings. No macOS privacy prompt appeared; `/Users` is shared by Docker Desktop
  file sharing (kind v0.33.0 docs: "check that the hostPath is included in the Preferences -> Resources -> File
  Sharing").
- **Write test** (`make it TEST=kind_up`, check `run_data_mount`): a pod on each worker (image: the pinned Postgres
  18.7-alpine digest, `/bin/sh`) writes one file as **root (UID 0)** and one as **non-root UID 65532**; the host reads
  every file with the expected content. **Non-root result: UID 65532 can write** — no fix was needed (folder mode stays
  `drwxr-xr-x`, owner the macOS user). On the host every file is owned by **501:20** (the macOS user), whatever UID
  wrote it: Docker Desktop file sharing maps ownership, so the host owner does not identify the writing pod. Test files
  live only under `.graybench-data/_it/` and are removed at the end of the IT.

## 4. Bring-up timings (2026-12-03; `date +%s` around each command)

"Clean" here means: a new kind cluster (all three node containers and their containerd stores are new), but the node
image `kindest/node@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed` (1.28 GB) is already cached
in Docker Desktop (`docker images kindest/node --digests`, unchanged across the cycles). The new nodes pulled the
Envoy Gateway, Envoy, Postgres and Toxiproxy images from their registries (pod events "Successfully pulled image …"),
and helm pulled the chart (`Pulled: docker.io/envoyproxy/gateway-helm:v1.9.4`). A first-ever pull of the node image would
add time and is not measured here.

| Step | Start (IST) | Seconds | Result |
|---|---|---|---|
| a) `make kind-down` (the 2026-11-30 cluster) | 21:52:09 | 2 | deleted |
| (development, not counted) clean `make kind-up` with the script before two fixes (Envoy rollout wait; `/host_mnt` mount source) | 21:52:23 | 83 | up; then torn down (`make kind-down`, 2 s) |
| b) cycle 1: `make kind-up` (clean) | 21:55:57 | **106** | up; chart digest `sha256:34ea35e4…776e44` = VERSIONS.md |
| b) cycle 1: `make kind-up` again (healthy cluster) | 21:57:47 | **3** | nothing changed: helm skipped ("already deployed with gateway-helm-v1.9.4"; `helm history` revision 1 before and after), every apply "unchanged", Secret kept |
| b) cycle 1: `make it TEST=kind_up` | after 21:57:50 (not timed) | — | **IT kind_up: PASS 7/7 checks** |
| c) `make kind-down` | before 21:58:31 | 2 | deleted |
| c) cycle 2: `make kind-up` (clean) | 21:58:31 | **108** | up; chart digest `sha256:34ea35e4…776e44` = VERSIONS.md |
| c) cycle 2: `make it TEST=kind_up` | after 22:00:19 (not timed) | — | **IT kind_up: PASS 7/7 checks** |

Both clean bring-ups are under 600 s (tracker M1.1: "< 10 min"). The cluster was left up at the end of P-M1.1.

## 5. Digests re-observed on the new cluster (2026-12-03, IT check `image_digests` / `node_image`)

| Image | Running digest (status `imageID`) | = VERSIONS.md |
|---|---|---|
| `docker.io/envoyproxy/gateway:v1.9.4` (controller, shutdown-manager, certgen job) | `sha256:defcc385af0998a5e879d56c2760825cd6f107b2ddd62002166c3731f8173164` | yes |
| `docker.io/envoyproxy/envoy:distroless-v1.39.6` | `sha256:1cac8b3a2f72d5a0918f54d7b49e68aae0b0ba325c2d50c8a9a3fff7a4d1f994` | yes |
| `docker.io/library/postgres:18.7-alpine` | `sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71` | yes |
| `ghcr.io/shopify/toxiproxy:2.13.0` | `sha256:5d3dae09bc185dcc5ff6cf43abf6062a4a720aff0c4306a471e773acdcd107aa` | yes |
| kind node containers (`docker inspect … .Config.Image`) | `kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed` | yes |
| EG Helm chart (helm "Digest:" on both clean installs) | `sha256:34ea35e4e79924115ed18f454caaa26d0d416cd5536de53f10a2b1f419776e44` | yes |

kube-system images (`kindnetd v20260820-69b56db7`, `coredns v1.14.2`, `etcd 3.6.8-0`, `kube-apiserver`,
`kube-controller-manager`, `kube-proxy`, `kube-scheduler` v1.36.4) and `local-path-provisioner v20260820-69b56db7`
(`local-path-storage`) come preloaded in the pinned node image ("already present on machine"); they are covered by the
node image digest and are listed, not digest-checked, by the IT.

## 6. Re-measurement (2026-12-03, 22:23 IST, P-M1.2)

`docker info` now reports values that differ from §1 (§1 stays as recorded at 21:44 / 22:00 IST):

| Item | Value | Command |
|---|---|---|
| Docker VM CPUs | **NCPU 8** | `docker info --format 'NCPU={{.NCPU}} MemTotal={{.MemTotal}}'` |
| Docker VM memory | **MemTotal 10418937856 bytes** = 9.703 GiB | same |
| View inside a kind node | `nproc` 8; `MemTotal: 10174744 kB` (`graybench-worker`) | `docker exec graybench-worker sh -c 'nproc; grep MemTotal /proc/meminfo'` |
| Docker Engine | 29.6.1 (unchanged) | `docker version --format '{{.Server.Version}}'` |

NCPU 8 now matches the user-set 8 CPUs (index §3 row 26); what changed between 22:00 and 22:23 IST, and why memory is
9.703 GiB rather than the 12 GB the user set, is NOT VERIFIED (the Docker Desktop settings were not read). C1 is
unaffected (D-032 binds the machine). The §2 "effective resources" figures (NCPU 10, 11.668 GiB) are superseded by this
measurement for runs from now on; no testbed run used either figure. Nothing was re-run on the cluster in P-M1.2.

## 7. loadgen Job (2026-12-04, P-M1.6; testbed settings, not frozen values)

| Setting | Value | Where | Why |
|---|---|---|---|
| loadgen container resources | requests = limits **cpu "1", memory 1Gi** → QoS **Guaranteed** (read back by the IT) | `deploy/testbed/templates/loadgen-job.yaml` | noise control; no documented project value. 1 CPU: the run at 1 000 req/s used one in-flight peak of 30–240 requests (IT runs below). 1Gi: the run keeps one record per arrival in memory until the end (≈ 60 000 at 1 000 req/s × 60 s); longer runs must re-check it |
| Job | `backoffLimit: 0`, `restartPolicy: Never` (a failed run is never re-run by Kubernetes), `activeDeadlineSeconds` = duration + 5 s + 120 s, `imagePullPolicy: Never` (image from `make images`) | same | no retries (code-standards §4 rule 6) |
| Pod security | non-root 65532, `readOnlyRootFilesystem`, all capabilities dropped, no privilege escalation, seccomp RuntimeDefault, no service-account token | same | brief §R3 "Images" |
| Inputs / outputs | ConfigMap `<job>`: `spec.json` + `classes.yaml` (copy of `deploy/classes.yaml`) at `/etc/graybench/run`; results to the spec's `out_dir` under hostPath `/graybench-data` | same | §3.1 run-data mount |
| Targets | Envoy **pod IPs** and the Envoy Service's `targetPort` for port 80 (**10080**), discovered at run time; Host header `graybench.test` (the Gateway listener has no hostname) | `tools/it/test_loadgen_rate.sh` | brief §S2 "loadgen: … targeting Envoy pod IPs with configured shares" |

Development IT runs (`make it TEST=loadgen_rate`, seed 69010, 1 000 req/s for 60 s, shares 0.5/0.5, image
`graybench/loadgen:ed6ba38461fe-dirty`, i.e. the uncommitted P-M1.6 tree, before the summary's lag fields were renamed;
the clean-tree run that counts as the M1.6 evidence is recorded below the table; both runs had the same schedule hash
`5db187a1…`, 59 761 arrivals; every response 404, no route yet):

| Run | Achieved rate (window [0, 60) s) | Dropped | Per gateway (req/s) | Send lag p50 / p99 / max (µs) | Max in flight |
|---|---|---|---|---|---|
| it-loadgen-rate-20261203t173517z (job check then failed on the image-ID comparison, since replaced) | 996.02 (−0.398 %) | 0 | 498.45 / 497.57 | 583 / 1 328 / 14 387 | 30 |
| it-loadgen-rate-20261203t202151z — **PASS 5/5** | 996.00 (−0.400 %) | 0 | 498.45 / 497.57 | 590 / 23 415 / 163 420 | 240 |

The −0.4 % is the Poisson count of this seed (59 761 scheduled for an expected 60 000), not sender loss: every arrival
was sent. The second run's larger lag tail (p99 23 ms, max 163 ms; one request sent after 60 s) was not investigated
(cause NOT VERIFIED); it did not change the achieved rate beyond 1 request.

**Clean-tree IT run (M1.6 evidence, 2026-12-04):** `it-loadgen-rate-20261203t203310z`, image `graybench/loadgen:a900c1f96904`
(built by `make images` from commit a900c1f, no `-dirty`), "IT loadgen_rate: PASS 5/5 checks": Job Complete after 64 s on
graybench-worker, QoS Guaranteed, logged version a900c1f96904; **achieved 996.00 req/s over [0, 60) s (−0.400 %;
scheduled 59 761, all sent, one after 60 s), dropped client_overload 0**; per gateway 498.45 / 497.57 req/s; every
response 404; **send lag p50 / p99 / max 581 / 1 327 / 16 052 µs** (reported only, no threshold yet); max in flight 34;
schedule hash `5db187a1…` (same as both development runs).

## 8. svc testbed profile, calibration v1 and the M1.3 IT rate (2026-12-04, P-M1.3; testbed settings, not frozen values)

Evidence `K8S` for the svc testbed profile on this cluster. The calibration runs used the uncommitted P-M1.3 tree (images
`graybench/svc:39efb96efd35-dirty`, `graybench/loadgen:39efb96efd35-dirty`); the clean-tree IT is §8.6. Latencies are
**client-side** (loadgen `t_done_us − t_send_us`, through Envoy, 2xx only, nearest-rank percentiles), not svc-side service
time (receipts come with P-M1.4). Run outputs stay in `.graybench-data/calibration/svc/<run>/` and
`.graybench-data/it/svc_healthy/<run>/` (`requests.jsonl.gz`, `loadgen_summary.json`, `svc_report.json`; git-ignored, never
committed). Decisions: D-035 "Testbed calibration v1", D-036 "M1.3 IT rate deviation".

### 8.1 What `make deploy-testbed` installs

`make images` (loadgen, svc) → `tools/deploy-testbed.sh`: Secret `graybench/postgres-auth` gets keys `password` (random, created
once) and `dsn` (built from it; never printed or written to disk); the pre-P-M1.3 kubectl objects `postgres` and `toxiproxy`
(Deployments and Services not owned by Helm) are deleted once; `helm upgrade --install graybench deploy/helm/graybench -f
values-testbed.yaml --set-file classesYaml=deploy/classes.yaml` (`--wait`); then `graybench routes render | kubectl apply` and a wait
until each HTTPRoute is Accepted + ResolvedRefs and the ClientTrafficPolicy Accepted.

| Object | Settings |
|---|---|
| svc Deployment | 5 replicas; spread over the two workers (hostname, maxSkew 1, DoNotSchedule, nodeTaintsPolicy Honor, matchLabelKeys pod-template-hash; 3 + 2); pod security: non-root 65532, read-only root filesystem, no privilege escalation, all capabilities dropped, seccomp RuntimeDefault, no service-account token; `POD_UID` from the downward API; flags `--role=service --concurrency=8 --echo-pod=true --feedback=off --dep-url=http://127.0.0.1:20001 --list-base-rows --search-base-iters`; readiness `/readyz` (DB ping + Toxiproxy proxy `dep` present), liveness `/healthz`; GOMAXPROCS = Go default (2 under the 400m limit, logged at start-up) |
| Toxiproxy sidecar | native sidecar (init container, `restartPolicy: Always`) per svc pod, pinned digest (`deploy/VERSIONS.md`); `-host=127.0.0.1 -port=8474 -config=…/toxiproxy.json`: proxy `dep` 127.0.0.1:20001 → `depstub.graybench.svc:8080`; API reachable only inside the pod |
| depstub Deployment | 1 replica; the svc image with `--role=depstub --dep-base-delay-ms=257` |
| Postgres Deployment | moved from `deploy/testbed/20-postgres.yaml`; 18.7-alpine pinned digest; emptyDir (data lost on a pod restart; the migration Job restores it) |
| Migration Job | Helm post-install/post-upgrade hook; `files/migrate.sql`: items(id bigint PK, payload bytea), 200 000 rows, payload = md5(id) × 8 (256 B), idempotent and convergent (upsert + delete outside 0…199 999 + VACUUM ANALYZE); prints rows and a content md5 (`c2493c97fffa18e2eb741168774fed58` on 2026-12-04) |
| Routes | 4 HTTPRoutes `route-<class>` (Exact path + method, `timeouts.request` = route_timeout_ms, backendRef `svc:8080`, annotation `graybench.io/classes-hash`), ClientTrafficPolicy `graybench-early-header-removal` (`earlyRequestHeaders.remove`: x-gateway-destination-endpoint, x-graybench-class, x-graybench-feedback, x-graybench-pod) |
| Labels | every chart object and every generated route carries `app.kubernetes.io/part-of=graybench`, `app.kubernetes.io/managed-by=graybench` |

### 8.2 CPU and memory budget (Docker VM: NCPU 8, 9.703 GiB, §6; requests = limits; user decision 3, 2026-12-04)

All kind nodes share the VM's 8 CPUs, so the budget is one list for the whole VM.

| Pod | Count | CPU each (requests = limits) | CPU total | Memory each | Memory total | Set in |
|---|---|---|---|---|---|---|
| Envoy (envoy 1 + shutdown-manager 0.1) | 2 | 1.1 | 2.2 | 640Mi | 1280Mi | §3 (M1.1) |
| loadgen Job (during runs) | 1 | 1 | 1.0 | 1Gi | 1Gi | §7 (M1.6) |
| Postgres | 1 | 1.75 | 1.75 | 1Gi | 1Gi | `values-testbed.yaml` |
| svc pod = svc 400m / 256Mi + Toxiproxy sidecar 50m / 64Mi | 5 | 0.45 | 2.25 | 320Mi | 1600Mi | `values-testbed.yaml` |
| depstub | 1 | 0.1 | 0.1 | 64Mi | 64Mi | `values-testbed.yaml` |
| Envoy Gateway controller (chart default, unchanged: requests 100m / 256Mi, memory limit 1Gi, **no CPU limit**) | 1 | budget 0.2 | 0.2 | ≤ 1Gi | 1Gi | EG chart v1.9.4 |
| System reserve (control plane, 3 kubelets, containerd, kube-proxy, kindnet, CoreDNS, local-path; Docker VM processes) | — | budget 0.5 | 0.5 | — | — | — |
| **Total** | | | **8.0** | | ≈ 5.9 GiB + system | |

The migration Job (200m / 128Mi) runs only inside `helm upgrade`, never during a load run. svc gets "what fits": 8 − 5.75 =
2.25 CPU → 0.45 per pod. Measured (whole node cgroups minus the Guaranteed pods; this also contains loadgen, which started
after the first snapshot): 0.140–0.160 cores during runs 91112–91114 and the development IT; whole-VM use at 80 req/s ≈ 1.6
cores. An alternative split (svc 350m + 50m, Postgres 2 CPUs; runs 91107–91110) was worse at 80 req/s (91110 failed) and was
reverted.

### 8.3 Calibration constants v1 (D-035)

Work per request = base × size^e / exp(0.5·σ²·e²) (σ = 0.5 and e from `deploy/classes.yaml`), so the class mean of work ≈ base.

| Class | Constant (Helm value) | Value | Work at size 1 | Work at size 20 (clip max) |
|---|---|---|---|---|
| list (e 0.5) | `calibration.listBaseRows` | **31 000** rows of `SELECT md5(payload) FROM items ORDER BY id LIMIT n` | 30 046 rows | 134 371 rows (< 200 000 in the table) |
| search (e 0.3) | `calibration.searchBaseIters` | **640 000** chained SHA-256 rounds | 632 840 | 1 554 545 |
| export (e 0.7) | `calibration.depBaseDelayMs` | **257 ms** depstub wait per 16 384 B unit (timer, no CPU) | 15 411 B / ≈ 241.7 ms | 125 470 B / ≈ 1 968 ms |
| read (e 0.0) | — | **not calibrated** (user, 2026-12-04): LRU hit, else primary-key SELECT | — | — |

Calibration runs (seeds 91100–91112, healthy only, 90 s with a 30 s warm-up) stopped when list, search and export were all
within ±15 % at 80 req/s. **Final run 91112** (80 req/s, the §8.2 budget):

| Class | n | Mean (ms) | vs target | p50 | p99 | SLO (p99) |
|---|---|---|---|---|---|---|
| read | 1 824 | 1.65 | −86.2 % vs 12 (not calibrated) | 0.32 | 42.74 | 100 |
| list | 1 843 | 30.80 | −12.0 % vs 35 | 26.32 | 102.51 | 250 |
| search | 1 036 | 62.27 | −11.0 % vs 70 | 39.92 | 196.44 | 400 |
| export | 100 | 249.83 | −3.9 % vs 260 | 238.53 | 448.96 | 1 500 |

0 non-2xx of 7 155; svc CPU 33.5 % of 2.25 cores (9.963 ms CPU per request); Postgres 0.756 of 1.75 cores. These are
calibration targets, not thresholds, and say nothing about the simulator.

### 8.4 All calibration and ceiling runs (seed block 91100–91199; healthy, no faults; 90 s, warm-up 30 s)

Means and p99 in ms (read / list / search / export); "svc CPU" = svc pods' use of their limits; "pred. 300" = svc CPU per
request × 300 req/s ÷ svc limits; throttling = CFS periods throttled / periods and throttled time (svc: sum of 5 pods).

| Seed | Rate | Settings (rows / iters / delay; svc pod; Postgres) | Means | p99 | non-2xx | svc CPU | pred. 300 | svc throttling | Postgres CPU, throttling | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| 91100 | 60 | 2 000 / 100 000 / 250; 450m; 1 CPU (`SELECT payload`, 50 000 × 128 B) | 1.2 / 2.3 / 11.2 / 242.8 | 8 / 17 / 31 / 447 | 0 | 7.3 % | 38.1 % | 2/3556, 0.005 s | 0.027; 0/884 | pass, far below targets |
| 91101 | 60 | 40 000 / 550 000 / 257; 450m; 1 CPU (200 000 × 128 B) | 0.9 / 9.2 / 45.0 / 261.1 | 11 / 59 / 143 / 497 | 0 | 23.8 % | 124.7 % | 150/3770, 5.7 s | 0.157; 0/902 | pass; list per row too cheap → md5 query, 256 B rows |
| 91102 | 60 | 32 000 / 820 000 / 257; 450m; 1 CPU | 13.5 / 125.1 / 117.8 / 295.9 | 191 / 707 / 435 / 633 | 187 | 33.4 % | 170.1 % | 546/4131, 15.5 s | 0.674; 363/900, 90.3 s | FAIL (Postgres throttled) |
| 91103 | 80 | 28 000 / 650 000 / 257; 450m; 1.75 | 2.4 / 30.9 / 66.9 / 279.2 | 60 / 134 / 237 / 515 | 0 | 35.8 % | 140.7 % | 423/4249, 10.1 s | 0.710; 34/906, 2.4 s | pass |
| 91104 | 105 | as 91103 | 5.6 / 42.8 / 97.0 / 279.5 | 79 / 196 / 338 / 547 | 0 | 47.9 % | 141.6 % | 754/4424, 20.0 s | 1.012; 135/919, 13.8 s | pass; list +22 %, search +39 % |
| 91105 | 115 | 24 000 / 520 000 / 257; 450m; 1.75 | 2.0 / 25.7 / 50.8 / 261.9 | 54 / 109 / 187 / 560 | 0 | 40.7 % | 111.6 % | 370/4428, 8.5 s | 0.859; 33/919, 2.0 s | pass; list −27 %, search −28 % |
| 91106 | 120 | 28 000 / 580 000 / 257; 450m; 1.75 | 10.3 / 78.6 / 106.8 / 286.4 | 138 / 511 / 418 / 580 | 13 (11 × 504, 2 × 503) | 53.2 % | 138.1 % | 975/4462, 30.2 s | 1.183; 269/906, 40.8 s | **FAIL** |
| 91107 | 105 | 30 000 / 450 000 / 257; 350m + 50m; 2 | 2.8 / 34.4 / 53.3 / 256.3 | 76 / 189 / 436 / 487 | 1 (504) | 38.1 % | 114.9 % | 278/4373, 8.5 s | 0.975; 51/904, 4.7 s | **FAIL** (search p99) |
| 91108 | 105 | as 91107, GOMAXPROCS 1 | 13.9 / 90.1 / 77.1 / 298.1 | 181 / 675 / 467 / 555 | 156 (150 × 504, 6 × 503) | 41.8 % | 124.9 % | 521/4379, 12.5 s | 1.108; 152/918, 37.1 s | **FAIL** |
| 91109 | 80 | as 91107 (GOMAXPROCS default) | 1.5 / 27.8 / 44.6 / 264.6 | 40 / 95 / 216 / 757 | 0 | 29.7 % | 115.1 % | 231/4183, 6.9 s | 0.760; 11/917, 0.7 s | pass; list −21 %, search −36 % |
| 91110 | 80 | 36 000 / 560 000 / 257; 350m + 50m; 2 | 3.8 / 43.2 / 74.4 / 277.8 | 82 / 343 / 471 / 662 | 33 (504) | 38.1 % | 150.5 % | 466/4257, 16.9 s | 0.962; 81/906, 15.9 s | **FAIL** → budget reverted |
| 91111 | 80 | 29 000 / 640 000 / 257; 450m; 1.75 | 1.6 / 29.4 / 63.3 / 265.8 | 43 / 122 / 222 / 519 | 0 | 32.5 % | 128.7 % | 232/4176, 10.5 s | 0.704; 19/909, 1.5 s | pass; list −16.0 % |
| **91112** | **80** | **31 000 / 640 000 / 257; 450m; 1.75 (final)** | 1.7 / 30.8 / 62.3 / 249.8 | 43 / 103 / 196 / 449 | 0 | 33.5 % | 132.8 % | 400/4200, 13.2 s | 0.756; 28/907, 1.5 s | **pass, all within ±15 %** |
| 91113 | 90 | final | 2.1 / 33.7 / 68.8 / 251.3 | 53 / 159 / 210 / 535 | 0 | 39.2 % | 136.2 % | 509/4344, 16.2 s | 0.865; 55/910, 6.8 s | pass (ceiling probe) |
| 91114 | 100 | final | 4.7 / 63.2 / 89.1 / 280.6 | 75 / 508 / 320 / 596 | 3 (504) | 43.5 % | 139.6 % | 686/4385, 22.7 s | 1.017; 167/925, 24.6 s | **FAIL** (ceiling probe; list p99) |

### 8.5 IT rate and measured throughput ceiling (D-036)

- **Rule of 2026-12-04:** 300 req/s if the predicted svc CPU use is ≤ 60 %, else the highest rate giving ≤ 50 %. Predicted at
  300 req/s with the final budget and constants: **128.7–139.6 %** (runs 91111–91114) → the rule's rate ≈ **107–117 req/s**
  (measured svc CPU at 100 req/s: 43.5 %).
- **Measured ceiling** (final constants and budget): highest rate that passed **90 req/s** (91113), lowest that failed
  **100 req/s** (91114). Earlier budgets: 105 req/s passed once (91104) and failed twice (91107, 91108); 120 req/s failed (91106).
- **CFS throttling evidence** (final settings; from `cpu.stat` of the pod cgroups, run window ≈ 95 s):

  | Rate | Run | svc pods: throttled periods / periods, time | Postgres: use, throttled periods / periods, time | Outcome |
  |---|---|---|---|---|
  | 80 | 91112 | 400 / 4 200 (9.5 %), 13.2 s | 0.756 of 1.75 cores (43.2 %); 28 / 907 (3.1 %), 1.5 s | pass |
  | 90 | 91113 | 509 / 4 344 (11.7 %), 16.2 s | 0.865 (49.4 %); 55 / 910 (6.0 %), 6.8 s | pass |
  | 100 | 91114 | 686 / 4 385 (15.6 %), 22.7 s | 1.017 (58.1 %); 167 / 925 (18.1 %), 24.6 s | fail |

- **Observation (not a decision):** the whole VM used ≈ 1.6–2.2 of 8 CPUs in these runs; the failures come from the per-pod CFS
  quotas (requests = limits, noise control) under bursts — several 25–30 ms list queries at once in Postgres, and searches of
  ≈ 30–40 ms CPU against a 40 ms-per-100 ms svc container quota, which also stalls read and list on the same pod — not from VM
  CPU exhaustion.
- **IT rate: 80 req/s** (user, 2026-12-04, D-036) — one step below the measured ceiling and the calibration rate. SLO thresholds
  unchanged. The IT prints the predicted (300 req/s) and measured svc CPU use on every run.
- Development IT (uncommitted tree, `it-svc-healthy-20261203t215152z`, 80 req/s, 60 s, seed 69011): PASS 6/6 — p99 read 39.72,
  list 100.11, search 219.81, export 489.75 ms; 0 non-2xx of 4 772; 4 772/4 772 with x-graybench-pod; svc CPU 33.1 %.

### 8.6 Clean-tree IT (M1.3 evidence, 2026-12-04)

After commit 3aa9b71: `make deploy-testbed` (images `graybench/svc:3aa9b71d48c2`, `graybench/loadgen:3aa9b71d48c2`; Helm
revision 14; migration content md5 `c2493c97fffa18e2eb741168774fed58`; 4 HTTPRoutes Accepted + ResolvedRefs,
ClientTrafficPolicy Accepted), then `make it TEST=svc_healthy` — run `it-svc-healthy-20261203t220232z`, seed 69011,
80 req/s for 60 s (no warm-up), **"IT svc_healthy (it): PASS 6/6 checks"**:

| Class | n | non-2xx | Mean (ms) | p50 | p99 | Max | SLO (p99) | p99 ≤ SLO |
|---|---|---|---|---|---|---|---|---|
| read | 1 832 | 0 | 2.12 | 0.32 | 51.40 | 151.28 | 100 | yes |
| list | 1 746 | 0 | 30.70 | 26.05 | 101.27 | 182.42 | 250 | yes |
| search | 1 089 | 0 | 62.88 | 39.99 | 244.62 | 351.05 | 400 | yes |
| export | 105 | 0 | 258.40 | 255.82 | 479.02 | 548.80 | 1 500 | yes |

Achieved 79.53 req/s (= the seed's scheduled count; −0.58 % vs nominal), 4 772 sent, 0 dropped, send lag p99 2 342 µs;
4 772/4 772 responses carry `x-graybench-pod`, each a current svc pod UID; all 5 pods served (929–974 each; pods 2 + 3 on
the two workers, each 2/2 Ready, QoS Guaranteed). CPU: svc pods 33.8 % of 2.25 cores (10.195 ms CPU per request; predicted
at 300 req/s 135.9 %, rate for 50 % ≈ 110 req/s); Postgres 0.710 of 1.75 cores, throttled 15/617 periods (0.77 s); svc pods
throttled 16–66 of ≈ 560 periods each. Then `make it TEST=kind_up`: **"IT kind_up: PASS 7/7 checks"** (image_digests: 12
containers match VERSIONS.md digests incl. the 5 Toxiproxy sidecars, 6 own-image containers match `bin/image/*.ref`).

### 8.7 Receipt logging IT (P-M1.4, 2026-12-04)

The initial `make deploy-testbed` attempt exposed that unquoted Helm `off` rendered as boolean false; the chart default was
quoted and final `make check` passed before the successful deployment (revision 22). The receipt IT deployed
`svc.feedback=log`, run ID `it-receipts-20261204t142414z`, seed 91120, 80 req/s for 60 s, and waited 3 s for log flush.
The loadgen Job completed: 4,884 scheduled/dispatched/sent, all status 200. Receipt join by `lid`: 4,884/4,884 2xx
(100 %); duration plausibility passed for 4,884/4,884 (100 %), with no exceptions to explain; 0 client responses carried
`x-graybench-feedback`; 0 dropped records across 5 pod status endpoints, with no writer errors. All timings below are µs
(p50/p99, nearest rank). The reported gap is client latency − (wait + svc), Envoy + network overhead only. Its
cross-clock comparison is a **plausibility check (offline analysis, D-038)**; no timestamps were subtracted.

| Class | Joined 2xx | svc_us p50/p99 | wait_us p50/p99 | Client latency p50/p99 | Gap p50/p99 |
|---|---:|---:|---:|---:|---:|
| export | 115 | 249829 / 454721 | 2 / 24 | 250141 / 454938 | 331 / 6996 |
| list | 1,858 | 25595 / 89195 | 2 / 13 | 26084 / 101782 | 274 / 38416 |
| read | 1,833 | 91 / 12840 | 2 / 17 | 329 / 50551 | 243 / 42933 |
| search | 1,078 | 38978 / 204969 | 2 / 17 | 39347 / 205479 | 270 / 14432 |

`svc.feedback=off` was redeployed before the healthy-behavior check. Run `it-svc-healthy-20261204t142546z`, seed 69011,
80 req/s for 60 s: **IT svc_healthy (it): PASS 6/6 checks**, 4,772/4,772 status 200, all class p99s within SLO,
5/5 svc pods served. `make it TEST=kind_up`: **IT kind_up: PASS 7/7 checks**, including testbed-only run-data write/read
as UID 65532 on both workers. These are local `K8S` results from the implementation worktree, not clean-tree or product
performance claims.

### 8.8 Faultd smoke and A/B evidence (P-M1.5, 2026-12-05)

The P-M1.5 mechanics smoke at 80 req/s × 60 s, seeds 91130–91136, passed after restoring the Postgres migration and
checking that no fault remained running, no Toxiproxy toxic remained and no idle-in-transaction session remained. It is
smoke evidence, not B0. Client p99 values below are µs for all traffic and, when available, the fixed targeted pod:

| Run | All traffic p99 µs by class (read/list/search/export) | Targeted pod p99 µs |
|---|---|---|
| no-fault | 69 845 / 528 134 / 266 566 / 645 249 | 80 260 / 547 875 / 328 182 / 645 249 |
| F-CPU | 109 878 / 297 292 / 313 704 / 510 712 | 147 165 / 345 010 / 358 601 / 510 712 |
| F-POOL | 57 298 / 107 313 / 209 253 / 733 984 | 79 081 / 111 868 / 237 579 / 733 984 |
| F-LOCK | 58 056 / 174 527 / 313 562 / 561 656 | 69 227 / 186 035 / 435 585 / 397 687 |
| F-DEP | 58 936 / 115 615 / 211 119 / 1 421 223 | 73 055 / 111 680 / 204 896 / 1 421 223 |
| F-CACHE | 45 012 / 121 065 / 193 182 / 487 501 | 37 652 / 107 160 / 179 537 / 487 501 |
| F-MEM | 44 707 / 108 758 / 230 226 / 422 766 | 57 564 / 108 758 / 201 884 / 422 766 |

NetworkPolicy correction (2026-12-05): the earlier TCP 9091 port-forward result was invalid evidence for NetworkPolicy,
because kubectl port-forward enters the pod network namespace through the container runtime and is not subject to the
CNI policy path. The corrected test used a client pod pinned to the Postgres alpine image and connected directly by
TCP to the depstub pod IP:9091. It reached the listener without a policy, timed out/refused with a deny-all-ingress
policy on the server, and reached it again after the policy was deleted: `NetworkPolicy enforcement = enforced`.
Against the deployed svc pods with the chart's `deny-faultd-admin` policy, direct pod-IP `8080/healthz` checks reached
all 5 pods. Direct pod-IP 9091 remained unreachable (wget exit 1); the admin listener is bound to 127.0.0.1, so that
refusal is expected independently of policy. Localhost binding and the bearer-token Secret remain controls.

The clean A/B diagnosis used seed 69011 and the unchanged `svc_healthy` 80 req/s × 60 s IT. b1e8337 A passed twice:
list p99 94.23 ms, then 94.34 ms; 0 non-2xx both times. Current B passed after the migration table was restored:
list p99 128.11 ms and 151.06 ms in the final runs; 0 non-2xx. The first clean-state failures were traced to the
Postgres `items` table being absent after a Postgres rollout without rerunning migration, not to P-M1.5.

The final receipt IT passed 4,884/4,884 joins and 0 dropped records. The final healthy IT passed 6/6:
read 47.47 ms, list 151.06 ms, search 245.34 ms, export 474.55 ms p99; 4,772/4,772 status 200. `kind_up` passed 7/7.
