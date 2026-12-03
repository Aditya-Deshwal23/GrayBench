"""Protocol (written before any confirmatory run):
  seeds: ML training 10000-10149 | validation/tuning 20000-20005 | CONFIRMATORY TEST 30000-30019 (touched only after freeze)
  1. `tune`   : choose hyper-parameters of every policy on VALIDATION seeds only (objective: mean log SLO-normalised affected-class p99)
  2. `select` : per scenario choose the 'best non-ML baseline' on VALIDATION seeds (lowest mean np99_aff among non-ML policies)
  3. FREEZE   : params + selection written to results/frozen.json; nothing below may change them
  4. `test`   : run the full grid on test seeds (matched workloads / faults / telemetry across policies), resumable
Primary endpoint: SLO-normalised p99 (np99_aff) and SLO goodput (good_aff) of the AFFECTED classes during the fault window.
Secondary: unaffected-class latency (collateral), steady-state regression, detection/recovery, false exclusions, extra load."""
import os as _os
GRIP_ROOT = _os.environ.get('GRIP_ROOT') or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
import json, math, os, pickle, sys, time
sys.path.insert(0, (GRIP_ROOT + ""))
import numpy as np, pandas as pd
from gripsim2.engine import Sim2
from gripsim2 import policies as P, ml as ML
from scen import SCEN, CORE, ROBUST

RES = (GRIP_ROOT + "/results"); VAL = list(range(20000, 20006)); TEST = list(range(30000, 30020))
NONML = ["lor", "peak_ewma", "prequal", "envoy_pc", "ejector", "hedge_adaptive", "matrix_rules", "cell_ewma", "replica_ratio", "heur_resource", "polish"]
CORE_POL = ["rr"] + NONML + ["linear", "gbdt", "hci_soft", "grip3"]
ROB_POL = ["lor", "prequal", "envoy_pc", "ejector", "matrix_rules", "polish", "gbdt", "grip3"]
ABL = ["grip3_nopool", "grip3_noattr", "grip3_noprobe", "grip3_withguard", "grip3_nowork", "gbdt_notele", "oracle"]
ABL_SC = ["cell_abrupt", "cell_rare", "cell_extreme", "cell_mild", "staggered", "resource_db", "fleet_uniform", "class_wide", "fleet_sync_resource", "overload", "mix_shift", "capacity_change"]   # = P u N u {cell_mild}; extended before any ablation block ran
DEF = dict(q_rif=0.34, ej_thr=2.0, mx_thr=2.5, theta=1.0, tau=8000.0, tg2=0.64, pol_thr=2.2, g_thr=2.2, g_tau=8000.0, g_tg2=0.64)
_M = None
def mlm():
    global _M
    if _M is None: _M = pickle.load(open(f"{RES}/ml_models.pkl", "rb"))["models"]
    return _M

def make(name, p):
    M = mlm() if ("gbdt" in name or name == "linear") else None
    g3 = dict(hard=True, use_bounds=True, probe="voi", guard=False, tau=p["g_tau"], tg2=p["g_tg2"], thr_h=p["g_thr"])
    R = {"rr": (P.RR, {}), "lor": (P.LOR, {}), "peak_ewma": (P.PeakEWMA, {}), "prequal": (P.Prequal, dict(q_rif=p["q_rif"])), "envoy_pc": (P.EnvoyPC, {}),
         "ejector": (P.Ejector, dict(thr=p["ej_thr"])), "hedge_adaptive": (P.HedgeAdaptive, {}), "matrix_rules": (P.MatrixRules, dict(thr=p["mx_thr"])),
         "cell_ewma": (P.CellEWMA, dict(tau=p["tau"])), "replica_ratio": (P.ReplicaRatio, {}), "heur_resource": (P.HeurResource, dict(theta=p["theta"])),
         "polish": (P.Polish, dict(hard=True, probe="uniform", tau=p["tau"], thr_h=p["pol_thr"], tg2=p["tg2"])),
         "hci_soft": (P.HCI, dict(tau=p["g_tau"], tg2=p["g_tg2"])), "grip3": (P.HCI, g3), "oracle": (P.Oracle, dict(hard=False)),
         "grip3_nopool": (P.CellEWMA, dict(g3, tau=p["g_tau"])), "grip3_noattr": (P.HCI, dict(g3, attr=False, capchk=False)), "grip3_noprobe": (P.HCI, dict(g3, probe="none")),
         "grip3_withguard": (P.HCI, dict(g3, guard=True)), "grip3_nowork": (P.HCI, dict(g3, wait="count"))}
    if M:
        R["linear"] = (ML.MLPol, dict(model=M["linear_full"]["model"], cols=M["linear_full"]["cols"])); R["gbdt"] = (ML.MLPol, dict(model=M["gbdt_full"]["model"], cols=M["gbdt_full"]["cols"]))
        R["gbdt_notele"] = (ML.MLPol, dict(model=M["gbdt_notele"]["model"], cols=M["gbdt_notele"]["cols"]))
    return R[name]

def run_one(scn, seed, pol, p, scdict=None):
    cls, kw = make(pol, p); m = Sim2(scdict or SCEN[scn], seed, cls, **kw).run(); m.update(scenario=scn, seed=seed, policy=pol); return m

def tune(part="A"):
    """Balanced objective (same for every policy): mean log SLO-normalised p99 of the affected classes over FAULT scenarios AND no-fault /
    non-attributable scenarios, so hair-trigger detectors pay for false positives. 4 validation seeds per scenario."""
    sel = ["cell_abrupt", "cell_rare", "replica_wide", "resource_db", "staggered", "steady", "mix_shift", "fleet_uniform", "class_wide"]; seeds = VAL[:4]; t0 = time.time()
    path = f"{RES}/tuned.json"
    T = json.load(open(path)) if (part == "B" and os.path.exists(path)) else dict(params=dict(DEF), tuning_log={}, val_seeds=seeds, objective="mean log np99_aff over " + ",".join(sel))
    p = T["params"]
    def obj(pol, pp): return float(np.mean([math.log(run_one(s, sd, pol, pp)["np99_aff"]) for s in sel for sd in seeds]))
    A = [("prequal", "q_rif", [0.34, 0.5, 0.67]), ("ejector", "ej_thr", [1.3, 1.6, 2.0, 3.0]), ("matrix_rules", "mx_thr", [1.4, 1.8, 2.5, 3.5]), ("heur_resource", "theta", [0.15, 0.5, 1.0, 2.0])]
    Bg = [("cell_ewma", "tau", [4000.0, 6000.0, 8000.0, 12000.0]), ("polish", "pol_thr", [1.5, 1.8, 2.5, 3.5]), ("polish", "tg2", [0.36, 0.64]),
          ("grip3", "g_tau", [3000.0, 4000.0, 6000.0, 8000.0]), ("grip3", "g_tg2", [0.25, 0.36, 0.64]), ("grip3", "g_thr", [1.5, 1.8, 2.2, 3.0])]
    for pol, key, vals in (A if part == "A" else Bg):
        sc_ = {v: obj(pol, dict(p, **{key: v})) for v in vals}; p[key] = min(sc_, key=sc_.get); T["tuning_log"][f"{pol}.{key}"] = {str(a_): c for a_, c in sc_.items()}
        print(pol, key, {k: round(v, 3) for k, v in sc_.items()}, "->", p[key], f"{time.time()-t0:.0f}s", flush=True)
    T["params"] = p; json.dump(T, open(path, "w"), indent=1)

def select():
    p = json.load(open(f"{RES}/tuned.json"))["params"]; rows = []; t0 = time.time()
    for scn in list(SCEN):
        for pol in NONML:
            for sd in VAL[:4]: rows.append(run_one(scn, sd, pol, p))
        print("validated", scn, f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(rows); df.to_csv(f"{RES}/validation_by_seed.csv", index=False)
    best = {s: df[df.scenario == s].groupby("policy").np99_aff.apply(lambda x: float(np.nanmean(np.log(x)))).idxmin() for s in SCEN}
    json.dump(dict(params=p, best_nonml_by_scenario=best, test_seeds=TEST, frozen_note="frozen before any test-seed run"), open(f"{RES}/frozen.json", "w"), indent=1); print(best)

def test(budget=230.0):
    fz = json.load(open(f"{RES}/frozen.json")); p = fz["params"]; path = f"{RES}/test_by_seed.csv"; t0 = time.time()
    df = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(); done = set(zip(df.scenario, df.policy, df.seed)) if len(df) else set(); rows = []
    plan = [(s, pol) for s in CORE for pol in CORE_POL] + [(s, pol) for s in ROBUST for pol in ROB_POL] + [(s, pol) for s in ABL_SC for pol in ABL]
    for scn, pol in plan:
        need = [sd for sd in TEST if (scn, pol, sd) not in done]
        if not need: continue
        if time.time() - t0 > budget: break
        for sd in need:
            try: rows.append(run_one(scn, sd, pol, p))
            except Exception as ex: print("RUN FAILED", scn, pol, sd, repr(ex), flush=True)
    if rows:
        out = pd.concat([df, pd.DataFrame(rows)], ignore_index=True) if len(df) else pd.DataFrame(rows); out.to_csv(path, index=False)
    left = sum(1 for (s, pol) in plan for sd in TEST if (s, pol, sd) not in done) - len(rows)
    print(f"added {len(rows)} runs in {time.time()-t0:.0f}s; remaining ~{left} runs", flush=True)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "tune": tune(sys.argv[2] if len(sys.argv) > 2 else "A")
    elif cmd == "select": select()
    elif cmd == "test": test(float(sys.argv[2]) if len(sys.argv) > 2 else 230.0)
