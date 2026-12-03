# 07 — Experimental protocol

Two programmes share one statistical method: **(A) the simulation programme** (executed in this phase, PREREG5) and **(B) the
real-testbed programme** (specified here, not executed — no Docker daemon, Kubernetes or Envoy was available).

## 1. Workloads

| Pattern | Simulation (executed) | Real testbed (planned) |
|---|---|---|
| Open-loop Poisson | yes, 200 req/s over 5 pods × 4 slots (≈ 45 % utilisation) | loadgen, open loop, seed-deterministic schedule |
| Class mix / heterogeneous cost | 6 classes: read_hot 38 % (12 ms), list 24 % (35 ms), search 12 % (70 ms), write 14 % (28 ms), complex 10 % (140 ms), export 2 % (260 ms); SLO 100–1 500 ms; log-normal size ⇒ size-dependent cost | 4 families on real resources (cache, Postgres pool, CPU, dependency) |
| Burst ×2 for 25 s (80/20 gateways) | burst2u | yes |
| Step growth ×1.5 | grow4u | yes |
| Near saturation (≈ 68 %) / low traffic (50 req/s) | hot4u / low4u | yes |
| Capacity drop (4 → 3 slots per pod) | capdrop2 | CPU limit change |
| Class-mix drift | drift4u (list share 24 → 45 %) | yes |
| Heavy tails (size σ 1.0, 2 % stragglers ×8) | heavy4u | yes |
| Unseen class | (v1 study) | yes |
| Bypass traffic (30 % through a native gateway) | bypass2 | a gateway without the picker |

## 2. Faults

Simulation fault kinds: **cell** (one pod × one class, multiplier 1 + σ), **replica** (one pod, all classes), **class** (all
pods, one class), **fleet** (everything), **resource** (one pod or all pods; each class slowed in proportion to its usage of
cpu/db/cache/ext). Window 40–75 s of a 100 s run; ramp 0.3 s unless stated.

| Real fault (faultd) | Simulator analogue | Scenarios |
|---|---|---|
| F-CPU (burner goroutines) | resource 0 (cpu), σ 4 → search ×3.8, complex ×2.8, others ×1.8–2.2 | cpu4u |
| F-POOL (held DB connections) | resource 1 (db), σ 4 → write ×4, list ×3.4, complex ×3, export ×2.6 | pool2; dbshared2 (all pods: negative control) |
| F-LOCK (export mutex duty cycle) | cell fault on export ×6 | lock4u |
| F-DEP (Toxiproxy latency) | resource 3 (ext), σ 8 → export ×4.2 | dep4u |
| F-CACHE (cache disabled) | resource 2 (cache), σ 4 → read ×3.4, search ×2.2 | cache4u |
| F-MEM (memory pressure) | replica ×2 | mem4u |
| abrupt / gradual / intermittent / migrating | cell ×8 abrupt; 20 s ramp; 4 s on/4 s off; moves pod every 12 s | cell*, grad4u, inter4u, migr4u |
| severity | ×2 (mild2, mild4u), ×3 (x3_4u), ×6 (rare4u on 2 % class), ×8 | — |
| two pods / two classes / majority | two4u (2 of 5 pods), multi4u (1 pod, 2 classes), major2 (3 of 5 pods: must NOT act) | — |
| fleet-wide / class-wide | fleet2, classw2 (negative controls) | — |
| picker crash / 50 % picker errors / gateway–picker partition | crash2, flaky2, part2 | kill/stall picker, NetworkPolicy |
| evidence exchange down / 20 % receipt loss / 2 s receipt delay | busdown4u, loss4u, delay4u | — |
| spoofed fast receipts from the faulty pod | spoof2 | malformed/forged header suite |
| pod restart (epoch change) / gateway restart / gateway loss | restart2, gwrst4u, gwloss4 | kubectl delete pod / Envoy rollout |

## 3. Topologies

Gateways: 1, 2, 3 (one native), 4 equal, 4 unequal (55/25/15/5, 70/10/10/10, shift 55/25/15/5 → 5/15/25/55), 8 and 16 (Zipf
shares). Pods: 3, 5, 10, 30 (arrival rate scaled to keep ≈ 45 % utilisation). Classes: 6 in the simulator (+1 unseen); 4 on
the testbed; K up to 50 and R up to 1 000 only in the decision-cost microbenchmark (`10_SCALABILITY_AND_DEPLOYMENT_DESIGN.md`).

## 4. Seeds and phases (PREREG5)

| Phase | Seeds | Use |
|---|---|---|
| unit tests | 69000–69099 | invariants and mechanism tests |
| development | 70000–70007 | design iteration (exploratory only) |
| validation | 71000–71011 | equal-budget tuning and selection |
| confirmatory | 72000–72029 | frozen arms, 30 paired seeds, PRIMARY family |
| stress | 73000–73019 | exploratory robustness family |
| estimator benchmark | 74000+ | EST-1 |
| PREREG3 set A / PREREG4 set B | 50000–50015 / 60000–60015 | immutable history, not re-run except bit-for-bit checks |

Common random numbers: arrivals, classes, sizes, noise, fault placement and telemetry are pure functions of (seed, scenario),
identical across arms. A run is keyed by (phase, scenario, arm, seed); runners are resumable; failed runs are kept with status.

## 5. Baselines

Simulation arms: rr, lor (EG default), envoy_od (per-class least-request + error-based outlier ejection), orca_cls (model of
Envoy CSWRR with per-class utilisation — approximation), peakpc (per-class Peak-EWMA, contrib), c3 (C3 ranking without rate
control — approximation), c3cls (class-conditioned C3), prequal (Prequal-style HCL with free exact probes — optimistic
approximation), c3cg_v1 (frozen), c3cg2_pg / c3cg2_sh (this work), six ablations, oracle_ev (headroom only). Each tunable
arm had one parameter with three settings on validation (equal budget).

Real-testbed arms (planned; each must be verified on the pinned versions): EG LeastRequest; EG BackendUtilization with
per-class ORCA named metrics (`endpoint-load-metrics` header); EG passive health checks (outlier detection); per-class
Peak-EWMA via the Envoy contrib image or a documented standalone-Envoy fallback; C3-CG v1 and C3-CG2 through the picker;
Prequal-style strategy (approximation, labelled). Cloud load balancers (ALB, GCP, Cloudflare, Azure AGC) get a capability
comparison only — no end-to-end performance claims across incomparable environments.

## 6. Metrics

| Metric | Definition | Sim | Real |
|---|---|---|---|
| np99_aff (primary), P50/P95/P99/P99.9 affected and unaffected | percentiles of latency/SLO in the fault window; failures at timeout | ✓ (p99; others from raw logs) | ✓ |
| good_aff / good_unaff, SLO violations | share ≤ SLO and success | ✓ | ✓ |
| time to detect / steer / restore | ttd_s (share < 50 % fair for the window), rec_s (≥ 80 % after fault end) | ✓ | ✓ |
| false exclusions, missed faults | decisions on cells with true multiplier ≤ 1.4 (episodes per pod × class × 10 s); fault scenarios without any exclusion | ✓ | ✓ (faultd log as ground truth) |
| collateral impact | collat_frac (unaffected classes diverted from the faulty pod), np99_unaff | ✓ | ✓ |
| worst-case regret | max over declared family of mean / best mean | ✓ | ✓ |
| probe overhead | probe slot-seconds ÷ fleet slot capacity | ✓ | ✓ |
| errors and timeouts, fallback correctness | fail_pct; fail-open routed share | ✓ | ✓ |
| picker overhead, CPU, memory, telemetry bandwidth | added p50/p99; CPU per 1 000 req/s; header bytes | microbenchmark only | ✓ |

## 7. Statistics

Per-seed paired log ratios; mean with Student-t 95 % interval (df = n − 1), back-transformed; two-sided p; Holm–Bonferroni
within each hypothesis family; non-inferiority by one-sided t against +5 %; worst-case regret with 2 000-resample paired
bootstrap over seeds. Reported for every metric family: mean, median, sd, interval, effect size (Cohen's d_z on log ratios),
test, n, failed runs, exact configuration (hash), pre-registered or exploratory. A/A control: two identical arms must not
differ (required again on the real testbed before any comparison). Power: n = 30 detects ≈ 8 % effects at sd_log 0.10 and
≈ 25 % at sd_log 0.30 (α/18, 80 % power); the noisiest fault scenarios (cell4e, cell8z, inter4u) would need > 100 seeds to
detect 10 % effects — such comparisons are reported as inconclusive, never as "no difference".

## 8. Pre-registration requirements (both programmes)

1. Write the prereg (hypotheses, thresholds, families, arms, grids, seeds, decision and kill rules) before validation.
2. SHA-256-stamp it with every code and parameter file it depends on.
3. Tune and select on validation seeds only; equal budgets; disclose design iteration.
4. FREEZE manifest (code, parameters, chosen settings, analysis script) before the first confirmatory run.
5. Confirmatory runs refuse to start if any frozen hash differs; results sealed until the run set completes.
6. Deviations are logged with reasons; thresholds never change after confirmatory data are opened.

## 9. Real-testbed protocol (planned)

Gate B0 (fault realism + A/A) → Gate C0 (integration: endpoint echo ≥ 99.9 % of 10 000 requests, 0 forged dispatches in
1 000 attempts, 0 added non-2xx on picker kill, added p99 ≤ 2 ms at 1 000 req/s per gateway) → native baselines verified →
picker shadow/canary/enforce on validation seeds → PREREG-R + FREEZE (its scenario set must include a picker-replica kill
during a class fault and a one-gateway topology, the two weaknesses the simulated stress family exposed — D-020) →
≥ 20 paired seeds × all scenarios × all arms →
analysis → simulator validity (Spearman ρ of arm ranks per regime, H6 of the original prereg). Details and gates:
`15_TWO_YEAR_IPD_ROADMAP.md`.
