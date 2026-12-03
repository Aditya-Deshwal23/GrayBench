"""Pre-registered confirmatory analysis for PREREG5 (seeds 72000-72029) + exploratory stress analysis (73000-73019).
Every number reported in the GrayBench package comes from the files this script writes (results/gate5_eval.json, *.csv)."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import numpy as np, pandas as pd
from stats5 import paired, holm, noninf_p, means, regret_table, boot_maxregret
from scen5 import PRIMARY, CONTROLS, FAULTS_P, STRESS
from prereg5_config import (H1_SCENARIOS, H1_EFFECT, H1_MIN_PASS, NONINF_MARGIN, DEPLOYABLE_EG, CONTRIB, LITERATURE, H6_FE_MAX, H6_PROBE_MAX,
                            ALPHA, BOOT, ABLATIONS)

RES = os.path.join(HERE, "results")
raw = pd.read_csv(os.path.join(RES, "conf.csv")); failed = raw[raw.status != "ok"]; df = raw[raw.status == "ok"].copy()
V2, SH, V1 = "c3cg2_pg", "c3cg2_sh", "c3cg_v1"
MAIN = ["rr", "lor", "envoy_od", "orca_cls", "peakpc", "c3", "c3cls", "prequal", V1, V2, SH]
ABL = list(ABLATIONS)
REG_ARMS = MAIN + ABL                                      # every confirmatory arm except the oracle enters the regret minimum
G = {"rows": int(len(raw)), "failed_runs": int(len(failed)), "requests": int(df.n.sum()), "seeds": sorted(df.seed.unique().tolist()),
     "arms": sorted(df.arm.unique().tolist()), "scenarios": PRIMARY}
M = means(df, REG_ARMS, PRIMARY); R = regret_table(M); mx = R.max()
ci, _ = boot_maxregret(df, REG_ARMS, PRIMARY, B=BOOT)
G["worst_case_regret"] = {a: dict(value=float(mx[a]), ci=list(ci[a]), worst_scenario=str(R[a].idxmax())) for a in mx.sort_values().index}
M.round(4).to_csv(os.path.join(RES, "conf_means_np99_aff.csv")); R.round(4).to_csv(os.path.join(RES, "conf_regret.csv"))
Mo = means(df, REG_ARMS + ["oracle_ev"], PRIMARY); Mo.round(4).to_csv(os.path.join(RES, "conf_means_with_oracle.csv"))

def fam(pairs, metric="np99_aff"):
    rs = [paired(df, s, a, b, metric) for (s, a, b) in pairs]; adj = holm([r["p"] for r in rs])
    for r, q in zip(rs, adj): r["p_holm"] = float(q)
    return rs

# H1
h1 = fam([(s, V2, V1) for s in H1_SCENARIOS]); n1 = sum(1 for r in h1 if r["pct"] <= H1_EFFECT and r["p_holm"] < ALPHA)
G["H1"] = dict(results=h1, n_pass=n1, needed=H1_MIN_PASS, passed=bool(n1 >= H1_MIN_PASS))
# H2 non-inferiority vs v1
h2 = [paired(df, s, V2, V1) for s in PRIMARY]; pn = [noninf_p(r, NONINF_MARGIN) for r in h2]; adj = holm(pn)
for r, p, q in zip(h2, pn, adj): r["p_noninf"] = p; r["p_noninf_holm"] = float(q)
G["H2"] = dict(results=h2, passed=bool(all(r["p_noninf_holm"] < ALPHA for r in h2)), n_fail=int(sum(1 for r in h2 if r["p_noninf_holm"] >= ALPHA)))
# H3/H4 bootstrap separation
def sep(comps): return {c: dict(v2=list(ci[V2]), comp=list(ci[c]), separated=bool(ci[V2][1] < ci[c][0]), v2_value=float(mx[V2]), comp_value=float(mx[c])) for c in comps}
G["H3"] = dict(per=sep(DEPLOYABLE_EG + CONTRIB)); G["H3"]["passed"] = all(v["separated"] for v in G["H3"]["per"].values())
G["H4"] = dict(per=sep(LITERATURE)); G["H4"]["passed"] = all(v["separated"] for v in G["H4"]["per"].values())
# H5 vs lor
h5 = [paired(df, s, V2, "lor") for s in PRIMARY]; G["H5"] = dict(results=h5, passed=bool(all(r["hi"] < NONINF_MARGIN for r in h5)))
# H6 safety
fe = df[(df.arm == V2) & df.scenario.isin(CONTROLS)].groupby("scenario").false_excl_episodes.mean()
v2runs = df[df.arm == V2]; Rmax = v2runs.max_excluded_frac.max(); probe = v2runs.probe_load_frac.max()
G["H6"] = dict(false_excl_per_run_controls={s: float(v) for s, v in fe.items()}, max_excluded_frac=float(Rmax), max_probe_load_frac=float(probe),
               a=bool((fe <= H6_FE_MAX).all()), b=bool(Rmax <= 2 / 5 + 1e-9), c=bool(probe <= H6_PROBE_MAX))
G["H6"]["passed"] = G["H6"]["a"] and G["H6"]["b"] and G["H6"]["c"]
# H7 vs peakpc, H8 sh vs pg
h7 = fam([(s, V2, "peakpc") for s in FAULTS_P]); G["H7"] = dict(results=h7, wins=int(sum(1 for r in h7 if r["p_holm"] < ALPHA and r["pct"] < 0)), losses=int(sum(1 for r in h7 if r["p_holm"] < ALPHA and r["pct"] > 0)))
h8 = fam([(s, SH, V2) for s in PRIMARY]); G["H8"] = dict(results=h8, sh_better=int(sum(1 for r in h8 if r["p_holm"] < ALPHA and r["pct"] < 0)), sh_worse=int(sum(1 for r in h8 if r["p_holm"] < ALPHA and r["pct"] > 0)))
# H9 ablations (ablation / full): positive = removing the component hurts
G["H9"] = {}
for ab in ABL:
    rs = fam([(s, ab, V2) for s in PRIMARY]); worse = [r["scenario"] for r in rs if r["p_holm"] < ALPHA and r["pct"] > 0]; better = [r["scenario"] for r in rs if r["p_holm"] < ALPHA and r["pct"] < -5]
    G["H9"][ab] = dict(results=rs, sig_worse_without=worse, sig_better_without=better, retained_with_evidence=bool(worse and not better), worst_case_regret=float(mx[ab]))
# R2 screen and decisions
G["R2_max_regret_le_2"] = {a: bool(R[a].max() <= 2.0) for a in MAIN}
D1 = G["H1"]["passed"] and G["H2"]["passed"] and G["H6"]["passed"]
G["decision"] = dict(D1=D1, D2=bool(D1 and G["H3"]["passed"]), D3=bool(G["H4"]["passed"]), K1=not (G["H1"]["passed"] and G["H2"]["passed"]), K2=not G["H6"]["passed"])
# secondary metrics
SEC = ["good_aff", "np99_unaff", "good_unaff", "ttd_s", "rec_s", "collat_frac", "false_excl_episodes", "any_false_excl", "probe_load_frac", "extra_load", "fail_pct", "max_excluded_frac"]
sec = df[df.arm.isin(MAIN + ["oracle_ev"])].groupby(["scenario", "arm"])[SEC].mean(); sec.round(4).to_csv(os.path.join(RES, "conf_secondary.csv"))
G["rec_s_missing_frac"] = {a: float(df[(df.arm == a) & df.scenario.isin([s for s in FAULTS_P if s not in ("cpu4u", "pool2")])].rec_s.isna().mean()) for a in MAIN}
# all pairwise effects of V2 vs every main arm (for the package tables)
allp = [paired(df, s, V2, b) for s in PRIMARY for b in MAIN if b != V2]; pd.DataFrame(allp).to_csv(os.path.join(RES, "conf_effects_v2_vs_all.csv"), index=False)
json.dump(G, open(os.path.join(RES, "gate5_eval.json"), "w"), indent=1, default=float)
print(json.dumps(dict(rows=G["rows"], failed=G["failed_runs"], requests=G["requests"], H1=(G["H1"]["n_pass"], G["H1"]["passed"]), H2=G["H2"]["passed"],
                      H3=G["H3"]["passed"], H4=G["H4"]["passed"], H5=G["H5"]["passed"], H6=G["H6"]["passed"], H7=(G["H7"]["wins"], G["H7"]["losses"]),
                      H8=(G["H8"]["sh_better"], G["H8"]["sh_worse"]), decision=G["decision"]), indent=1))
print(pd.Series({a: v["value"] for a, v in G["worst_case_regret"].items()}).round(3).to_string())

# ---------------- exploratory stress family ----------------
sp = os.path.join(RES, "stress.csv")
if os.path.exists(sp):
    st = pd.read_csv(sp); sf = st[st.status != "ok"]; st = st[st.status == "ok"]
    SA = [a for a in ["lor", "peakpc", "prequal", "c3cls", V1, V2, SH, "pg_noSafe"] if a in set(st.arm)]
    MS = means(st, SA, [s for s in STRESS if s in set(st.scenario)]); MS.round(4).to_csv(os.path.join(RES, "stress_means_np99_aff.csv"))
    eff = []
    for s in MS.index:
        for b in [V1, "peakpc", "lor", "prequal", SH, "pg_noSafe"]:
            if b in SA:
                r = paired(st, s, V2, b)
                if r: eff.append(r)
    pd.DataFrame(eff).to_csv(os.path.join(RES, "stress_effects.csv"), index=False)
    S2 = ["ttd_s", "rec_s", "false_excl_episodes", "probe_load_frac", "np99_unaff", "good_aff", "fail_pct", "max_excluded_frac"]
    st.groupby(["scenario", "arm"])[S2].mean().round(4).to_csv(os.path.join(RES, "stress_secondary.csv"))
    print("stress rows", len(st), "failed", len(sf))
