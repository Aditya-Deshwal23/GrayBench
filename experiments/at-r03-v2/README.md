# experiments/at-r03-v2/ — AT-R03 v2 validation (`SIM` only)

AT-R03 v2 is the slow-noise estimator of D-059 (`progress-tracker.md`, decision log continuation): pooled per-cell
centring across one deployment's A/A runs, i.i.d. part from the pooled total per-request variance with the
1/(1 − Q̄) factor, delete-one-run jackknife interval. Code: `runner/graybench_runner/noise_v2.py`; validation harness
`runner/graybench_runner/noise_v2_selftest.py`; B0-shaped synthetic streams `replay_synth.b0_receipts`. v1 (D-044,
`noise.py`) stays runnable and is computed on the same streams for comparison only.

Every result here is `SIM` (synthetic healthy streams through the real record schemas, join and frozen estimator). No
real data, no testbed run. Nothing here changes R-009, the 0.10 / 0.02 thresholds, the frozen estimator, `sim/`, the
B0 prereg or B0 values.

| File | What | Seeds |
|---|---|---|
| `results/validation-development.{txt,json}` | development run (Phase 2), full D-059 layout, 20 replicate deployments; not a verdict | 91900–91933 |
| `results/validation-final.{txt,json}` | final validation (Phase 3), run once on committed code; the D-059 verdict | 92000–92033 |

Reproduce (from the repository root, `.venv` active):

```sh
graybench replay --selftest-v2 development --workers 6 --results-dir experiments/at-r03-v2/results
graybench replay --selftest-v2 final --workers 6 --results-dir experiments/at-r03-v2/results
```

Outputs are deterministic for a given seed block (seeded per run as `random.Random(f"{seed}/{replicate}/{run}")`;
the jackknife has no random draw; the v1 comparison's bootstrap uses `numpy.random.default_rng([seed, replicate])`).
Runtime about 4–5 minutes with 6 workers on the Mac.
