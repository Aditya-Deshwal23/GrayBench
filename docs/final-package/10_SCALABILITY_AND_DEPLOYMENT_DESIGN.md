# 10 — Scalability and deployment design

Status: design + simulation + microbenchmark. The 30/100/300/1 000-backend sizes are **test targets**, not supported-system
claims. Nothing here ran on Kubernetes.

## 1. Cluster-local architecture

Each customer cluster runs its own GrayBench picker next to its own Envoy Gateway. Request decisions, receipts and evidence
never leave the cluster. A separate, optional management layer (later, not built now) would only collect **aggregated,
anonymised experiment reports** (e.g. regret tables from Resilience Assessments), never request data or routing control.

```mermaid
flowchart LR
  subgraph clusterA[customer cluster A]
    EA[Envoy replicas] -- ext_proc --> PA[picker A, 2 replicas]
    PA <-. evidence exchange .-> PA
    EA --> SA[pods + receipt middleware]
  end
  subgraph clusterB[customer cluster B]
    EB[Envoy replicas] -- ext_proc --> PB[picker B]
    EB --> SB[pods]
  end
  PA -. aggregated reports only, opt-in .-> MGMT[(management layer: reports, no control)]
  PB -. aggregated reports only, opt-in .-> MGMT
```

## 2. Multi-tenant separation

One picker installation per cluster and per Helm release; within a cluster, one picker can serve several routes/services
with **separate state per (service, class table)** — no evidence crosses services. Tenants of a multi-tenant SaaS API share
pods by design; GrayBench does not route per tenant (a noisy tenant shows up as a class or pod effect). RBAC: read-only on
EndpointSlices/Services of the target namespace; no Secrets; fault API token only for the runner (testbed only).

## 3. Multiple gateways and picker replicas

| Topology | State placement | Simulated evidence |
|---|---|---|
| 1 picker, G Envoy replicas | per-stream load state, one evidence table | PRIMARY family (G = 2, 3, 4, 8), STRESS (G = 1, 4 variants, 16) |
| 2+ picker replicas (HA) | streams partitioned; evidence exchanged every tick | exchange delay 0 / 0.5 / 2 s (dev); exchange outage 60 s (busdown4u) |
| shared global state | one view | `c3cg2_sh` arm; not selected |

Recommendation: **2 picker replicas** with stream partitioning and evidence exchange. Reason: the stress family shows that a
picker outage during a class fault forfeits protection (fail-open = least-request); replication shortens outages, and
partitioned streams keep each replica's in-path state small.

## 4. Operational overhead

| Item | Estimate / measurement | Evidence |
|---|---|---|
| per-request picker work | one argmin over ≤ R candidates (or d sampled) | Go microbenchmark §5 |
| per-tick work | backbone medians + shrinkage + state machine, O(R·K·log R) | Go microbenchmark §5 |
| state | ≈ 48 B per cell + 64 B per pod per stream → R = 1 000, K = 50: ≈ 2.4 MB of cells + 64 KB per stream | arithmetic |
| receipt bandwidth | ≈ 130–160 bytes per response header (v2) inside the cluster; stripped before the client | format §4 of `06` |
| evidence exchange (HA) | ≤ 16 B per updated cell per tick; R = 30, K = 20 → ≤ 9.6 KB per 500 ms | arithmetic |
| probe load | ≤ 1.5 % of fleet slot-seconds (fleet budget) | I7, simulation |
| added latency | budget 5 ms; target ≤ 2 ms p99 at 1 000 req/s per gateway | [UNVERIFIED] Gate C0 |

## 5. Measured decision cost (Go, stdlib, one goroutine)

Evidence level: **unit-tested microbenchmark** of a Go re-implementation of the decision arithmetic in `04` (cell statistics,
backbone medians, shrinkage, bound, I6 state machine, share-aware ranking). It is not a picker process: no gRPC, no ext_proc
stream, no receipt parsing, no locking between streams. Go 1.24.7, `go test -bench . -benchtime 2s -benchmem`, Intel Xeon
@ 2.30 GHz (cloud sandbox), 29 Nov 2026. Raw output: `experiments_v2/gobench/bench.txt`. `TestRouteNeverPicksExcluded` passes.

| Per-request routing decision (K = 20 classes) | full ranking (d = 0) | d = 4 sampled candidates |
|---|---|---|
| R = 5 pods | 67 ns | — |
| R = 30 | 409 ns | 137 ns |
| R = 100 | 1.40 µs | 188 ns |
| R = 300 | 4.48 µs | 347 ns |
| R = 1 000 | 13.7 µs | 841 ns |

All routing decisions allocate 0 bytes.

| Control tick (every 500 ms) | time per tick | share of one core | memory allocated per tick |
|---|---|---|---|
| R = 5, K = 6 | 2.4 µs | < 0.001 % | 1.4 KB |
| R = 30, K = 20 | 75 µs | 0.015 % | 9.8 KB |
| R = 100, K = 20 | 341 µs | 0.07 % | 30 KB |
| R = 300, K = 50 | 3.23 ms | 0.65 % | 171 KB |
| R = 1 000, K = 50 | 12.5 ms | 2.5 % | 519 KB |

Reading: at 1 000 req/s per gateway with R = 30, full ranking costs ≈ 0.4 ms of CPU per second (0.04 % of a core). The
arithmetic is therefore far below the 2 ms latency budget; whether the **whole** picker path (ext_proc round trip, header
handling, stream state) meets it is Gate C0 and is unmeasured. With full ranking, cost grows linearly in R, so above a few
hundred pods per route d-choice sampling keeps the decision under 1 µs.

## 6. Growth limitations

- Per-decision cost grows with R when all candidates are ranked; above a few hundred pods per route use d-choice sampling
  (d = 4). Routing quality with sampling was **not evaluated in any simulation run** (the option exists in `c3cg2.py`).
- The peer-relative test needs R ≥ 3 pods per class; with R = 3 at most one pod per class can be excluded.
- Very sparse classes (≪ 1 receipt/s per pod) cannot be attributed quickly (detectability boundary, `05` §4).
- One shared picker process is a throughput ceiling; the per-gateway design scales by adding picker replicas.
- K large: memory is linear in R·K; tick time linear in K.
- The simulator's largest queueing runs were R = 30 pods (with 4 gateways) and G = 16 gateways (with 5 pods); anything
  beyond is extrapolation.
