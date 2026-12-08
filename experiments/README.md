# experiments/

One folder per experiment: `experiments/<id>/` (decision D-023, brief §R1). Seeds: `SEED_REGISTRY.md` (register a
block before its first use). Current experiments: `b0-realism/` (Gate B0 draft pre-registration; no B0 data exists),
`smoke/` (P-M2.1 runner functional check on the D-042 development host; not a measured result), `at-r03-v2/` (AT-R03 v2
validation on synthetic B0-shaped streams, `SIM`, D-059; final validation FAIL on coverage) and `gate-a/` (Gate A
interview kit, P-M3: recruiting, consent, guide, notes template, `tally.py`; 0 of 8 interviews held; private contact
material only in the git-ignored `gate-a/private/`).

## Layout of an experiment folder (brief §R1, §E9)

| Path | Contents | Tracked? |
|---|---|---|
| `experiment.yaml` | the experiment spec (schema in `runner/graybench_runner/spec.py`, task P-M2.1; unknown keys are errors) | yes |
| `prereg.md` | the pre-registration, written and stamped **before** the first run it covers (AUDIT6 practice) | yes |
| `FREEZE.json` | written by `graybench freeze <exp>`: git commit, SHA-256 of prereg, spec, analysis script/config, classes, manifests, image digests, tool versions | yes |
| `README.md` | what the experiment is, and where its raw data is archived | yes |
| `raw/` | raw run data, below | **no** (git-ignored), except `raw/manifest.json` |
| `results/` | `summary.csv`, `report.md` and figures derived from `raw/` | yes |

`b0-realism/` predates this layout: it holds `prereg.md` (formerly `PREREG-B0.md`), `B0-CONFIG.json`, `analyze_b0.py`,
`tests/` (synthetic fixtures only) and the draft stamp `FREEZE-B0-DRAFT.json` (revision 4: path change only). Its
`FREEZE.json` is written in P-M2.3b.

## Data formats (brief §E9; proposed in Phase R / M1 — contracts once recorded)

| File | Contents |
|---|---|
| `run.json` | experiment_id, run_id, phase, scenario, arm, seed, git commit, image digests, classes hash, start/end (wall clock, for humans only), status, failure reason |
| loadgen `requests.jsonl.gz` | `{rid, lid, class, size, gateway, t_send_us, t_done_us, status, pod, err}`. The `t_*` fields are LoadgenMonoUs; latency = `t_done − t_send`. |
| svc `receipts-<pod>.jsonl.gz` | testbed analysis only: the receipt fields + `lid` + `t_pod_us` (PodMonoUs) |
| faultd `faults-<pod>.jsonl` | `{fault, phase=start\|ramp\|stop, params, t_pod_us, wall}` |
| picker `decisions.jsonl` | the decision trace |
| picker `audit.jsonl` | the audit log |
| `manifest.json` (tracked) | every raw file with its byte count and SHA-256 |
| `summary.csv` (tracked) | one row per run, with every §E1 metric and the run status |

Raw files are git-ignored (`/.gitignore`: `experiments/*/raw/**` except `manifest.json`). Their archive location is
recorded in `LOCAL_PATHS.md` (local only) and in the experiment's README.

## P-M2.1 runner workflow

From the repository root:

```sh
graybench seeds check
graybench freeze experiments/<id>
graybench run experiments/<id> --dry-run
graybench run experiments/<id> [--only SCENARIO/ARM/SEED] [--retry-failed]
graybench report experiments/<id>
```

`run` checks the baseline before each attempt: GrayBench pods are Ready; the Gateway has current-generation
`Accepted` and `Programmed` conditions; each HTTPRoute has current-generation `Accepted` and `ResolvedRefs` conditions
from the matching Envoy Gateway parent; Postgres contains 200,000 items; every svc pod reports zero active faults; and
a 10-second, 20 req/s Envoy probe has zero non-2xx responses. The probe runs while every svc pod uses its unique
`idle-<run_id>` run ID, so probe data is not part of the experiment run. Only after the baseline passes does the runner
switch every pod to the experiment `run_id`, verify `GET /v1/run` and receipt status, and start load. Rollback switches
all svc pods to the idle ID, verifies that ID with `GET /v1/run` on every pod, confirms zero active faults, and checks
the non-probe baseline. Faults are stopped in `finally`; files are collected only from the experiment's own `run_id`,
never from an `idle-*` ID.

Each attempt is appended to `raw/state.jsonl`; each row includes both `run_id` and `idle_run_id`, and the file is never
overwritten. Resume skips keys whose latest attempt is `ok`.
A prior non-`ok` attempt requires `--retry-failed`, which appends a new attempt rather than replacing the old one.
Statuses are `ok`, `rejected_baseline`, `failed_run_switch`, `fault_misaligned`, `failed_<step>`, and `interrupted`.
Baseline failures are retried once after 30 seconds; if still failing, the run is recorded as `rejected_baseline` and
the plan continues. `run.json` records the idle ID, run metadata, baseline results, status, fault alignment and collected
file list; `manifest.json` records byte counts and SHA-256 hashes.

Addendum 2026-12-05 (P-M2.3a, records P-M2.2 commits `a8b78b4` and `ce6197e`):
- `rejected_baseline` is recorded only for the two typed baseline findings: a Gateway/HTTPRoute condition not met
  (`BaselineConditionError`) or an active fault on a svc pod (`ActiveFaultError`). `failed_baseline_check` is every
  other baseline failure after the retry: a query, client or port-forward error, a pod not Ready, a Postgres item
  count other than 200,000, or a probe with non-2xx responses (`BackendError` and other exceptions). Neither status
  is a measured result; `run.json` keeps each attempt's reason and exception type.
- Dirty-tree rule (`run.json` `dirty`, `graybench freeze`): repository changes are ignored only for this experiment's
  own `<exp>/FREEZE.json`, `<exp>/raw/**` and `<exp>/results/**`; any other change, including another experiment's
  outputs, marks the tree dirty.

Fault timing uses `t0_obs`: the runner-monotonic time when the loadgen's `schedule ready` event is observed
(`t0_source=schedule_ready_log_observed`). The loadgen's true T0 precedes this observation by an unmeasured delay
`d >= 0`, so loadgen-clock fault onset is later than the t0_obs-based schedule by `d`. Per-fault `lead_s` and `lag_s`
are optional nonnegative seconds, defaulting to `0.0`; scheduled start is `t0_obs + start_s - lead_s`, and scheduled
stop is `t0_obs + start_s + duration_s + lag_s`. Start and stop alignment errors are each the runner-monotonic
difference between the scheduled time and the corresponding faultd 2xx acknowledgement time. Either absolute error
over 250 ms records `fault_misaligned`. Faultd `t_pod_us` and `wall` are retained as opaque evidence only; timestamps
from runner, loadgen and pod clocks are never converted or subtracted across clock domains.

For B0, `b0-requests.csv` uses the preregistered columns
`run_id,arm,fault_type,seed,class,t_rel_s,latency_us,status`; `t_rel_s` is derived only from loadgen `t_send_us` and
`loadgen_summary.t0_us` on the loadgen clock. The P-M2.1 smoke is functional validation only (`K8S-dev`, D-042);
it is not B0 evidence and is not a measured result.

## P-M2.3a replay and slow-noise outputs (AT-R03/R04 tooling)

```sh
graybench replay <healthy run dirs...> --calibration-runs <calibration run dirs...> --bootstrap-seed <seed> --out <dir>
graybench replay --selftest [--workers N]    # SIM validation only
```

Calibration is fitted only on B0 calibration-arm runs (arm `calibration`, seeds 90200–90204); any other run is refused,
and calibration runs are never replayed. Receipts are joined to loadgen records by `lid`; unmatched requests, unmatched
receipts and receipts that are not evidence (`out` ≠ `ok`, class mismatch, …) are counted per run in `summary.json`,
never dropped silently. Events are ordered and placed only on the loadgen clock (`t_done_us − t0_us`); accusations and
noise ticks count only inside the loadgen measured window. Outputs (sorted rows, fixed 6-decimal floats, byte-identical
on re-run):

| File | Contents |
|---|---|
| `replay_false_accusations.csv` | per cell (pod × class): `healthy_cell_hours`, `accusations` (frozen rule incl. the shared-failure guard), `rate_per_cell_hour`, exact Poisson 95 % `lo95`/`hi95` (χ²), `accusations_unguarded` |
| `slow_noise.csv` | AT-R03: `all`, each class, each pod: `runs`, `var_emp`, `iid_pred` (mean s²_k/W), `excess_var`, `slow_noise_sd`, bootstrap-over-runs `lo95`/`hi95` |
| `summary.json` | totals, rate and interval, per-run join counts, calibration run IDs, bootstrap seed, AT-R04 threshold 0.02 (no verdict) |
| `calibration.json` | the fitted a_k, b_k, s²_k, α⁰_b with class and pod order |

Addendum 2026-12-06 (D-044; supersedes the `slow_noise.csv` and `summary.json` rows above where they differ):
- `slow_noise.csv` rows are `all`, each class, each pod and each cell (`pod/class`); columns `scope, name, assessed,
  runs, assessed_cell_runs, var_emp, iid_pred, excess_var, slow_noise_sd, lo95, hi95`. `var_emp` = mean_t[(m_t − m̄)²]
  of the decayed means (ticks with W ≥ 3), `iid_pred` = mean_t[ŝ²·Σw²/W²] with ŝ² the run's own unbiased per-request
  residual variance of the cell. A cell with mean W < 10 in a run is `not assessed (insufficient density)` and is left
  out of every AT-R03 value; a group with no assessed cell is reported as not assessed.
- Calibration uses log(svc_us/1000) without a floor (as the frozen `calibrate()`); svc_us ≤ 0 is read as 1 µs. The
  replay residual keeps the frozen rule's log(max(svc_ms, 0.5)) (architecture §6.2). `summary.json` adds
  `svc_us_nonpositive_by_class` (calibration and replay runs) and `svc_below_frozen_0_5ms_floor_by_class`.

Addendum 2026-12-06 (P-M3 Phase 0a; supersedes the calibration sentence of the addendum above): calibration fits on the
same transform as the frozen rule's residual, log(max(svc_us/1000, 0.5)) (architecture §6.2 applies to calibration and
residuals alike); `calibrate.FROZEN_FLOOR_MS` / `calibrate.log_service_ms` are the single definition used by both. The
frozen `cal.pkl` is still reproduced within 1e-9 (its calibration sample never goes below 0.5 ms).

Addendum 2026-12-06 (task C2; quantile scopes): the per-class latency quantiles in a run's `summary.json`
(`p50_latency_us_2xx`, `p99_latency_us_2xx`, written by `collect.py`) cover **every** record of `requests.jsonl.gz`,
all phases including the warm-up. Analyses use the loadgen **measured window** only (`analyze_b0.py` does). The console
API serves both scopes and labels each one (`/v1/runs/{run_id}/series` `totals[].scope`: `run` = all phases, equal to
`summary.json`; `measured_window` = the loadgen measured window).

## Rules (`CLAUDE.md`)

Never invent results. Label every result `SIM`, `UNIT` or real-testbed (`SEP`/`PROXY`/`K8S`/`RFAULT`). Timestamps from
different clock domains are never subtracted. Frozen research inputs under `sim/` (except `sim/golden/`) are read-only.
