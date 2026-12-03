<!-- Append this block, unchanged, to the END of project-overview.md. -->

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
