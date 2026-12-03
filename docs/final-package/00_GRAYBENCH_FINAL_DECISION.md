# 00 — GrayBench final decision

Date: 29 Nov 2026. Read this first. Evidence levels: every performance number below is **simulated** (pre-registered
confirmatory set, 30 paired seeds, unless marked *exploratory*) or **unit-tested**; nothing has run on Envoy, Envoy Gateway or
Kubernetes, and no customer was interviewed.

## 1. Decision

**Verdict: SELECT WITH CONDITIONS.** GrayBench stays the two-year IPD project with its problem identity unchanged:
*Class-Aware Self-Healing Load Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway Distributed Services.*

**Final formulation:** a pre-registered empirical systems study with an open Kubernetes testbed, whose system under test is
**C3-CG2** — a deterministic, fail-open per-request picker that (1) pools per-request backend service-time receipts across
gateway replicas, (2) attributes slowness per (pod × request class) with a peer-relative confidence bound and a
shared-failure guard, (3) excludes only the affected class under capacity guards with staged recovery and fleet-bounded
probes, and (4) ranks pods by an expected-completion score using a **share-aware** estimate of each pod's outstanding work.

**Conditions:** (C1) a machine with Docker and ≥ 8 cores / 16 GB by month 1; (C2) Gate B0 (real faults are class-specific)
by month 3, else re-scope to a fault-characterisation study; (C3) Gate C0 (integration, fail-open, spoofing, ≤ 2 ms) by
month 5, else standalone Envoy and no deployability claims; (C4) every claim stays at "simulation" level until the real
confirmatory study (G-B2, month 18) passes; (C5) ≥ 2 picker replicas in any enforce-mode use and a recorded class-aware
native fallback, because a picker outage forfeits protection (the exploratory stress family's largest loss, `08` §5).

## 2. What stays, what changes, what is rejected

| Stays (from the original design) | Changes (C3-CG → C3-CG2), each measured | Rejected (with evidence) |
|---|---|---|
| problem identity, six components, fail-open, class from trusted routes, receipts on one clock, residual model, two-way robust backbone + shrinkage, peer-relative bound, shared-failure and capacity guards, staged recovery, pre-registration discipline, native baselines, roadmap gates | evidence pooled across gateways (removing it: worst-case regret 1.10 → 1.76); pod-reported occupancy (→ 1.39 without); share-aware load (significant in capdrop2); probes only for excluded cells with one fleet budget (→ 1.28 without; v1 probe load 2.4 % vs cap 1.5 %); queue exponent 1 instead of C3's 3 (→ 1.24 with 3); I6 fresh-evidence 2-tick rule (no np99 effect; halves false exclusions — kept for safety); receipt plausibility bound; pod-epoch reset; censoring; receipt v2 (`inf`, `acnt`); integration path P2 via EG Endpoint Override | capacity certificates, leases, receipt-driven CAPS steering, out-of-band operator (earlier study); ML predictors; per-class Peak-EWMA or least-request ranking under C3-CG2 exclusion (dev: worse); Bonferroni-strict and 1-tick detection rules; VOI probes; adaptive algorithm switching (no measured need; label leakage risk); a shared global picker as default (not better at validation, single in-path state domain) |

## 3. Answers to the fifteen questions

1. **Strongest final formulation:** §1 — an empirical study + open testbed with C3-CG2 (per-gateway mode, exponent 1) as the
   system under test.
2. **C3-CG:** **materially improved** into C3-CG2 (v1 kept frozen as a historical reference). Not hybridised with native
   policies (both hybrids lost in development); not rejected.
3. **Strongest competitor overall:** per-class **Peak-EWMA** (tuned τ = 30 s; needs the Envoy contrib build): best point
   estimate in the 2-gateway single-cell fault, a time to detect close to C3-CG2's (2.3 s vs 2.4 s mean over the fault
   scenarios), and, running inside Envoy, it keeps working when a picker fails — which gives it the **lowest worst-case regret in
   the exploratory stress family** (1.89 vs 3.30 for C3-CG2). The **Prequal-style** arm ties it at confirmatory minimax
   (2.42 vs 2.45) but is an optimistic approximation. On stock Envoy Gateway the
   competitor that still has to be beaten for real is **BackendUtilization with genuine per-class ORCA metrics** — our model
   of it is an approximation and no conclusion is drawn from it.
4. **Where GrayBench wins (simulation):** multi-gateway class faults with equal, unequal and shifting shares (−20 % to −52 %
   vs v1; −6 % to −42 % vs tuned Peak-EWMA, significant in 5 of 7), two-pod and two-class faults, intermittent faults, CPU
   and DB-pool resource faults, mild (2×) faults, and the healthy, burst, fleet-wide and capacity-drop controls where a
   latency-only policy pays a price (C3-CG2's affected-class p99/SLO is 27–57 % lower than Peak-EWMA's there). Worst-case regret **1.10 [1.07, 1.20]** vs 2.09 (v1), 2.42 (Prequal-style), 2.45 (Peak-EWMA),
   3.93 (least-request). Stress-family details: `08` §5.
5. **Where it loses:** in the exploratory stress family it is worse than per-class Peak-EWMA in 8 of 32 scenarios:
   **picker outages and partitions** (+180 % to +232 %: fail-open means least-request, while Peak-EWMA runs inside Envoy),
   **evidence-exchange outage or 2 s receipt delay** (+30 %, +17 %), **short or moving faults** (a 15 s fault ended by a pod
   restart +68 %, a fault moving every 12 s +20 %) and **a single gateway** (+15 %). It also trails an **oracle** with instant
   knowledge (1.4–1.9× in abrupt cell faults: detection delay and restore time) and, slightly, its own shared-picker variant
   (confirmatory: 4 of 18 scenarios, 1.6–6.3 %). In the confirmatory 2-gateway single-cell fault Peak-EWMA's point estimate
   is 5.5 % better (not significant).
6. **Statistically established?** **Yes, in simulation only:** all six pre-registered confirmatory hypotheses passed (Holm
   within families, 30 paired seeds, separated bootstrap intervals). **Not established on any real system.**
7. **Real algorithmic novelty:** modest. Pooling receipts across gateways and **share-aware concurrency compensation**
   (outstanding ÷ the gateway's share of the pod's admissions, from counters in receipts) are the only elements not found in
   the surveyed prior art, and the second is unverified against forward citations of C3. Everything else is known.
8. **Honest research contribution:** an empirical-systems contribution — the benchmark and pre-registered methodology, the
   measured diagnosis of why gateway-local evidence fails with multiple gateways, the C3-CG2 design with ablation-backed
   components, and a detectability boundary for per-cell attribution.
9. **Evidence levels reached:** Source-inspected (docs) for Envoy Gateway integration; **Unit-tested** (parity, invariants,
   Go decision core); **Simulator-tested** (pre-registered). Separate-process, Real-proxy, Kubernetes, Real-resource-fault,
   Customer and Production levels: **none**.
10. **Scale:** in simulation (exploratory) the advantage over Peak-EWMA holds at 10 and 30 pods and at 4 and 16 gateways; it is
    inconclusive at 3 pods and reversed at 1 gateway. Decision arithmetic measured in Go (`10` §5): 0.41 µs per request at 30
    pods, 13.7 µs at 1 000 pods with full ranking and 0.84 µs with 4 sampled candidates; a 500 ms control tick at 1 000 pods ×
    50 classes takes 12.5 ms. Nothing was measured on a cluster or through Envoy.
11. **IEEE/ACM paper:** realistic at **workshop / student-research level now**, and at a mid-tier IEEE conference or journal
    **after** the real study (months 18–23). A top systems venue is unlikely without production-scale evidence.
12. **Patent:** not worth pursuing as a goal. If anything, a registered agent should assess the share-aware compensation (T1)
    against the A10 Networks family before any public release; default is open publication (`11`).
13. **AI/ML:** **no measurable value** — the remaining gap is detection delay and sample size, not prediction quality; excluded.
14. **Services:** first a **Resilience Assessment** (no runtime component), then the **Benchmark Platform**, and only after
    G-P and G-B2 a **Runtime Intelligence** picker (`13`).
15. **Right two-year IPD project?** **Yes, with the conditions in §1**: gray and fail-slow failures are well documented and
    current products do not handle the class-specific multi-gateway case (all surveyed ejection is error-based; no surveyed
    self-hosted proxy pools gray-failure evidence across its replicas); whether real single-pod faults are class-specific is
    exactly what Gate B0 tests in month 3. The simulation phase produced a strong pre-registered result, the real-testbed plan
    fits commodity hardware, and both a positive and a negative real outcome are publishable.

## 4. Scorecards (summary)

Research performance (A, simulation, confirmatory): lowest worst-case regret among all deployable, native and literature arms
with separated intervals; never significantly worse than any baseline in any of 18 scenarios (its own shared-picker variant
aside); 0 false-exclusion episodes in controls; probe load ≤ 1.19 %. Exploratory stress family: better than per-class
Peak-EWMA in 18 of 32 scenarios, worse in 8, with a higher worst-case regret (3.30 vs 1.89) set by picker outages.

Research contribution (B): novelty low–moderate, mathematics moderate, attribution and multi-gateway contribution good
(simulation), systems engineering and real-world evidence not yet, reproducibility strong, publication readiness
workshop-level (`14` §5).

## 5. Where to go next

Month 1: run P01–P05 of `ai-workflow-rules.md` on a Docker machine, then the integration spike (P16–P17) — the single most
informative real experiment. Keep `PREREG5` results immutable; write PREREG-R before any real confirmatory run.
