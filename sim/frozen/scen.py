"""Scenario catalogue for the class-dependent gray-failure study. 'aff' = classes affected by the injected fault (ANALYSIS metadata only)."""
from gripsim2.model import MIX0, KA
T = 100_000.0
BASE = dict(R=5, C=4, T=T, lam=0.20, warmup=20_000.0, scrape=1000.0, delay=1000.0, tick=500.0, omega=(1, 1, 1, 1), tnoise=1.0)
def sc(**k): d = dict(BASE); d.update(k); return d
def F(kind, sigma, t0=40_000.0, t1=75_000.0, ramp=300.0, **k): return dict(kind=kind, sigma=sigma, t0=t0, t1=t1, ramp=ramp, **k)
ALL = list(range(6))
MIX_SHIFT = [.20, .45, .08, .10, .15, .02, 0.0]; MIX_NEW = [.34, .22, .11, .12, .09, .02, .10]
OVER = [(0.0, 0.20, MIX0), (45_000.0, 0.40, MIX0), (70_000.0, 0.20, MIX0)]
CELL = [F("cell", 7.0, cls=1)]
SCEN = {
 "steady":              sc(aff=[]),
 "cell_abrupt":         sc(faults=CELL, aff=[1]),
 "cell_gradual":        sc(faults=[F("cell", 7.0, cls=1, ramp=20_000.0)], aff=[1]),
 "cell_rare":           sc(faults=[F("cell", 5.0, cls=5)], aff=[5]),
 "cell_mild":           sc(faults=[F("cell", 0.8, cls=2)], aff=[2]),
 "cell_extreme":        sc(faults=[F("cell", 15.0, cls=4)], aff=[4]),
 "replica_wide":        sc(faults=[F("replica", 2.0)], aff=ALL),
 "resource_db":         sc(faults=[F("resource", 3.0, res=1, ramp=2000.0)], aff=[1, 3, 4, 5]),
 "fleet_uniform":       sc(faults=[F("fleet", 1.0, ramp=1000.0)], aff=ALL),
 "class_wide":          sc(faults=[F("class", 2.0, cls=4, ramp=500.0)], aff=[4]),
 "fleet_sync_resource": sc(faults=[F("resource", 2.0, res=1, rep=-1, ramp=1000.0)], aff=[1, 3, 4, 5]),
 "staggered":           sc(faults=[F("cell", 6.0, cls=1, t0=30_000.0, t1=55_000.0), F("cell", 6.0, cls=4, t0=50_000.0, t1=75_000.0), F("resource", 2.0, res=2, t0=65_000.0, t1=90_000.0, ramp=2000.0)], aff=[0, 1, 4]),
 "mix_shift":           sc(phases=[(0.0, 0.20, MIX0), (50_000.0, 0.20, MIX_SHIFT)], aff=[]),
 "capacity_change":     sc(speed_change=(50_000.0, "rand", 1.7), aff=[]),
 "telem_bad":           sc(faults=[F("resource", 3.0, res=1, ramp=2000.0)], delay=8000.0, tnoise=3.0, loss=0.2, lie_hot=dict(t0=40_000.0), aff=[1, 3, 4, 5]),
 "unseen_class":        sc(phases=[(0.0, 0.20, MIX0), (45_000.0, 0.20, MIX_NEW)], faults=[F("cell", 3.0, cls=1)], aff=[1]),
 "overload":            sc(phases=OVER, faults=CELL, aff=[1]),
 "ctrl_crash":          sc(faults=CELL, outage=(45_000.0, 65_000.0, 1.0), aff=[1]),
 "ctrl_partial":        sc(faults=CELL, outage=(40_000.0, 80_000.0, 0.5), aff=[1]),
 "two_gateways":        sc(faults=CELL, gateways=2, aff=[1]),
}
CORE = ["steady", "cell_abrupt", "cell_rare", "cell_mild", "cell_extreme", "replica_wide", "resource_db", "fleet_uniform", "class_wide", "staggered", "mix_shift"]
ROBUST = ["cell_gradual", "fleet_sync_resource", "capacity_change", "telem_bad", "unseen_class", "overload", "ctrl_crash", "ctrl_partial", "two_gateways"]
