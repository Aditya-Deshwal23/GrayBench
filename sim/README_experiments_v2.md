# experiments_v2 — code and raw data of the PREREG5 study (simulation only)

Evidence level: **Simulator-tested** (performance) and **Unit-tested** (invariants, parity). Nothing here ran on Envoy,
Envoy Gateway or Kubernetes.

## Layout

| Path | Contents |
|---|---|
| `gb5/simx.py` | behaviour-preserving extension of the frozen `gripsim2.engine.Sim2` (R > 5, receipt counters, receipt faults, probe accounting, heavy-tailed workload) |
| `gb5/c3cg2.py` | C3-CG2 policy family (subclasses the frozen C3-CG v1 so the v1 option set reproduces stored results) |
| `gb5/baselines5.py` | tunable per-class Peak-EWMA wrapper; oracle-evidence headroom arm |
| `gb5/scen5.py` | 18 PRIMARY + 32 STRESS scenarios |
| `gb5/run5.py`, `gb5/conf.sh` | resumable runner (dev / val / conf / stress) |
| `gb5/prereg5_config.py`, `gb5/PREREG5.md`, `gb5/PREREG5_STAMP.json` | pre-registration (stamped before validation) |
| `gb5/tune5.py`, `gb5/FREEZE5_MANIFEST.json` | validation tuning and selection; freeze before confirmatory |
| `gb5/stats5.py`, `gb5/analyze5.py`, `gb5/make_figs5.py` | statistics, pre-registered analysis, figures |
| `gb5/estbench.py` | EST-1 estimator benchmark |
| `gb5/summarize5.py`, `gb5/dev_report.py` | Markdown tables (T-A…T-I), development report |
| `gb5/package5.py` | packaging only, written after all analyses: builds `results/benchmark_summary.json`; changes no result |
| `gb5/tests/` | parity (stored set-A rows reproduced), invariant and mechanism tests |
| `gb5/results/` | raw per-run CSVs (dev, val, conf, stress, estbench), `tuned5.json`, `gate5_eval.json`, tables, logs |
| `gb5/reproduce_v2.sh` | quick reproduction (tests, hashes, bit-for-bit cells, regenerated analysis) or `full` |
| `gobench/` | Go decision-cost microbenchmark (stdlib only) and its output |

## Reproduce

Unzip `graybench-research-evidence.zip`, copy its `exp/` folder to `<root>/frozen/`, copy `gb5/` to `<root>/gb5/`, then
`cd <root>/gb5 && ./reproduce_v2.sh` (run here with Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, matplotlib
3.11.2, pytest 9.1.1; Go 1.24.7 for the microbenchmark). `./reproduce_v2.sh full` re-runs
validation, confirmatory, stress and EST-1 (measured here on 2 cores: 13 + 26 + 18 + 0.5 min). Go microbenchmark: `cd gobench && go test -bench . -benchtime 2s`.

The frozen simulator files are never modified; their SHA-256 values are in both manifests and match `FREEZE3_MANIFEST.json`
of the original package.

Quick mode was re-checked on a fresh copy of this folder (29 Nov 2026): 11/11 tests pass, 22 + 23 hashes identical, 6/6
stored confirmatory cells re-run bit-for-bit, and the regenerated `gate5_eval.json`, `tuned5.json`, regret, effect and
stress tables are byte-identical to the files shipped here (24 s on 2 cores).
