# 12 — AI/ML decision

**Decision: no machine-learning model in the GrayBench core. ML is not a deliverable.** The core stays deterministic,
transparent statistical inference (robust two-way decomposition, empirical-Bayes shrinkage, one-sided confidence bounds,
fixed hysteresis) — because that is what the evidence supports, not to avoid ML for its own sake.

## 1. What was tested (immutable earlier evidence)

| Approach | Where | Result |
|---|---|---|
| Quantile GBDT service-time predictor (GRIP-2) | earlier research package | +19 % worse than GRIP-3's deterministic estimator |
| Linear predictor | same | +10.5 % worse |
| Telemetry-driven predictors (CPU/DB/cache pressure) | same | no gain over deterministic evidence; scrape delay made them worse |

## 2. What the new work adds (PREREG5 phases)

The new experiments located where the remaining loss actually is, using an **oracle-evidence** arm (the same actuator fed
with the true latent fault multipliers — a headroom reference, not deployable). See `08_BENCHMARK_AND_RESULTS.md` §3 for the
measured headroom. The remaining gap between C3-CG2 and the oracle comes from **detection delay** (a fault must first be
observed in completed requests and pass a confidence bound) and **sampling noise at low per-cell receipt rates** (EST-1,
`05_MATHEMATICAL_MODEL.md` §6). Neither is a prediction problem that a learned model would solve better:

- **Detection delay** is bounded by physics: evidence of an 8× slower request exists only once that request completes (or
  is overdue). A model cannot see the slowdown earlier; it can only lower the evidence threshold, which raises false
  exclusions — a trade-off the confidence bound already makes explicitly and auditable.
- **Sparse cells** need more samples, not a better function class. Pooling evidence across gateways (C3-CG2) multiplies the
  effective sample rate by the number of gateways; this gave a much larger gain than any predictor did.
- **Service-time baselines** per (class, size) are well fitted by a log-linear model with robust trimming (calibration);
  the residual is dominated by irreducible per-request noise (σ ≈ 0.25–0.35 in log space) and stragglers.

## 3. When ML would be reconsidered (pre-declared, not planned)

Only if the real testbed shows (a) class service times that are strongly non-log-linear in request features that the gateway
can see (payload size, query parameters), **and** (b) the deterministic calibration leaves residual structure that costs
≥ 10 % np99 in validation. Then a small, offline-trained, fixed (not online-learning) regression of the healthy baseline could
be compared against the log-linear calibration on unseen workloads, using the same paired, pre-registered protocol. If it does
not improve routing decisions in confirmatory runs, it is excluded.

## 4. Where AI tooling is used

Coding assistants (Copilot/Claude) may help write code under `ai-workflow-rules.md`; they are not part of the system and
their output is verified by tests and golden parity. The project should not be described as "AI-based" or "ML-based".
