# 03 — Prior art and competitor matrix

Status: research document. Product facts were checked against current official documentation on 29 Nov 2026 (links in §5).
"Read" levels: **V** = official documentation or the paper/venue page read; **S** = abstract or search snippet only. Nothing in
this file was tested on a running system. The 37-row matrix of the earlier research package (`PRIOR_ART_MATRIX.csv`) remains
valid and is superseded only where a row below says so.

## 1. What the GrayBench problem needs from a solution

A pod passes health checks but is several times slower for **one request class** (search, export, list) while other classes
on the same pod are normal; several gateway replicas each see only part of the traffic. A solution must (1) see slowness, not
only errors; (2) see it per (pod × class); (3) tell a single-pod problem from a class-wide or fleet-wide one; (4) act only on
the affected class; (5) keep capacity; (6) restore safely; (7) agree across gateways; (8) fail safe.

## 2. Products and open-source data planes

| Solution (version read) | Detects | Does **not** detect | Evidence level | Class granularity | Backend telemetry | Slow-but-successful | Common-mode handling | Redistribution / recovery | Multi-gateway consistency | What GrayBench must beat |
|---|---|---|---|---|---|---|---|---|---|---|
| **Envoy Gateway** (docs v1.10; v1.9.x is the pinned line) | errors via passive health checks (outlier detection), failed active checks | slowness (no latency-based LB type) | endpoint (per route via BackendTrafficPolicy) | per HTTPRoute (one route per class) | ORCA through `BackendUtilization` | only indirectly through Least Request in-flight counts | none (no peer test) | LB type per route; Endpoint Override reads a header and falls back to the configured LB | each Envoy replica balances independently | per-route Least Request (default), per-route BackendUtilization with per-class named metrics, outlier detection |
| **Envoy Proxy** (v1.39 docs) | outlier detection: consecutive 5xx, consecutive gateway failures, local-origin failures (timeouts, resets), success-rate and failure-percentage | latency outliers (no latency ejection) | endpoint per cluster | per cluster (one cluster per class) | ORCA (in-band header/trailer; out-of-band stream added 2026) | contrib **Peak-EWMA** (cost = RTT_peak_ewma × (active+1), P2C); requires a contrib build and its HTTP filter | none | ejection with max_ejection_percent; Peak-EWMA shifts load continuously | per replica | per-class Peak-EWMA (strongest native class-fault policy in our simulations) |
| **ORCA / client-side WRR** (Envoy, gRPC, GCP) | backend-reported utilization, QPS, errors/s | slowness unless the backend encodes it as a metric | endpoint | per cluster; per class only if the backend emits per-class named metrics | yes (the whole point) | only through a utilization proxy | none | weights recomputed every weight_update_period after a blackout period | per replica | ORCA per class with genuine per-class metrics (approximated in simulation only; real arm required) |
| **HAProxy** | active checks; passive `observe layer7` + `error-limit` + `on-error mark-down` (errors) | slowness (error-based) | server | per backend section | agent-check can feed weights | no native latency ejection | none | mark-down / slowstart | per instance | only if HAProxy support is claimed (it is not) |
| **NGINX / NGINX Plus** | passive failures (max_fails); Least Time = lowest average latency + fewest active connections | per-class slowness unless one upstream per route | upstream server | per upstream block | no | yes for Least Time (header or last_byte) | none | continuous re-weighting | per instance (shared zone in Plus) | out of scope (not the target data plane); noted as prior art for latency-aware LB |
| **AWS ALB Automatic Target Weights** | targets with a disproportionate ratio of 5xx and TCP/TLS errors vs peers, every 5 s | slowness | target group | per target group | no | no (error-based) | peer-relative errors | weighted random reduces traffic, recovers gradually | managed (single logical LB) | capability comparison only (incomparable environment) |
| **Google Cloud Application LB** | outlier detection (errors); custom-metric balancing from ORCA reports | slowness unless reported as a metric | backend / endpoint | per backend service | ORCA custom metrics (max 2 per backend) | indirect | none | WEIGHTED_ROUND_ROBIN weights | managed | capability comparison only |
| **Cloudflare Load Balancing** | health monitors; pool RTT (dynamic steering) | per-endpoint per-class slowness | pool / endpoint | per pool | no | pool-level RTT only | none | least outstanding requests, adaptive routing | global managed | capability comparison only |
| **Azure Application Gateway for Containers** | health probes | slowness (no latency strategy) | endpoint | per route/service policy | ORCA (Load Aware strategy) | no | none | Least Request (P2C), Load Aware weights | managed | capability comparison only |
| **Istio** | outlierDetection: consecutive5xxErrors, consecutiveGatewayErrors | slowness | host | per DestinationRule / subset | no | no | maxEjectionPercent, minHealthPercent | ejection + LEAST_REQUEST | per sidecar/gateway | comparable only through its Envoy features |
| **Linkerd** (2.20) | EWMA latency-aware P2C; consecutive-failure circuit breaking; rate-limit-aware penalties (2.20) | per-class (per-route) slowness at endpoint level | endpoint per Service | per Service, not per route | no | yes (EWMA latency) | none | penalties and backoff | per client proxy | not the target data plane; noted |
| **Cilium** (1.20) | eBPF L4 (random, Maglev); L7 via embedded Envoy (CiliumEnvoyConfig, reduced extension set) | as Envoy, minus missing extensions | endpoint | per Envoy cluster | no | no | none | Envoy features | per node | out of scope |
| **Kong Gateway** | passive health (errors, timeouts); `latency` algorithm (EWMA) | per-class slowness unless one upstream per route | target | per Upstream | no | yes (latency algorithm) | none | circuit breaker | per node | out of scope |
| **Gateway API Inference Extension** (v1.x) | n/a — a protocol: InferencePool + Endpoint Picker over ext_proc returning `x-gateway-destination-endpoint` | — | — | any (picker decides) | any | any | any | `failureMode` FailOpen/FailClose (default FailClose) | picker is shared by all gateways that use the pool | this is GrayBench's **integration path P1**, not a competitor |

Conclusions: (a) **no surveyed product attributes slowness to a (pod × class) cell with a peer-relative test**; the
closest native mechanisms are per-route latency-aware P2C (Envoy contrib Peak-EWMA, NGINX Least Time, Linkerd EWMA, Kong
latency) and per-route utilization weights from backend reports (ORCA); (b) every product's ejection logic is **error-based**;
(c) **no surveyed self-hosted proxy (Envoy/Envoy Gateway, Istio, Linkerd, HAProxy, NGINX, Kong, Cilium) pools gray-failure
evidence across its replicas** — each proxy learns alone, which is exactly the defect GrayBench measured; the managed
services (ALB ATW, GCP, Azure AGC, Cloudflare) document detection per target group or pool but not whether their internal
nodes pool evidence, so no claim is made about them beyond (b); a shared Endpoint Picker (Inference Extension) sees every
gateway's requests but brings no gray-failure logic of its own; (d) Envoy Gateway still exposes no latency-aware LB type (Round Robin, Random, Least Request, Consistent
Hash, Backend Utilization), so the strongest native class-fault policy needs the contrib build.

## 3. Research systems

| System (venue) | Mechanism | Assumptions | Inputs | Actions | Recovery | Evaluation | Strongest result | Limits | Relevance | Faithful implementation feasible? |
|---|---|---|---|---|---|---|---|---|---|---|
| **C3** (NSDI'15) | replica ranking ψ = R̄ − 1/μ̄ + q̂³/μ̄ with concurrency compensation q̂ = 1 + os·n + q; distributed cubic rate control | replicas serve one request type; clients see similar load | server feedback piggybacked on responses (queue size, service time) | rank and send; rate-limit per server | implicit (scores) | Cassandra on EC2 + simulation | up to ~3× better p99.9, higher throughput | class-blind; n assumes equal clients | GrayBench v1 adopted the ranking; v2 keeps the feedback idea, replaces os·n | ranking yes; rate control not implemented (labelled approximation) |
| **Prequal** (NSDI'24) | asynchronous reusable probes of requests-in-flight (RIF) and RIF-conditioned latency; hot-cold lexicographic (HCL) rule | probing cheap; server latency ≈ f(RIF) | probe responses | pick from probe pool | probe ageing | testbed + YouTube production (years) | large tail-latency, error and CPU reductions at higher utilisation | class-agnostic; probe cost | strongest literature comparator; our arm is an **optimistic approximation** (free exact probes) | probes yes; production fidelity no |
| **DIAL** (ICAC'17; TCC'22) | infer co-located interference from queueing models; shift load away from compromised VMs | tenant-side only | response times, arrival rates, utilisation | weight shifting | continuous | OpenStack, AWS | up to 70 % / 48 % tail reduction vs interference-oblivious / -aware LB | VM-level, not class-level | idea of inferring hidden contention | partial (no hidden-host model in our sim) |
| **IASO** (ATC'19) | peer-based fail-slow metric from timeouts | timeouts available everywhere | timeout signals | isolate slow node | operator | 39 000 nodes, 7 months, 232 incidents | isolates a slow node within minutes | node level; minutes | peer-relative attribution precedent | not as a router |
| **Perseus** (FAST'23) | latency-vs-throughput regression to define a "normal" drive; outlier scoring | drive-level telemetry | per-drive latency and throughput | flag/isolate drives | operator | 248 K drives, 10 months | 304 cases; isolation cut node p99.99 by 48 % | storage, minutes | load-conditioned baselines (we condition on size and class instead) | concept only |
| **SLATE** (NSDI'26) | service-layer traffic engineering: global optimisation + local exploration across clusters, request classes, call trees | latency profiles per service/class | per-class latency profiles, topology | per-class routing weights across clusters | re-optimisation in seconds | multi-cluster, Envoy-integrated | lower average latency and egress cost than global load balancers | optimises average latency across clusters; not a single-pod gray-failure detector | closest recent work that treats request classes as first-class in routing | not attempted (different objective) |
| **Panorama** (OSDI'18) | requesters as in-situ observers of the components they call | instrumentation | error/latency observations by callers | detection, reporting | — | 15 reproduced gray failures detected in < 7 s | fast detection | detection only, no routing | "the gateway/picker as observer" is exactly this idea | not a router |
| **Gray failure** (HotOS'17) | defines differential observability | — | — | — | — | Azure experience | framing | — | problem framing | — |
| **Xinda / ADR** (NSDI'25) | study of slow-fault tolerance in 10 systems; adaptive detection library | — | runtime signals | adaptive timeouts | — | 6–10 systems | static thresholds fail; "danger zones" | not load balancing | supports adaptive, peer-relative evidence | — |
| **ORCA-based routing** | backend-reported utilisation → weights | utilisation predicts latency | ORCA reports | weighted RR | blackout/expiration | Envoy, gRPC, GCP | production use | blind to slow-but-idle cells | mandatory real baseline | yes on Envoy (M4.1–M4.2) |
| **Per-class Peak-EWMA** | per-route latency × active P2C | per-route clusters | gateway-observed latency | continuous | decay (10 s default) | Finagle/Linkerd heritage | strong in class faults | costs healthy traffic; no common-mode test | strongest native arm | yes with contrib build (M4.3) |
| **GRIP-3** (project's own earlier design) | gateway-local queue-free evidence | single gateway | gateway latency of queue-free samples | exclusion + probes | staged | simulator | — | fails with multiple gateways (11–23 % false "queue-free" labels) | superseded | n/a |
| **Neptune** | **not identified**: targeted searches found no load-balancing or gray-failure system by this name; nothing is claimed about it | — | — | — | — | — | — | — | — | — |

## 4. Honest novelty ledger (after the v2 experiments)

| Element | Closest prior art | Verdict |
|---|---|---|
| Per-(pod × class) degradation evidence from backend-measured service time | C3 server feedback; A10 patent family (expected processing time per URL/attribute); per-route latency LB | **established** — not claimable alone |
| Peer-relative attribution with a class-wide/fleet-wide shared-failure guard | IASO/Perseus peer comparison; Envoy success-rate outlier detection (peer mean/stdev); Amazon US8949658 (peer response-time deviation) | **established idea**, applied per cell; combination only |
| Capacity-gated, bounded, staged per-class exclusion | outlier detection max_ejection_percent, slow start, ATW gradual recovery | **established components** |
| Evidence exchange across gateway replicas (pooled receipts) | shared-state / gossip practice; no surveyed load balancer does it for gray-failure evidence | **engineering choice with measured benefit**; weak novelty |
| Share-aware concurrency compensation (local outstanding ÷ this gateway's share at that pod, estimated from backend arrival counters carried in receipts) | C3's os·n with equal clients | **potentially new detail — unverified**; needs a forward-citation search of C3 before any claim |
| Receipt plausibility bound (reported service + wait must explain picker-observed latency) | input validation practice | small engineering safeguard |
| Detectability boundary (minimum detectable slowdown vs per-cell receipt rate) | standard sequential-test power analysis | useful characterisation, not novel statistics |
| Pre-registered paired benchmark of class-aware pickers vs deployable Envoy Gateway policies with an open testbed | load-balancer papers evaluate their own systems; chaos tools inject faults without paired LB comparisons | **plausible empirical-systems contribution** (main claim) |

Unsupported claims that must not appear: "first class-aware load balancer", "novel gray-failure detection", "beats Prequal"
(our Prequal arm is an optimistic approximation and the real Prequal was not run), "Envoy-integrated" (nothing ran on Envoy).

## 5. Sources (read 29 Nov 2026 unless noted)

Products: Envoy Gateway load-balancing concepts https://gateway.envoyproxy.io/docs/concepts/load-balancing/ ·
EG load-balancing task (Endpoint Override) https://gateway.envoyproxy.io/docs/tasks/traffic/load-balancing/ ·
EG Backend Utilization https://gateway.envoyproxy.io/v1.9/tasks/traffic/backend-utilization/ ·
EG ext_proc https://gateway.envoyproxy.io/docs/tasks/extensibility/ext-proc ·
EG v1.9 announcement https://gateway.envoyproxy.io/news/releases/v1.9/ ·
Envoy outlier detection https://www.envoyproxy.io/docs/envoy/v1.23.7/intro/arch_overview/upstream/outlier ·
Envoy Peak-EWMA (contrib) https://www.envoyproxy.io/docs/envoy/latest/api-v3/config/contrib/load_balancing_policies/peak_ewma/peak_ewma ·
Envoy CSWRR https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/load_balancing_policies/client_side_weighted_round_robin/v3/client_side_weighted_round_robin.proto ·
Envoy ORCA OOB PR https://github.com/envoyproxy/envoy/pull/44403 ·
Envoy override_host https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/load_balancing_policies/override_host/v3/override_host.proto ·
ORCA load report proto https://www.envoyproxy.io/docs/envoy/latest/xds/data/orca/v3/orca_load_report.proto ·
Gateway API Inference Extension spec https://gateway-api-inference-extension.sigs.k8s.io/reference/spec/ ·
Envoy AI Gateway InferencePool + HTTPRoute https://aigateway.envoyproxy.io/docs/capabilities/inference/httproute-inferencepool ·
HAProxy circuit breaking https://haproxy.com/documentation/haproxy-configuration-tutorials/reliability/circuit-breakers ·
NGINX HTTP load balancing https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/ ·
AWS ALB ATW https://aws.amazon.com/blogs/networking-and-content-delivery/improving-availability-with-application-load-balancer-automatic-target-weights ·
GCP custom metrics https://docs.cloud.google.com/load-balancing/docs/https/applb-custom-metrics ·
Cloudflare least outstanding requests https://developers.cloudflare.com/load-balancing/understand-basics/traffic-steering/origin-level-steering/least-outstanding-requests-pools ·
Azure AGC load-balancing strategies https://learn.microsoft.com/en-us/azure/application-gateway/for-containers/load-balancing-strategies ·
Istio outlier detection (practitioner guide) https://oneuptime.com/blog/post/2026-02-24-how-to-set-up-outlier-detection-in-istio-destinationrule/view ·
Linkerd load balancing https://linkerd.io/docs/reference/load-balancing/ and 2.20 announcement https://linkerd.io/2026/06/23/announcing-linkerd-2.20/ ·
Cilium L7 traffic management https://docs.cilium.io/en/stable/network/servicemesh/l7-traffic-management ·
Kong Upstream https://developer.konghq.com/gateway/entities/upstream/.

Research: C3 https://usenix.org/conference/nsdi15/technical-sessions/presentation/suresh · Prequal https://www.usenix.org/conference/nsdi24/presentation/wydrowski ·
DIAL https://www.pace.cs.stonybrook.edu/icac17.pdf · IASO https://www.usenix.org/conference/atc19/presentation/panda ·
Perseus https://www.usenix.org/conference/fast23/presentation/lu · SLATE https://www.usenix.org/conference/nsdi26/presentation/lim ·
Panorama https://www.usenix.org/conference/osdi18/presentation/huang · Gray failure https://www.microsoft.com/en-us/research/publication/gray-failure-achilles-heel-cloud-scale-systems/ ·
Xinda/ADR https://www.usenix.org/conference/nsdi25/presentation/lu.

Not searched (blocking a novelty claim): full-text IEEE Xplore/ACM DL, forward citations of C3/Prequal/DIAL/IASO/Perseus/SLATE,
vendor benchmark reports, Indian patent database (InPASS). See `11_IP_AND_PATENT_SCREENING.md`.
