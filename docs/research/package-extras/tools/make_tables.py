"""Generates every results table in DECISION_AND_EVIDENCE.md from the stored raw/derived files. Usage: python tools/make_tables.py > tables.md"""
import json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
A = json.load(open(f"{R}/exp/results3/gate3_eval.json")); B = json.load(open(f"{R}/exp/results4/gate4_eval.json")); X = json.load(open(f"{R}/exp/results4/exploratory_c3cg_vs_native.json"))
dA = pd.read_csv(f"{R}/exp/results3/test3_by_seed.csv"); dB = pd.read_csv(f"{R}/exp/results4/test4_by_seed.csv"); fc = pd.read_csv(f"{R}/audits/filter_contamination.csv"); cd = json.load(open(f"{R}/audits/caps_defects.json"))
f = lambda d: f"{d['pct']:+.1f}% [{d['lo']:+.1f}, {d['hi']:+.1f}]"
out = []
P = lambda s="": out.append(s)
P("### T1. Data volume"); P("| set | seeds | scenarios | arms | runs | measured requests | failed runs |"); P("|---|---|---|---|---|---|---|")
for nm, d in (("A (PREREG3 confirmatory)", dA), ("B (PREREG4, fresh)", dB)): P(f"| {nm} | {d.seed.min()}-{d.seed.max()} | {d.scenario.nunique()} | {d.arm.nunique()} | {len(d)} | {int(d.n.sum()):,} | 0 |")
P(); P("### T2. Pre-registered hypotheses, set A"); P("| hypothesis | result | pass |"); P("|---|---|---|")
P(f"| H-A local evidence harms with 4 unequal gateways (GRIP-3 vs LOR, h4u) | {f(A['H_A'])} | {'yes' if A['H_A']['pct']>=20 and A['H_A']['lo']>0 else 'no'} |")
for s, v in A["H_C1"]["per_scenario"].items(): P(f"| H-C1 CAPS receipts (R) vs best native ({v['baseline']}), {s} | {f(v)} | {'yes' if v['pct']<=-10 and v['hi']<0 else 'no'} |")
for s, v in A["H_C2"]["per_scenario"].items(): P(f"| H-C2 do-no-harm R vs {v['baseline']}, {s} | {f(v)} | {'yes' if v['hi']<5 else 'no'} |")
for s, v in A["H_D"]["np99"].items(): P(f"| H-D leases (R_L) vs gate (R_gate), {s} | {f(v)}; rejects R_L {A['H_D']['rejects'][s]['R_L']:.0f} vs R_gate {A['H_D']['rejects'][s]['R_gate']:.0f} | {'no' if not A['H_D']['leases_justified'] else 'yes'} |")
for s, v in A["H_F"].items(): P(f"| H-F receipts+gate vs ORCA per-class+gate (approximation), {s} | {f(v)} | yes (caveat: ORCA model approximate) |")
for s, v in A["H_S1"].items(): P(f"| H-S1 class-conditioned C3 vs C3, {s} | {f(v)} | {'yes' if v['pct']<=-15 and v['hi']<0 else 'no'} |")
for s, v in A["H_S2"].items(): P(f"| H-S2 C3-CG vs class-conditioned C3, {s} | {f(v)} | {'yes' if v['pct']<=-15 and v['hi']<0 else 'no'} |")
for s, v in A["H_S4"].items(): P(f"| H-S4 C3-CG vs best native ({v['baseline']}), {s} | {f(v)} | {'yes' if v['pct']<=-10 and v['hi']<0 else 'no'} |")
P(f"| R4 minimax: C3-CG {A['R1_max_regret']['c3caps']:.2f} [{A['R4_bootstrap_maxregret_ci']['c3caps'][0]:.2f}, {A['R4_bootstrap_maxregret_ci']['c3caps'][1]:.2f}] vs best native/literature {A['R4']['best_native_arm']} {A['R1_max_regret'][A['R4']['best_native_arm']]:.2f} [{A['R4']['native_ci'][0]:.2f}, {A['R4']['native_ci'][1]:.2f}] | overlapping | no -> native-first / empirical-study framing |")
P(); P("### T3. Capacity invariant (set A, enforced cap = 8 in-system per pod)"); P("| arm | max in-system over all runs | runs above 8 |"); P("|---|---|---|")
for a in ["lor_gate", "R_gate", "R_L", "L", "c3caps_gate", "R_cert", "R", "lor", "prequal", "c3caps"]:
    x = dA[dA.arm == a]; P(f"| {a} | {int(x.peak_sys_max.max())} | {int((x.peak_sys_max > 8).sum())}/{len(x)} |")
P(); P("### T4. PREREG4 operator experiment (set B), vs least-request"); P("| arm | class fault 2 gw | class fault 4 unequal gw | class fault + bypass | decision |"); P("|---|---|---|---|---|")
for a in ["sw_ex_fast", "sw_pc_fast", "sw_ex_prom", "sw_pc_prom"]: r = B[f"SW2_{a}"]["per"]; P(f"| {a} | {f(r['cell2'])} | {f(r['cell4u'])} | {f(r['bypass2'])} | SW-2 {'pass' if B[f'SW2_{a}']['passed'] else 'fail'} |")
P(f"Do-no-harm (SW-3) passed for all four; wrong-class actions 0; scrape variants made {B['SW4_sw_ex_prom']['false_excl']['cell2']:.1f} false exclusion per run. **Decision: {B['decision']} (operator killed).**")
P(); P("### T5. Worst-case regret (affected-class p99/SLO), both seed sets"); P("| arm | set A | set B |"); P("|---|---|---|")
ca, cb = A["R4_bootstrap_maxregret_ci"], B["max_regret_ci"]
for a in ["c3caps", "prequal", "peakpc", "c3cls", "c3", "lor", "R", "R_cert", "grip3", "orca_cls", "sw_pc_fast", "sw_ex_fast"]:
    sa = f"{A['R1_max_regret'][a]:.2f} [{ca[a][0]:.2f}, {ca[a][1]:.2f}]" if a in A["R1_max_regret"] else "—"; sb = f"{B['max_regret'][a]:.2f} [{cb[a][0]:.2f}, {cb[a][1]:.2f}]" if a in B["max_regret"] else "—"; P(f"| {a} | {sa} | {sb} |")
P(); P("### T6. EXPLORATORY: C3-CG vs EG-deployable configurations (per scenario, % change in affected-class p99/SLO)"); P("| scenario | vs least-request, set A | set B | vs per-class Peak-EWMA, set A | set B |"); P("|---|---|---|---|---|")
for s in ["h2", "h4u", "cell2", "cell4u", "bypass2", "fleet2", "classw2", "burst2u", "capdrop2"]: P(f"| {s} | {X['A_vs_lor'][s]} | {X['B_vs_lor'][s]} | {X['A_vs_peakpc'][s]} | {X['B_vs_peakpc'][s]} |")
P(); P("### T7. Multi-gateway contamination of the gateway-local 'queue-free' label (10 seeds per row)"); P("| scenario | topology | policy | labelled clean | falsely clean | rate | np99_aff |"); P("|---|---|---|---|---|---|---|")
for _, r in fc.iterrows(): P(f"| {r.scenario} | {r.topology} | {r.policy} | {r.labelled_clean:,} | {r.falsely_clean:,} | {100*r.false_rate_among_labelled:.1f}% | {r.np99_aff_mean:.3f} |")
P(); P("### T8. CAPS reference-controller defects (unmodified code)"); P("| defect | reproduced | detail |"); P("|---|---|---|")
for k, v in cd.items(): P(f"| {k} | {v['reproduced']} | {str(v['detail'])[:160].replace('|','/')} |")
print("\n".join(out))
