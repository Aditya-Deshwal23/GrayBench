# GrayBench — final research specification and evaluation package

Produced 29 Nov 2026 for the two-year IPD project. **Verdict: SELECT WITH CONDITIONS** (`00_GRAYBENCH_FINAL_DECISION.md`).

## Where to start

1. `00_GRAYBENCH_FINAL_DECISION.md` — decision, what changed, answers to the 15 questions, verdict.
2. `08_BENCHMARK_AND_RESULTS.md` — every executed benchmark with intervals (simulation and unit tests only).
3. `04_FINAL_ALGORITHM_DESIGN.md` and `05_MATHEMATICAL_MODEL.md` — the selected algorithm and its mathematics.
4. `15_TWO_YEAR_IPD_ROADMAP.md` — what to do next, month by month, with stop/go gates.

## Index

| File | Contents |
|---|---|
| `00_GRAYBENCH_FINAL_DECISION.md` | final direction, kept/changed/rejected, 15 answers, verdict |
| `01_PROJECT_CHARTER.md` | problem, target environment, objectives, scope, definitions |
| `02_RESEARCH_QUESTIONS_AND_HYPOTHESES.md` | RQs, PREREG5 hypotheses with results, real-testbed hypotheses, success/kill criteria |
| `03_PRIOR_ART_AND_COMPETITOR_MATRIX.md` | 14 products and 13 research systems, novelty ledger, sources |
| `04_FINAL_ALGORITHM_DESIGN.md` | C3-CG2: inputs, state, outputs, parameters, pseudocode, variants |
| `05_MATHEMATICAL_MODEL.md` | equations, multi-gateway bias derivation, detectability boundary, probe bound, hysteresis, counterexamples |
| `06_FINAL_SYSTEM_ARCHITECTURE.md` | request flow, picker internals, receipt v2, state scopes, failure boundaries, recovery (Mermaid) |
| `07_EXPERIMENTAL_PROTOCOL.md` | workloads, faults, scenarios, seeds, baselines, metrics, statistics, pre-registration |
| `08_BENCHMARK_AND_RESULTS.md` | data volume, regret, per-scenario tables, hypotheses, ablations, secondary metrics, stress, EST-1 |
| `09_FAILURE_AND_RISK_ANALYSIS.md` | invariants I1–I12, failure modes, security, integration and research risks |
| `10_SCALABILITY_AND_DEPLOYMENT_DESIGN.md` | cluster-local architecture, tenants, HA, overhead, Go decision-cost benchmark, limits |
| `11_IP_AND_PATENT_SCREENING.md` | candidate distinctions, closest patents, Indian CRI/Section 31 points, questions for an agent |
| `12_AI_ML_DECISION.md` | why no ML in the core; when it would be reconsidered |
| `13_SERVICE_AND_PRODUCT_SCOPE.md` | assessment → benchmark platform → runtime picker; unverified assumptions |
| `14_IEEE_RESEARCH_AND_PUBLICATION_PLAN.md` | contributions, draft abstract, structure, venues, contribution scorecard |
| `15_TWO_YEAR_IPD_ROADMAP.md` | 24-month plan with gates |
| `16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md` | decisions D-001…D-020, deviations X1–X12, unresolved questions |
| `results/` | `gate5_eval.json`, `tuned5.json`, `benchmark_summary.json`, tables (CSV and generated Markdown), figures |
| `experiments_v2/` | the study's code, pre-registration, stamps, raw per-run CSVs, Go microbenchmark |

## Final selected algorithm

**C3-CG2, per-gateway mode, queue exponent 1**: pooled per-request backend receipts across gateways; share-aware outstanding
estimate; pod-reported occupancy guard; peer-relative per-(pod × class) bound (z 1.645, ln 1.5, 2 fresh ticks) with
shared-failure and capacity guards; class-scoped exclusion with staged recovery; probes only for excluded cells within one
1.5 % fleet budget; receipt plausibility bound; pod-epoch reset; censoring; fail-open.

## Headline results (simulation only)

- **Confirmatory, pre-registered (30 paired seeds, 18 scenarios):** worst-case regret **1.10 [1.07, 1.20]** vs 2.45 for tuned
  per-class Peak-EWMA, 2.42 for a Prequal-style approximation, 2.09 for C3-CG v1 and 3.93 for Envoy Gateway's least-request;
  all six hypotheses pass; 0 false-exclusion episodes in the six control scenarios.
- **Exploratory stress family (32 scenarios, 20 seeds):** better than per-class Peak-EWMA in 18, worse in 8 (picker outages,
  evidence-exchange outage or delay, short or moving faults, one gateway); stress worst-case regret 3.30 vs Peak-EWMA's 1.89.
- **Decision arithmetic (Go microbenchmark):** 0.41 µs per request at 30 pods; 75 µs per 500 ms tick at 30 pods × 20 classes.

## What was actually tested

| Item | Evidence level |
|---|---|
| Reproduction of all stored earlier evidence (identical) | Unit-/Simulator-tested |
| PREREG5 confirmatory study: 18 arms × 18 scenarios × 30 paired seeds (9 720 runs, 158.6 M simulated requests, 0 failed) — all six pre-registered hypotheses passed | Simulator-tested |
| Stress family (32 scenarios × 8 arms × 20 seeds; 0 failed), development and validation phases, EST-1 estimator benchmark | Simulator-tested (exploratory where stated) |
| Parity, invariant and mechanism tests (11) | Unit-tested |
| Decision-cost microbenchmark of the core in Go | Unit-tested / benchmark |
| Current product and paper facts | Source-inspected (official docs, papers) |

## What remains untested

Envoy, Envoy Gateway, Kubernetes, ext_proc, InferencePool/Endpoint Override integration, override_host, the receipt
middleware, real resource faults, real ORCA per-class metrics, contrib Peak-EWMA on Envoy Gateway, picker overhead, picker HA,
a second real application, customer need (no interviews held or invented), patent searches in patent databases,
systematic IEEE/ACM and forward-citation searches. The sandbox had no Docker daemon or cluster, and package downloads were
blocked.

## Missing or inaccessible inputs

The team repository's code (only its README had been readable earlier); any Git history; the original project-selection
directive as a separate file (its requirements appear inside the attached directive); the earlier GRIP/CAPS packages
(referenced by the evidence package, not attached). Nothing was inferred about their contents.
