"""Markdown tables for 08_BENCHMARK_AND_RESULTS.md, generated from result files only (no hand-typed numbers)."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import numpy as np, pandas as pd
from scen5 import PRIMARY, STRESS, CONTROLS, FAULTS_P
from stats5 import tci, paired

RES = os.path.join(HERE, "results"); OUT = os.path.join(RES, "tables"); os.makedirs(OUT, exist_ok=True)
G = json.load(open(os.path.join(RES, "gate5_eval.json"))); T = json.load(open(os.path.join(RES, "tuned5.json")))
conf = pd.read_csv(os.path.join(RES, "conf.csv")); conf = conf[conf.status == "ok"]
L = []
def P(s=""): L.append(s)
def f(x, d=3): return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"
def pct(r): return f"{r['pct']:+.1f}% [{r['lo']:+.1f}, {r['hi']:+.1f}]"

P("### T-A. Data volume"); P("| phase | seeds | scenarios | arms | runs | failed | measured requests |"); P("|---|---|---|---|---|---|---|")
for ph, fn in (("development", "dev.csv"), ("validation", "val.csv"), ("confirmatory", "conf.csv"), ("stress", "stress.csv")):
    p = os.path.join(RES, fn)
    if os.path.exists(p):
        d = pd.read_csv(p); ok = d[d.status == "ok"]
        P(f"| {ph} | {int(ok.seed.min())}–{int(ok.seed.max())} ({ok.seed.nunique()}) | {ok.scenario.nunique()} | {ok.arm.nunique()} | {len(d)} | {int((d.status != 'ok').sum())} | {int(ok.n.sum()):,} |")
e = pd.read_csv(os.path.join(RES, "estbench.csv")); P(f"| EST-1 | 74000–{74000 + e.seed.nunique() - 1} ({e.seed.nunique()}) | 36 rate×slowdown cells | {e.rule.nunique()} rules | {len(e)} rule-runs | 0 | — |")

P(); P("### T-B. Worst-case regret, confirmatory PRIMARY family (18 scenarios, 30 paired seeds; oracle excluded from the minimum)")
P("| rank | arm | worst-case regret | 95 % bootstrap interval | worst scenario |"); P("|---|---|---|---|---|")
for i, (a, v) in enumerate(sorted(G["worst_case_regret"].items(), key=lambda x: x[1]["value"])):
    P(f"| {i+1} | {a} | {v['value']:.3f} | [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}] | {v['worst_scenario']} |")

M = pd.read_csv(os.path.join(RES, "conf_means_with_oracle.csv"), index_col=0)
A = ["lor", "envoy_od", "peakpc", "prequal", "c3cls", "c3cg_v1", "c3cg2_pg", "c3cg2_sh", "oracle_ev"]
P(); P("### T-C. Mean affected-class p99/SLO per scenario (30 seeds; lower is better; bold = best non-oracle)")
P("| scenario | " + " | ".join(A) + " |"); P("|---|" + "---|" * len(A))
for s in PRIMARY:
    row = M.loc[s]; best = min(row[a] for a in A if a != "oracle_ev")
    P(f"| {s} | " + " | ".join((f"**{row[a]:.3f}**" if (a != "oracle_ev" and abs(row[a] - best) < 1e-12) else f"{row[a]:.3f}") for a in A) + " |")

P(); P("### T-D. Pre-registered hypotheses (confirmatory)")
P("| hypothesis | result | pass |"); P("|---|---|---|")
P(f"| H1 C3-CG2 vs v1 in 7 multi-gateway fault scenarios (≤ −20 %, Holm p < 0.05, need ≥ 6) | " + "; ".join(f"{r['scenario']} {r['pct']:+.1f}% (p_holm {r['p_holm']:.1e})" for r in G['H1']['results']) + f" → {G['H1']['n_pass']}/7 | {'yes' if G['H1']['passed'] else 'no'} |")
h2fail = [r['scenario'] for r in G['H2']['results'] if r['p_noninf_holm'] >= 0.05]
P(f"| H2 non-inferior to v1 (+5 % margin, Holm) in all 18 | failures: {', '.join(h2fail) if h2fail else 'none'}; worst upper bound {max(r['hi'] for r in G['H2']['results']):+.1f}% | {'yes' if G['H2']['passed'] else 'no'} |")
P(f"| H3 regret interval below each deployable/native arm | " + "; ".join(f"{c}: {'separated' if v['separated'] else 'OVERLAP'} ({v['comp_value']:.2f})" for c, v in G['H3']['per'].items()) + f" | {'yes' if G['H3']['passed'] else 'no'} |")
P(f"| H4 regret interval below each literature approximation | " + "; ".join(f"{c}: {'separated' if v['separated'] else 'OVERLAP'} ({v['comp_value']:.2f})" for c, v in G['H4']['per'].items()) + f" | {'yes' if G['H4']['passed'] else 'no'} |")
worst5 = max(G['H5']['results'], key=lambda r: r['hi'])
P(f"| H5 vs least-request: CI upper < +5 % everywhere | worst: {worst5['scenario']} {pct(worst5)} | {'yes' if G['H5']['passed'] else 'no'} |")
h6 = G['H6']
P(f"| H6 safety: false-exclusion episodes ≤ 0.10/run in controls; I3; probe ≤ 1.6 % | controls: " + ", ".join(f"{s} {v:.3f}" for s, v in h6['false_excl_per_run_controls'].items()) + f"; max excluded frac {h6['max_excluded_frac']:.2f}; max probe {100*h6['max_probe_load_frac']:.2f}% | {'yes' if h6['passed'] else 'no'} |")
P(f"| H7 vs tuned per-class Peak-EWMA in 12 fault scenarios (Holm) | wins {G['H7']['wins']}, losses {G['H7']['losses']}, inconclusive {12 - G['H7']['wins'] - G['H7']['losses']} | reported |")
P(f"| H8 shared picker vs per-gateway (Holm, 18) | shared better in {G['H8']['sh_better']}, worse in {G['H8']['sh_worse']} | reported |")
d = G["decision"]; P(f"| Decision | D1 = {d['D1']}, D2 = {d['D2']}, D3 = {d['D3']}, K1 = {d['K1']}, K2 = {d['K2']} | — |")

P(); P("### T-E. H7 detail: C3-CG2 vs tuned per-class Peak-EWMA (τ = 30 s)")
P("| scenario | change in np99_aff | Holm p | verdict |"); P("|---|---|---|---|")
for r in G["H7"]["results"]:
    v = "C3-CG2 better" if (r['p_holm'] < 0.05 and r['pct'] < 0) else "Peak-EWMA better" if (r['p_holm'] < 0.05 and r['pct'] > 0) else "inconclusive"
    P(f"| {r['scenario']} | {pct(r)} | {r['p_holm']:.1e} | {v} |")

P(); P("### T-F. Component retention (H9): ablation vs full C3-CG2, Holm over 18 scenarios")
P("| ablation | worst-case regret | significantly worse without the component in | significantly better (> 5 %) without it in | retained with evidence |"); P("|---|---|---|---|---|")
for ab, v in G["H9"].items():
    P(f"| {ab} | {v['worst_case_regret']:.3f} | {', '.join(v['sig_worse_without']) or 'none'} | {', '.join(v['sig_better_without']) or 'none'} | {'yes' if v['retained_with_evidence'] else 'no'} |")

P(); P("### T-G. Secondary metrics, mean over the 12 fault scenarios (conf)")
sec = pd.read_csv(os.path.join(RES, "conf_secondary.csv")); sec = sec[sec.scenario.isin(FAULTS_P)]
cols = ["np99_unaff", "good_aff", "ttd_s", "rec_s", "collat_frac", "false_excl_episodes", "probe_load_frac", "fail_pct"]
P("| arm | " + " | ".join(cols) + " |"); P("|---|" + "---|" * len(cols))
for a in ["lor", "envoy_od", "peakpc", "prequal", "c3cls", "c3cg_v1", "c3cg2_pg", "c3cg2_sh", "oracle_ev"]:
    r = sec[sec.arm == a][cols].mean(); P(f"| {a} | " + " | ".join(f(r[c], 3) for c in cols) + " |")
P(); P("rec_s missing (no restore observed before the run ended), share of fault runs: " + ", ".join(f"{a} {100*v:.0f}%" for a, v in G["rec_s_missing_frac"].items()))
ctrl = pd.read_csv(os.path.join(RES, "conf_secondary.csv")); ctrl = ctrl[ctrl.scenario.isin(CONTROLS)]
P(); P("False-exclusion episodes per run in CONTROL scenarios: " + "; ".join(f"{a} {ctrl[ctrl.arm == a].false_excl_episodes.mean():.3f}" for a in ["c3cg_v1", "c3cg2_pg", "c3cg2_sh"]))

P(); P("### T-H. Validation tuning (mean log np99_aff over PRIMARY, seeds 71000–71011; chosen in bold)")
P("| arm | settings → objective |"); P("|---|---|")
for a, tab in T["objective_mean_log_np99"].items():
    P(f"| {a} | " + "; ".join((f"**{k} → {v:.3f}**" if float(k) == float(T['chosen'][a]) else f"{k} → {v:.3f}") for k, v in tab.items()) + " |")

sp = os.path.join(RES, "stress.csv")
if os.path.exists(sp):
    st = pd.read_csv(sp); st = st[st.status == "ok"]; SA = ["lor", "peakpc", "prequal", "c3cls", "c3cg_v1", "c3cg2_pg", "c3cg2_sh", "pg_noSafe"]
    MS = st.groupby(["scenario", "arm"]).np99_aff.mean().unstack()[SA]
    P(); P("### T-I. Stress family (exploratory; 20 seeds; mean np99_aff; bold = best)")
    P("| scenario | " + " | ".join(SA) + " | C3-CG2 vs Peak-EWMA | C3-CG2 vs v1 |"); P("|---|" + "---|" * (len(SA) + 2))
    for s in [x for x in STRESS if x in MS.index]:
        row = MS.loc[s]; best = row.min(); r1 = paired(st, s, "c3cg2_pg", "peakpc"); r2 = paired(st, s, "c3cg2_pg", "c3cg_v1")
        P(f"| {s} | " + " | ".join((f"**{row[a]:.3f}**" if abs(row[a] - best) < 1e-12 else f"{row[a]:.3f}") for a in SA) + f" | {pct(r1)} | {pct(r2)} |")
    R = MS.div(MS.min(axis=1), axis=0); P(); P("Stress worst-case regret (exploratory): " + "; ".join(f"{a} {R[a].max():.2f} ({R[a].idxmax()})" for a in SA))
open(os.path.join(OUT, "results_tables.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))
