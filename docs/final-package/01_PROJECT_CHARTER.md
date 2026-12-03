# 01 — Project charter

**Project:** GrayBench — Class-Aware Self-Healing Load Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway
Distributed Services. Two-year undergraduate IPD project. Research contribution first; a useful service second.

## 1. Problem statement

A backend pod can keep passing health checks while one family of its requests (for example search, export or list) becomes
several times slower because of a resource on that pod — a starved database pool, a hot lock, a cold cache, a slow dependency
link, CPU contention. Other classes on the same pod stay normal. Several gateway replicas share the pods and each sees only
part of the traffic. Error-based outlier detection never fires (responses succeed), replica-level latency balancing dilutes
the signal, and per-route latency-aware balancing reacts per gateway with partial data and costs healthy traffic.

GrayBench asks: **can a load balancer detect this at (pod × request-class) granularity, attribute it to the right pod,
tell it apart from class-wide and fleet-wide slowdowns, steer only the affected class away, keep capacity, restore safely,
behave consistently across gateways, and fail safe — measurably better than what a team can deploy today?**

## 2. Target environment (for the real study; nothing here has been run on it yet)

- Kubernetes with **Envoy Gateway** (v1.9.x pinned; v1.10 docs are current) and **2–4 Envoy replicas**, HPA or multi-zone.
- One backend Deployment of **3–30 pods**; HTTP/JSON API with **≥ 3 endpoint families on different resources**; per-family
  SLOs differing by up to 10×.
- The team can add a small **feedback middleware or sidecar** that reports per-request service time (scrape-only telemetry
  was shown to be too slow).
- Not targeted: single-gateway homogeneous APIs, L4/TCP services, teams without a staging cluster.

## 3. Objectives (measurable)

| # | Objective | Measure | Status |
|---|---|---|---|
| O1 | A self-healing picker that reduces affected-class tail latency during class faults | np99_aff vs every baseline, worst-case regret | simulation: done (PREREG5); real: not started |
| O2 | No harm to unaffected classes and in non-attributable regimes | np99_unaff, CONTROL scenarios, non-inferiority | simulation: done |
| O3 | Correct multi-gateway behaviour | unequal-share scenarios, share-change scenarios | simulation: done |
| O4 | Safety under failures and adversarial feedback | invariants I1–I12, fail-open, spoof suite | simulation + unit tests: done; real: not started |
| O5 | An open, reproducible benchmark with real resource faults on Envoy Gateway | Gate C0, B0, G-B2 | not started (needs Docker/Kubernetes) |
| O6 | A pre-registered real-system confirmatory study | PREREG-R (to be written at month 13) | not started |

## 4. Scope and non-goals

In scope: the picker (C3-CG2), the testbed (service, fault injector, load generator, runner, statistics), native and
literature baselines, the simulator (frozen + extensions), a read-only console after the APIs stabilise.

Non-goals: a general chaos platform; autoscaling; admission control in the default path; capacity leases or certificates;
multi-cluster routing; ML in the core; a SaaS control plane or commercial dashboard; claims about production readiness.

## 5. Definitions

| Term | Meaning |
|---|---|
| Request class *k* | endpoint family derived from trusted route configuration (method + path), never from client headers |
| Cell (b, k) | pod *b* × class *k*; the unit of evidence and action |
| Receipt | per-request backend feedback: service duration, admission wait, queue length, in-flight count, admission counter, pod epoch, outcome — all from the pod's own monotonic clock |
| Request-class gray failure | m_bk ≥ 2 for one (b, k) while m_bj ≈ 1 for other classes and m_ak ≈ 1 for other pods (m = latent service-time multiplier) |
| Class-wide / fleet-wide slowdown | ≥ ceil(R/2) pods slow for class k / all pods slow for all classes — detectable, not attributable; no steering |
| Exclusion | a cell leaves the candidate set for its class only (FULL → EXCLUDED → STAGE → FULL) |
| np99_aff | p99 over affected-class requests in the fault window of latency ÷ class SLO; failures enter at the timeout (3 × SLO cap 3 s) |
| Worst-case regret | max over declared scenarios of (arm mean np99_aff ÷ best arm mean np99_aff) |
| Evidence level | Source-inspected < Unit-tested < Simulator-tested < Separate-process-tested < Real-proxy-integrated < Kubernetes-tested < Real-resource-fault-tested < Customer-validated < Production-validated |
| C3-CG v1 | the frozen candidate of the earlier study (immutable) |
| **C3-CG2** | the final candidate of this phase (`04_FINAL_ALGORITHM_DESIGN.md`) |

## 6. Constraints

Commodity hardware (kind on a laptop/desktop: ≥ 8 cores, 16 GB for the testbed), no paid infrastructure, Go/Python/
TypeScript only, every result from scripts over raw files, pre-registration and freeze before confirmatory runs, old results
immutable, no pushes to remote repositories by assistants.
