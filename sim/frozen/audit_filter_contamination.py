"""Audit of the GRIP-3 'queue-free' predicate (gateway-local in-flight < C) under multiple gateways with realistic routing.
A sample is LABELLED clean when the gateway's local in-flight count at dispatch was < C; it is FALSELY clean if it nevertheless waited in the backend queue."""
import os, sys, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gripsim2.engine import Sim2
from gripsim2 import policies as P
from scen import SCEN
G3 = dict(hard=True, use_bounds=True, probe="voi", guard=False, tau=4000.0, tg2=0.36, thr_h=1.5)
TOPO = [("G1", dict(gateways=1)), ("G2_equal", dict(gateways=2)), ("G2_80_20", dict(gateways=2, gateway_weights=[.8, .2])), ("G4_equal", dict(gateways=4)), ("G4_70_10_10_10", dict(gateways=4, gateway_weights=[.7, .1, .1, .1]))]
POL = [("lor", P.LOR, {}), ("grip3", P.HCI, G3)]; rows = []
for scn in ("steady", "cell_abrupt"):
    for tname, tk in TOPO:
        for pname, cls, kw in POL:
            lab = false = prim = 0; waits = []; np99 = []
            for sd in range(30000, 30010):
                sc = dict(SCEN[scn]); sc.update(tk); s = Sim2(sc, sd, cls, **kw); m = s.run(); C = s.C
                for cl in s.copies:
                    for p in cl:
                        if p.mirror or p.is_hedge or p.t_start < 0: continue
                        prim += 1
                        if p.n0 < C:
                            lab += 1
                            if p.t_start - p.t_disp > 1e-6: false += 1; waits.append(p.t_start - p.t_disp)
                np99.append(m["np99_aff"])
            r = dict(scenario=scn, topology=tname, policy=pname, seeds=10, dispatched=prim, labelled_clean=lab, falsely_clean=false, false_rate_among_labelled=round(false / max(1, lab), 4),
                     mean_wait_ms_of_false=round(float(np.mean(waits)), 2) if waits else 0.0, np99_aff_mean=round(float(np.mean(np99)), 3)); rows.append(r); print(r, flush=True)
out = sys.argv[1] if len(sys.argv) > 1 else "filter_contamination.csv"
with open(out, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
