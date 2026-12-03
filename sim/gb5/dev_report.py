"""Exploratory summary of a phase CSV (dev or val). Prints mean np99_aff per scenario x arm, worst-case regret and key paired effects."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import pandas as pd, numpy as np
from stats5 import means, regret_table, paired
from scen5 import PRIMARY, STRESS

phase = sys.argv[1] if len(sys.argv) > 1 else "dev"; fam = sys.argv[2] if len(sys.argv) > 2 else "PRIMARY"
df = pd.read_csv(os.path.join(HERE, "results", f"{phase}.csv")); df = df[df.status == "ok"]
scens = [s for s in (PRIMARY if fam == "PRIMARY" else STRESS) if s in set(df.scenario)]
arms = [a for a in df.arm.unique() if a != "oracle_ev"]
M = means(df, arms, scens); R = regret_table(M); mx = R.max().sort_values()
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print("runs", len(df), "failed", int((pd.read_csv(os.path.join(HERE, "results", f"{phase}.csv")).status != "ok").sum()))
print("\nWORST-CASE REGRET (np99_aff, scenarios:", len(scens), ")"); print(mx.round(3).to_string())
print("\nWORST SCENARIO per arm"); print(R.idxmax().loc[mx.index[:12]].to_string())
show = list(mx.index[:10]) + [a for a in ("c3cg_v1", "lor", "peakpc", "prequal", "oracle_ev") if a in df.arm.unique() and a not in mx.index[:10]]
M2 = means(df, show, scens); print("\nMEANS np99_aff"); print(M2.round(3).to_string())
ref = sys.argv[3] if len(sys.argv) > 3 else "c3cg_v1"
for a in [x for x in mx.index[:6] if x != ref]:
    row = []
    for s in scens:
        r = paired(df, s, a, ref)
        if r: row.append(f"{s}:{r['pct']:+.0f}%[{r['lo']:+.0f},{r['hi']:+.0f}]")
    print(f"\n{a} vs {ref}: " + "  ".join(row))
sec = df[df.arm.isin(show)].groupby("arm")[["false_excl_episodes", "any_false_excl", "probe_load_frac", "extra_load", "max_excluded_frac"]].mean().round(4)
print("\nSAFETY/OVERHEAD (mean over runs)"); print(sec.to_string())
ctrl = df[df.scenario.isin(["h2", "h4u", "fleet2", "classw2", "burst2u", "capdrop2"]) & df.arm.isin(show)]
print("\nfalse-exclusion episodes per run in CONTROL scenarios"); print(ctrl.groupby(["arm"])["false_excl_episodes"].mean().round(3).to_string())
