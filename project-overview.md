# GrayBench — Project Overview

> Source of truth #1 of 6. Read with `architecture.md`, `code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md`.
> Decision date: 28 Nov 2026. Every number below is **SIMULATED** (event-driven simulator) unless explicitly labelled otherwise. Nothing in this project has yet run on Envoy, Envoy Gateway or Kubernetes.

---

## 0. Final decision (read this first)

**Build GrayBench: a pre-registered, real-contention empirical study — with an open Kubernetes testbed — of whether a class-aware, shared-capacity-aware self-healing load balancer (C3-CG) beats the load-balancing configurations a platform team can actually deploy on Envoy Gateway when one backend pod degrades for one family of API endpoints.**

- The **system under test** is **C3-CG** ("C3 with Class evidence and Gated exclusion"): a deterministic per-request picker that combines C3-style queue ranking with per-(pod × request-class) degradation evidence, attribution-gated exclusion and budgeted probes. It is our self-healing load balancer. It is a **hypothesis**, not a claimed winner.
- The **instrument** is the GrayBench testbed: a service with real per-endpoint resource paths, real fault injection, multi-gateway Envoy Gateway on kind, an open-loop load generator, a pre-registration/freeze-aware experiment runner, statistics, and an operator console.
- The project **succeeds as research whether C3-CG wins or loses**, because the deliverable is a trustworthy, reproducible answer. C3-CG is shipped as a product component **only** if it passes the pre-registered real-system gates in `progress-tracker.md`.

### Why this and not the alternatives (evidence summary)

| Previous / candidate direction | Why it failed or remains unproven | Reusable component | What GrayBench does differently |
|---|---|---|---|
| EBMSH / original Self-Healing-Load-Balancer (HAProxy matrix + dashboard) | Route × instance rules, dashboard-first, no ML, no evaluation against strong baselines; repo source not inspectable by us (only README) | Single-writer action records, readback, staged reintegration | Evidence-driven picker evaluated against native policies; console is a research instrument, not the product core |
| ScopeLB (route-specific isolation) | Overlapped native route policies and latency-aware routing; safety evidence and real Envoy testing inadequate | Idea of per-route isolation | Isolation is only one mechanism inside C3-CG; head-to-head against per-class Peak-EWMA (the native latency-aware pattern); real Envoy testing is Gate C |
| RouteProof-R (active diagnosis first) | No incremental value over simpler reactive/retry-budget baselines | — | Probes are budgeted (≤ 1.5 % of fleet capacity) and their value was measured (removing them: +8.9 % worse p99, set from GRIP study) |
| DRAINWISE, ReqShield/GraphQL, generic predictive LB, IndexShield | See earlier reports; native mechanisms already cover them or results were invalid | — | Out of scope |
| GRIP-2 (telemetry + quantile GBDT) | Telemetry and supervised ML added nothing over deterministic estimators | Simulator, statistics | **No ML in the core** |
| GRIP-3 (gateway-local queue-free evidence) | Pre-registered headline B1 failed (1/5). **Multi-gateway defect**: gateway-local in-flight counts mislabel 11–23 % of "queue-free" samples with 2–4 gateways; healthy p99/SLO 0.37 → 0.81 at 4 gateways; +46.6 % [+42.1, +51.2] worse than least-request with 4 unequal gateways | Estimator, attribution gating, exclusion state machine, probes | Evidence comes from **backend-measured service durations** (one clock domain); queue term from C3 with concurrency compensation |
| CAPS-LB (backend receipts + signed capacity certificates/leases) | Receipt-driven steering vs best native: −10.0 % [−17.6, −1.6] (class fault, 2 gw), −4.7 % [−15.3, +7.1] (4 gw), −3.8 % (bypass): below the pre-registered 10 % bar; **+67 % to +160 % worse** in healthy and capacity-drop regimes. Snapshot certificates are not reservations (peak 38 requests in-system vs cap 8, over cap in 144/144 runs). Leases worse than a simple gate (+25.9 % [+5.8, +49.9] in bursts). 10 of 12 named reference-controller defects reproduced | Receipt boundary semantics (durations from one clock); gate invariant tests | Receipts are evidence only; no certificates, no leases |
| Native-first out-of-band operator (EndpointSlice / policy switch) | Pre-registered on fresh seeds and **killed (D4)**: −17 % to −35 % vs least-request with streamed evidence, below the 30 % bar; with 15 s Prometheus scrapes only −3 % to −4 % and one false exclusion per run | Proof that scrape-delayed evidence is too slow | Per-request feedback is mandatory for any steering benefit |
| **C3-CG (this project's candidate)** | Best worst-case regret of all 22 arms on two independent seed sets (1.62 and 1.64); never worse than the Envoy Gateway default on any of 9 regimes on either set. **Not** significantly better than an optimistic Prequal-style approximation (1.73 / 1.80, intervals overlap). Loses to per-class Peak-EWMA by 44–64 % when a class fault meets 4 unequal gateways | — | Must now be proven (or refuted) on a real data plane with real contention |

The pre-registered rule from the decision experiment (R4) said: because no new algorithm was **strictly** better at minimax than the best native-or-literature arm, the work must be framed as an empirical systems study, not as a new superior algorithm. GrayBench obeys that rule.

---

## 1. Project identity

- **Name:** GrayBench
- **Full technical title:** *GrayBench: Does Class-Aware, Shared-Capacity-Aware Load Balancing Beat Native Envoy Gateway Policies Under Real Request-Class Gray Failures? A Pre-Registered Study with an Open Kubernetes Testbed*
- **System under test:** C3-CG — Class-evidence C3 with Gated exclusion.
- **One sentence:** GrayBench measures, under real resource faults and with pre-registered statistics, whether a self-healing load balancer that reasons per (pod × request class) protects the degraded endpoint family better than Envoy Gateway's own options, without hurting healthy traffic.
- **Product promise (only after Gate B2 passes):** "When one pod becomes slow for one kind of request, the affected requests are steered away within seconds; when the whole fleet is slow, nothing is moved; when the picker fails, traffic falls back to least-request with no extra errors."

## 2. Abstract (IPD submission text)

Multi-tenant SaaS APIs on Kubernetes increasingly sit behind several Envoy-based gateway replicas that share a pool of backend pods. A pod can enter a *request-class gray failure*: it passes health checks and serves most endpoints normally, while one endpoint family (for example search or export) becomes several times slower because of a pool, lock, cache or dependency problem on that pod. Error-based outlier detection never fires, replica-level latency balancing dilutes the signal, and per-route latency-aware policies help the faulty class but cost healthy traffic. Across three simulation studies (11,248 runs, about 184 million simulated requests, two independent pre-registered seed sets) we found that (i) gateway-local evidence becomes unreliable with multiple gateways, (ii) capacity certificates and leases add cost without benefit, (iii) scrape-delayed telemetry is too slow to help, and (iv) a deterministic candidate, C3-CG, achieved the lowest worst-case regret of 22 policies and never regressed against the Envoy Gateway default, but was not significantly better than an optimistic Prequal-style approximation. GrayBench turns these simulated findings into a real-system test: an open testbed with real contention faults (CPU, database-pool, lock and dependency faults), two to four Envoy Gateway replicas, native baselines (least-request, BackendUtilization/ORCA, per-class Peak-EWMA) and the C3-CG picker integrated through Envoy external processing with fail-open. All hypotheses, thresholds and seeds are pre-registered and frozen before confirmatory runs. The contribution is an empirical answer, an open benchmark, and — only if it survives — a deployable class-aware picker.

## 3. Customer niche and persona (hypothesis — Gate A is NOT passed)

- **Persona:** the platform/SRE team (3–10 engineers) of a multi-tenant B2B SaaS company running its public API on Kubernetes behind **Envoy Gateway with ≥ 2 Envoy replicas** (HPA or multi-zone), routing to **3–30 pods per backend Deployment**.
- **Workload:** an HTTP/JSON API with **≥ 3 endpoint families that use different resources** inside the same pod: cheap cached reads, database-pool-bound list endpoints, CPU-bound search, dependency-bound export/report. Per-family SLOs differ by 10×.
- **Incident:** one pod degrades for one family only (its DB connection pool is starved by a leaked transaction, a lock is hot, a cache shard is cold, a dependency connection is slow, a noisy tenant hammers one path). Health checks pass. Replica-level dashboards look normal because the slow family is a minority of traffic.
- **Current workarounds:** manual pod restart after an alert; over-provisioning; hedged retries; Envoy outlier detection (error-based, never fires on slowness); one route + cluster per endpoint family with latency-aware load balancing (per-class Peak-EWMA from the Envoy contrib build, not exposed by Envoy Gateway) — which, in our simulations, helps the faulty class but costs healthy traffic (C3-CG's healthy p99/SLO is 26 % lower) and hurts badly when capacity changes (C3-CG's is 51 % lower).
- **When they would use GrayBench:** (a) to qualify a load-balancing configuration before production against realistic class faults; (b) once C3-CG passes Gate B2, to run it in shadow, canary and enforce modes on one HTTPRoute.
- **Measurable benefit we will test:** affected-family p99/SLO and SLO goodput during the fault; unchanged unaffected-family p99; zero added errors on picker failure.
- **Who should NOT use it:** single-gateway deployments with homogeneous endpoints; services where every endpoint uses the same bottleneck; L4/TCP services; teams without a staging cluster; deployments that cannot add a small feedback middleware or sidecar (scrape-only evidence was shown to be too slow).

**Gate A protocol (no interviews have been held; none are invented):** interview 8 platform engineers from teams matching the persona, using the script in `progress-tracker.md` §6. Pass: ≥ 5 of 8 report a class-specific slowdown on a subset of pods in the last 12 months that took manual action, and can name the endpoint family and the workaround.

## 4. Problem statement (formal)

Pods `b ∈ B`, request classes `k ∈ K` (derived from the gateway's route configuration, never from client headers), gateways `g ∈ G` sharing all pods. Pod `b` serves class `k` with service-time multiplier `m_bk(t) ≥ 1` (latent). A *request-class gray failure* is a period where `m_bk ≥ 2` for one `(b, k)` while `m_bj ≈ 1` for other classes `j` and `m_ak ≈ 1` for other pods `a`.
Objective of a routing policy π: minimise, per regime, the p99 of latency/SLO of affected requests, subject to: (S1) no increase above +5 % in p99/SLO of unaffected classes; (S2) no action in fleet-wide or class-wide regimes; (S3) picker failure never adds errors; (S4) never route to an endpoint outside the allow-list. Robustness criterion: worst-case regret over regimes, `max_r  p99(π,r) / min_π' p99(π',r)`.

## 5. Research question and hypotheses (to be pre-registered again, with fresh seeds, before the real confirmatory study)

**RQ:** Under real class-specific gray failures in a multi-gateway, shared-capacity Envoy Gateway deployment, does C3-CG achieve lower worst-case regret on affected-class p99/SLO than every deployable Envoy Gateway configuration, without harming unaffected classes or non-attributable regimes?

| ID | Hypothesis | Simulated prior evidence | Falsified if |
|---|---|---|---|
| H1 | Real single-pod resource faults produce class-specific degradation | Not testable in simulation | < 3 of 5 fault types give affected-class p99 ≥ 2× baseline while every other class stays ≤ 1.25× |
| H2 (primary) | C3-CG worst-case regret < that of every deployable EG configuration, non-overlapping 95 % bootstrap intervals | 1.62 vs 2.26 (set A), 1.64 vs 2.32 (set B): separated (exploratory) | intervals overlap or order reverses |
| H3 | C3-CG never worse than EG least-request by > 5 % in any regime | Held in 9/9 regimes on both sets | any regime CI upper bound > +5 % |
| H4 | C3-CG worst-case regret < Prequal-style | Not supported (overlap) | expected to fail; reported either way |
| H5 | Picker overhead ≤ 2 ms added p99 at 1,000 req/s per gateway; killing the picker adds 0 errors | Not measured | either bound violated |
| H6 | Simulator ranks policies like the real testbed (Spearman ρ ≥ 0.7 per regime) | — | ρ < 0.7 in ≥ 3 regimes → simulator claims withdrawn |

## 6. Primary contribution and explicit non-claims

**Contribution (narrow):** a pre-registered, real-contention empirical comparison of class-aware self-healing load balancing against deployable Envoy Gateway policies in multi-gateway shared-capacity deployments, with an open, reproducible testbed and the C3-CG reference picker.

**Non-claims (must never appear in code comments, UI, reports or slides):**
- not "novel algorithm" or "first" — C3 (NSDI'15), Prequal (NSDI'24), DIAL (ICAC'17), IASO (ATC'19), Perseus (FAST'23) and Envoy's own policies cover most mechanisms;
- not "production-ready", "zero overhead", "no application change" (C3-CG needs a feedback middleware or sidecar);
- not "capacity guarantee" (no leases; bypass traffic is unaccounted);
- not "ML-based" (there is no learned model in the core; supervised GBDT/linear predictors were tested and lost);
- not "Envoy-integrated" or "Kubernetes-tested" until those evidence levels are reached.

## 7. Scope (feature budget: six components, no more)

1. `svc` — the service under test (Go) with four endpoint families bound to distinct resources and a feedback middleware.
2. `faultd` — real fault injection (CPU, DB pool, lock, dependency delay, memory) with an authenticated admin API.
3. `loadgen` — open-loop load generator with class mix and per-gateway shares, logging every request.
4. `picker` — the C3-CG picker (and a Prequal-style strategy for comparison) behind Envoy external processing, fail-open.
5. `runner` — pre-registration, freeze manifests, scenario orchestration, policy apply/rollback, collection and statistics.
6. `console` — operator/research console (API + web) over runner and picker state.

**Non-goals:** a general chaos platform; support for arbitrary customer services in Year 1; capacity leases or certificates; admission control (optional experiment arm only); autoscaling; ML models; multi-cluster; gRPC streaming; a dashboard built before APIs are frozen.

## 8. Success metrics and kill criteria (summary — exact gates in `progress-tracker.md`)

Metrics (definitions in `architecture.md` §9): affected-class p99/SLO in the fault window (primary), affected/unaffected SLO goodput, time-to-steer, time-to-restore, false exclusions, worst-case regret, picker added latency p50/p99, errors added on picker failure.
Kill criteria: H1 fails → re-scope to a fault-characterisation study; Gate C0 fails on Envoy Gateway → study runs on a standalone pinned Envoy and product claims are dropped; H5 fails → C3-CG is not deployable; H2 fails → negative-result paper with a static configuration recommendation (still a valid outcome).

## 9. Evidence classification and current status

Evidence ladder (never promote a claim without the evidence): Source-inspected < Unit-tested < Simulator-tested < Separate-process-tested < Real-proxy-integrated < Kubernetes-tested < Real-resource-fault-tested < Customer-validated < Production-validated.

| Claim | Level now | Key numbers |
|---|---|---|
| Gateway-local evidence fails with multiple gateways | Simulator-tested | false-clean 11–23 % (GRIP-3), +46.6 % [+42.1, +51.2] vs LOR |
| Certificates are not reservations | Simulator-tested | peak 38 vs cap 8; 144/144 runs over cap; gate/lease never above cap |
| Leases not worth their cost | Simulator-tested | +25.9 % [+5.8, +49.9] worse than a gate in bursts |
| Scrape-based evidence too slow | Simulator-tested | −3 % to −4 % vs LOR; 1 false exclusion/run |
| C3-CG minimax advantage over deployable EG configs | Simulator-tested, exploratory, replicated on 2 seed sets | 1.62 vs 2.26; 1.64 vs 2.32 |
| C3-CG never worse than EG least-request | Simulator-tested, replicated | 9/9 regimes, both sets |
| Any Envoy / Gateway / Kubernetes behaviour | Source-inspected (docs) only | — |
| Real faults are class-specific | Not tested | — |
| Customer need | Not tested | Gate A protocol defined |

## 10. Pinned assumptions and unresolved gates

- Envoy Gateway **v1.9.x** (the version whose BackendUtilization docs were read); exact patch, Gateway API CRD version, Envoy image digests and kind node image are pinned in M1 and never changed mid-study.
- Envoy Gateway's documented load-balancing types are Round Robin, Random, Least Request (default), Consistent Hash and Backend Utilization; Peak-EWMA is **not** exposed and requires the Envoy contrib image plus a patch policy (Gate C0 verifies).
- The C3-CG integration path (Gateway API Inference Extension endpoint picker + override-host with fallback, or an Envoy patch policy) is **unverified**; Gate C0 decides (see `architecture.md` §7).
- Simulator parameters are starting points; real tuning uses validation runs only.

## 11. One-page IPD synopsis

**Title:** GrayBench — real-contention evaluation of class-aware self-healing load balancing on Kubernetes.
**Problem:** In multi-gateway Kubernetes ingress, one pod can become slow for one endpoint family while passing health checks; existing policies either ignore it (least-request, error-based outlier detection) or fix it at a cost to healthy traffic (per-route latency-aware balancing).
**Objectives:** (1) build an open testbed that reproduces class-specific gray failures with real resource contention; (2) implement native baselines and the C3-CG self-healing picker with fail-open integration; (3) run a pre-registered confirmatory comparison; (4) deliver the picker as a component only if it passes the gates.
**Methodology:** event-driven simulation (done) → testbed realism gate → integration spike → validation tuning → frozen pre-registration → paired multi-seed confirmatory runs → bootstrap/t-interval statistics → simulator-validity check.
**Expected outcomes:** an open benchmark; an empirical answer with confidence intervals; a deployable picker or a documented negative result.
**Evaluation:** affected-class p99/SLO and goodput, unaffected-class harm, worst-case regret over 9+ regimes, overhead, failure behaviour.
**Feasibility:** commodity laptop/desktop (kind), Go/Python/TypeScript, no GPU, no paid infrastructure; 24 months with go/no-go gates at months 3, 8, 13 and 18.

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**Supersedes §0 and §9 where they name C3-CG or quote earlier numbers.**

The approved decision is **SELECT WITH CONDITIONS** (`00_GRAYBENCH_FINAL_DECISION.md`, 29 Nov 2026). The system under test
is **C3-CG2**, implemented as **C3-CG2.1** (identical except for re-basing the share estimator after a pod restart).

Simulation evidence (`SIM`, PREREG5 confirmatory, 30 paired seeds): worst-case regret 1.10 [1.07, 1.20] vs 2.45 per-class
Peak-EWMA, 2.42 Prequal-style and 3.93 least-request; all six pre-registered hypotheses passed.

Exploratory stress: Peak-EWMA has the lower worst case (1.89 vs 3.30), driven by picker outages.

Conditions C1–C5 apply unchanged. C5 is now tested by AT-K01.

**Added non-claims (§6):**
- the bound's calibration under real, slowly varying infrastructure noise is unknown (simulation shows false accusations rise sharply above a slow-noise sd of ≈ 0.15–0.3);
- behaviour under endpoint churn and pod warm-up is untested;
- class slowdowns below ≈ 1.5× are by design not acted on.

**Added gate (§10):** the noise-calibration gate (R-009) must pass before any enforce-mode run.

**G-B2 timing (§8):** decision at month 17, analysis complete at month 18.
