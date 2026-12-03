"""Validation tuning and final-algorithm selection exactly as PREREG5 section 4. Reads results/val.csv, writes results/tuned5.json."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import numpy as np, pandas as pd
from prereg5_config import GRID, TIE_TOL
from scen5 import PRIMARY
from stats5 import means, regret_table

df = pd.read_csv(os.path.join(HERE, "results", "val.csv")); bad = int((df.status != "ok").sum()); df = df[df.status == "ok"]
obj = df[df.scenario.isin(PRIMARY)].groupby("arm").np99_aff.apply(lambda x: float(np.mean(np.log(x)))).to_dict()
chosen, table = {}, {}
for name, (param, vals) in GRID.items():
    keys = [f"{name}@{param}={v}" for v in vals]; sc = {k: obj[k] for k in keys}
    best = min(sc.values()); pick = next(v for v, k in zip(vals, keys) if math.exp(sc[k] - best) <= 1 + TIE_TOL)
    chosen[name] = pick; table[name] = {str(v): sc[k] for v, k in zip(vals, keys)}
tuned_arms = [f"{n}@{GRID[n][0]}={chosen[n]}" for n in GRID] + ["lor", "rr", "c3cg_v1"]
M = means(df, tuned_arms, PRIMARY); R = regret_table(M); mx = R.max()
pg, sh = f"c3cg2_pg@expo={chosen['c3cg2_pg']}", f"c3cg2_sh@expo={chosen['c3cg2_sh']}"
final = "c3cg2_sh" if mx[sh] < mx[pg] / 1.05 else "c3cg2_pg"
out = dict(chosen=chosen, objective_mean_log_np99=table, validation_worst_case_regret={a: float(mx[a]) for a in mx.sort_values().index},
           final_algorithm=final, rule="c3cg2_pg unless c3cg2_sh worst-case regret is >5% lower", failed_runs=bad, seeds=sorted(df.seed.unique().tolist()))
json.dump(out, open(os.path.join(HERE, "results", "tuned5.json"), "w"), indent=1)
print(json.dumps({k: out[k] for k in ("chosen", "final_algorithm", "failed_runs")}, indent=1)); print(mx.sort_values().round(3).to_string())
