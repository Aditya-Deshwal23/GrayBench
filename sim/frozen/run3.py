"""Decision experiment runner (see PREREG3.md and PREREG3_ADDENDUM.md). Usage: python run3.py tune | select | test [budget_s]"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from gripsim2.engine import Sim2
from gripsim2 import policies as P
from gripsim2.policies_post import EnvoyPCEwma
from gripsim2.caps_policies import OrcaWRR, C3Rank, LeaseLOR, CapsPolicy, C3Class, C3Caps
from scen3 import SC3, ORDER
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results3"); os.makedirs(RES, exist_ok=True)
VAL = list(range(40000, 40006)); TEST = list(range(50000, 50016))
G3 = dict(hard=True, use_bounds=True, probe="voi", guard=False, tau=4000.0, tg2=0.36, thr_h=1.5)       # GRIP-3 estimator/actuator parameters, frozen in the earlier study
DEF = dict(cap_ratio=1.5, orca_period=1000.0, orca_cls_period=1000.0, route="p2c", reserve_frac=0.15, c3cls_a=0.25, c3cls_tau=8000.0)
NATIVE = ["lor", "lor_gate", "peakpc", "peakpc_gate", "orca", "orca_gate", "orca_cls", "orca_cls_gate", "prequal", "c3", "c3_gate"]
CAPS = ["R", "R_gate", "R_cert", "R_cert_gate", "R_L"]; NEW = ["c3cls", "c3cls_gate", "c3caps", "c3caps_gate"]
ARMS = NATIVE + ["grip3"] + CAPS[:4] + ["L", "R_L"] + NEW
TUNE_SC = ["cell2", "cell4u", "burst2u", "h4u", "fleet2", "bypass2"]

def arm(name, p):
    gate = dict(mode="gate", cap_ratio=p["cap_ratio"]); lease = dict(mode="lease", cap_ratio=p["cap_ratio"], reserve_frac=p["reserve_frac"])
    R = lambda **k: dict(evidence="receipt", route=p["route"], **dict(G3, **k)); c3c = dict(a_cell=p.get("c3cls_a", 0.25), tau=p.get("c3cls_tau", 8000.0))
    A = {"lor": (P.LOR, {}, None), "lor_gate": (P.LOR, {}, gate), "peakpc": (EnvoyPCEwma, {}, None), "peakpc_gate": (EnvoyPCEwma, {}, gate),
         "orca": (OrcaWRR, dict(per_class=False, period=p["orca_period"], blackout=2000.0), None), "orca_gate": (OrcaWRR, dict(per_class=False, period=p["orca_period"], blackout=2000.0), gate),
         "orca_cls": (OrcaWRR, dict(per_class=True, period=p["orca_cls_period"], blackout=2000.0), None), "orca_cls_gate": (OrcaWRR, dict(per_class=True, period=p["orca_cls_period"], blackout=2000.0), gate),
         "prequal": (P.Prequal, dict(q_rif=0.5), None), "c3": (C3Rank, {}, None), "c3_gate": (C3Rank, {}, gate),
         "grip3": (CapsPolicy, dict(evidence="local", route="argmin", cap="none", **G3), None),
         "R": (CapsPolicy, dict(cap="none", **R()), None), "R_gate": (CapsPolicy, dict(cap="none", **R()), gate),
         "R_cert": (CapsPolicy, dict(cap="cert", **R()), None), "R_cert_gate": (CapsPolicy, dict(cap="cert", **R()), gate),
         "c3cls": (C3Class, c3c, None), "c3cls_gate": (C3Class, c3c, gate),
         "c3caps": (C3Caps, dict(cap="none", **R()), None), "c3caps_gate": (C3Caps, dict(cap="none", **R()), gate),
         "L": (LeaseLOR, {}, lease), "R_L": (CapsPolicy, dict(cap="lease", **R()), lease)}
    return A[name]

def run_one(scn, seed, name, p):
    cls, kw, adm = arm(name, p); cfg = dict(SC3[scn])
    if adm: cfg["admit"] = adm
    m = Sim2(cfg, seed, cls, **kw).run(); m.update(scenario=scn, seed=seed, arm=name); return m

def mlog(arm_name, p, scs, seeds): return float(np.mean([math.log(run_one(s, sd, arm_name, p)["np99_aff"]) for s in scs for sd in seeds]))

def tune():
    p = dict(DEF); log = {}; t0 = time.time()
    for key, vals, a in (("cap_ratio", [1.25, 1.5, 2.0], "lor_gate"), ("orca_period", [1000.0, 3000.0, 10000.0], "orca"), ("orca_cls_period", [1000.0, 3000.0, 10000.0], "orca_cls"),
                         ("route", ["argmin", "p2c"], "R_gate"), ("reserve_frac", [0.10, 0.15, 0.25], "R_L"), ("c3cls_a", [0.15, 0.25, 0.5], "c3cls"), ("c3cls_tau", [4000.0, 8000.0, 16000.0], "c3cls")):
        sc_ = {v: mlog(a, dict(p, **{key: v}), TUNE_SC, VAL) for v in vals}; p[key] = min(sc_, key=sc_.get); log[f"{a}.{key}"] = {str(k): v for k, v in sc_.items()}
        print(a, key, {k: round(v, 3) for k, v in sc_.items()}, "->", p[key], f"{time.time()-t0:.0f}s", flush=True)
        json.dump(dict(params=p, log=log, val_seeds=VAL, objective="mean log np99_aff over " + ",".join(TUNE_SC)), open(f"{RES}/tuned3.json", "w"), indent=1)

def select():
    p = json.load(open(f"{RES}/tuned3.json"))["params"]; t0 = time.time(); seeds = VAL[:4]; vp = f"{RES}/validation3_by_seed.csv"
    old = pd.read_csv(vp) if os.path.exists(vp) else pd.DataFrame(); have = set(zip(old.scenario, old.arm, old.seed)) if len(old) else set(); rows = old.to_dict("records") if len(old) else []
    for scn in ORDER:
        for a in NATIVE + CAPS + NEW:
            for sd in seeds:
                if (scn, a, sd) not in have: rows.append(run_one(scn, sd, a, p))
        print("validated", scn, f"{time.time()-t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(vp, index=False)
    df = pd.DataFrame(rows)
    ml = lambda sub: sub.groupby(["scenario", "arm"]).np99_aff.apply(lambda x: float(np.mean(np.log(x)))).unstack()
    t = ml(df); best_native = {s: t.loc[s, NATIVE].idxmin() for s in ORDER}; best_caps = t[CAPS].mean(axis=0).idxmin(); mean_new = {a: float(t[a].mean()) for a in NEW}
    json.dump(dict(params=p, best_native_by_scenario=best_native, best_caps_arm=best_caps, caps_mean_log_by_arm={a: float(t[a].mean()) for a in CAPS}, new_mean_log_by_arm=mean_new, test_seeds=TEST), open(f"{RES}/frozen3.json", "w"), indent=1)
    print(json.dumps(dict(best_native=best_native, best_caps=best_caps, caps_mean_log={a: round(float(t[a].mean()), 3) for a in CAPS}, new_mean_log={a: round(v, 3) for a, v in mean_new.items()}), indent=1))

def test(budget=240.0):
    fz = json.load(open(f"{RES}/frozen3.json")); p = fz["params"]; path = f"{RES}/test3_by_seed.csv"; t0 = time.time()
    df = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(); done = set(zip(df.scenario, df.arm, df.seed)) if len(df) else set(); rows = []
    for scn in ORDER:
        for a in ARMS:
            need = [sd for sd in TEST if (scn, a, sd) not in done]
            if not need: continue
            if time.time() - t0 > budget: break
            for sd in need:
                try: rows.append(run_one(scn, sd, a, p))
                except Exception as ex: print("RUN FAILED", scn, a, sd, repr(ex), flush=True)
    if rows: (pd.concat([df, pd.DataFrame(rows)], ignore_index=True) if len(df) else pd.DataFrame(rows)).to_csv(path, index=False)
    left = sum(1 for s in ORDER for a in ARMS for sd in TEST if (s, a, sd) not in done) - len(rows); print(f"added {len(rows)} runs in {time.time()-t0:.0f}s; remaining ~{left}", flush=True)

if __name__ == "__main__":
    {"tune": tune, "select": select}.get(sys.argv[1], lambda: test(float(sys.argv[2]) if len(sys.argv) > 2 else 240.0))()
