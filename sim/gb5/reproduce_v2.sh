#!/usr/bin/env bash
# Reproduce the GrayBench v2 (PREREG5) evidence. Layout expected:
#   <root>/frozen/   = exp/ folder of graybench-research-evidence.zip (gripsim2/, scen.py, scen3.py, run3.py, results3/) - read-only
#   <root>/gb5/      = this folder
# Quick mode (~2 min on 2 cores): tests, hash checks, re-run 6 stored confirmatory cells, regenerate analysis and figures.
# Full mode (~70 min on 2 cores): `./reproduce_v2.sh full` re-runs validation, confirmatory, stress and EST-1 (overwrites results/).
set -e; cd "$(dirname "$0")"
echo "== 1. unit, parity and invariant tests"; python3 -m pytest -q tests/ | tail -2
echo "== 2. hash checks (PREREG5 stamp and FREEZE5 manifest)"
python3 - <<'PY'
import json, hashlib, os
for man in ("PREREG5_STAMP.json", "FREEZE5_MANIFEST.json"):
    m = json.load(open(man)); bad = [f for f, h in m["sha256"].items() if f != "gb5/results/val.csv" and hashlib.sha256(open(os.path.join("..", f), "rb").read()).hexdigest() != h]
    print(man, len(m["sha256"]), "files;", "all identical" if not bad else f"CHANGED: {bad}")
PY
echo "== 3. bit-for-bit re-run of stored confirmatory cells"
python3 - <<'PY'
import sys; sys.path.insert(0, "."); import pandas as pd, run5
d = pd.read_csv("results/conf.csv"); bad = 0
for scn, arm, sd in [("cell4u", "c3cg2_pg", 72003), ("cell8z", "c3cg_v1", 72011), ("shift4", "peakpc", 72017), ("burst2u", "prequal", 72005), ("two4u", "pg_noBus", 72021), ("capdrop2", "c3cg2_sh", 72029)]:
    m = run5.run_one((scn, sd, arm, "conf")); r = d[(d.scenario == scn) & (d.arm == arm) & (d.seed == sd)].iloc[0]
    ok = abs(m["np99_aff"] - r["np99_aff"]) <= 1e-12 * max(1, abs(r["np99_aff"])); bad += not ok; print(scn, arm, sd, "IDENTICAL" if ok else "MISMATCH")
sys.exit(1 if bad else 0)
PY
echo "== 4. regenerate tuning, gate evaluation, tables and figures from raw CSVs"
python3 tune5.py > /dev/null && python3 analyze5.py > /dev/null && python3 make_figs5.py > /dev/null && echo "regenerated"
if [ "$1" = "full" ]; then
  echo "== 5. FULL re-run (overwrites results)"; rm -f results/val.csv results/conf.csv results/stress.csv
  python3 run5.py val ALL PRIMARY 2 && python3 tune5.py && ./conf.sh && python3 estbench.py 2 && python3 analyze5.py && python3 make_figs5.py
fi
