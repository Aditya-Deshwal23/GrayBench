# 13 — Service and product scope (secondary objective)

Commercialisation is secondary. Nothing below has been validated with customers: **Gate A (8 platform/SRE interviews) has
not been run, and no interview has been invented.** Every commercial statement is a hypothesis.

## 1. Target customer (hypothesis)

Platform/SRE teams (3–10 engineers) of multi-tenant B2B SaaS APIs on Kubernetes behind Envoy-based ingress with ≥ 2 replicas,
3–30 pods per backend, ≥ 3 endpoint families on different resources, staging cluster available, willing to add a small
response-feedback middleware. Not for: single-gateway homogeneous APIs, L4 services, teams that cannot change the app or add
a sidecar, regulated environments that forbid an extra in-path component.

## 2. Three offerings, in the order they could become credible

| Offering | What the customer gets | Prerequisites (verified?) | Earliest credible point |
|---|---|---|---|
| **1. GrayBench Resilience Assessment** | a controlled study of *their* staging service: real faults (CPU, DB pool, lock, dependency, cache) on one pod; their current LB configuration vs native alternatives (least-request, BackendUtilization, outlier detection, per-route Peak-EWMA); report with paired intervals and a recommended static configuration | testbed + faultd + runner working on EG (not verified); bring-your-own-service mode (optional extension) | after Gate C0 and Gate B0 (month ≈ 6–8); needs no picker in production |
| **2. GrayBench Benchmark Platform** | open, reproducible benchmark (scenarios, pre-registration tooling, statistics, console) that vendors/teams run themselves | runner + console + documented arms | after the confirmatory real study (month ≈ 17–20) |
| **3. GrayBench Runtime Intelligence** | the C3-CG2 picker behind ext_proc in shadow → canary → enforce, with fail-open, kill switch and audit | Gate G-P (picker safety + ≥ 20 % exploratory benefit vs least-request on the real testbed) **and** Gate G-B2 (confirmatory) | not before month 17; possibly never |

Recommendation: lead with **Offering 1**. It needs no production in-path component, produces value even if the picker loses
(the recommendation can be a native configuration), and generates the real-world evidence the research needs.

## 3. Deployment model (Offering 3, if ever)

Cluster-local only: the picker runs in the customer's cluster next to Envoy Gateway; request decisions never leave the
cluster; feedback headers are stripped at the route; the console is read-only; no SaaS control plane (`10_SCALABILITY_AND_
DEPLOYMENT_DESIGN.md` §4). Rollback = set mode `baseline` (target ≤ 5 s) then point the route back at the Service.

## 4. Integration requirements (none verified on a cluster)

- Envoy Gateway v1.9.x/v1.10 with either InferencePool support (P1) or Endpoint Override + EnvoyExtensionPolicy ext_proc (P2),
  else standalone Envoy (P3, research only).
- A feedback middleware/sidecar emitting the v2 receipt (service µs, wait µs, queue length, in-flight, admission counter,
  pod epoch, outcome).
- Per-class HTTPRoutes generated from one class table.
- A second picker replica or fast restart: during a picker outage protection falls back to least-request (measured cost in
  `08_BENCHMARK_AND_RESULTS.md` stress results).

## 5. Unverified commercial assumptions (each needs evidence before it is stated as fact)

1. Teams recognise class-specific gray failures and spend manual effort on them (Gate A).
2. They would add a feedback middleware for faster mitigation (Gate A question 6).
3. An external in-path picker is acceptable to security/operations (override_host is documented by Envoy as "functional but
   not much production burn time").
4. Assessment value is high enough to pay for without a runtime component.
5. Cloud-managed load balancers (ALB ATW, GCP custom metrics, Azure AGC load-aware) do not already solve it for the target
   customers — current docs show they are error- or utilisation-based, not latency-per-class, but customers may accept that.

No universal SaaS compatibility is claimed; no service is promised that depends on unverified integrations.
