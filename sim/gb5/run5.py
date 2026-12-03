"""PREREG5 runner. Phases: dev (seeds 70000-70007, design iteration, exploratory), val (71000-71011, tuning/selection),
conf (72000-72029, confirmatory, frozen), stress (73000-73019, exploratory robustness). Resumable: keyed by (scenario, arm, seed).
Usage: python run5.py <phase> [arm,arm,...|ALL] [scenario,...|PRIMARY|STRESS|ALL] [workers]"""
import json, math, os, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import pandas as pd
from multiprocessing import Pool
from simx import SimX
from gripsim2 import policies as P
from gripsim2.caps_policies import OrcaWRR, C3Rank, C3Class
from c3cg2 import C3CG2, C3CapsX
from baselines5 import PeakPC, OracleEvidence
from scen5 import SC5, PRIMARY, STRESS

SEEDS = {"dev": list(range(70000, 70008)), "val": list(range(71000, 71012)), "conf": list(range(72000, 72030)), "stress": list(range(73000, 73020))}
RES = os.path.join(HERE, "results"); os.makedirs(RES, exist_ok=True)
TUNED = os.path.join(RES, "tuned5.json")

# v2 building blocks (option dicts for C3CG2; anything not given = v1)
SAFE = dict(plaus=True, epoch=True, censor=True)
B = dict(evidence="bus")
V2S = dict(evidence="bus", load="share", occ="backend", probes="excl", pbudget="fleet", **SAFE)       # per-gateway pickers + evidence bus
V2G = dict(evidence="bus", load="global", occ="global", probes="excl", pbudget="fleet", **SAFE)       # one shared picker (exact global view)

DEV_ARMS = {
 "c3cg_v1": (C3CapsX, {}),
 "E": (C3CG2, dict(B)),
 "E_Lshare": (C3CG2, dict(B, load="share")),
 "E_Lglobal": (C3CG2, dict(B, load="global")),
 "E_Lbackend": (C3CG2, dict(B, load="backend")),
 "E_Lshare_Ob": (C3CG2, dict(B, load="share", occ="backend")),
 "E_Lglobal_Og": (C3CG2, dict(B, load="global", occ="global")),
 "L_share_only": (C3CG2, dict(load="share", occ="backend")),
 "v2s": (C3CG2, dict(V2S)),
 "v2g": (C3CG2, dict(V2G)),
 "v2s_voi": (C3CG2, dict(V2S, probes="voi")),
 "v2s_noprobe": (C3CG2, dict(V2S, probes="none")),
 "v2s_x2": (C3CG2, dict(V2S, expo=2.0)),
 "v2s_x1": (C3CG2, dict(V2S, expo=1.0)),
 "v2s_k1": (C3CG2, dict(V2S, kappa=1.0)),
 "v2s_zb": (C3CG2, dict(V2S, z=2.935)),
 "v2s_d500": (C3CG2, dict(V2S, xdelay=500.0)),
 "v2s_d2000": (C3CG2, dict(V2S, xdelay=2000.0)),
 "v2s_nosafe": (C3CG2, dict(V2S, plaus=False, epoch=False, censor=False)),
 "v2s_lor": (C3CG2, dict(V2S, rank="lor")),
 "v2s_pe": (C3CG2, dict(V2S, rank="pe")),
 "v2g_x2": (C3CG2, dict(V2G, expo=2.0)),
 "oracle_ev": (OracleEvidence, dict(V2S)),
 # dev batch 2 (added after dev batch 1; still dev seeds only)
 "v2g_x1": (C3CG2, dict(V2G, expo=1.0)),
 "v2s_x1_f": (C3CG2, dict(V2S, expo=1.0, fresh=True)),
 "v2s_x2_f": (C3CG2, dict(V2S, expo=2.0, fresh=True)),
 "v2g_x2_f": (C3CG2, dict(V2G, expo=2.0, fresh=True)),
 "v2s_x1_bt2": (C3CG2, dict(V2S, expo=1.0, fresh=True, bad_ticks=2)),
 "v2s_x1_d500": (C3CG2, dict(V2S, expo=1.0, fresh=True, xdelay=500.0)),
 "v2s_x1_zb": (C3CG2, dict(V2S, expo=1.0, fresh=True, z=2.935)),
}

def base_arms(p):
    """Competitors with their tunable parameters (PREREG5 section 4: equal validation budget of 3 settings per tunable arm)."""
    return {
     "rr": (P.RR, {}), "lor": (P.LOR, {}),
     "envoy_od": (P.EnvoyPC, dict(consec=p.get("od_consec", 5), base_ej=p.get("od_base_ej", 30000.0))),
     "peakpc": (PeakPC, dict(tau=p.get("pe_tau", 10000.0))),
     "orca_cls": (OrcaWRR, dict(per_class=True, period=p.get("orca_period", 1000.0), blackout=2000.0)),
     "c3": (C3Rank, dict(alpha=p.get("c3_alpha", 0.9))),
     "c3cls": (C3Class, dict(a_cell=p.get("c3cls_a", 0.25), tau=p.get("c3cls_tau", 8000.0))),
     "prequal": (P.Prequal, dict(q_rif=p.get("pq_q", 0.5))),
     "c3cg_v1": (C3CapsX, {}),
    }

def val_arms():
    from prereg5_config import GRID, CLASSES, FIXED
    A = {}
    for name, (param, vals) in GRID.items():
        cls, base = CLASSES[name]
        for v in vals: A[f"{name}@{param}={v}"] = (cls, dict(base, **{param: v}))
    A.update(FIXED); A["c3cg_v1"] = (C3CapsX, {}); return A

def conf_arms():
    from prereg5_config import GRID, CLASSES, FIXED, ABLATIONS, STRESS_EXTRA
    chosen = json.load(open(TUNED))["chosen"]; A = {}
    for name, (param, vals) in GRID.items():
        cls, base = CLASSES[name]; A[name] = (cls, dict(base, **{param: chosen[name]}))
    A.update(FIXED); A["c3cg_v1"] = (C3CapsX, {}); pg = A["c3cg2_pg"][1]
    for ab, mod in ABLATIONS.items():
        if mod is None: mod = dict(expo=3.0 if pg["expo"] != 3.0 else 1.0)
        A[ab] = (C3CG2, dict(pg, **mod))
    for ab, mod in STRESS_EXTRA.items(): A[ab] = (C3CG2, dict(pg, **mod))
    A["oracle_ev"] = (OracleEvidence, dict(pg)); return A

def arm_table(phase):
    if phase == "val": return val_arms()
    if phase in ("conf", "stress"): return conf_arms()
    p = json.load(open(TUNED))["params"] if os.path.exists(TUNED) and phase == "dev_tuned" else {}
    A = dict(base_arms(p)); A.update(DEV_ARMS); return A

def run_one(args):
    scn, seed, arm, phase = args; A = arm_table(phase); cls, kw = A[arm]; t0 = time.time()
    try:
        m = SimX(dict(SC5[scn]), seed, cls, **kw).run()
    except Exception as ex:
        return dict(scenario=scn, seed=seed, arm=arm, status="FAILED", error=repr(ex)[:300], trace=traceback.format_exc()[-600:])
    m.update(scenario=scn, seed=seed, arm=arm, status="ok", wall_s=time.time() - t0); return m

def run(phase, arms, scens, workers=2, seeds=None):
    path = os.path.join(RES, f"{phase}.csv"); seeds = seeds or SEEDS[phase]
    df = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    done = set(zip(df.scenario, df.arm, df.seed)) if len(df) else set()
    todo = [(s, sd, a, phase) for s in scens for a in arms for sd in seeds if (s, a, sd) not in done]
    print(f"{phase}: {len(todo)} runs to do ({len(done)} done)", flush=True); rows = []; t0 = time.time(); last = t0
    with Pool(workers) as pool:
        for i, m in enumerate(pool.imap_unordered(run_one, todo, chunksize=2)):
            rows.append(m)
            if time.time() - last > 60 or i == len(todo) - 1:
                df = pd.concat([df, pd.DataFrame(rows)], ignore_index=True) if len(df) else pd.DataFrame(rows); df.to_csv(path, index=False); rows = []; last = time.time()
                print(f"  {i+1}/{len(todo)} {time.time()-t0:.0f}s", flush=True)
    return path

if __name__ == "__main__":
    phase = sys.argv[1]; A = arm_table(phase)
    arms = list(A) if len(sys.argv) < 3 or sys.argv[2] == "ALL" else sys.argv[2].split(",")
    sc_arg = sys.argv[3] if len(sys.argv) > 3 else "PRIMARY"
    scens = PRIMARY if sc_arg == "PRIMARY" else STRESS if sc_arg == "STRESS" else list(SC5) if sc_arg == "ALL" else sc_arg.split(",")
    run(phase, arms, scens, int(sys.argv[4]) if len(sys.argv) > 4 else 2)
