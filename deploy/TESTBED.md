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
