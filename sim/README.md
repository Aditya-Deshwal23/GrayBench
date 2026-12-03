# sim/ — the frozen reference simulator (P-M0.2)

Everything here is simulation evidence: **`SIM`** (simulator runs) and **`UNIT`** (unit tests, invariants, parity).
Nothing in `sim/` ran on Envoy, Envoy Gateway or Kubernetes.

## Subfolders

| Path | What it is | Editable? |
|---|---|---|
| `frozen/` | `gripsim2` simulator (engine, policies, `caps/`), the PREREG3/PREREG4 runners (`run2.py`, `run3.py`, `run4.py`, `scen.py`, `scen3.py`), analyses, `results3/` (incl. `frozen3.json`), `results4/`, FREEZE3 manifest, PREREG4 stamp, `tests/` | **no** (FREEZE3 17, PREREG4_STAMP 15) |
| `gb5/` | PREREG5 study: `simx.py` (Sim2 extension), `c3cg2.py` (C3-CG2), baselines, 18 PRIMARY + 32 STRESS scenarios, `run5.py`, `results/` (incl. `conf.csv`), `tests/` | **no** (PREREG5_STAMP 22, FREEZE5 23) |
| `audit6/` | 2026-11-29 refinement audit: `c3cg2_1_candidate.py` (**C3CG2_1** = C3-CG2 + share re-base on a pod epoch change, R-004), EST-2/EST-2b/AUD-1, `results/`, `tests/` | **no** (AUDIT6_STAMP 6, ADD1 3) |
| `gobench/` | Go decision-arithmetic latency benchmark (Go 1.24.7 at the time) | **no** |
| `golden/` | P-M0.2: `tests/test_repro_cell.py`, `results/parity_540.txt`. P-M0.3: C3-CG2.1 golden vectors — `recorder.py`, `generate.py`, `compare.py`, `DESIGN.md`, `SCHEMA.md`, `schema_v1.json`, `vectors/` (234 + `INDEX.json`), `tests/test_generate.py` | yes |
| `README_experiments_v2.md`, `requirements-frozen.txt`, `PROVENANCE.json` | Final-package README of the study; the pinned environment; SHA-256 of every imported file (186 entries) | README: no; requirements: pins on user decision; PROVENANCE: append entries only |

## Rules

- The frozen trees (`frozen/`, `gb5/`, `audit6/`, `gobench/`) are never edited, formatted, linted or "improved"
  (`CLAUDE.md` §2 rule 9). `make verify-frozen` checks every file against its recorded SHA-256 and runs in `make check`
  and in the pre-push hook.
- New code that drives the frozen simulator lives in `sim/golden/` or `tools/sim/` and imports the frozen modules
  read-only (via `sys.path`), with `PYTHONDONTWRITEBYTECODE=1` / `sys.dont_write_bytecode` so no cache is written.
- C3-CG2 is the system under test; C3-CG2.1 (`audit6/c3cg2_1_candidate.py:C3CG2_1`, PG options of
  `run5.conf_arms()["c3cg2_pg"][1]`) is its implementation version. Golden vectors never come from `C3Caps` or v1.

## Environment (D-024)

Python 3.13.18, numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, pandas 3.0.5, matplotlib 3.11.2, pytest 9.1.1
(`requirements-frozen.txt`). Install: `python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev]' -r
sim/requirements-frozen.txt`.

## Running

| Command | What | Expected |
|---|---|---|
| `make sim-test` | `cd sim/frozen && python -m unittest discover -s tests` | 34 OK |
| | `cd sim/gb5 && python -m pytest -q tests` | 11 passed |
| | `cd sim/audit6 && python -m pytest -q -rx tests` | 9 passed, 1 xfailed (finding A-3; correct) |
| | `pytest sim/golden/tests`: `test_repro_cell.py` (cell2 / c3caps / 50003 via `run3.run_one`, `frozen3.json` params, np99_aff 0.595726) and `test_generate.py` (determinism, schema, invariants, 16 case properties, comparator) | 22 passed |
| `make golden` | `sim/golden/compare.py --regenerate`: `generate.py` into a temporary directory, compared with `golden/vectors` | 234 vectors match; Go parity: none until P-M6.2 |
| `make sim-parity` (`JOBS=8` default) | `tools/sim/parity_c3cg2_1.py`: C3CG2_1 on 18 PRIMARY scenarios × seeds 72000–72029 vs `gb5/results/conf.csv` `c3cg2_pg` | 540/540 within 1e-12 relative |
| `make verify-frozen` | hashes: PROVENANCE, PREREG5_STAMP, FREEZE5, FREEZE3, PREREG4_STAMP, AUDIT6 | ALL OK |

## Parity result (2026-12-03, darwin/arm64, `SIM`)

`sim/golden/results/parity_540.txt`: 540/540 within 1e-12 relative; 539/540 bit-identical to the stored CSV text.
The exception, `classw2` / 72004, differs by 41 ULP (9.1e-15 absolute). In the same environment the **frozen**
`gb5/c3cg2.C3CG2` with the same options gives the same value as `C3CG2_1` (1.5126874004044293), so C3-CG2.1 and C3-CG2
agree bit-for-bit on that row; the difference is between this platform and the one that wrote `conf.csv`
(cause NOT VERIFIED).
