# GrayBench — product and deployment strategy (refined)

Date: 29 Nov 2026. Commercialisation stays a secondary objective of a two-year research project. **No customer evidence
exists:** Gate A (8 platform/SRE interviews) has not been run, and nothing below has been validated with a customer
(evidence level `CUST` not reached). Research value is not willingness to pay; every commercial statement here is a
hypothesis with the evidence that would settle it.

## 1. Target customer (as defined for the project)

A platform/SRE team operating a **multi-tenant B2B SaaS API on Kubernetes**, behind **multiple Envoy Gateway replicas**,
whose backend pods serve **request classes with distinguishable resource behaviour** (e.g. search on CPU, export on locks,
reads on cache, writes on a DB pool).

| Qualifies when | Does not qualify when |
|---|---|
| ≥ 2 gateway replicas; ≥ 3 pods per backend; ≥ 3 endpoint families on different resources | single gateway (simulated: no advantage; Peak-EWMA better with one gateway) |
| A staging cluster that mirrors production routing | no staging, or staging that differs materially |
| Team can add a small response middleware or sidecar (Stage 3 only) | team cannot change the app or add a sidecar (Stage 3 impossible; Stages 1–2 still possible) |
| Routes can be split per endpoint family | L4-only services, gRPC-streaming-heavy services (not studied) |
| Security accepts an in-path, fail-open component for internal gateways | internet-facing gateways without a security review of override_host (Envoy: trusted downstream and upstream only) |

## 2. Operational pain — hypotheses and how to test them

| Hypothesis | Current evidence | Test |
|---|---|---|
| H-P1 Teams see "one endpoint slow on some pods" incidents that error-based ejection does not catch | General gray-failure and fail-slow literature (not class-specific); product docs show error-based ejection `SRC` | Gate A question set; ask for incident write-ups, not opinions |
| H-P2 Mitigation today is manual (restart or cordon a pod, disable an endpoint) and takes minutes | none | Gate A: time-to-mitigate in their last 3 incidents |
| H-P3 They would accept a feedback middleware for faster mitigation | none | Gate A question 6; Stage-1 debrief |
| H-P4 An assessment that recommends a native configuration is worth paying for on its own | none | Stage-1 pilot (unpaid first), then a paid offer |

## 3. What customers can do today (alternatives GrayBench must beat or complement)

| Alternative | Strength | Weakness for class-specific gray failures |
|---|---|---|
| Native Envoy Gateway LeastRequest / RoundRobin | zero cost | no latency or class awareness |
| EG BackendUtilization with per-class ORCA metrics | native, in-proxy, survives a picker outage | backend must emit ORCA; per-class behaviour **unverified**; the simulated approximation was weak, but the real arm may be strong (P1-8) |
| Envoy outlier detection (consecutive 5xx, success rate) | native | error-based; slow but successful responses do not eject |
| Envoy contrib Peak-EWMA per route | latency-aware, in-proxy, survives a picker outage; strongest simulated competitor | contrib build, not exposed by EG; per-gateway evidence only |
| Separate Deployments per endpoint family (bulkheads) | removes cross-class interference at the source | more pods and cost; does not fix a slow pod *within* a class pool |
| Service mesh latency-aware balancing (e.g. EWMA in a mesh proxy) | mature for east-west traffic | not the north-south gateway path; per-proxy evidence |
| Managed cloud load balancers (e.g. ALB automatic target weights) | managed | documented anomaly detection is error-based |
| Manual runbook: per-endpoint latency alerts, then restart the pod | simple | minutes of impact; on-call load |

**Implication:** Stage 1 must compare these honestly on the customer's own service. The expected outcome may well be "use
bulkheads plus BackendUtilization", and that answer is still a valid assessment result.

## 4. Three stages, refined

### Stage 1 — Resilience Assessment (no runtime routing component)
- **What the customer gets:** a controlled study of their staging service. Injected class-specific faults are compared across their current gateway configuration and native alternatives, with paired intervals. The report recommends a static configuration and states whether class-specific gray failures occur in their stack at all.
- **Refinement:** **no application change.**
  - Faults are injected externally: Toxiproxy on dependencies, a `stress-ng` container co-located with one pod for CPU, a DB connection-hog job for pool exhaustion, network delay on one pod.
  - Latency is measured at the client (`loadgen`).
  - The feedback middleware is not needed.
- **Prerequisites:** runner + loadgen working against Envoy Gateway; Gate B0 passed (faults realistic); written authorisation; scoped namespace; maximum fault duration; kill switch (RR-25).
- **Does not need:** Gate C0, the picker, receipts.
- **Earliest credible point:** after Gate B0 and a testbed dry run (AT-P02): month ≈ 4–6.
- **Exit evidence:** ≥ 1 pilot report accepted by the customer's SRE lead.

### Stage 2 — Benchmark Platform (reproducible comparative evaluation)
- **What the customer gets:** the open benchmark — scenarios, pre-registration tooling, statistics, read-only console — to evaluate their own LB configurations or products.
- **Prerequisites:** real confirmatory study analysed (G-B2, month 17; analysis month 18); fresh-clone reproduction (M14.1).
- **Earliest credible point:** month ≈ 18–20.
- **Exit evidence:** an external team reproduces one published result.

### Stage 3 — Runtime Intelligence (not offered today)
- **What it would be:** the C3-CG2.1 picker behind ext_proc, in shadow → canary → enforce, fail-open, with kill switch and audit.
- **Required implementation pieces, stated plainly:**
  - **a feedback middleware or sidecar in every participating service**, emitting the receipt v2 headers (or an out-of-band stream);
  - per-class HTTPRoutes;
  - two picker replicas with evidence exchange;
  - Envoy Gateway settings (early header removal, explicit ext_proc fail-open settings).
- **Gates, all of them:**
  - G-P;
  - G-B2;
  - Gate C0 on the customer's EG version;
  - the noise-calibration gate on *their* A/A data (P0-3);
  - the HA gate (P0-5);
  - an override_host security review (P1-13).
- **Not before month 17; possibly never.**

## 5. Deployment model and requirements

| Item | Stage 1 | Stage 2 | Stage 3 |
|---|---|---|---|
| Runs where | customer staging | customer CI or lab | customer cluster (cluster-local only; no SaaS control plane) |
| Installs | runner job, loadgen, fault tools (scoped) | runner, console (read-only) | picker ×2, Helm chart, EG policies, middleware in services |
| App changes | none | none | middleware or sidecar per service |
| Gateway changes | none (configurations under test applied in staging only) | none | ClientTrafficPolicy, EnvoyExtensionPolicy, BackendTrafficPolicy per class route |
| Data leaving the cluster | the report only | none | none |
| Rollback | stop the job | — | mode `baseline` ≤ 5 s, then restore the Service backendRef; uninstall removes only `managed-by=graybench` objects |

## 6. Adoption friction and how each is handled

| Friction | Handling |
|---|---|
| Middleware or sidecar in every service (Stage 3) | Small libraries for the stack's main languages, or a sidecar; Stage 1–2 need none |
| In-path component on the request path | Fail-open with explicit Envoy Gateway settings; added p99 ≤ 2 ms and p99.9 ≤ 5 ms must be shown on their version (AT-I08) |
| override_host's documented security posture | Stage 3 limited to internal or staging gateways until a security review passes |
| A picker outage removes protection | Two replicas, PDB, spread; measured kill-one gate (AT-K01) |
| Operational ownership | The customer's platform team owns deployment and on-call. GrayBench provides the chart, runbooks, alerts and the metric catalog. The picker can always be switched to `baseline` |
| Change approval | Shadow mode first (no routing effect) with a written evaluation plan |
| Version coupling to Envoy Gateway | Supported versions listed per release; every integration field re-verified per version |

## 7. Roles

| Role | Who | What they need to see |
|---|---|---|
| Economic buyer | Head of Platform / Infrastructure | incident cost avoided; operational risk of the component |
| Champion | SRE lead | Stage-1 evidence on their own service |
| Users | platform engineers / SREs | console, alerts, runbooks |
| Approvers | security; service owners (middleware); change advisory | threat table with test results; fail-open proof; rollback drill |

## 8. Integration effort (estimates, unmeasured)

| Stage | Customer time | Basis |
|---|---|---|
| Stage 1 | ≈ 2–4 engineer-days (staging access, load profile, fault scope approval, debrief) | estimate from the testbed procedure; verify in the first pilot |
| Stage 3 | ≈ 2–6 engineer-weeks (middleware per service, routes, security review, shadow and canary) | estimate; no customer data |

## 9. Evidence needed before each claim

| Claim | Evidence required |
|---|---|
| "Class-specific gray failures happen on Kubernetes SaaS stacks" | Gate B0 (testbed) **and** ≥ 1 Stage-1 pilot finding them in a real staging stack |
| "GrayBench finds the best native configuration for you" | Stage-1 pilots with reproducible reports |
| "The picker reduces affected-class tail latency" | G-B2 real confirmatory result on the testbed, then a customer shadow/canary evaluation |
| "Safe to run in production" | AT-I*, AT-K*, AT-X07 on the customer's versions; a pilot without incident |

## 10. What not to promise

- Runtime Intelligence as a product, or any production performance number. All current numbers are simulated.
- Compatibility with gateways other than the tested Envoy Gateway versions.
- Protection during a picker outage beyond native fallback behaviour.
- Detection of class slowdowns below ≈ 1.5×. The threshold intends this; detection is reliable from ≈ 2× at ≥ 1 receipt/s per cell, under simulator noise.
- "Zero false exclusions" — real-noise calibration is unmeasured (P0-3).
- Any ML or "AI" capability — there is none, by design.
