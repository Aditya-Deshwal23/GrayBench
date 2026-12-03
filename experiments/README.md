# experiments/

One folder per experiment: `experiments/<id>/` (decision D-023, brief §R1). Seeds: `SEED_REGISTRY.md` (register a
block before its first use). Current experiments: `b0-realism/` (Gate B0 draft pre-registration; no B0 data exists).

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

## Rules (`CLAUDE.md`)

Never invent results. Label every result `SIM`, `UNIT` or real-testbed (`SEP`/`PROXY`/`K8S`/`RFAULT`). Timestamps from
different clock domains are never subtracted. Frozen research inputs under `sim/` (except `sim/golden/`) are read-only.
