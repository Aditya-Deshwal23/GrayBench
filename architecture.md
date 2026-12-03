# GrayBench — Architecture, Algorithm and Protocols

> Source of truth #2 of 6. Status labels: **[VERIFIED-DOCS]** = read in official documentation on 28 Nov 2026; **[SIM]** = exercised only in the simulator; **[UNVERIFIED]** = must be proven by the named task before anything depends on it. Nothing here has run on Envoy, Envoy Gateway or Kubernetes yet.

---

## 1. Architectural principles

1. **Native first, custom only where measured.** Baselines use only Envoy Gateway (EG) objects. The C3-CG picker is the single custom data-path component and is always behind fail-open.
2. **Evidence from one clock.** Every duration is measured as a difference of two readings of the *same* monotonic clock on the *same* host. Timestamps from different hosts are never compared.
3. **Class comes from trusted route configuration**, never from a client-supplied header.
4. **No global state, no leases, no certificates.** Each picker decision uses local state plus backend feedback. There is no claim of a capacity guarantee.
5. **Every action is bounded, reversible and logged.** Exclusions are per (pod, class), capped, gated on capacity and on peer-relative attribution, and recovered in stages.
6. **The experiment harness is part of the product.** Pre-registration, freeze manifests and paired seeds are code, not documents.

## 2. Components

| Component | Language | Why it exists | Inputs → outputs | In request path? | Where it runs |
|---|---|---|---|---|---|
| Envoy Gateway + Envoy replicas | (upstream) | The customer's data plane | Gateway API objects → xDS → routing | yes | `envoy-gateway-system`; 2–4 Envoy pods |
| `svc` | Go | Service under test with 4 endpoint families on distinct resources | HTTP requests → responses + feedback header | yes (backend) | Deployment, 5 pods (default) |
| feedback middleware (in `svc`) | Go | Measures service duration, admission wait, queue length, outcome on the pod's monotonic clock | handler events → `x-graybench-feedback` header (and optional ORCA header for the ORCA arm) | yes (inside pod) | in-process |
| `faultd` (in `svc`) | Go | Real resource faults on one pod | authenticated admin calls → CPU/pool/lock/dependency/memory faults | no | in-process, separate admin port |
| Postgres, dependency stub, Toxiproxy | (upstream) / Go | Real DB pool and dependency paths | — | yes (from `svc`) | 1 Postgres pod; stub Deployment; Toxiproxy sidecar per `svc` pod |
| `picker` | Go | C3-CG (and Prequal-style) per-request endpoint choice | ext_proc request/response events + feedback → destination endpoint | **yes**, one ext_proc call per request, strict timeout, fail-open | Deployment in `graybench-system` |
| `loadgen` | Go | Open-loop Poisson load, class mix, per-gateway shares; ground-truth client log | scenario spec → requests → JSONL log | client | Deployment inside the cluster |
| `runner` | Python | Pre-registration, freeze, scenario orchestration, policy apply/rollback, collection, statistics | experiment spec → manifests, runs, raw CSV, reports | no | host machine |
| `console` | Python (API) + TypeScript/React (web) | Operator/research UI over runner and picker state | REST + SSE → screens | no | host machine |

Co-location: feedback middleware and `faultd` live inside `svc` (no extra process). The simulator (`sim/`, Python, from the research package) is offline only.

## 3. Diagrams

### 3.1 Testbed deployment

```mermaid
flowchart LR
  subgraph host[Developer machine]
    RUN[runner] --- CON[console API + web]
  end
  subgraph kind[kind cluster, pinned images]
    LG[loadgen] -->|per-gateway shares| E1[Envoy replica 1]
    LG --> E2[Envoy replica 2]
    EGC[Envoy Gateway controller] -. xDS .-> E1 & E2
    E1 & E2 -- ext_proc, fail-open --> PK[picker C3-CG]
    E1 & E2 --> S1[svc pod 1] & S2[svc pod 2] & S3[svc pod 3] & S4[svc pod 4] & S5[svc pod 5]
    S1 & S2 & S3 & S4 & S5 --> PG[(Postgres)]
    S1 & S2 & S3 & S4 & S5 -->|Toxiproxy sidecar| DEP[dependency stub]
  end
  RUN -->|kubectl apply / rollback, faultd admin, collect logs| kind
  CON -->|read-only| RUN
  CON -->|read-only state API| PK
```

### 3.2 Request data path with the picker

```mermaid
sequenceDiagram
  participant C as loadgen
  participant E as Envoy (gateway g)
  participant P as picker
  participant S as svc pod b
  C->>E: GET /api/search?... (client headers)
  E->>P: ext_proc request_headers (path, method, x-request-id)
  Note over P: class := table[method,path]; ignore client class/endpoint headers
  P-->>E: set x-gateway-destination-endpoint = ip:port of b (from allow-list)
  E->>S: request (headers stripped of internal hints)
  S-->>E: response + x-graybench-feedback (svc_us, wait_us, qlen, outcome)
  E->>P: ext_proc response_headers
  Note over P: record receipt; remove x-graybench-feedback
  P-->>E: header mutation (remove feedback)
  E-->>C: response
  Note over E,P: picker timeout/crash => Envoy proceeds without the header => fallback LB (least-request)
```

### 3.3 Experiment control path

```mermaid
flowchart TB
  A[experiment.yaml + prereg.md] --> B[runner freeze: SHA-256 manifest of code, images, params, seeds]
  B --> C{for each paired seed x scenario x arm}
  C --> D[apply arm manifests, wait for readiness checks]
  D --> E[start loadgen with seed; faultd schedule from scenario]
  E --> F[collect loadgen JSONL, picker decisions, svc fault log]
  F --> G[rollback to baseline; verify baseline readiness]
  G --> C
  C --> H[analysis: paired log ratios, t intervals, bootstrap regret]
  H --> I[report + console]
```

## 4. Request classes (testbed defaults)

| Class | Route match | Resource path inside `svc` | SLO (p99) | Idempotent (probe-eligible) |
|---|---|---|---|---|
| `read` | `GET /api/read` | pod-local cache, DB on miss | 100 ms | yes |
| `list` | `GET /api/list` | Postgres via a per-pod pool of 8 connections | 250 ms | yes |
| `search` | `GET /api/search` | CPU-bound in-process scoring | 400 ms | yes |
| `export` | `GET /api/export` | dependency stub via Toxiproxy | 1,500 ms | yes |

The class table is a single YAML file (`deploy/classes.yaml`) from which the runner generates HTTPRoutes **and** the picker configuration. Unknown routes are routed by the fallback policy and produce no evidence and no action.

## 5. Feedback ("receipt") contract

### 5.1 Measurement boundaries (all on the pod's monotonic clock)

| Field | Boundary | Unit |
|---|---|---|
| `wait_us` | middleware admission: request accepted by the pod's HTTP server → handler start (per-pod worker semaphore of size `C`, default 8) | µs |
| `svc_us` | handler start → handler end (includes DB pool wait, lock wait, dependency call: these are *inside* the handler) | µs |
| `qlen` | number of requests waiting at the admission semaphore when the response is written | count |
| `out` | `ok`, `err` (5xx from handler), `cancel` (client/proxy cancelled) | enum |

`svc_us` is "service duration as seen by the handler". It is **not** "queue-free application time": DB pool and lock waits are included deliberately, because that is how a class fault manifests. The admission wait is reported separately and is the only queue the middleware observes.

### 5.2 Wire format

```
x-graybench-feedback: v=1;rid=<x-request-id>;pod=<pod UID>;ep=<pod start epoch, unix s>;cls=<class>;svc_us=<int>;wait_us=<int>;qlen=<int>;out=<ok|err|cancel>
```
Validation (picker, `internal/feedback`): reject and count (never crash) when any field is missing, non-integer, negative, `svc_us` > 600 000 000, `cls` ≠ the class the picker derived, `pod` ≠ the pod the picker selected (or the endpoint Envoy reports, if the request fell back), unknown `v`. A rejected receipt is not evidence.
Alternative transport [UNVERIFIED, decided in task M5.2]: if ext_proc does not receive response headers on the chosen integration path, `svc` streams the same record to the picker over gRPC keyed by `rid`; the Go core consumes the same `Receipt` type either way.

### 5.3 Censoring and survivorship

A request that times out at the gateway (route timeout = 3 × SLO), is reset, or returns a gateway-generated 5xx produces no `svc` receipt. The picker records a **censored** observation for the (pod, class) it dispatched to, with residual = the clip maximum (+2.5 in log space) and `censored=true`. This was **not** in the simulated version; its effect must be measured (task M8.6).

### 5.4 Clock model

Picker-side durations use the picker host's monotonic clock; pod-side durations use the pod's. The two are never subtracted from each other. `ep` (pod epoch) detects pod restarts: when it changes, that pod's cells are reset.

## 6. C3-CG algorithm (system under test)

### 6.1 State (per picker state scope; see §8)

- For each pod `b`: `inf_b` (this scope's outstanding requests), `q̄_b` (EWMA of reported `qlen`, α = 0.9), `w̄_b` (EWMA of reported `wait_us` in ms, α = 0.9).
- For each cell `(b, k)`: time-decayed sufficient statistics `W_bk` (weight) and `M_bk` (weighted sum of residuals), decay `exp(−Δt/τ)`, τ = 4 s; state ∈ {FULL, EXCLUDED, STAGE}; counters `bad_bk`, `good_bk`, `n_since_bk`; probe tokens `tok_bk`.
- Calibration (from a healthy calibration run, never from test runs): per class `a_k, b_k` (log service time = `a_k + b_k·log size`, OLS with three rounds of 3-MAD trimming), robust residual variance `s²_k`, per-pod static offset `α⁰_b`.
- Globals: probe budget bucket `B` (slot-seconds), arrival-rate EWMA `λ̂`, occupancy EWMA `occ`.

### 6.2 Evidence update (on every valid receipt)

```
r = log(max(svc_us/1000, 0.5)) − (a_k + b_k·log size) − α⁰_b      # residual, log space
r = clip(r, −1.2, +2.5)
W_bk ← W_bk·e^{−Δt/τ} + 1 ;  M_bk ← M_bk·e^{−Δt/τ} + r
q̄_b ← 0.9·q̄_b + 0.1·qlen ;  w̄_b ← 0.9·w̄_b + 0.1·wait_ms
```

### 6.3 Inference (every tick, 500 ms)

Cell mean `m_bk = M_bk / W_bk`. Robust two-way backbone: `β_k` = weighted median over pods of `m_bk` (cells with `W ≥ 3`, weights `min(W,10)`, needs ≥ 3 cells, else 0); `α_b` = weighted median over classes of `m_bk − β_k` (same rules). Shrinkage (τ² = 0.36): `v = s²_k / W_bk`, `θ = τ²/(τ²+v)`, `μ_bk = β_k + α_b + θ·(m_bk − β_k − α_b)`, posterior variance `V_bk = τ²·v/(τ²+v)`; cells without data: `μ = β_k + α_b`, `V = τ²`.
*Simulator note:* removing the shrinkage changed p99 by +0.5 % (interval spans 0). Keep it for parity with the frozen simulator, but do not claim it.

### 6.4 Attribution and actions (every tick, per class k)

```
peer_k = median_b μ_bk
lb_bk  = μ_bk − peer_k − 1.645·sqrt(V_bk)        ub_bk = μ_bk − peer_k + 1.645·sqrt(V_bk)
accused_k = #{b : lb_bk > ln 1.5}
util_high = max(λ̂·mean_service·e^{max(0, median residual)}/(C·R), occ) > 0.7

FULL     → EXCLUDED  if lb_bk > ln 1.5 for 3 consecutive ticks
                       AND accused_k < ceil(R/2)          # shared-failure guard: class-wide slowdowns never accuse
                       AND excluded_k < floor(R/2)        # at most floor(R/2) pods excluded per class
                       AND NOT util_high                  # never remove capacity under overload
EXCLUDED → STAGE     after ≥ 2 s and ub_bk < ln 1.4 for 3 consecutive ticks
STAGE    → FULL      after ≥ 1.5 s, ≥ 8 fresh receipts, ub_bk < ln 1.4
STAGE    → EXCLUDED  if lb_bk > ln 1.5
```
A fleet-wide slowdown shifts every `μ_bk` equally, so `μ_bk − peer_k ≈ 0` and nothing is accused. A class-wide slowdown is absorbed by `β_k`.

### 6.5 Counterfactual probes (bounded)

Probes are mirrored copies of live requests of **idempotent** classes only, sent to a cell in EXCLUDED/STAGE (or with high `V`). The response is discarded and the latency is recorded as evidence. Tokens per tick: `0.03·λ̂·Δt` distributed ∝ `V_bk·(1 + 3·[state ≠ FULL])`. Each probe also costs `max(0.01, ŝ/1000)` slot-seconds from bucket `B`, refilled at `0.015·C·R` per second (cap 1.0): probe load ≤ 1.5 % of fleet capacity. No probes when `util_high`. **[UNVERIFIED]**: Envoy request mirroring through the chosen integration path (task M8.3). If mirroring is unavailable, probes are issued by the picker directly to the pod IP with a synthetic request from the class's probe template.

### 6.6 Routing decision (per request, O(R))

```
candidates = {b : state_bk = FULL} ∪ {b : state_bk = STAGE, with probability 0.25}
             (if empty: all allow-listed pods)
ŝ_b   = exp(a_k + b_k·log size + α⁰_b + μ_bk + s²_k/2)            # predicted service ms
q̂_b   = 1 + G_eff·inf_b + q̄_b                                    # C3 concurrency compensation
ψ_b   = w̄_b + q̂_b³ · ŝ_b
choose argmin ψ_b (ties: uniform random from the seeded RNG)
```
`G_eff` = number of gateway replicas when state is per gateway; 1 when state is shared (§8).

### 6.7 Invariants (each has a test)

I1 never return an endpoint outside the current allow-list; I2 a client header can never influence class or endpoint; I3 at most `floor(R/2)` pods excluded per class; I4 no exclusion while `util_high`; I5 no exclusion when `accused_k ≥ ceil(R/2)`; I6 exclusion only after 3 consecutive bad ticks with fresh evidence (a tick without a new receipt for that cell does not increment `bad_bk`: fixes CAPS defect #2); I7 probe load ≤ 1.5 % of slot-seconds per rolling 10 s; I8 receipts with pod-epoch change reset that pod's cells; I9 picker error or timeout ⇒ no destination header (fallback LB); I10 all randomness from a seeded RNG (determinism in tests).

### 6.8 Worked example (3 pods A, B, C; 2 gateways, per-gateway state, G_eff = 2; classes `read`, `search`)

Calibrated healthy means: `read` 12 ms (s² = 0.0986), `search` 70 ms (s² = 0.1429); α⁰ = 0 for all pods. Pod B's search path is 8× slow (its pool is starved); its reads are fine.

1. **Evidence.** After 10 s gateway g1 holds for (B, search): `W = 40`, raw mean residual 2.10; for (A, search) and (C, search) ≈ 0. Backbone β_search = median(0, 2.10, 0) = 0, α_B ≈ 0. `v = 0.1429/40 = 0.00357`, `θ = 0.36/0.36357 = 0.990`, `μ_B,search = 0.990 × 2.10 = 2.079`, `V = 0.00354` (sd 0.0595).
2. **Attribution.** peer = median(0, 2.079, 0) = 0. `lb_B = 2.079 − 1.645 × 0.0595 = 1.981 > ln 1.5 = 0.405` → bad tick. `accused = 1 < ceil(3/2) = 2`; excluded_search = 0 < floor(3/2) = 1; occupancy 0.45 < 0.7. After 3 consecutive bad ticks (1.5 s): **(B, search) → EXCLUDED**. (B, read) stays FULL.
3. **Scores before exclusion** (g1 state: inf = A 1, B 0, C 2; q̄ = 0.4, 0.1, 1.2; w̄ = 3, 1, 12 ms). Search: ŝ = 70 × e^{0.0714} = 75.2 ms for A and C, 75.2 × 8 = 601 ms for B. q̂ = 1 + 2·inf + q̄ = 3.4, 1.1, 6.2 → q̂³ = 39.3, 1.33, 238.3. ψ_A = 3 + 39.3 × 75.2 = 2 958; ψ_B = 1 + 1.33 × 601 = 802; ψ_C = 12 + 238.3 × 75.2 = 17 934 → **B would be chosen** (C3's cubic queue term outweighs an 8× slowdown when B is idle). This is exactly why exclusion exists.
4. **After exclusion:** search candidates {A, C} → **A**. Read (ŝ = 12 × e^{0.0493} = 12.6 ms everywhere): ψ_A = 498, ψ_B = 17.8, ψ_C = 3 015 → **B still serves reads**: the action is class-scoped.
5. **Negative control:** if every pod's search path were 2× slow, μ = 0.69 for all, peer = 0.69, every lb ≈ −0.1 → no action.
6. **Recovery:** B's search pool recovers. Probes (B is EXCLUDED, so it gets ≈ 4× token weight) return fast samples; once `ub_B < ln 1.4 = 0.336` for 3 ticks after ≥ 2 s, B → STAGE (eligible for 25 % of search picks); after ≥ 1.5 s and ≥ 8 fresh receipts within bounds, B → FULL.

### 6.9 Known weaknesses (from simulation; must be re-measured)

- With 4 gateways at 55/25/15/5 % shares, per-class Peak-EWMA beat C3-CG by 44–64 % in class faults (the per-gateway concurrency compensation `G·inf_b` misestimates load under unequal shares). The shared-state scope (§8) is the planned remedy, **[UNVERIFIED]**.
- In 2× bursts and capacity drops, C3-CG was 12–16 % worse than plain C3-style ranking (set A); probes and staged exclusions cost capacity at the wrong time.

## 7. Integration path (Gate C0 decides; nothing here is verified on a cluster)

| Option | Mechanism | Evidence | Status |
|---|---|---|---|
| **P1 (preferred)** | Gateway API Inference Extension `InferencePool` as the HTTPRoute backend, with `picker` as its endpoint picker (ext_proc) returning `x-gateway-destination-endpoint`; Envoy's override-host policy routes to it, with a fallback policy if the header is absent | Envoy docs: override-host consumes the endpoint header with a fallback policy, is "functional but lacks substantial production burn-in", trusted deployments only **[VERIFIED-DOCS, earlier phase]**; EG support for InferencePool and its fail-open field **[UNVERIFIED]** | try first (M5) |
| P2 | `EnvoyExtensionPolicy` ext_proc on the route + `EnvoyPatchPolicy` setting the cluster's load-balancing policy to override-host with least-request fallback | patch policies are version-fragile **[UNVERIFIED]** | if P1 fails |
| P3 | Standalone pinned Envoy (no EG) configured by static bootstrap, for the study only | standard Envoy config | research-only fallback; product claims dropped |

Gate C0 acceptance (M5): picker chooses the endpoint that actually serves the request (verified by `svc` echoing its pod UID) in ≥ 99.9 % of 10 000 requests; killing the picker mid-run adds 0 non-2xx responses and traffic continues via least-request; forged `x-gateway-destination-endpoint`, `x-graybench-class` and `x-graybench-feedback` from the client are stripped or ignored (0 dispatches to a forged target in 1 000 attempts); added p99 latency ≤ 2 ms at 1 000 req/s per gateway.

### 7.1 Modes, canary and rollback

- `baseline`: the HTTPRoute points at the plain Service (EG least-request). The picker is not in the path.
- `shadow`: the picker is in the path but returns no destination header; it logs `{rid, would_pick, state snapshot hash}`; the runner joins this with the actual endpoint and outcome. (Shadow decisions cannot be evaluated counterfactually for pods that were not chosen; they are used for agreement and false-action analysis only.)
- `canary(p)`: the destination header is returned for requests whose `hash(rid) mod 100 < p`.
- `enforce`: returned for all requests.
- **Rollback:** set mode to `baseline` (picker returns nothing) within one config push, then restore the HTTPRoute backendRef to the Service. Measured target: ≤ 5 s to 100 % baseline routing.
- **Uninstall:** `helm uninstall graybench` after rollback; EG objects created by GrayBench carry the label `app.kubernetes.io/managed-by=graybench` and are removed; the customer's own objects are never modified (GrayBench creates its own HTTPRoutes for the study).

## 8. Multi-gateway semantics and state scope

One `picker` Deployment serves all Envoy replicas. Each Envoy replica opens its own ext_proc gRPC stream; the picker identifies the gateway by the stream's peer address.
- `stateScope: perGateway` (default; matches the simulator): separate `inf_b`, cells and counters per gateway; `G_eff` = replica count.
- `stateScope: shared`: one state for all gateways (global in-flight view); `G_eff = 1`. Tested as a separate arm; it removes the unequal-share weakness but makes the picker a shared failure domain (fail-open still applies).
Picker replicas > 1 (HA) split state by stream; this is allowed only in `perGateway` scope.

## 9. Metric definitions (all computed by `runner/analysis`)

- **np99_aff** (primary): p99 over requests of the *affected classes* that **arrived** in the fault window, of `latency / SLO_class`; failures and timeouts enter at the timeout value (3 × SLO). Healthy scenarios: all classes, whole measured window. Latency is the loadgen-measured client latency (loadgen monotonic clock).
- **good_aff / good_unaff:** % of those requests with latency ≤ SLO and a 2xx status.
- **np99_unaff:** as np99_aff for unaffected classes (collateral).
- **time-to-steer:** first 1 s bin after fault onset where the faulty pod's share of the affected class is < 50 % of fair share for 2 consecutive bins; **time-to-restore:** first bin after fault end with share ≥ 80 % of fair share for 2 bins.
- **false exclusion:** an exclusion whose (pod, class) was not faulted at decision time (faultd log is ground truth; the picker never reads it).
- **regret(arm, scenario)** = mean np99_aff(arm) / min over arms of mean np99_aff; **worst-case regret** = max over scenarios; 95 % bootstrap interval over seeds (2 000 resamples).
- **added latency:** loadgen p50/p99 with picker in `shadow` minus `baseline`, same seed, same load.
- Paired effects: per-seed log ratio, mean, Student-t 95 % interval (df = seeds − 1), back-transformed to %.

## 10. Real fault catalogue (`faultd`)

| ID | Mechanism | Expected affected class | Parameter |
|---|---|---|---|
| F-CPU | goroutines burning CPU inside the pod's CPU limit | `search` (mostly), others mildly | cores burned |
| F-POOL | hold N of 8 Postgres connections in an open transaction | `list` | N |
| F-LOCK | hold the export handler's mutex for a duty cycle | `export` | duty % |
| F-DEP | Toxiproxy latency toxic on this pod's dependency link | `export` | added ms |
| F-CACHE | disable the pod-local cache | `read` (falls back to DB; may spill into `list`) | on/off |
| F-MEM | allocate to 90 % of the memory limit | all (negative control within pod) | % |

All faults have a start, end and ramp, are applied to one pod by default, and are logged with the pod's monotonic time and wall time for analysis only. The admin API requires a bearer token mounted from a Secret that only the runner can read; it listens on a separate port not exposed through any HTTPRoute.

## 11. Native baselines (manifests to verify against the pinned EG API reference, task M4.1)

```yaml
# per-class least-request (EG default), one HTTPRoute per class
apiVersion: gateway.envoyproxy.io/v1alpha1
kind: BackendTrafficPolicy
metadata: { name: lb-search, namespace: graybench }
spec:
  targetRefs: [{ group: gateway.networking.k8s.io, kind: HTTPRoute, name: route-search }]
  loadBalancer: { type: LeastRequest }
---
# per-class Backend Utilization (ORCA) with a per-class named metric emitted by svc   [UNVERIFIED field names]
spec:
  targetRefs: [{ group: gateway.networking.k8s.io, kind: HTTPRoute, name: route-search }]
  loadBalancer:
    type: BackendUtilization
    backendUtilization:
      metricNamesForComputingUtilization: ["named_metrics.search_util"]
      blackoutPeriod: 10s          # tuned on validation runs: {1s, 3s, 10s}
```
- `svc` emits ORCA per-request reports for the ORCA arm only (header name and text format to be verified in M4.2 against the pinned Envoy ORCA documentation). EG removes ORCA headers from client responses by default when Backend Utilization is enabled **[VERIFIED-DOCS]**.
- **Per-class Peak-EWMA** requires the Envoy contrib image (set through the `EnvoyProxy` resource's container image) plus a patch policy installing the contrib Peak-EWMA load-balancing policy and its companion filter on each class's cluster **[UNVERIFIED, M4.3]**. If impossible on the pinned EG, run this arm on P3 and say so.
- **Prequal-style** comparator: second strategy inside `picker` (hot-cold lexicographic rule over asynchronous probes of requests-in-flight and latency; `svc` exposes `GET /probe` returning in-flight count and recent latency). Label: "approximation of Prequal (NSDI'24)".

## 12. Security

| Threat | Control | Test |
|---|---|---|
| Client forges class, endpoint or feedback headers | HTTPRoute `RequestHeaderModifier` removes `x-graybench-*` and `x-gateway-destination-endpoint`; picker ignores client values and derives class from method + path; picker removes `x-graybench-feedback` from responses | spoof suite (M8.5) |
| Picker returns arbitrary destination | allow-list built from EndpointSlices of the target Service (read-only RBAC); a pick outside it is dropped and counted | unit + integration |
| Compromised or buggy pod sends absurd feedback | validation (§5.2), clip, per-pod rate limit on receipts; exclusion caps I3–I5 bound the damage | fuzz test |
| Fault API misuse | separate port, bearer token, NetworkPolicy allowing only the runner | integration |
| Secrets in logs/UI | no secrets in logs; console never shows tokens; structured log redaction | lint + review |
| override-host security posture | documented as trusted-deployment only; GrayBench is a staging/testbed tool until a security review | documented |

Picker RBAC: `get/list/watch` on EndpointSlices and Services in the target namespace only; no Secrets, no Pods/exec, no writes.

## 13. Failure, restart and partition behaviour

| Event | Behaviour | Evidence level |
|---|---|---|
| picker crash or ext_proc timeout (budget 5 ms) | Envoy proceeds without the destination header → fallback least-request; no added errors | [SIM] fail-open; [UNVERIFIED] on EG |
| picker restart | cold start: all cells FULL, no exclusions; evidence rebuilds in seconds | [SIM] |
| feedback missing for a cell | weight decays (τ = 4 s); cell drifts to its backbone prior; no exclusion without fresh evidence (I6) | [SIM] |
| pod restart (`ep` changes) | that pod's cells reset | to test |
| pod removed from EndpointSlice | removed from allow-list immediately; its state dropped | to test |
| whole fleet slow / overloaded | no accusations (peer-relative), `util_high` blocks exclusions and probes; ranking still uses queue terms | [SIM] |
| config push of a new mode | applied atomically at the next decision; mode changes are audit-logged | to test |

## 14. Scalability (assumptions, then what must be measured)

Per decision O(R) arithmetic over ≤ 30 pods; per tick O(R·K·log R) for medians (K ≤ 50 classes → ≤ 1 500 cells, ~36 KB of state per scope). Target ≥ 5 000 decisions/s per picker core in Go (unmeasured). Testbed scale: 5 pods × 8 workers, 300–1 000 req/s on one machine. Must be measured: picker CPU per 1 000 req/s, added p99, ext_proc stream count per Envoy replica, behaviour at R = 30 (synthetic pods) and K = 20 classes.

## 15. Mechanisms considered and rejected (do not re-introduce without new evidence)

- **Capacity certificates (snapshot headroom):** not reservations; over cap in 144/144 simulated runs.
- **Disjoint concurrency leases / escrow:** enforce the invariant (never above cap) but were 25.9 % worse than a plain backend gate in bursts and multiplied rejections when 30 % of traffic bypassed them; classic prior art exists (escrow, Doorman, Breakwater credits).
- **Backend admission gate:** keeps in-system work ≤ cap and gives the best SLO goodput under overload, but turns queueing into rejections and saturates p99 at the timeout. Optional experiment arm only; off by default.
- **Out-of-band operator changing native configuration (EndpointSlices or per-route policy):** killed by pre-registration (D4).
- **Supervised ML predictors:** worse than deterministic estimators (GBDT +19 %, linear +10.5 % worse than GRIP-3's estimator).

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**Status:** binding from 29 Nov 2026. It records decisions D-012…D-020 (final package `16_…`) and R-001…R-022
(`GRAYBENCH_REFINEMENT_DECISION_LOG.md`). The text above is kept as history. Where it conflicts with this block, this
block applies, in the precedence order of `00_GRAYBENCH_FINAL_DECISION.md`.

**A1. System under test (supersedes §6 heading and §6.1–§6.6 where they differ).** The system under test is **C3-CG2**,
implemented as **C3-CG2.1** (R-004). It differs from §6 as specified in the final package `04_FINAL_ALGORITHM_DESIGN.md` and
`06_FINAL_SYSTEM_ARCHITECTURE.md`:
- receipts are pooled across gateways in one evidence table;
- share-aware load replaces `G_eff`;
- the picker uses pod-reported occupancy;
- probes are sent only for EXCLUDED/STAGE cells, within one 1.5 % fleet budget;
- the queue exponent is 1;
- I6 requires **2** consecutive fresh ticks;
- receipt plausibility bound, pod-epoch reset, censoring;
- receipt v2 (`inf`, `acnt`).

C3-CG2.1 adds one change: on a pod epoch change, the share-estimator snapshots for that pod are re-based
(`cnt_snap ← acnt`, `own_snap ← own`).

**A2. Censoring (supersedes the censoring sentence of §5.3).** Censor (residual +2.5) only upstream-attributable outcomes:
route timeout (UT), upstream reset (UR/UC), upstream connection failure (UF). Never censor downstream resets or client
cancellations. If the picker cannot obtain Envoy response flags, censoring is off.

**A3. Clock model (clarifies §5.4).** Timestamps from different clock domains are never subtracted. Durations measured on
monotonic clocks in different domains may be compared in exactly one place, the plausibility bound
`S_eff = max(S_rep, L − w_rep)`. It is computed by a typed function with tolerance `max(1 ms, 0.1 %·L)`.

**A4. Receipt binding (supersedes "(or the endpoint Envoy reports, if the request fell back)" in §5.2).**
- In-band receipts are bound to their ext_proc stream.
- A receipt is accepted only if its `pod` equals the picker's own choice, or Envoy itself reports the served host (`selected_host_key` or an equivalent attribute; NOT VERIFIED).
- Out-of-band receipts must echo a picker-generated nonce. `x-request-id` is never used for binding.

**A5. Capacity guard under churn (adds to §6.4 and §13).** Guards use `R_k(t)`, the current number of allow-listed, Ready pods for
the class route. After every allow-list event and tick, while `excluded_k > ⌊R_k/2⌋`, move EXCLUDED → STAGE, smallest lower
bound first, and log `cap_release`. Removed pods drop their cells; new pods start FULL.

**A6. Integration (supersedes §7 P2 and the P1 preference).**
- P2 = EnvoyExtensionPolicy ext_proc + BackendTrafficPolicy **Endpoint Override** (header source; LeastRequest fallback); EnvoyPatchPolicy is no longer planned.
- Required settings: `failOpen: true`; explicit `messageTimeout` (start 10 ms); explicit `processingMode.request` (and `response` only for in-band receipts).
- Gate C0 selects the path that passes AT-I01…AT-I11 with the lowest added latency; tie-break P2.
- Gate C0 adds the tests AT-I03 (slow picker), AT-I05 (no feedback leak), AT-I06 (fallback binding), AT-I07 (config defaults), AT-I09 (header order), AT-I10 (flags). The spoof test runs with the picker healthy, killed and delayed.

**A7. Security (supersedes the control in §12, row 1).** Client-supplied override headers and all `x-graybench-*` headers are
removed with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`, which acts before routing. Envoy Gateway
applies the HTTPRoute RequestHeaderModifier only after routing, so it remains a second layer only. On P1, the override source
is dynamic metadata if Envoy Gateway allows it. Add threats T1–T19 from the refinement report §5 to this table.

**A8. Failure behaviour (corrects §13 row 1; adds rows).**
- Row 1: during a picker stall Envoy waits up to its configured `messageTimeout` (not the picker's 5 ms budget) and then proceeds without the header.
- Allow-list stale > 30 s → fail open.
- Class-table hash mismatch between routes and picker → picker enters shadow mode.
- Evidence exchange silent > 2 s → local evidence only.

**A9. Multi-gateway HA (adds to §8).**
- Two picker replicas, topology spread, PodDisruptionBudget `minAvailable: 1`.
- Evidence exchange messages carry `(replica_id, seq, pod_uid, epoch, class, ΔW, ΔM, n_fresh)`, applied at receive time; duplicates and older epochs are dropped.
- C5 is tested by AT-K01, with thresholds fixed in a stamped M8 safety protocol.
- The shared global picker stays a research arm only (D-018).

**A10. Noise calibration (new gate).** Before any enforce-mode run, the B0 A/A receipts must show slow-noise sd ≤ 0.10 and a
frozen-rule replay ≤ 0.02 false accusations per healthy cell-hour (R-009).

**A11. Known weaknesses (extends §6.9, all `SIM`).**
- Picker outages (+180–232 % vs in-proxy Peak-EWMA).
- Evidence-exchange outage or delay.
- Short or moving faults; a single gateway.
- Slow autocorrelated noise: 26.6 / 4.6 false accusations per healthy cell-hour at σ 0.30.
- Recovery stall while util_high.
