"""Pre-registered analysis for PREREG4.md (seeds 60000-60015). Paired by seed; Student-t on per-seed log ratios; bootstrap over seeds for max-regret."""
import json, math, os
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "results4")
df = pd.read_csv(f"{RES}/test4_by_seed.csv")
ORDER = ["h2", "h4u", "cell2", "cell4u", "fleet2", "classw2", "burst2u", "bypass2", "capdrop2"]
FAULT = ["cell2", "cell4u", "bypass2"]; NOHARM = ["h2", "h4u", "fleet2", "classw2", "burst2u", "capdrop2"]
SWA = ["sw_ex_fast", "sw_ex_prom", "sw_pc_fast", "sw_pc_prom"]


def tci(x):
    x = np.asarray(x, float); n = len(x); m = x.mean(); se = x.std(ddof=1) / math.sqrt(n); h = stats.t.ppf(.975, n - 1) * se
    return m, m - h, m + h


def pl(s, a, b, metric="np99_aff"):
    A = df[(df.scenario == s) & (df.arm == a)].set_index("seed")[metric].sort_index(); B = df[(df.scenario == s) & (df.arm == b)].set_index("seed")[metric].sort_index()
    j = A.index.intersection(B.index); A, B = A[j], B[j]; ok = (A > 0) & (B > 0) & A.notna() & B.notna(); lr = np.log(A[ok].values / B[ok].values)
    m, lo, hi = tci(lr)
    return dict(pct=100 * (math.exp(m) - 1), lo=100 * (math.exp(lo) - 1), hi=100 * (math.exp(hi) - 1), wins=int((lr < 0).sum()), n=len(lr))


G = {"rows": int(len(df)), "requests": int(df.n.sum()), "arms": sorted(df.arm.unique()), "seeds": int(df.seed.nunique())}
M = df.groupby(["scenario", "arm"]).np99_aff.mean().unstack().loc[ORDER]; GP = df.groupby(["scenario", "arm"]).good_aff.mean().unstack().loc[ORDER]
reg = M.div(M.min(axis=1), axis=0); maxreg = reg.max(axis=0); G["max_regret"] = {a: float(maxreg[a]) for a in maxreg.sort_values().index}
gdef = 100 - GP + 1; G["goodput_max_regret"] = {a: float(v) for a, v in gdef.div(gdef.min(axis=1), axis=0).max(axis=0).sort_values().items()}
rng = np.random.default_rng(0); seeds = sorted(df.seed.unique()); piv = {s: df[df.scenario == s].pivot(index="seed", columns="arm", values="np99_aff") for s in ORDER}; Bs = []
for _ in range(2000):
    idx = rng.integers(0, len(seeds), len(seeds)); mm = pd.DataFrame({s: piv[s].iloc[idx].mean() for s in ORDER}).T; Bs.append(mm.div(mm.min(axis=1), axis=0).max(axis=0))
Bs = pd.DataFrame(Bs); ci = {a: [float(Bs[a].quantile(.025)), float(Bs[a].quantile(.975))] for a in Bs.columns}; G["max_regret_ci"] = ci
best_other = min([a for a in maxreg.index if a not in SWA], key=lambda a: maxreg[a])
G["SW1"] = dict(best_other=best_other, sw_ex_fast=float(maxreg["sw_ex_fast"]), other=float(maxreg[best_other]), ci_sw=ci["sw_ex_fast"], ci_other=ci[best_other],
                passed=bool(maxreg["sw_ex_fast"] <= maxreg.min() + 1e-12 and ci["sw_ex_fast"][1] < ci[best_other][0]))


def sw2(arm, thr): r = {s: pl(s, arm, "lor") for s in FAULT}; return dict(per=r, passed=all(v["pct"] <= -thr and v["hi"] < 0 for v in r.values()))
def sw3(arm): r = {s: pl(s, arm, "lor") for s in NOHARM}; return dict(per=r, passed=all(v["hi"] < 5 for v in r.values()))
def sw4(arm):
    d = df[df.arm == arm]; act = d.groupby("scenario").actions.mean(); wr = d.groupby("scenario").wrong_class_actions.mean(); fe = d.groupby("scenario").false_excl.mean()
    ok = all(act[s] <= 0.5 for s in NOHARM) and all(wr[s] <= 0.25 for s in FAULT) and all(fe[s] <= 0.25 for s in ORDER)
    return dict(actions={s: float(act[s]) for s in ORDER}, wrong_class={s: float(wr[s]) for s in FAULT}, false_excl={s: float(fe[s]) for s in ORDER}, passed=bool(ok))


for a in SWA: G[f"SW2_{a}"] = sw2(a, 30); G[f"SW3_{a}"] = sw3(a); G[f"SW4_{a}"] = sw4(a)
c2 = df[df.scenario == "cell2"]; G["SW5"] = {a: dict(t_act_median_s=float(c2[c2.arm == a].t_act_s.median()), t_revert_median_s=float(c2[c2.arm == a].t_revert_s.median()),
                                               t_act_missing=int(c2[c2.arm == a].t_act_s.isna().sum()), t_revert_missing=int(c2[c2.arm == a].t_revert_s.isna().sum())) for a in SWA}
G["SW5"]["passed_fast"] = bool(G["SW5"]["sw_ex_fast"]["t_act_median_s"] <= 15 and G["SW5"]["sw_ex_fast"]["t_revert_median_s"] <= 45)
G["SW5"]["passed_prom"] = bool(G["SW5"]["sw_ex_prom"]["t_act_median_s"] <= 45 and G["SW5"]["sw_ex_prom"]["t_revert_median_s"] <= 120)
r6 = {s: pl(s, "sw_ex_prom", "lor") for s in ["cell2", "cell4u"]}; G["SW6"] = dict(per=r6, passed=all(v["pct"] <= -15 and v["hi"] < 0 for v in r6.values()))
G["vs_peakpc"] = {a: {s: pl(s, a, "peakpc") for s in ORDER} for a in ["sw_ex_fast", "sw_pc_fast"]}
G["vs_c3caps"] = {a: {s: pl(s, a, "c3caps") for s in ORDER} for a in ["sw_ex_fast", "sw_pc_fast"]}
G["vs_prequal"] = {a: {s: pl(s, a, "prequal") for s in ORDER} for a in ["sw_ex_fast", "sw_pc_fast"]}
D1 = G["SW2_sw_ex_fast"]["passed"] and G["SW3_sw_ex_fast"]["passed"] and G["SW4_sw_ex_fast"]["passed"]
D3 = (not D1) and G["SW2_sw_pc_fast"]["passed"] and G["SW3_sw_pc_fast"]["passed"] and G["SW4_sw_pc_fast"]["passed"]
G["decision"] = "D1" + ("+D2" if G["SW6"]["passed"] else "") if D1 else ("D3" if D3 else "D4")
json.dump(G, open(f"{RES}/gate4_eval.json", "w"), indent=1, default=float)
M.round(3).to_csv(f"{RES}/means_np99_aff.csv"); GP.round(2).to_csv(f"{RES}/means_good_aff.csv"); reg.round(3).to_csv(f"{RES}/regret_np99.csv")
df.groupby(["scenario", "arm"])[["np99_unaff", "fail_pct", "extra_load", "goodput"]].mean().round(4).to_csv(f"{RES}/secondary_means.csv")
print(json.dumps(dict(rows=G["rows"], requests=G["requests"], decision=G["decision"], SW1=G["SW1"]["passed"],
                      SW2={a: G[f"SW2_{a}"]["passed"] for a in SWA}, SW3={a: G[f"SW3_{a}"]["passed"] for a in SWA}, SW4={a: G[f"SW4_{a}"]["passed"] for a in SWA},
                      SW5=(G["SW5"]["passed_fast"], G["SW5"]["passed_prom"]), SW6=G["SW6"]["passed"]), indent=1))
