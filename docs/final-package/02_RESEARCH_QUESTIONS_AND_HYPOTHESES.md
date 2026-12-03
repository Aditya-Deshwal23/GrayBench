# 02 — Research questions and hypotheses

## 1. Research questions

**RQ1 (primary).** Under request-class-specific gray failures in a multi-gateway, shared-capacity Envoy Gateway deployment,
does a class-aware self-healing picker achieve lower worst-case regret on affected-class tail latency than every
configuration a team can deploy today, without harming unaffected classes or non-attributable regimes?

**RQ2 (multi-gateway).** What state must gateway replicas share for attribution and load estimation to stay correct when
their traffic shares are unequal or change — and can that be done without a coordinator or a shared in-path failure domain?

**RQ3 (attribution limits).** Which slowdowns are detectable and attributable from per-request service-time evidence, as a
function of per-cell receipt rate, noise, fault size and the fraction of pods affected?

**RQ4 (realism).** Do real single-pod resource faults on Kubernetes produce class-specific degradation, and does the simulator
rank policies like the real testbed?

**RQ5 (safety).** Can the picker fail open, resist forged/lying feedback and bound its own capacity cost (exclusions, probes)?

## 2. Hypotheses tested in this phase (PREREG5, simulation, confirmatory seeds 72000–72029)

| ID | Hypothesis | Falsified if | Result |
|---|---|---|---|
| H1 | C3-CG2 cuts affected-class p99/SLO vs C3-CG v1 by ≥ 20 % in multi-gateway class-fault scenarios | < 6 of 7 scenarios with ≤ −20 % and Holm p < 0.05 | **supported** 7/7 (−20 % to −52 %) |
| H2 | C3-CG2 is non-inferior to v1 (+5 %) everywhere | any Holm-adjusted non-inferiority p ≥ 0.05 | **supported** (worst upper bound +2.1 %) |
| H3 | worst-case regret below every EG-deployable configuration and per-class Peak-EWMA, separated intervals | any interval overlap | **supported** (1.10 vs ≥ 2.45) |
| H4 | same vs C3, class-conditioned C3 and Prequal-style approximations | any overlap | **supported** (vs ≥ 2.42) |
| H5 | never worse than EG least-request by > 5 % | any CI upper bound ≥ +5 % | **supported** (worst +1.0 % [−0.3, +2.3]) |
| H6 | safety bounds hold (false exclusions ≤ 0.1/run in controls; I3; probe ≤ 1.6 %) | any violation | **supported** (0.000; 0.40; 1.19 %) |
| H7 | (reported) vs tuned per-class Peak-EWMA in 12 fault scenarios | — | 8 better, 0 worse, 4 inconclusive |
| H8 | (reported) shared picker vs per-gateway | — | shared better in 4, worse in 0 |
| H9 | each retained component shows a measured benefit | ablation not worse anywhere | 5 of 6 components measured; the I6 detection rule retained on safety grounds only |

Scope limit: these hypotheses are about a **stylised simulator**. They say nothing yet about Envoy, real contention or
customers. They make the real-system hypotheses below worth testing; they do not replace them.

## 3. Hypotheses for the real testbed (PREREG-R, to be frozen in month 15 with fresh seeds)

| ID | Hypothesis | Falsification criterion |
|---|---|---|
| H-R1 | real single-pod faults are class-specific | < 3 of 5 fault types give affected-class p99 ≥ 2× baseline with every other class ≤ 1.25× |
| H-R2 | C3-CG2 worst-case regret < every EG-deployable configuration (LeastRequest, BackendUtilization with genuine per-class ORCA metrics, outlier detection) and per-class Peak-EWMA, separated 95 % bootstrap intervals | overlap or reversal |
| H-R3 | never worse than EG LeastRequest by > 5 % in any regime | any CI upper bound > +5 % |
| H-R4 | worst-case regret < Prequal-style strategy | reported either way (approximation) |
| H-R5 | added p99 ≤ 2 ms at 1 000 req/s per gateway; killing the picker adds 0 errors | either bound violated |
| H-R6 | simulator ranks arms like the testbed (Spearman ρ ≥ 0.7 per regime) | ρ < 0.7 in ≥ 3 regimes → simulator claims withdrawn |
| H-R7 | per-gateway mode with evidence exchange within 5 % of the shared picker's regret | > 5 % worse |
| H-R8 | share estimates within ±0.05 of true gateway shares under unequal and changing shares | larger error after 10 s |

## 4. Success and kill criteria

| Gate | Success | Kill / re-scope |
|---|---|---|
| G-A (month 3) | ≥ 5 of 8 interviewees recognise the problem | drop product framing; study continues |
| G-B0 (month 3) | H-R1 + A/A pass | re-scope to "when do class-specific gray failures arise on Kubernetes?" |
| G-C0 (month 5) | endpoint echo ≥ 99.9 %, fail-open 0 errors, 0 forged dispatches, ≤ 2 ms | standalone Envoy (P3); no deployability claims |
| G-P (month 12) | safety holds and ≥ 20 % exploratory gain vs LeastRequest | stop C3-CG2 development; study continues with native and Prequal-style arms |
| G-B2 (month 18) | H-R2, H-R3, H-R5 pass | negative-result paper + static configuration recommendation (still a valid outcome) |

The project succeeds as research whether C3-CG2 wins or loses on the real testbed: the deliverable is a trustworthy,
reproducible answer.
