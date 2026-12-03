"""Pre-registered analysis (PREREG3.md + PREREG3_ADDENDUM.md). Paired by seed; Student-t on per-seed log ratios (df = seeds-1); bootstrap over seeds for max-regret."""
import json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "results3")
df = pd.read_csv(f"{RES}/test3_by_seed.csv"); fz = json.load(open(f"{RES}/frozen3.json")); bn = fz["best_native_by_scenario"]; BCAPS = fz["best_caps_arm"]
ORDER = ["h2", "h4u", "cell2", "cell4u", "fleet2", "classw2", "burst2u", "bypass2", "capdrop2"]
NATIVE = ["lor", "lor_gate", "peakpc", "peakpc_gate", "orca", "orca_gate", "orca_cls", "orca_cls_gate", "prequal", "c3", "c3_gate"]
COMPLEX = ["lor", "peakpc", "c3", "prequal", "orca", "orca_cls", "c3cls", "c3caps", "R", "R_cert", "R_gate", "R_cert_gate", "L", "R_L"]
CPX = {a: i for i, a in enumerate(["lor", "lor_gate", "peakpc", "peakpc_gate", "c3", "c3_gate", "prequal", "orca", "orca_gate", "orca_cls", "orca_cls_gate", "c3cls", "c3cls_gate", "c3caps", "c3caps_gate", "grip3", "R", "R_cert", "R_gate", "R_cert_gate", "L", "R_L"])}
def tci(x): x = np.asarray(x, float); n = len(x); m = x.mean(); se = x.std(ddof=1) / math.sqrt(n); h = stats.t.ppf(.975, n - 1) * se; return m, m - h, m + h
def get(s, a, metric): d = df[(df.scenario == s) & (df.arm == a)]; return d.set_index("seed")[metric].sort_index()
def pl(s, a, b, metric="np99_aff"):
    A, B = get(s, a, metric), get(s, b, metric); j = A.index.intersection(B.index); A, B = A[j], B[j]; ok = (A > 0) & (B > 0) & A.notna() & B.notna(); lr = np.log(A[ok].values / B[ok].values)
    m, lo, hi = tci(lr); return dict(pct=100 * (math.exp(m) - 1), lo=100 * (math.exp(lo) - 1), hi=100 * (math.exp(hi) - 1), wins=int((lr < 0).sum()), n=len(lr))
def have(s, *arms): return all(((df.scenario == s) & (df.arm == a)).any() for a in arms)
G = {"best_native": bn, "best_caps_arm_validation": BCAPS}
# ---- means and regret
M = df.groupby(["scenario", "arm"]).np99_aff.mean().unstack(); GP = df.groupby(["scenario", "arm"]).good_aff.mean().unstack(); arms = [a for a in M.columns]
M = M.loc[[s for s in ORDER if s in M.index]]; GP = GP.loc[M.index]
reg = M.div(M.min(axis=1), axis=0); maxreg = reg.max(axis=0); eligible = [a for a in arms if reg[a].max() <= 2.0]
def key(a): return (round(maxreg[a] / 0.05), CPX.get(a, 99))     # ties within ~5% resolved by simplicity
cand = sorted(eligible, key=lambda a: (maxreg[a], CPX.get(a, 99))); best_a = min(cand, key=lambda a: maxreg[a]) if cand else None
tied = [a for a in cand if maxreg[a] <= 1.05 * maxreg[best_a]] if best_a else []; final_a = min(tied, key=lambda a: CPX.get(a, 99)) if tied else None
gdef = (100 - GP + 1); regg = gdef.div(gdef.min(axis=1), axis=0); maxregg = regg.max(axis=0)
G["R1_max_regret"] = {a: float(maxreg[a]) for a in sorted(arms, key=lambda a: maxreg[a])}; G["R2_eligible"] = eligible; G["R1_minimizer"] = best_a; G["R1_tied_within_5pct"] = tied; G["R1_final_by_simplicity"] = final_a
G["R3_goodput_max_regret"] = {a: float(maxregg[a]) for a in sorted(arms, key=lambda a: maxregg[a])}
# R4 bootstrap over seeds
seeds = sorted(df.seed.unique()); rng = np.random.default_rng(0); piv = {s: df[df.scenario == s].pivot(index="seed", columns="arm", values="np99_aff") for s in M.index}; B = []
for _ in range(2000):
    idx = rng.integers(0, len(seeds), len(seeds)); mm = pd.DataFrame({s: piv[s].iloc[idx].mean() for s in piv}).T; B.append((mm.div(mm.min(axis=1), axis=0)).max(axis=0))
B = pd.DataFrame(B); G["R4_bootstrap_maxregret_ci"] = {a: [float(B[a].quantile(.025)), float(B[a].quantile(.975))] for a in arms}
bn_best = min([a for a in NATIVE if a in arms], key=lambda a: maxreg[a]); new_best = min([a for a in arms if a not in NATIVE and a != "grip3"], key=lambda a: maxreg[a])
G["R4"] = dict(best_native_arm=bn_best, best_nonnative_arm=new_best, native_ci=G["R4_bootstrap_maxregret_ci"][bn_best], nonnative_ci=G["R4_bootstrap_maxregret_ci"][new_best],
               nonnative_strictly_better=bool(G["R4_bootstrap_maxregret_ci"][new_best][1] < G["R4_bootstrap_maxregret_ci"][bn_best][0]))
# ---- hypotheses
if have("h4u", "grip3", "lor"): G["H_A"] = pl("h4u", "grip3", "lor")
def cmp_best(arm, scs): return {s: dict(pl(s, arm, bn[s]), baseline=bn[s]) for s in scs if have(s, arm, bn[s])}
c1 = cmp_best(BCAPS, ["cell2", "cell4u", "bypass2"]); G["H_C1"] = dict(arm=BCAPS, per_scenario=c1, passes=sum(1 for v in c1.values() if v["pct"] <= -10 and v["hi"] < 0), needed=2)
c2 = cmp_best(BCAPS, ["h2", "h4u", "fleet2", "classw2", "capdrop2"]); G["H_C2"] = dict(arm=BCAPS, per_scenario=c2, all_noninferior=all(v["hi"] < 5 for v in c2.values()))
G["H_C1_all_caps_arms_exploratory"] = {a: {s: pl(s, a, bn[s]) for s in ["cell2", "cell4u", "bypass2"] if have(s, a, bn[s])} for a in ["R", "R_gate", "R_cert", "R_cert_gate", "R_L"] if a in arms}
if have("burst2u", "R_L", "R_gate"):
    d = {s: pl(s, "R_L", "R_gate") for s in ["burst2u", "bypass2"] if have(s, "R_L", "R_gate")}; rj = {}
    for s in d: ra = df[(df.scenario == s) & (df.arm == "R_L")].rejects.mean(); rb = df[(df.scenario == s) & (df.arm == "R_gate")].rejects.mean(); rj[s] = dict(R_L=float(ra), R_gate=float(rb), fewer_pct=float(100 * (1 - ra / max(rb, 1e-9))))
    G["H_D"] = dict(np99=d, rejects=rj, leases_justified=bool(any(v["pct"] <= -5 and v["hi"] < 0 for v in d.values()) or any(rj[s]["fewer_pct"] >= 30 and d[s]["hi"] < 5 for s in d)))
oc = {a: float(df[df.arm == a].overcap_frac.max()) for a in ["R_cert", "R_gate", "R_L", "lor_gate", "c3_gate", "c3caps_gate"] if a in arms}; G["H_E"] = dict(max_overcap_frac=oc, burst2u_R_cert=float(df[(df.scenario == "burst2u") & (df.arm == "R_cert")].overcap_frac.mean()) if have("burst2u", "R_cert") else None,
    burst2u_lor=float(df[(df.scenario == "burst2u") & (df.arm == "lor")].overcap_frac.mean()))
if "orca_cls_gate" in arms: G["H_F"] = {s: pl(s, "R_gate", "orca_cls_gate") for s in ["cell2", "cell4u"] if have(s, "R_gate", "orca_cls_gate")}
if "R_gate" in arms:
    rr = {}
    for s in ["h2", "h4u", "fleet2", "classw2"]:
        if have(s, "R_gate"): d = df[(df.scenario == s) & (df.arm == "R_gate")]; rr[s] = float((d.rejects / (d.admitted + d.rejects)).mean() * 100)
    G["H_G"] = dict(reject_pct=rr, max_extra_load={a: float(df[df.arm == a].extra_load.max()) for a in ["R", "R_gate", "R_cert", "R_cert_gate", "R_L", "c3caps", "c3caps_gate"] if a in arms})
if have("cell2", "c3cls", "c3"): G["H_S1"] = {s: pl(s, "c3cls", "c3") for s in ["cell2", "cell4u"] if have(s, "c3cls", "c3")}
if have("cell2", "c3caps", "c3cls"): G["H_S2"] = {s: pl(s, "c3caps", "c3cls") for s in ["cell2", "cell4u"] if have(s, "c3caps", "c3cls")}
G["H_S3"] = {a: {s: pl(s, a, "c3") for s in ["h2", "h4u", "fleet2", "classw2", "burst2u", "capdrop2"] if have(s, a, "c3")} for a in ["c3cls", "c3caps"] if a in arms}
if "c3caps" in arms: G["H_S4"] = {s: dict(pl(s, "c3caps", bn[s]), baseline=bn[s]) for s in ["cell2", "cell4u", "bypass2"] if have(s, "c3caps", bn[s])}
json.dump(G, open(f"{RES}/gate3_eval.json", "w"), indent=1, default=float)
M.round(3).to_csv(f"{RES}/means_np99_aff.csv"); GP.round(2).to_csv(f"{RES}/means_good_aff.csv"); reg.round(3).to_csv(f"{RES}/regret_np99.csv")
pd.DataFrame({"fail_pct": df.groupby(["scenario", "arm"]).fail_pct.mean(), "rejects": df.groupby(["scenario", "arm"]).rejects.mean(), "overcap_frac": df.groupby(["scenario", "arm"]).overcap_frac.mean(), "extra_load": df.groupby(["scenario", "arm"]).extra_load.mean(), "np99_unaff": df.groupby(["scenario", "arm"]).np99_unaff.mean()}).round(4).to_csv(f"{RES}/secondary_means.csv")
print(json.dumps({k: G[k] for k in ("R1_minimizer", "R1_tied_within_5pct", "R1_final_by_simplicity", "R2_eligible", "R4")}, indent=1, default=float)); print("rows", len(df), "scenarios", df.scenario.nunique(), "arms", df.arm.nunique(), "seeds", df.seed.nunique())
