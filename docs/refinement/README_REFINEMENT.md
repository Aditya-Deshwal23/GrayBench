# GrayBench refinement package — 29 Nov 2026

The complete system-refinement, product-hardening and research-quality audit of GrayBench. The research identity and the
approved decision (**SELECT WITH CONDITIONS**, system under test **C3-CG2**) are unchanged.

**Recommendation:** continue; implement C3-CG2 as **C3-CG2.1**; apply the category-A changes now; add five P0 gate conditions,
including a new noise-calibration gate at Gate B0.

## Read in this order

1. `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` — executive summary, baseline assessment, audit of areas A–H, research and
   technology review, before/after table, frozen decisions, unresolved risks, final recommendation.
2. `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md` — every finding with problem, evidence, change, acceptance, regression risk and
   verification; the do-not-implement list; the implementation sequence; milestone exit criteria.
3. `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` — tests AT-U, AT-S, AT-I, AT-K, AT-R, AT-O, AT-X and AT-P, each with status (PASSED here / DONE / NOT RUN / NOT VERIFIED).
4. `GRAYBENCH_UPDATED_RISK_REGISTER.md` — RR-01…RR-30, scored.
5. `GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md` — target customer, alternatives, three stages, friction, roles, claims not to make.
6. `GRAYBENCH_REFINEMENT_DECISION_LOG.md` — R-001…R-022, experiment-set records, deviations.
7. `amendments/` — dated, append-only blocks for the six source-of-truth files and the final package.

## Evidence (everything executed in this audit)

`evidence/audit6/`:
- pre-registration `PREREG_AUDIT6.md` and addendum `PREREG_AUDIT6_ADD1.md`, with SHA-256 stamps written before the runs;
- experiment code: `est2.py`, `est2b.py`, `aud1.py`;
- the candidate fix `c3cg2_1_candidate.py` and the test-only `SimXCounterReset`;
- tests in `tests/test_audit6.py`;
- analysis scripts `analyze_*.py`, `check_candidate_parity.py`;
- raw and summary results in `results/`, including the terminal outputs `pytest_audit6.txt`, `pytest_gb5_regression.txt` and `candidate_parity.txt`.

`evidence/gobench/`: `latency_test.go` and `latency.txt` (decision-arithmetic latency percentiles), plus the earlier
`core_test.go` and `bench.txt`.

To rerun, put the original `frozen/` (from the research evidence zip, `exp/`) and `gb5/` (from the final package,
`experiments_v2/gb5`) next to `audit6/` under one root, then:

```
cd audit6 && python3 -m pytest -q -rxX tests/          # 9 passed, 1 xfailed
python3 est2.py 2 && python3 analyze_est2.py           # ~2.5 min on 2 cores
python3 aud1.py 2 && python3 analyze_aud1.py           # ~1.2 min
python3 est2b.py 2 && python3 analyze_est2b.py         # ~0.5 min
python3 check_candidate_parity.py                      # 36/36 identical
cd ../gobench && go test -run 'Latency|RouteNeverPicksExcluded' -count=1 -v
```

No frozen file, raw result or pre-registration was modified. Nothing ran on Envoy, Envoy Gateway or Kubernetes. Nothing was
pushed to any repository.
