# Console demo-data contract — `graybench.console.demo-data/1`

Created 2026-12-08 (task C3 stage 1, D-056, `ui-context.md` Amendment 2026-12-08-UI-A2). Fixtures in `v1/` are
**extracted, never written by hand**: `tools/console/demo_data.py extract` (tests: `tools/console/tests/`). They contain
real recorded runs and frozen simulator results only. Nothing is invented, sampled or interpolated. A new contract
version gets a new folder (`v2/`) and a new `contract` string; `v1` is not edited in place.

## Files

| File | Label shown in the UI | Content | Source (read-only) |
|---|---|---|---|
| `manifest.json` | — | provenance of every fixture (below) | — |
| `recorded-run.json` | Recorded run | one healthy run, every request, per-second CPU and latency | `.graybench-data/archive/p-ops1a.tar.gz` (git-ignored; SHA-256 in the manifest) |
| `routing-proof.json` | Recorded run (development machine; functional check, not a measurement) | the three picker-stub integration tests | `.graybench-data/it/<test>/<run>/report.txt` (git-ignored) |
| `simulation.json` | Simulation | per-scenario comparison of C3-CG2 with the native and deployable baselines | `sim/gb5/results/` (frozen; each SHA-256 checked against `sim/PROVENANCE.json`) |

## Selection rules (no other selection)

- **Recorded run:** the 20-run qualification series of P-OPS1a (seeds 91820–91839, `deploy/TESTBED.md` §13.6), sorted by
  `c_w_ms` (window svc pod CPU per request, from `qualification_report.json`; ties by seed); the **lower median**, index
  `(n − 1) // 2` (the 10th of 20). Routing as recorded: Envoy's own balancing (Envoy Gateway default); no picker in the
  path (baseline routing, no arm).
- **Routing proof:** the run ids named in `deploy/TESTBED.md` §11.2 (`config_dump` 130818z — the converged run, not the
  first attempt — `header_order` 130919z, `picker_echo` 131112z).
- **Simulation:** PREREG5 confirmatory PRIMARY family (18 scenarios, 30 paired seeds); subject `c3cg2_pg`; comparators
  the PREREG5 H3 set "deployable and native": `lor`, `rr`, `envoy_od`, `orca_cls`, `peakpc`. Stored summaries only; no
  new simulator output was produced in stage 1.

## `recorded-run.json`

| Field | Meaning, unit |
|---|---|
| `run` | `run_id`, `date` (UTC, from the run id), `machine`, `seed`, `routing`, `rate_per_s` (req/s), `duration_s`, `warmup_s`, `measured_window_s` [start, end) s, `sent`, `counts_by_status`, `selection` {words, rank, of, `cpu_ms_per_request`}, `checks_passed` {passed, of} |
| `classes[]` | `name`, `slo_ms` (latency target, ms), `target_mean_ms` (calibration target, ms), `window` = the IT's own measured-window figures (`svc_report.json`, verbatim: n, non2xx, mean/p50/p99/max ms) |
| `gateways[]` | `id` (`envoy-0`, `envoy-1`: Ready Envoy pods sorted by name, the rule of `tools/it/test_svc_healthy.sh`), `pod`, `node`, `cpu_limit_m` (millicores) |
| `pods[]` | the 5 svc pods: `uid`, `name`, `node`, `cpu_limit_m` (svc container + Toxiproxy sidecar) |
| `other_pods[]` | Postgres: `role`, `name`, `node`, `cpu_limit_m` |
| `requests.columns` | equal-length arrays ordered by send time (then loadgen id): `t_send_us` (µs after the loadgen run start t0), `latency_us` (µs, send to response; −1 = no response), `class` / `gateway` / `pod` (indexes into `classes`, `gateways`, `pods`; pod −1 = no echo), `status` (HTTP; 0 = transport error), `lid` (loadgen id). Exact integers from `requests.jsonl.gz`. |
| `per_second.classes` | per class, arrays indexed by second k = [k, k+1) s after t0, requests by **send** time: `n`, `p50_ms`, `p99_ms` (nearest rank over 2xx responses, as runner `collect.py`; `null` when n = 0). Cross-checked cell by cell against the IT's `timeline.json` during extraction. |
| `per_second.pod_cpu_cores` | per pod name (svc, Envoy, Postgres), arrays indexed by second: CPU cores used (pod cgroup usage over the 1 s bin; stall sampler v2 via `timeline.json`; rounded to 0.0001 core; `null` = no sample). Alignment with the loadgen clock: within the 1 s sampling interval. |

Size limit: ≤ 2 MB (checked).

## `routing-proof.json`

`machine`, `note` ("Functional check on a development machine, not a measurement"), `picker` (what the stub does), and
`tests[]`: `test`, `title`, `run_id`, `date`, `passed`, `checks[]` {name, result PASS/FAIL, detail — verbatim from
`report.txt`}, `notes[]` (the report's other lines, verbatim), optional `loadgen` {seed, sent, rate_per_s, image_tag} and
`dispatch` {evaluated, matched}.

## `simulation.json`

`study`, `metric` {id `np99_aff`, words, unit "× target"}, `effect` and `regret` (definitions in words), `arms[]` {id,
plain name}, `subject`, `scenarios[]` {id, role control/fault, description (plain words for `sim/gb5/scen5.py` SC5),
`np99_aff` per arm (scenario mean, × target), `regret` per arm (÷ the best of all 17 simulated policies), `vs` per
baseline {pct, lo, hi (% change of C3-CG2 vs that baseline, 95 % interval), wins, n (seeds)}}, `worst_case_regret` per
arm {value, lo, hi (95 % bootstrap interval), scenario} from `results_tables.md` T-B.

## `manifest.json`

`contract`; `generated_by` {script, script_sha256, script_commit (last commit touching the script), repo_head,
tree_clean — read when the extraction starts, before anything is written}; `fixtures[]` {file, label, bytes, sha256, sources[] {path, sha256}, and per fixture: run id(s), seed,
machine, host facts, image tags, selection rule, record reference, archive path and SHA-256}.

## Rules checked by `demo_data.py validate` (and `tools/console/tests/`)

- every fixture's bytes and SHA-256 equal the manifest; every source has a SHA-256;
- `contract`, `kind` and `label` agree (Recorded run / Simulation);
- no evidence, decision, gate, milestone or test codes in fixture text shown by the UI (`SRC`, `K8S`, `D-0nn`,
  `AT-xnn`, `P-M…`, `M1.2`, `G-B0`, "Gate X");
- the recorded run has a date, machine and run id, ≤ 2 MB, request columns of equal length ordered by send time;
- re-extraction from the local raw data reproduces `recorded-run.json` and `routing-proof.json` byte for byte (skipped in
  CI, where the raw data does not exist).

## Commands

```sh
make demo-data            # extract into console/demo-data/v1 (needs the git-ignored raw data)
python3 -I tools/console/demo_data.py validate console/demo-data/v1
```
