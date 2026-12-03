#!/usr/bin/env bash
# Reproduce the GrayBench research evidence. Run from this folder. Deterministic given seeds.
set -e; cd "$(dirname "$0")"
echo "== 1. all unit tests (simulator, CAPS reference controller, admission/lease invariants, operator)"; (cd exp && python3 -m unittest tests.test_gripsim2 tests.test_caps tests.test_caps_integration tests.test_caps_exp tests.test_switch 2>&1 | tail -3)
echo "== 2. bit-for-bit re-run of stored cells (set A and set B)"
(cd exp && python3 - <<'PY'
import json, sys; sys.path.insert(0, '.')
import pandas as pd, run3, run4
p = json.load(open('results3/frozen3.json'))['params']; d3 = pd.read_csv('results3/test3_by_seed.csv'); d4 = pd.read_csv('results4/test4_by_seed.csv'); bad = 0
for scn, a, sd in (('cell2', 'c3caps', 50003), ('burst2u', 'R_L', 50007), ('h4u', 'prequal', 50011)):
    m = run3.run_one(scn, sd, a, p); r = d3[(d3.scenario == scn) & (d3.arm == a) & (d3.seed == sd)].iloc[0]; ok = abs(m['np99_aff'] - r['np99_aff']) < 1e-9; bad += not ok; print(scn, a, sd, 'IDENTICAL' if ok else 'MISMATCH')
for scn, a, sd in (('cell4u', 'sw_ex_fast', 60005), ('bypass2', 'c3caps', 60009)):
    m = run4.run_one(scn, sd, a); r = d4[(d4.scenario == scn) & (d4.arm == a) & (d4.seed == sd)].iloc[0]; ok = abs(m['np99_aff'] - r['np99_aff']) < 1e-9; bad += not ok; print(scn, a, sd, 'IDENTICAL' if ok else 'MISMATCH')
sys.exit(1 if bad else 0)
PY
)
echo "== 3. re-derive the pre-registered gate evaluations and the report tables from raw CSVs"; (cd exp && python3 analyze3.py > /dev/null && python3 analyze4.py > /dev/null && echo "gate3_eval.json and gate4_eval.json regenerated"); python3 tools/make_tables.py > /tmp/graybench_tables_check.md && echo "tables regenerated"
echo "== 4. defect audit of the CAPS reference controller"; (cd audits && python3 -I audit_caps_defects.py | tail -1)
if [ "$1" = "full" ]; then
  echo "== 5. FULL re-run (hours on 1-2 CPUs; overwrites results): tuning, selection, confirmatory set A, set B, contamination audit"
  (cd exp && python3 run3.py tune && python3 run3.py select && for i in $(seq 1 20); do python3 run3.py test 600; done && python3 analyze3.py && for i in 1 2 3; do python3 run4.py 900; done && python3 analyze4.py && python3 audit_filter_contamination.py ../audits/filter_contamination.csv)
fi
