"""PREREG5 scenario catalogue. aff = classes counted as affected (analysis metadata only; never read by a policy).
Classes: 0 read_hot, 1 list, 2 search, 3 write, 4 complex, 5 export (see gripsim2/model.py). Default fault window 40-75 s of a 100 s run.
Real-fault analogues (stylised; mapping in 07_EXPERIMENTAL_PROTOCOL.md): F-CPU = resource 0, F-POOL = resource 1, F-CACHE = resource 2,
F-DEP = resource 3, F-LOCK = cell fault on export, F-MEM = replica-wide."""
from scen import BASE, sc, F, ALL
from gripsim2.model import MIX0

def zipf(n): w = [1.0 / (i + 1) for i in range(n)]; s = sum(w); return [round(x / s, 4) for x in w]
EQ2 = dict(gateways=2); U2 = dict(gateways=2, gateway_weights=[.8, .2]); EQ4 = dict(gateways=4); U4 = dict(gateways=4, gateway_weights=[.55, .25, .15, .05])
U4B = dict(gateways=4, gateway_weights=[.70, .10, .10, .10]); U8 = dict(gateways=8, gateway_weights=zipf(8)); U16 = dict(gateways=16, gateway_weights=zipf(16))
G1 = dict(gateways=1)
CELL = [F("cell", 7.0, cls=1)]
def cells(*spec): return [F("cell", s, cls=c, rep=r, **kw) for (r, c, s, kw) in spec]
INTER = [F("cell", 7.0, cls=1, rep=2, t0=t, t1=t + 4000.0, ramp=200.0) for t in range(40000, 76000, 8000)]
MIGR = [F("cell", 7.0, cls=1, rep=0, t0=40000.0, t1=52000.0), F("cell", 7.0, cls=1, rep=2, t0=52000.0, t1=64000.0), F("cell", 7.0, cls=1, rep=4, t0=64000.0, t1=76000.0)]
SHIFT = [(0.0, [.55, .25, .15, .05]), (55000.0, [.05, .15, .25, .55])]
LOSS = [(0.0, [.25, .25, .25, .25]), (55000.0, [.34, .33, .33, 0.0])]
HOT = [(0.0, 0.30, MIX0)]; LOW = [(0.0, 0.05, MIX0)]; GROW = [(0.0, 0.20, MIX0), (50000.0, 0.30, MIX0)]
MIX_SHIFT = [.20, .45, .08, .10, .15, .02, 0.0]

SC5 = {
 # ---------------- primary family P (declared regret family; 9 original PREREG3 scenarios + 9 new) ----------------
 "h2":        sc(aff=[], **EQ2),
 "h4u":       sc(aff=[], **U4),
 "cell2":     sc(faults=CELL, aff=[1], **EQ2),
 "cell4u":    sc(faults=CELL, aff=[1], **U4),
 "fleet2":    sc(faults=[F("fleet", 1.0, ramp=1000.0)], aff=ALL, **EQ2),
 "classw2":   sc(faults=[F("class", 2.0, cls=4, ramp=500.0)], aff=[4], **EQ2),
 "burst2u":   sc(phases=[(0.0, 0.20, MIX0), (45_000.0, 0.40, MIX0), (70_000.0, 0.20, MIX0)], faults=[F("fleet", 0.0, t0=45_000.0, t1=70_000.0)], aff=[], **U2),
 "bypass2":   sc(faults=CELL, aff=[1], gateways=3, gateway_weights=[.35, .35, .30], native_gw=[2]),
 "capdrop2":  sc(capacity_changes=[(50_000.0, 3)], faults=[F("fleet", 0.0, t0=50_000.0, t1=80_000.0)], aff=[], **EQ2),
 "cell4e":    sc(faults=CELL, aff=[1], **EQ4),
 "cell8z":    sc(faults=CELL, aff=[1], **U8),
 "mild2":     sc(faults=[F("cell", 1.0, cls=1)], aff=[1], **EQ2),
 "two4u":     sc(faults=cells((1, 1, 5.0, {}), (3, 1, 5.0, {})), aff=[1], **U4),
 "multi4u":   sc(faults=cells((2, 1, 5.0, {}), (2, 4, 5.0, {})), aff=[1, 4], **U4),
 "shift4":    sc(faults=CELL, aff=[1], gateways=4, gateway_weights=SHIFT),
 "inter4u":   sc(faults=INTER, aff=[1], **U4),
 "cpu4u":     sc(faults=[F("resource", 4.0, res=0, ramp=1000.0)], aff=ALL, **U4),
 "pool2":     sc(faults=[F("resource", 4.0, res=1, ramp=1000.0)], aff=[1, 3, 4, 5], **EQ2),
 # ---------------- stress family S (exploratory, reported separately) ----------------
 "cell1":     sc(faults=CELL, aff=[1], **G1),
 "cell4b":    sc(faults=CELL, aff=[1], **U4B),
 "cell16z":   sc(faults=CELL, aff=[1], **U16),
 "x3_4u":     sc(faults=[F("cell", 2.0, cls=1)], aff=[1], **U4),
 "mild4u":    sc(faults=[F("cell", 1.0, cls=1)], aff=[1], **U4),
 "grad4u":    sc(faults=[F("cell", 7.0, cls=1, ramp=20_000.0)], aff=[1], **U4),
 "migr4u":    sc(faults=MIGR, aff=[1], **U4),
 "major2":    sc(faults=cells((0, 1, 3.0, {}), (2, 1, 3.0, {}), (4, 1, 3.0, {})), aff=[1], **EQ2),
 "rare4u":    sc(faults=[F("cell", 5.0, cls=5)], aff=[5], **U4),
 "lock4u":    sc(faults=[F("cell", 5.0, cls=5, rep=1)], aff=[5], **U4),
 "dep4u":     sc(faults=[F("resource", 8.0, res=3, ramp=1000.0)], aff=[5], **U4),
 "cache4u":   sc(faults=[F("resource", 4.0, res=2, ramp=1000.0)], aff=[0, 2], **U4),
 "mem4u":     sc(faults=[F("replica", 1.0)], aff=ALL, **U4),
 "dbshared2": sc(faults=[F("resource", 2.0, res=1, rep=-1, ramp=1000.0)], aff=[1, 3, 4, 5], **EQ2),
 "hot4u":     sc(phases=HOT, faults=CELL, aff=[1], **U4),
 "low4u":     sc(phases=LOW, faults=CELL, aff=[1], **U4),
 "grow4u":    sc(phases=GROW, faults=CELL, aff=[1], **U4),
 "drift4u":   sc(phases=[(0.0, 0.20, MIX0), (50_000.0, 0.20, MIX_SHIFT)], faults=CELL, aff=[1], **U4),
 "heavy4u":   sc(faults=CELL, aff=[1], workload="heavy", **U4),
 "r3_4u":     sc(R=3, lam=0.12, faults=CELL, aff=[1], **U4),
 "r10_4u":    sc(R=10, lam=0.40, faults=CELL, aff=[1], **U4),
 "r30_4u":    sc(R=30, lam=1.20, faults=CELL, aff=[1], **U4),
 "gwloss4":   sc(faults=CELL, aff=[1], gateways=4, gateway_weights=LOSS),
 "crash2":    sc(faults=CELL, outage=(45_000.0, 65_000.0, 1.0), aff=[1], **EQ2),
 "flaky2":    sc(faults=CELL, outage=(40_000.0, 80_000.0, 0.5), aff=[1], **EQ2),
 "part2":     sc(faults=CELL, picker_partition=(0, 45_000.0, 65_000.0), aff=[1], **EQ2),
 "busdown4u": sc(faults=CELL, bus_down=(30_000.0, 90_000.0), aff=[1], **U4),
 "loss4u":    sc(faults=CELL, receipt_loss=0.2, aff=[1], **U4),
 "delay4u":   sc(faults=CELL, receipt_delay=2000.0, aff=[1], **U4),
 "spoof2":    sc(faults=cells((2, 1, 7.0, {})), spoof=dict(pod=2, factor=0.125, t0=0.0, t1=1e9), aff=[1], **EQ2),
 "restart2":  sc(faults=cells((2, 1, 7.0, dict(t1=55_000.0))), pod_restarts=[(55_000.0, 2)], aff=[1], **EQ2),
 "gwrst4u":   sc(faults=CELL, gw_restart=(0, 50_000.0), aff=[1], **U4),
}
PRIMARY = ["h2", "h4u", "cell2", "cell4u", "fleet2", "classw2", "burst2u", "bypass2", "capdrop2",
           "cell4e", "cell8z", "mild2", "two4u", "multi4u", "shift4", "inter4u", "cpu4u", "pool2"]
STRESS = [s for s in SC5 if s not in PRIMARY]
CONTROLS = ["h2", "h4u", "fleet2", "classw2", "burst2u", "capdrop2"]            # no attributable single-pod fault: actions are false
FAULTS_P = [s for s in PRIMARY if s not in CONTROLS]
