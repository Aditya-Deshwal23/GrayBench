# 06 — Final system architecture

Status: design. **Nothing in this file has run on Envoy, Envoy Gateway or Kubernetes.** Items marked [UNVERIFIED] must be
proven at Gate C0. The component set is unchanged from `architecture.md` (six components); what changes is the picker
internals, the receipt format (v2) and the multi-gateway state model.

## 1. Components

| Component | Role | Change in this phase |
|---|---|---|
| Envoy Gateway + 2–4 Envoy replicas | data plane; per-class HTTPRoutes | integration via InferencePool endpoint picker (P1) or Endpoint Override + EnvoyExtensionPolicy ext_proc (P2) |
| `svc` + feedback middleware | service under test; emits receipts | **receipt v2** adds `inf` (pod in-flight) and `acnt` (cumulative admissions per epoch) |
| `faultd` | real resource faults | unchanged |
| `loadgen` | open-loop load, per-gateway shares | adds share schedules (55/25/15/5 → 5/15/25/55) and gateway loss |
| `picker` | C3-CG2 per-request decisions, fail-open | per-stream load state + shared evidence table + optional evidence exchange between replicas |
| `runner` | prereg, freeze, orchestration, statistics | ports `stats5.py` (Holm, non-inferiority, paired bootstrap) |
| `console` | read-only research UI | unchanged; shows per-stream share estimates and exchange health |

## 2. Request flow

```mermaid
sequenceDiagram
  participant C as loadgen
  participant E as Envoy replica g
  participant P as picker (stream g)
  participant S as svc pod b
  C->>E: GET /api/search (client headers)
  Note over E: route strips x-graybench-* and x-gateway-destination-endpoint
  E->>P: ext_proc request_headers (method, path, x-request-id)
  Note over P: class from route table; candidates = non-excluded cells; psi = wbar + (1 + O_hat + qbar) * s_hat
  P-->>E: x-gateway-destination-endpoint = ip:port of b (allow-listed)
  E->>S: request
  S-->>E: response + x-graybench-feedback v=2 (svc_us, wait_us, qlen, inf, acnt, ep, out)
  E->>P: ext_proc response_headers (+ picker clock gives latency L)
  Note over P: validate; S_eff = max(svc, L - wait); update share, cell evidence (shared table); remove header
  P-->>E: header mutation (remove feedback)
  E-->>C: response
  Note over E,P: picker error or > 5 ms: no destination header -> fallback least-request (fail-open)
```

## 3. Picker internals

```mermaid
flowchart LR
  subgraph picker[picker process]
    S1[stream handler g1: o, s_hat, I, qbar, wbar] --> RK[ranker: candidates, psi, argmin]
    S2[stream handler g2] --> RK
    RK --> AL[allow-list from EndpointSlices]
    S1 & S2 -->|validated receipts| EV[(shared evidence table: W, M, fresh per cell)]
    T[ticker 500 ms: backbone, shrinkage, bounds, guards, state machine] --> EV
    T --> ST[(cell states FULL / EXCLUDED / STAGE)]
    ST --> RK
    T --> PB[fleet probe bucket 1.5 %]
    PB --> PR[probe scheduler: mirror idempotent requests to non-FULL cells]
    T --> AU[audit log, decision log, metrics, /v1/state]
  end
  EX[(evidence exchange with other picker replicas, <= 500 ms, optional)] <--> EV
```

Purity boundary (code standards §4): the ranker, estimator, state machine and share estimator are pure functions with time
and randomness passed in; I/O lives in the stream handlers, allow-list watcher and exchange.

## 4. Feedback mechanism (receipt v2)

```
x-graybench-feedback: v=2;rid=<x-request-id>;pod=<pod UID>;ep=<pod epoch>;cls=<class>;svc_us=<int>;wait_us=<int>;qlen=<int>;inf=<int>;acnt=<uint64>;out=<ok|err|cancel>
```
All durations on the pod's monotonic clock; `inf` = requests admitted and not finished after this response; `acnt` = admissions
since the pod epoch started. The parser accepts v=1 and v=2 for one release (v=1 receipts update evidence but not share/occupancy).
Validation adds: `inf` ≤ 64·C; `acnt` monotonic within an epoch; receipts with a decreasing `acnt` in the same epoch are
rejected. Transport: in-band response header if ext_proc receives response headers on the chosen path [UNVERIFIED], else an
out-of-band stream keyed by `rid` (same `Receipt` type).

## 5. Multi-gateway state management

| Scope | Load state (o, ŝ, I, q̄, w̄) | Evidence (cells) | Failure domain | Status |
|---|---|---|---|---|
| **per-gateway + shared evidence (default)** | per Envoy stream | one table in the picker process | picker process (fail-open) | selected; simulated |
| per-gateway + exchange (HA, ≥ 2 replicas) | per stream, streams partitioned across replicas | per replica + exchange of cell updates every tick | each replica; exchange optional | simulated with 0 / 0.5 / 2 s delay and a 60 s exchange outage |
| shared state | one global view | one table | the single picker | simulated (`c3cg2_sh`); not selected |
| independent per-gateway (v1) | per stream with G × local | per stream | per stream | rejected (multi-gateway defects D-MG1…4) |

No leases, certificates or global coordinator. The exchange carries cell statistics only, is idempotent (sum of decayed
contributions) and never blocks routing.

## 6. Failure boundaries

```mermaid
flowchart TB
  A[picker error / timeout / crash] --> B[no destination header]
  B --> C[Envoy fallback policy: per-route LeastRequest]
  D[exchange outage] --> E[replicas continue on local evidence]
  F[receipt missing / malformed] --> G[not evidence; counted; cells decay toward backbone]
  H[pod epoch change] --> I[reset that pod's cells]
  J[util_high] --> K[no exclusions, no probes; ranking only]
  L[accused >= ceil R/2] --> M[shared failure: no exclusion]
```

The native gateway is always the ultimate fallback. Residual risk: during a picker outage the fallback is least-request, so
class-fault protection is lost for that time (stress results in `08`).

## 7. Recovery flow (per cell)

```mermaid
stateDiagram-v2
  [*] --> FULL
  FULL --> EXCLUDED: lb > ln1.5 on 2 fresh ticks AND accused < ceil(R/2) AND excluded < floor(R/2) AND not util_high
  EXCLUDED --> STAGE: >= 2 s AND ub < ln1.4 for 3 ticks (evidence from bounded probes)
  STAGE --> FULL: >= 1.5 s AND >= 8 fresh receipts AND ub < ln1.4
  STAGE --> EXCLUDED: lb > ln1.5
  FULL --> FULL: pod epoch change resets evidence
  EXCLUDED --> FULL: pod epoch change
  STAGE --> FULL: pod epoch change
```

## 8. Modes, canary, rollback, uninstall

Unchanged from `architecture.md` §7.1: `baseline` / `shadow` / `canary(p)` (hash of request id) / `enforce`; rollback by
setting `baseline` then restoring the Service backendRef (target ≤ 5 s); uninstall removes only objects labelled
`app.kubernetes.io/managed-by=graybench`.

## 9. Integration paths (Gate C0 decides) [UNVERIFIED]

P1: InferencePool backendRef with the picker as Endpoint Picker (`failureMode: FailOpen`; InferencePool support must be
enabled in Envoy Gateway). P2: `EnvoyExtensionPolicy` ext_proc on each class route + `BackendTrafficPolicy` Endpoint Override
reading `x-gateway-destination-endpoint` with LeastRequest as the fallback policy (documented EG feature; replaces the earlier
patch-policy plan). P3: standalone pinned Envoy with override_host + fallback (research only).
