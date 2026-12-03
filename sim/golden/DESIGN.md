# sim/golden — golden-vector design (P-M0.3)

Evidence level: **SIM** (simulator runs of the reference) and **UNIT** (tests over them). Nothing here ran on Envoy,
Envoy Gateway or Kubernetes.

**Reference.** `sim/audit6/c3cg2_1_candidate.py:C3CG2_1` = `sim/gb5/c3cg2.py:C3CG2` + the R-004 share re-base, with
`PG = COMMON_V2 + load="share"` and `expo = 1.0` (`generate.py` asserts this equals `run5.conf_arms()["c3cg2_pg"]`),
inside the frozen simulator `SimX` (or the test-only `SimXCounterReset` for pod restarts). Never `C3Caps` or v1.
`recorder.py:RecC3CG2_1` subclasses `C3CG2_1`; every hook calls `super()` and only records. No frozen file is edited.

## 1. Hooks recorded and why

| Simulator → policy call | Why the Go core needs it | Recorded as (SCHEMA.md) |
|---|---|---|
| `route(now, lid, req)` | the decision: candidates, ψ, tie-break | request event `q`: inputs `t g lid k x o`; outputs `c psi why u up b` |
| `on_dispatch(now, p)` | `o += 1`, `own += 1` | implied by `b` and `mir` (checked: dispatched pod = decision) |
| `mirror_targets(…)` | probe: token, fleet bucket, util_high | `mir`, and `pb`, `tok` after a probe |
| `on_finish(now, p, S)` | receipt: plausibility bound, epoch reset + re-base, share estimate, q̄/w̄, residual | receipt event `r` (`svc wait L qlen inf acnt ep` in; `r shr qq ww` out) |
| `publish` → `observe` on every gateway | evidence exchange (bus, no delay) | `r` of the receipt or cancel event |
| `reset_pod(b, ep)` | I8 and R-004 | `reset`, `cs`, `os`, `own`, `tr` (epoch_reset) in the receipt |
| `on_cancel(p)` | censoring: expired before service ⇒ +2.5 | cancel event `x` |
| `on_tick(now)` → `refresh`, `actions`, `update_tokens` | estimator, attribution, state machine, guards, occupancy, util_high, tokens, bucket | tick event `t`, one record per gateway |

Values the reference keeps only in locals are read from its own frames with a scoped `sys.settrace` (never
recomputed): `route` → `sc` (ψ, pod) and the candidates; `TablePolicy.cands` → `out` (before the all-pods fallback);
`on_tick` → `dt inst share lam_t util_model`; `actions` → per class, at the first line event on `for i in range(R):`,
`peer lb ub nex nbad`. Not recorded (unused by the PG decision path): `work` (TablePolicy wait model), `pe/pt/cinf`
(rank "pe"), `e2/bias/nobs` (guard off), `max_ex_frac` (metric); `pend` and `part_lids` are asserted empty.
Self-checks abort generation if: the reference's own `EXCL` log differs from the recorded accusations; a draw is
unlabelled or the draw count differs from STAGE pods + candidates; a dispatch differs from the decision; the two
passes (count, record) differ.

## 2. Where randomness is consumed

The picker's only random source is `Base.__init__`: `self.rng = random.Random(500000 + 7·seed + g)`, one per gateway.
On the PG path it is used only inside `route`:

1. `TablePolicy.cands(k)`: `rng.random()` once for each STAGE pod of class k, ascending pod (short-circuit: never for
   FULL or EXCLUDED); the pod is a candidate if u < 0.25. No candidate ⇒ all pods (`why = argmin_all_pods`).
2. `C3CG2.route`: `min(sc, key=ψ·(1 + 1e-6·u))` — one `rng.random()` per candidate, in candidate order, also when
   there is a single candidate; the first minimum wins.
3. `Base.lor` (unknown class, picker partition): `rng.sample(c, 2)` and, on equal load, `rng.random()`. Not reached by
   these cases (no class-6 traffic, no partitions); recorded with purpose `l` if it ever is.

Recording: `RecRandom(random.Random)` overrides `random`, `getrandbits`, `sample`, `choice`, `randrange`, `shuffle`
(overriding both `random` and `getrandbits` keeps `_randbelow` unchanged) and continues the policy's exact state via
`setstate`; the recorder labels draws `s` (inside `cands`), `t` (after `cands`), `l` (inside `lor`). Simulator RNGs
(workload 100000+seed, faults 200000+seed, telemetry 300000/310000+seed, engine 400000+seed, receipt loss 700000+seed)
belong to the environment; their effects arrive as recorded inputs.

## 3. How the Go side replays

Load `init` (per-gateway state + fleet bucket), then apply `events` in order. The Go core takes its randomness from an
injected source (I10); for parity it is a replay source returning the vector's `u` values in order (`s` draws, then
`t` draws; an `l` sample returns the recorded pair). Compare (brief §C4): decisions, candidates, states, transitions,
reasons exactly; ψ, μ, V, lb, ub, residuals and EWMAs |Δ| ≤ 1e-9. The reference uses δ = 0 in the plausibility bound
(`model.delta_ms`); the product's δ = max(1 ms, 0.1 %·L) (I11) must be set to 0 for parity runs.

## 4. Observations (from the generated vectors and the exploratory runs that sized the cases)

- **The shared-failure guard (I5) never binds in the reference.** Accusation is relative to the class median
  (`peer = sorted(μ)[R//2]`), and lb > ln 1.5 needs μ above the peer, so at most ⌈R/2⌉ − 1 cells are accused: the
  guard `accused < ⌈R/2⌉` always holds. `shared_r3` shows "no majority exclusion" through the median; with R = 2 the
  peer is the maximum, so nothing is ever accused. The cap ⌊R/2⌋ is reached (`cap_r5`) but did not bind in any
  configuration tried: an excluded cell holds the median until it restores. Binding guard and cap tests (AT-U03, I3,
  I5) therefore need synthetic inputs in the Go unit tests; these vectors cannot show them.
- **Detection in a short run is likely, not certain.** At λ = 0.08/ms the ranking moves class-1 traffic off a ×8 pod
  after a few receipts and the cell's mean freezes near 0.2 (pure decay keeps M/W): ranking avoids the pod, exclusion
  never happens (05 §6). Detection cases use λ = 0.15/ms; `INDEX.json` lists transitions per seed.
- **Recovery is probe-limited**: in `stage_recovery` (3 seeds) the excluded cell received about 4 probes/s (both
  gateways), went EXCLUDED → STAGE 8–12 s after its fault ended and was FULL again after 10–13.5 s; the faulty
  evidence has to decay (τ = 4 s) under a trickle of healthy probe receipts.
- **Receipt epochs**: the simulator stamps the epoch when a request completes, so a request that started before a
  restart reports the new epoch and its evidence lands after the reset.

Files and fields: `SCHEMA.md`. Cases, seeds and properties: `generate.py` (`CASES`), `vectors/INDEX.json`, asserted
by `tests/test_generate.py`.
