# sim/golden — golden vector schema, version 1

Machine-readable: `schema_v1.json` (JSON Schema 2020-12; `tests/test_generate.py` validates every vector). Design and
replay: `DESIGN.md`. Evidence level of every value: **SIM** (the reference run in the frozen simulator).

## Files

- `vectors/<case>__<seed>__w<NN>.json.gz` — one vector = one window of one run (case, seed); windows of a run are
  consecutive (`window` 0 … `windows`−1, `first_event`) and each starts from its own `init` snapshot, so every vector
  replays on its own. Each run is split into equal windows of at most 800 events (the prompt allows ≤ 2 000).
- `vectors/INDEX.json` (plain JSON) — every vector with its summary; per case the property, source scenario, seeds and
  transitions per seed.
- **Compression** (P-M0.3 rule: plain JSON above 20 MB ⇒ `.json.gz`): the plain set is 61.9 MB, so vectors are gzip
  files written deterministically — `gzip.compress(data, compresslevel=9, mtime=0)`: header mtime 0, no file name,
  OS byte 255. 234 vectors + index = 18.7 MB on disk (2026-12-03). The content is compact JSON (no spaces, ASCII,
  `allow_nan=False`, floats as Python `repr`, i.e. shortest round-trip) plus a final newline.
- Drift check (`make golden` → `compare.py --regenerate`): same files and structure; integers, strings, booleans,
  states, decisions, reasons and every draw (`u`) exact; other floats |a − b| ≤ 1e-12·max(1, |a|, |b|);
  `provenance` not compared (it names the generating platform, Python and numpy).

## Conventions

Times and durations in ms (simulator clock); rates per ms. Pods `i = 0 … R−1`, classes `k = 0 … K−1` (K = 6: read_hot,
list, search, write, complex, export). Per-cell arrays are flat, length R·K, index `j = i·K + k` (as in the reference).
States: 0 FULL, 1 EXCLUDED, 2 STAGE. Flags 0/1 are integers; `util_high` is a JSON boolean.

## Top level

| Field | Meaning |
|---|---|
| `schema` (1), `kind` | format identifiers |
| `case`, `property`, `seed`, `window`, `windows`, `first_event` | which run and which part of it; `property` is what `tests/test_generate.py` asserts for the case |
| `provenance` | `platform`, `python`, `numpy` of the generating machine (not compared) |
| `source` | `policy` (`sim/audit6/c3cg2_1_candidate.py:C3CG2_1`), `options` (PG + expo 1.0), `simulator` (`SimX` / `SimXCounterReset`), `scenario_from` (the SC5 entry), `generator` |
| `scenario` | the scenario dict given to the simulator (`aff` emptied; analysis-only metadata) |
| `model` | `R C G K tick_ms`; `allow` (allow-list, constant in the simulator); `calib` (`a b s2` per class, `alpha0` per pod); `gmean` (healthy mean service, ms); `consts` read from the policy (`tau_ms tg2 wmin thr_h thr_r bad_ticks z expo share_floor ew pb_rate util_thr`); `delta_ms` (0: δ of the plausibility bound); `faults` (ground truth `[kind, pod, class, resource, sigma, t0, t1, ramp]`, kind 0 = cell; analysis only) |
| `init` | `hub` (`pbud` fleet probe bucket, slot-s; `pb_t` last refill time) and `gw[g]`: the full picker state of gateway g at the window start — `o` (local outstanding), `own own_snap cnt_snap shr irep own_since seen_ep qq ww` per pod; `lam n_arr t_last occ util_high glob`; per cell `W M T` (decayed sums, last update), `mu V state bad good t_in n_since tok fresh` |
| `events` | the window's events in simulator order (below) |
| `summary` | counts: events, requests, receipts, cancels, ticks, transitions by reason, resets, censored, probes, util_high gateway-ticks |

## Events (`e`)

**`q` — request** (input `t g lid k x o`; outputs after the event):
`c` candidates (ascending), `psi` ψ per candidate (same order), `why` (`argmin`, `argmin_all_pods` = no FULL or
selected STAGE pod, `lor_unknown_class`, `lor_partitioned`), `u` the random draws in order and `up` their purposes
(`s` = STAGE-candidate draw, one per STAGE pod of class k, ascending; `t` = tie-break draw, one per candidate; `l` =
least-request fallback), `b` chosen pod, `mir` probe target (0 or 1 pod); after a probe `pb` (bucket) and `tok` (token
of the probed cell). The decision is `b = c[argmin_i ψ_i·(1 + 1e-6·u_t,i)]` (first minimum).

**`r` — receipt at the dispatching gateway** (input as observed: `g lid b k x mir`, `svc` reported service, `wait`
admission wait, `L` picker-observed latency, `qlen` pod queue length, `inf` pod in-flight after completion, `acnt`
cumulative admissions this epoch, `ep` pod epoch, `lost` receipt lost): outputs `r` residual published to every
gateway (null if none), `reset` epoch reset (then `cs`/`os` = re-based `cnt_snap`/`own_snap` and `own`; `tr`
transitions `[pod, class, from, to, "epoch_reset"]`), `shr qq ww` of pod b after the receipt.

**`x` — cancellation** (`g lid b k mir started`): `r` = +2.5 if censored (expired before service), else null.

**`t` — tick**, `gw[g]` for every gateway in order: `dt lam inst share lam_t util_model occ util_high` (occupancy and
arrival-rate terms), `pb` bucket after this gateway's tick; `est` estimates — `W` decayed weight, `mu` μ, `V`,
`beta` β per class, `alpha` α per pod, `glob`, `peer` per class, `lb ub` per cell, `nbad` accused per class — or
`est_ref: 0` when bit-identical to gateway 0's; `nex` EXCLUDED per class before this tick's transitions; `fresh`
(fresh receipt since the last tick); after the tick `state bad good t_in n_since tok`; `load` (`own own_snap cnt_snap
shr irep own_since qq ww` per pod); `tr` transitions `[pod, class, from, to, reason, gt]`, reason `accuse` (FULL →
EXCLUDED), `restore` (EXCLUDED → STAGE), `promote` (STAGE → FULL), `stage_fail` (STAGE → EXCLUDED), in the
reference's order (class, then pod); `gt` is the ground-truth fault multiplier at that time (analysis only).
