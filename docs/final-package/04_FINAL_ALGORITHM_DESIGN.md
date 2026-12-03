# 04 — Final algorithm design: C3-CG2

**Selected final candidate: C3-CG2 in per-gateway mode (`c3cg2_pg`) with queue exponent x = 1.** Selected on validation seeds
71000–71011 by the pre-registered rule (PREREG5 §4): validation worst-case regret 1.121 (per-gateway) vs 1.147 (shared
picker) — the per-gateway design was not worse, so the design without a shared in-path failure domain wins. Confirmatory
evidence: `08_BENCHMARK_AND_RESULTS.md`. Evidence level: **Simulator-tested + Unit-tested**. Nothing has run on Envoy.

The name is kept for lineage. With x = 1 the ranking is **no longer C3's cubic rule**; it is an expected-completion score
fed by class-specific backend evidence. What remains from C3 is the use of server-reported feedback and concurrency
compensation, generalised to unequal gateways.

## 1. What changed from C3-CG v1 (and why)

| # | v1 | C3-CG2 | Evidence for the change |
|---|---|---|---|
| C1 | each gateway learns only from its own receipts | **evidence exchange**: every valid receipt updates every gateway's estimator (in one picker process: a shared table; across picker replicas: exchange ≤ 500 ms) | dev: v1 worst-case regret 2.19 vs 1.93 with exchange alone; ablation `pg_noBus` in `08` |
| C2 | Ô = G × local outstanding | **share-aware** Ô = local outstanding ÷ ŝ(g, b), ŝ from admission counters in receipts | derivation `05` §5; ablation `pg_gxLoad` |
| C3 | occupancy = local in-flight × G, local arrival rate | **pod-reported in-flight** and share-corrected arrival rate | dev: share-aware load without it was worse than v1-like (2.14 vs 1.44 with it); ablation `pg_localOcc` |
| C4 | VOI probes for all cells, one 1.5 % budget per gateway | probes only for EXCLUDED/STAGE cells, **one fleet budget** | v1 measured 2.4 % probe load on dev (I7 violated); ablation `pg_v1Probes` |
| C5 | ψ = w̄ + q̂³ŝ | ψ = w̄ + q̂ · ŝ (**x tuned = 1**) | validation mean log np99: x = 1 −0.426, x = 2 −0.406, x = 3 −0.391; ablation `pg_altExpo` |
| C6 | 3 ticks, stale evidence counts | **I6: 2 consecutive ticks with fresh evidence** | EST-1: 0 false accusations / 40 healthy cell-hours vs 0.1 (v1 rule); ablation `pg_v1Detect` |
| C7 | — | **receipt plausibility bound** S_eff = max(S_rep, L − w) | stress spoof2 (exploratory): np99 0.497 with the safety bundle vs 1.470 without (`pg_noSafe`) and 1.692 for v1; unit test |
| C8 | — | **pod-epoch reset**, **censoring** of expired requests | stress restart2 (exploratory): restore time 8.5 s vs 17.3 s without the safety bundle, np99 unchanged; unit test |

Retained unchanged from v1: residual model and calibration, decayed cell statistics (τ = 4 s), robust two-way backbone with
shrinkage (τ²_γ = 0.36), peer-relative one-sided bound (z = 1.645, threshold ln 1.5), shared-failure and capacity guards,
FULL/EXCLUDED/STAGE machine (restore ub < ln 1.4, dwell 2 s / 1.5 s, STAGE share 25 %, 8 fresh receipts), fail-open.

## 2. Inputs, state, outputs

**Inputs per request:** method + path → class k (trusted route table), request size feature x, allow-listed endpoints, picker
monotonic time. **Receipt v2 per response** (pod clock; header `x-graybench-feedback: v=2;...`): `rid`, pod UID, pod epoch,
class, `svc_us`, `wait_us`, `qlen`, `inf` (pod in-flight after this response), `acnt` (cumulative admissions this epoch),
outcome. Picker-observed latency L (picker clock).

**State per gateway stream g:** local outstanding o_b; share estimate ŝ_b with snapshots (own dispatches, last acnt);
pod-reported in-flight I_b; queue EWMA q̄_b; admission-wait EWMA w̄_b; arrival-rate EWMA λ; occupancy EWMA; util_high.
**State per cell (b, k)** (shared evidence; per-gateway copies only in multi-replica mode): W, M, last-update time, fresh flag,
posterior μ, V, state ∈ {FULL, EXCLUDED, STAGE}, bad/good counters, time in state, fresh receipts since STAGE, probe tokens.
**Fleet:** probe bucket (cap 1 slot-second). **Outputs:** destination endpoint (header) or none (fail-open); optional mirror
probe target; audit records for every transition; decision log; metrics.

## 3. Parameters (fixed before confirmatory runs)

| Parameter | Value | Parameter | Value |
|---|---|---|---|
| tick | 500 ms | τ (evidence decay) | 4 s |
| τ²_γ (shrinkage prior) | 0.36 | W_min for backbone | 3 |
| z | 1.645 | accusation threshold | ln 1.5 |
| consecutive fresh ticks | 2 | restore threshold / ticks | ln 1.4 / 3 |
| EXCLUDED dwell / STAGE dwell / STAGE receipts | 2 s / 1.5 s / 8 | STAGE candidate probability | 0.25 |
| shared-failure guard | accused < ⌈R/2⌉ | exclusion cap | excluded < ⌊R/2⌋ per class |
| util_high | max(model, occupancy) > 0.7 | probe budget | 1.5 % of C·R slot-seconds, fleet-wide |
| probe tokens | 3 % of arrivals to non-FULL cells ∝ V, cap 3 | share EWMA / min Δacnt / floor | 0.3 / 8 / 0.02 |
| EWMAs q̄, w̄ | α = 0.9 | queue exponent x | **1** (validated) |
| residual clip | [−1.2, +2.5] | censored residual | +2.5 |
| picker budget | 5 ms then fail-open | evidence exchange delay (multi-replica) | ≤ 500 ms |

## 4. Pseudocode

```text
on_request(req, g, now):                          # one ext_proc call per request; budget 5 ms
  k ← class_table[req.method, req.path]            # never from client headers
  if k unknown or picker degraded: return NONE     # fallback LB (least-request)
  C ← {b ∈ allow_list : state[b,k] = FULL} ∪ {b : state[b,k] = STAGE with prob 0.25}
  if C = ∅: C ← allow_list
  for b in C:
     ŝ_b ← exp(a_k + b_k·log x + α⁰_b + μ[b,k] + s²_k/2)
     Ô_b ← o[g,b] / max(ŝhr[g,b], 0.02)            # share-aware outstanding (shared-picker mode: Σ_g o[g,b])
     ψ_b ← w̄[g,b] + (1 + Ô_b + q̄[g,b])^x · ŝ_b      # x = 1
  b* ← argmin ψ (seeded tie-break); o[g,b*] += 1; own[g,b*] += 1
  maybe_probe(k, b*, g)                             # mirror to a non-FULL cell if tokens and fleet budget allow, not util_high
  return b* (endpoint header)

on_response(resp, g, now):
  o[g,b] −= 1
  rc ← parse_and_validate(resp.feedback)           # reject: missing/invalid fields, cls ≠ derived class, pod ≠ dispatched pod
  if rc invalid: count reject; return
  if rc.epoch ≠ seen_epoch[b]: reset cells of b (W = M = 0, FULL)
  S ← max(rc.svc, L − rc.wait − δ)                 # plausibility bound
  if rc.acnt − acnt_snap[g,b] ≥ 8: ŝhr[g,b] += 0.3·((own[g,b] − own_snap[g,b])/(rc.acnt − acnt_snap[g,b]) − ŝhr[g,b]); snapshot
  I[g,b] ← rc.inf;  q̄ ← 0.9 q̄ + 0.1 rc.qlen;  w̄ ← 0.9 w̄ + 0.1 rc.wait
  r ← clip(log S − (a_k + b_k log x) − α⁰_b, −1.2, 2.5)
  publish(b, k, r)                                  # local estimator now; other gateways via the shared table / exchange

on_expired_before_service(b, k): publish(b, k, +2.5)    # censored evidence

on_tick(now):                                       # every 500 ms
  decay and snapshot cells; backbone β_k, α_b (weighted medians); shrink → μ, V
  occupancy ← EWMA(Σ_b I_b /(C·R)); λ_total ← λ_g / ŝ_g; util_high ← max(model, occupancy) > 0.7
  refill fleet probe bucket (ρ·C·R·Δt)
  for each class k: peer ← median_b μ[b,k]; lb, ub ← μ − peer ∓ z√V
     for each pod b: FULL: if lb > ln1.5 and fresh[b,k]: bad += 1; elif lb ≤ ln1.5: bad ← 0
                           exclude if bad ≥ 2 and accused_k < ⌈R/2⌉ and excluded_k < ⌊R/2⌋ and not util_high   (audit)
                     EXCLUDED → STAGE after ≥ 2 s and ub < ln1.4 for 3 ticks
                     STAGE → FULL after ≥ 1.5 s, ≥ 8 fresh receipts and ub < ln1.4;  STAGE → EXCLUDED if lb > ln1.5
  allocate probe tokens to non-FULL cells ∝ V (3 % of arrivals), unless util_high
  clear fresh flags
```

## 5. Deployment modes

- **Per-gateway (selected, `c3cg2_pg`):** one picker Deployment; each Envoy replica's ext_proc stream has its own load state
  (o, ŝ, I, q̄, w̄); the cell evidence table is shared inside the process. With ≥ 2 picker replicas (HA), streams are
  partitioned across replicas and replicas exchange evidence (receipt summaries) every tick; if the exchange fails each
  replica continues on its own evidence (v1-like, still correct).
- **Shared picker (`c3cg2_sh`, reported):** one state for all streams (exact global outstanding). Not selected: it was not
  better on validation (1.147 vs 1.121) and makes the picker a single in-path state domain.

## 6. Variants considered and their fate

| Variant | Phase | Verdict |
|---|---|---|
| per-class Peak-EWMA ranking + C3-CG2 exclusion (`v2s_pe`) | dev | rejected: dev worst-case regret 2.54 (ranking costs healthy/burst traffic) |
| least-request ranking + C3-CG2 exclusion (`v2s_lor`) — "native-first" hybrid | dev | rejected: 1.79 vs 1.29 for the C3-style ranking |
| UCB penalty on ŝ (κ = 1) | dev | rejected: no gain (1.32 vs 1.29) |
| Bonferroni z = 2.94 | dev | rejected: 10–18 % slower in fault scenarios for a small false-exclusion gain |
| 1-tick rule | EST-1 | rejected: 0.3 false accusations per healthy cell-hour |
| VOI probes (v1) | dev | rejected (1.38 vs 1.29; more probe load) |
| no probes | dev | rejected on safety: excluded cells never restored in 95 % of fault runs |
| exchange delay 2 s | dev | acceptable only as degraded mode (1.63 vs 1.30 at 0 s); 500 ms costs little |
| ML service-time predictors | earlier study | rejected (`12_AI_ML_DECISION.md`) |
| capacity certificates, leases, out-of-band operator | earlier study (PREREG3/4) | rejected, unchanged |
| adaptive policy switching between algorithms | not built | no measured need: C3-CG2 was not dominated in any PRIMARY scenario family at validation; a switcher keyed to scenario labels would leak the answer |

## 7. Complexity

Per request O(|C|) (≤ R) arithmetic, or O(d) with d sampled candidates for large R; per tick O(R·K·log R); state ≈ 48 bytes
per cell + 64 bytes per pod per stream. Measured costs: `10_SCALABILITY_AND_DEPLOYMENT_DESIGN.md`.
