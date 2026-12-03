# 05 — Mathematical model of C3-CG2

Notation: pods b = 1..R, classes k = 1..K, gateways g = 1..G, slots per pod C. Logs are natural. All durations are differences
of one clock (pod-side for receipts, picker-side for picker-observed latency). Equations marked **[v1]** are unchanged from
the frozen design; **[v2]** are new or changed in this phase. Everything here is exercised in simulation and unit tests only.

## 1. Service-time model and residuals [v1]

For a request of class k with size x served by pod b: S = base_k(x) · u_b · m_bk(t) · ε, with healthy pod speed u_b, latent
fault multiplier m_bk ≥ 1 and noise ε (log-normal with class scale σ_k ≈ 0.25–0.35, plus rare stragglers). Offline calibration
on healthy data (three rounds of 3-MAD trimming) gives log base_k(x) ≈ a_k + b_k log x, a residual variance s²_k and a static
pod offset α⁰_b. Each valid receipt contributes the clipped residual

  r = clip( log max(S, 0.5 ms) − (a_k + b_k log x) − α⁰_b , −1.2, +2.5 ),  so that E[r | healthy] ≈ 0 and E[r | fault] ≈ log m_bk.

**[v2] plausibility bound.** With picker-observed latency L (dispatch → response, picker clock) and reported admission wait w,
the service duration used is S_eff = max(S_rep, L − w − δ) with δ the network/processing slack (0 in the simulator). An honest
pod has S_rep ≈ L − w − δ, so nothing changes; a pod that under-reports S cannot appear faster than the picker observed it.
**[v2] censoring.** A request that expires before service contributes r = +2.5 (the clip maximum) for its cell.

## 2. Cell statistics, robust backbone and shrinkage [v1]

Exponentially decayed sufficient statistics with time constant τ = 4 s: W_bk ← W_bk e^{−Δt/τ} + 1, M_bk ← M_bk e^{−Δt/τ} + r;
cell mean m_bk = M_bk / W_bk. With a stationary receipt rate λ_bk (per second) the expected weight is W ≈ λ_bk τ.

Two-way robust decomposition (cells with W ≥ 3, weights min(W, 10), needs ≥ 3 cells):
β_k = wmedian_b m_bk (class-wide effect), α_b = wmedian_k (m_bk − β_k) (pod-wide effect), γ_bk = m_bk − β_k − α_b.
Empirical-Bayes shrinkage with prior variance τ²_γ = 0.36: v = s²_k / W_bk, θ = τ²_γ / (τ²_γ + v),
μ_bk = β_k + α_b + θ γ_bk, V_bk = τ²_γ v / (τ²_γ + v); cells without data: μ = β_k + α_b, V = τ²_γ.

## 3. Attribution [v1 test, v2 freshness rule]

peer_k = median_b μ_bk;  lb_bk = μ_bk − peer_k − z √V_bk;  ub_bk = μ_bk − peer_k + z √V_bk;  z = 1.645.
A cell is **accused** on a tick if lb_bk > ln 1.5. **[v2] I6:** a tick advances the cell's counter only if a new receipt for
that cell arrived since the previous tick; a tick with lb ≤ ln 1.5 resets it; exclusion after **2** counted ticks (v1: 3
ticks, freshness not required). Guards (unchanged): accused_k < ⌈R/2⌉ (shared-failure guard), excluded_k < ⌊R/2⌋,
not util_high.

What the test can and cannot attribute:
- **Fleet-wide** slowdown shifts every μ_bk equally → μ − peer ≈ 0 → no accusation (detectable from β/α against calibration,
  not attributable — and steering cannot help).
- **Class-wide** slowdown (all pods, one class) is absorbed by β_k → no accusation.
- **Majority** slowdown (≥ ⌈R/2⌉ pods for class k) moves the median → no accusation. *Without a healthy reference half,
  attribution is impossible by construction.* Ranking still prefers the healthier pods through μ.
- **Pod-wide** slowdown (one pod, all classes, e.g. CPU) enters through α_b, which is part of μ_bk − peer_k → the pod is
  accused for every class that crosses the bound (acts as replica ejection, bounded by the guards).
- **Two-class fault on one pod**: each class tested separately; both can be excluded.

## 4. Detectability boundary (new characterisation)

Ignoring shrinkage (θ ≈ 1 when W is moderate) and peer noise, a cell with slowdown f is accused on a tick when
log f − z s_k / √W > ln 1.5. With W ≈ λ_bk τ, the **minimum detectable slowdown** at per-cell receipt rate λ is approximately

  f_min(λ) ≈ 1.5 · exp( z s_k / √(λ τ) ).

With s_k = 0.35, z = 1.645, τ = 4 s: f_min ≈ 2.67 at 0.25 receipts/s, 2.31 at 0.5, 2.00 at 1, 1.84 at 2, 1.71 at 5, 1.64 at
10. Faults below 1.5× are never acted on by design. Because the test is repeated every tick, the probability of detection
within a window exceeds the single-tick value; EST-1 (synthetic receipt streams through the frozen estimator, 6 930 rule-runs)
measured, for the selected rule (z = 1.645, 2 fresh ticks): detection within 60 s of a 2× fault 0.12 / 0.44 / 0.92 / 1.00 at
0.25 / 0.5 / 1 / ≥ 2 receipts per second per cell; of a 3× fault 0.72 at 0.25/s and 1.00 from 0.5/s; of an 8× fault 1.00
everywhere (median delay 14.5 s at 0.25/s, 2.0–3.5 s at ≥ 1/s); and **zero** false accusations in 40 healthy cell-hours,
versus 0.1 per cell-hour for the v1 rule (stale evidence counted) and 0.3 for a 1-tick rule. Receipt loss p multiplies the
effective rate by (1 − p); pooling evidence across G gateways multiplies a gateway's effective rate by ~1/share — the main
reason v2 detects faults that low-share gateways in v1 never saw.

## 5. Multi-gateway load estimation [v2]

Let o_{g,b} be gateway g's outstanding requests at pod b, O_b = Σ_g o_{g,b}. **[v1]** C3 compensation: Ô_b = G · o_{g,b}.
If g's requests are a thinning of b's admissions with share s_{g,b}, then by Little's law (same sojourn at the same pod)
E[o_{g,b}] = s_{g,b} E[O_b], so E[G · o_{g,b}] = G s_{g,b} E[O_b]: **biased by the factor G s_{g,b}** — ×2.2 for a 55 % gateway
of four, ×0.2 for a 5 % gateway, which then sees a queued, slow pod as idle.

**[v2] share-aware estimator.** Each receipt from pod b carries its cumulative admission counter A_b. Between consecutive
receipts from b, gateway g counts its own dispatches to b, Δown_{g,b}, and updates ŝ_{g,b} ← ŝ + 0.3 (Δown_{g,b} / ΔA_b − ŝ)
(only when ΔA_b ≥ 8). Then Ô_b = o_{g,b} / max(ŝ_{g,b}, 0.02). Given ŝ = s, the estimator is unbiased; its variance is
≈ E[O_b] / s for Poisson-like o, so small gateways see a noisier but correctly centred load signal. Equal shares reduce it to
C3's os·n. **Shared picker mode:** Ô_b = O_b exactly (for picker-routed traffic; bypass traffic is only visible through q̄_b).

**[v2] occupancy.** occ = EWMA( Σ_b I_b / (C R) ) with I_b the pod-reported in-flight count at its last receipt;
λ_total = λ_g / ŝ_g; util_model = λ_total · E[S] · e^{max(0, glob)} / (C R); util_high = max(util_model, occ) > 0.7.
(v1 used local in-flight × G and the local arrival rate.)

## 6. Ranking [v1 form, v2 exponent]

For a request of class k and size x: ŝ_b = exp(a_k + b_k log x + α⁰_b + μ_bk + s²_k/2) (log-normal mean), q̂_b = 1 + Ô_b + q̄_b
(q̄_b = EWMA of reported queue length), ψ_b = w̄_b + q̂_b^x · ŝ_b over non-excluded candidates (STAGE cells with probability
0.25); argmin, seeded tie-break. C3 uses x = 3 to discourage herding when each client sees only its own load. With x = 1,
ψ is an expected-completion estimate (admission wait + work ahead + own service). **The exponent is tuned on validation**;
dev runs favoured x ∈ {1, 2} once Ô_b is unbiased (results in `08_BENCHMARK_AND_RESULTS.md`).

Why exclusion is still needed: with x = 3 an idle pod that is 8× slower for the class scores better than a busy healthy pod
(worked example in `architecture.md` §6.8: ψ_B = 802 vs ψ_A = 2 958). With x = 1 the same example gives ψ_B ≈ 662 vs
ψ_A ≈ 259 — ranking alone avoids B, but a p99 metric is driven by the occasional request that still lands on B; exclusion
makes that probability zero for the class.

## 7. Probes and the fleet budget [v2]

Tokens accrue only for EXCLUDED/STAGE cells (∝ V_bk, 3 % of arrivals, cap 3); a probe mirrors a live idempotent request.
One fleet bucket B (cap 1 slot-second) refills at ρ C R slot-seconds per second, ρ = 0.015; a probe costs max(0.01, ŝ/1000)
slot-seconds. Hence probe work over T seconds ≤ ρ C R T + 1 — **≤ 1.5 % of fleet capacity** plus one slot-second, independent
of G. **[v1]** used one bucket per gateway: bound G × 1.5 % (measured 2.4 % mean on dev runs; I7 violated).

## 8. Recovery, hysteresis and flapping

EXCLUDED → STAGE after ≥ 2 s and ub < ln 1.4 for 3 ticks; STAGE → FULL after ≥ 1.5 s, ≥ 8 fresh receipts and ub < ln 1.4;
STAGE → EXCLUDED if lb > ln 1.5. A full flap requires μ − peer to move from above ln 1.5 + z√V to below ln 1.4 − z√V, i.e. by
at least 0.069 + 2z√V in log space, and takes ≥ 3.5 s plus detection. Noise alone produced no false accusation in EST-1, so
noise-driven flapping requires an event rate below what 40 cell-hours can resolve; intermittent real faults with on/off
periods comparable to detection + recovery (tested: 4 s on / 4 s off) do cause lagging decisions, measured as "false"
exclusions at the off-transitions (`08`, inter4u).

## 9. Pod restarts and missing feedback

A change of pod epoch in a receipt resets that pod's cells (W = M = 0, FULL). Missing feedback simply removes samples: W
decays with τ, V → τ²_γ, so no cell is accused without fresh evidence (I6) and a cell's estimate relaxes to its backbone.
An EXCLUDED cell with no probes never accumulates the evidence needed to return (ub stays ≈ 1.645 × 0.6 ≈ 0.99 > ln 1.4):
probes are a **safety** requirement for recovery, not an optimisation (dev: without probes, restore was not observed in
95 % of fault runs).

## 10. Metric caveats and counterexamples

- Regret is relative to the best arm in the set; adding or removing an arm changes it. Absolute means are always reported.
- np99 over a short fault window is dominated by the first seconds after onset: shorter windows favour faster detectors
  (stress results: pod-restart and migrating faults favour per-class Peak-EWMA).
- When the picker is unavailable, fail-open routes by least-request: protection is lost exactly during the outage (stress
  results: picker crash, flaky picker, gateway–picker partition).
- The share-aware estimator assumes a gateway's share at a pod is stable over a few receipt intervals; a sudden share change
  is tracked with time constant ≈ 1/0.3 receipt intervals (shift4 scenario).
- The simulator is stylised (FCFS slots, log-normal noise, no network, no GC pauses, no retries); real contention may differ.
