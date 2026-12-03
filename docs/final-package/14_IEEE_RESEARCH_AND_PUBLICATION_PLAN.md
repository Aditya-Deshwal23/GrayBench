# 14 — Research and publication plan

## 1. Defensible contributions (as of this phase)

1. **An empirical study design and open benchmark** for request-class gray failures behind multiple gateways: 18 pre-declared
   regret scenarios + 32 stress scenarios, paired seeds, pre-registration and freeze tooling, Holm-controlled hypotheses.
2. **A diagnosis of why gateway-local evidence fails with multiple gateways**: partitioned evidence, biased G·local
   concurrency compensation, a wrong occupancy guard and a per-gateway probe budget — each measured by ablation.
3. **C3-CG2**, a deterministic class-aware picker that pools backend-measured evidence across gateways, estimates remote load
   with share-aware compensation, and keeps C3-CG's attribution and capacity guards; in simulation it has the lowest
   worst-case regret with separated intervals against every deployable, native and literature-approximation arm.
4. **A detectability boundary** for peer-relative per-cell attribution (minimum detectable slowdown vs per-cell receipt rate),
   with an estimator benchmark.
5. (Planned) **real-contention evidence** on Envoy Gateway with real resource faults — the contribution a systems venue will
   weigh most, and the one that does not exist yet.

Not claimable: a new load-balancing paradigm; first class-aware load balancing; superiority over the real Prequal, real ORCA
or production systems; production readiness.

## 2. Draft abstract (simulation-stage; to be rewritten after the real study)

> Multi-tenant APIs on Kubernetes often sit behind several Envoy-based gateway replicas sharing the same backend pods. A pod
> can become several times slower for one endpoint family while passing health checks; error-based outlier detection never
> fires and per-route latency-aware balancing reacts per gateway on partial data. We study class-aware self-healing load
> balancing for such request-class gray failures. We show that gateway-local evidence and C3-style concurrency compensation
> become biased when gateway traffic shares are unequal, and present C3-CG2, which pools per-request backend service-time
> receipts across gateways, estimates remote load from each gateway's share of a pod's admissions, attributes slowdowns per
> (pod, class) with a peer-relative bound and a shared-failure guard, and excludes only the affected class under capacity
> guards. In a pre-registered simulation study (30 paired seeds, 18 scenarios, 9 720 confirmatory runs) C3-CG2's worst-case
> regret was 1.10 [1.07, 1.20] versus 2.45 for tuned per-class Peak-EWMA, 2.42 for an optimistic Prequal-style approximation
> and 3.93 for Envoy Gateway's default least-request, it was never significantly worse than any baseline in any confirmatory scenario, and
> it cut affected-class p99 by 20–52 % relative to its predecessor in multi-gateway faults. In an exploratory stress family
> it lost to per-class Peak-EWMA when the picker failed, in short or moving faults and with a single gateway. We release the
> benchmark and testbed and report [real-testbed results pending].

## 3. Suggested paper structure (8–12 pages)

1. Introduction (problem, why existing mechanisms miss it, contributions).
2. Background: gray/fail-slow failures; Envoy/EG load balancing; ORCA; C3; Prequal; per-route latency LB.
3. Problem model and metrics (cells, regimes, worst-case regret, attribution limits).
4. Why gateway-local evidence fails with multiple gateways (D-MG1…4 with derivations).
5. C3-CG2 design (evidence pooling, share-aware load, attribution, guards, recovery, fail-open).
6. Detectability analysis (EST-1).
7. Testbed and methodology (real faults, pre-registration, paired seeds).
8. Results: simulation (this phase) + real testbed (months 16–18); ablations; overhead; failure tests.
9. Limitations and threats to validity (stylised simulator, approximations, single-author scenario design, picker outages).
10. Related work (`03`).

## 4. Potential venues (check current calls for papers; none verified for 2027 dates)

| Tier | Examples | Fit | Requirement |
|---|---|---|---|
| Student / workshop | ACM Student Research Competitions at systems conferences; cloud/performance workshops (e.g. HotCloudPerf-type); IEEE conference workshops on cloud reliability | good for the simulation-stage results and the benchmark | honest simulation framing |
| Mid-tier conferences | IEEE CLOUD, IEEE IC2E, IEEE/IFIP CNSM or NOMS, ACM/SPEC ICPE, IEEE CCGrid | good once the real study exists | real-contention evidence, artifact |
| Journals | IEEE Access, IEEE Transactions on Network and Service Management, Journal of Systems and Software, Future Generation Computer Systems | good for the full study | complete evaluation, reproducibility |
| Top systems venues | NSDI, ATC, EuroSys, SoCC | stretch | production-scale or very strong real evidence; novelty beyond a combination |

## 5. Research contribution scorecard (B) — honest

| Dimension | Rating now | Why | What would raise it |
|---|---|---|---|
| Novelty | low–moderate | a combination of known mechanisms; share-aware compensation possibly new but unsearched | forward-citation search; a crisp theorem or bound |
| Mathematical contribution | moderate | bias derivation for multi-gateway compensation; detectability boundary; fleet probe bound | formal analysis of the linear vs cubic ranking under staleness |
| Fault-attribution quality | good (sim) | 0 false-exclusion episodes in controls; 0.044/run over fault scenarios, all in intermittent faults; 0.011/run in the stress family (v1 0.756) | real-fault validation (G-B0) |
| Multi-gateway contribution | good (sim) | the main measured effect (ablation: removing exchange 1.10 → 1.76) | real 2–4 replica testbed |
| Systems engineering | low so far | no picker on Envoy yet; decision arithmetic measured in Go (13.7 µs per request at 1 000 pods with full ranking, < 1 µs with d = 4); picker outages are the largest simulated weakness | Gate C0, overhead numbers, picker HA |
| Real-world evidence | **none** | nothing ran on Envoy/Kubernetes; no customer interviews | G-B0, G-C0, G-B2, G-A |
| Reproducibility | strong | hashes, freeze manifests, bit-for-bit cells, scripts regenerate every table | fresh-clone reproduction on a second machine |
| Practical value | plausible | assessment offering needs no runtime component | customer interviews |
| Publication readiness | workshop-ready (simulation); not conference-ready | lacks real evidence | months 16–18 |

## 6. Missing evidence before any conference submission

Real fault realism (H-R1); integration and overhead (H-R5); genuine ORCA per-class arm and contrib Peak-EWMA on the real
data plane; real confirmatory study (H-R2/H-R3); simulator validity (H-R6); second application; systematic IEEE/ACM and
forward-citation search; IP decision before public release (`11`).
