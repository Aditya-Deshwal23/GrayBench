"""Native-first operator experiment (PREREG4.md). Fresh seeds 60000-60015. No tuning: all parameters fixed in PREREG4.md before the first run."""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from gripsim2.engine import Sim2
from gripsim2.model import K
from gripsim2.policies import mu_log, AL0
from gripsim2.switch_policies import SwitchLB
import run3
from scen3 import SC3, ORDER
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results4"); os.makedirs(RES, exist_ok=True)
SEEDS = list(range(60000, 60016)); P3 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results3", "frozen3.json")))["params"]
REF = ["lor", "c3", "c3cls", "c3caps", "peakpc", "prequal"]
SW = {"sw_ex_fast": dict(actuator="ex", scrape=1000.0, lag=500.0), "sw_ex_prom": dict(actuator="ex", scrape=15000.0, lag=5000.0),
      "sw_pc_fast": dict(actuator="pc", scrape=1000.0, lag=500.0), "sw_pc_prom": dict(actuator="pc", scrape=15000.0, lag=5000.0)}
ARMS = REF + list(SW)

class SimSW(Sim2):                                    # backend-side evidence: EVERY completion on the backend, whichever gateway sent it
    def _finish(self, p, S):
        op = getattr(self, "_swop", None)
        if op is not None and not p.mirror and p.k < K:
            req = self.reqs[p.lid]; r = math.log(max(S, 0.5)) - mu_log(p.k, req.x) - AL0[p.rep]; op.observe(p.rep, p.k, -1.2 if r < -1.2 else (2.5 if r > 2.5 else r), self.now)
        super()._finish(p, S)

def run_one(scn, seed, arm):
    if arm in REF: return run3.run_one(scn, seed, arm, P3)
    s = SimSW(dict(SC3[scn]), seed, SwitchLB, **SW[arm]); m = s.run(); m.update(scenario=scn, seed=seed, arm=arm); ev = s._swop.events
    aff = set(SC3[scn].get("aff") or []); cellf = [f for f in s.flist if f[0] == 0]; on = [e for e in ev if e[1] in ("EXCL", "SWITCH")]
    m["actions"] = len(on); m["wrong_class_actions"] = sum(1 for e in on if e[3] not in aff)
    m["false_excl"] = sum(1 for e in on if e[1] == "EXCL" and s.fault_mult(e[2], e[3], e[0]) < 1.4)
    if cellf:
        _, rep, ck, _, sg, t0, t1, rp = cellf[0]; a = [e for e in on if e[3] == ck and e[0] >= t0]; m["t_act_s"] = (a[0][0] + 2000.0 - t0) / 1000.0 if a else float("nan")
        off = [e for e in ev if e[3] == ck and e[1] in ("RESTORE", "REVERT")]; last_on = max([e[0] for e in a], default=-1)
        rr = [e for e in off if e[0] >= t1 and e[0] >= last_on]; m["t_revert_s"] = (rr[0][0] + 2000.0 - t1) / 1000.0 if rr else float("nan")
    else: m["t_act_s"] = m["t_revert_s"] = float("nan")
    return m

def test(budget=240.0):
    path = f"{RES}/test4_by_seed.csv"; t0 = time.time(); df = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    done = set(zip(df.scenario, df.arm, df.seed)) if len(df) else set(); rows = []
    for scn in ORDER:
        for a in ARMS:
            need = [sd for sd in SEEDS if (scn, a, sd) not in done]
            if not need: continue
            if time.time() - t0 > budget: break
            for sd in need:
                try: rows.append(run_one(scn, sd, a))
                except Exception as ex: print("RUN FAILED", scn, a, sd, repr(ex), flush=True)
    if rows: (pd.concat([df, pd.DataFrame(rows)], ignore_index=True) if len(df) else pd.DataFrame(rows)).to_csv(path, index=False)
    left = sum(1 for s in ORDER for a in ARMS for sd in SEEDS if (s, a, sd) not in done) - len(rows); print(f"added {len(rows)} runs in {time.time()-t0:.0f}s; remaining ~{left}", flush=True)

if __name__ == "__main__": test(float(sys.argv[1]) if len(sys.argv) > 1 else 240.0)
