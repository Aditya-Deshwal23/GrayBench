"""AUD-1 (refinement audit, exploratory): edge-case scenarios that PREREG5 did not cover, run with the FROZEN PREREG5 arms
(run5.arm_table('conf'), tuned parameters from gb5/results/tuned5.json, read-only) plus one candidate arm.
Seeds 76000-76011 (fresh). Pre-registered in PREREG_AUDIT6.md before any run. Writes only to audit6/results/aud1.csv.

Scenarios
  maj4of6_4u   one pod 8x slower for 4 of its 6 classes (majority of the pod's classes), 4 unequal gateways
  capcell4u    class fault on pod 0 + fleet capacity drop (4 -> 3 worker slots per pod) during the fault
  recover_cool class fault 40-55 s, normal load afterwards (control for recover_hot)
  recover_hot  same fault, then a load surge to ~0.8 utilisation from 55 s (fault has ended): does recovery stall?
  gwadd4       class fault 40-75 s; a 4th gateway joins at 55 s (0 % -> 25 % share)
Candidate arm (NOT adopted; exploratory only)
  cand_probe_hot  C3-CG2 (frozen pg settings) but probes for EXCLUDED/STAGE cells continue while util_high (budget unchanged)
"""
import math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common6  # noqa: F401
import pandas as pd
from multiprocessing import Pool
import scen5, run5
from simx import SimX
from c3cg2 import C3CG2
from gripsim2.model import K, SLO
from gripsim2.engine import TIMEOUT_MS

SEEDS = list(range(76000, 76012))
MIX = [0.38, 0.24, 0.12, 0.14, 0.1, 0.02, 0.0]
B = dict(scen5.SC5["cell4u"]); B.pop("faults", None); B.pop("aff", None)
F = lambda **k: dict(kind="cell", sigma=7.0, t0=40000.0, t1=75000.0, ramp=300.0, **k)
SCN = {
    "maj4of6_4u": dict(B, faults=[F(cls=c, rep=0) for c in range(4)], aff=[0, 1, 2, 3]),
    "capcell4u": dict(B, faults=[F(cls=1)], aff=[1], capacity_changes=[(50000.0, 3)]),
    "recover_cool": dict(B, faults=[dict(F(cls=1), t1=55000.0)], aff=[1]),
    "recover_hot": dict(B, faults=[dict(F(cls=1), t1=55000.0)], aff=[1], phases=[(0.0, 0.2, MIX), (55000.0, 0.34, MIX), (95000.0, 0.2, MIX)]),
    "gwadd4": dict(B, faults=[F(cls=1)], aff=[1], gateway_weights=[(0.0, [0.34, 0.33, 0.33, 0.0]), (55000.0, [0.25, 0.25, 0.25, 0.25])]),
}


class CandProbeHot(C3CG2):
    """CANDIDATE ONLY. Identical to C3-CG2 except that probes for EXCLUDED/STAGE cells are not blocked by util_high."""
    name = "cand_probe_hot"

    def update_tokens(self, dt):
        uh = self.util_high; self.util_high = False
        try: super().update_tokens(dt)
        finally: self.util_high = uh

    def mirror_targets(self, now, lid, req, rep):
        uh = self.util_high; self.util_high = False
        try: return super().mirror_targets(now, lid, req, rep)
        finally: self.util_high = uh


def arms():
    A = run5.arm_table("conf"); out = {a: A[a] for a in ("lor", "peakpc", "c3cg_v1", "c3cg2_pg", "c3cg2_sh")}
    out["cand_probe_hot"] = (CandProbeHot, dict(A["c3cg2_pg"][1])); return out


def post_np99(sim, sc):
    """p99 of latency/SLO for the affected classes over arrivals in the 40 s after the (first) fault ends."""
    f = sc["faults"][0]; t1 = f["t1"]; t2 = min(sc["T"], t1 + 40000.0); aff = set(sc.get("aff") or [])
    v = sorted(min(sim.first_fin[i] - r.t, TIMEOUT_MS) / SLO[r.k] for i, r in enumerate(sim.reqs) if r.k in aff and t1 <= r.t <= t2)
    return v[min(len(v) - 1, int(0.99 * len(v)))] if v else float("nan")


def run_one(args):
    scn, seed, arm = args; cls, kw = ARMS[arm]; sc = dict(SCN[scn]); t0 = time.time()
    try:
        s = SimX(sc, seed, cls, **kw); m = s.run(); m["np99_post"] = post_np99(s, sc)
        m["excl_on_pod0"] = sum(1 for pol in s.pols for e in getattr(pol, "events", []) if e[1] == "EXCL" and e[2] == 0)
    except Exception as ex:  # keep failed runs
        return dict(scenario=scn, seed=seed, arm=arm, status="FAILED", error=repr(ex)[:300])
    m.update(scenario=scn, seed=seed, arm=arm, status="ok", wall_s=time.time() - t0); return m


ARMS = arms()

if __name__ == "__main__":
    jobs = [(s, sd, a) for s in SCN for a in ARMS for sd in SEEDS]; t0 = time.time()
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as p: rows = list(p.imap_unordered(run_one, jobs, chunksize=2))
    df = pd.DataFrame(rows); df.to_csv(os.path.join(HERE, "results", "aud1.csv"), index=False)
    print("done", len(df), "failed", int((df.status != "ok").sum()), round(time.time() - t0), "s")
