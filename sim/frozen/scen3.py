"""Decision-experiment scenarios (shared-capacity multi-gateway). aff = classes affected by the injected fault (analysis metadata only).
Zero-sigma 'fleet' faults only define the measurement window (burst / capacity-drop period); they have no effect on service."""
from scen import BASE, sc, F, ALL
from gripsim2.model import MIX0
EQ2 = dict(gateways=2); U4 = dict(gateways=4, gateway_weights=[.55, .25, .15, .05]); CELL = [F("cell", 7.0, cls=1)]
SC3 = {
 "h2":      sc(aff=[], **EQ2),
 "h4u":     sc(aff=[], **U4),
 "cell2":   sc(faults=CELL, aff=[1], **EQ2),
 "cell4u":  sc(faults=CELL, aff=[1], **U4),
 "fleet2":  sc(faults=[F("fleet", 1.0, ramp=1000.0)], aff=ALL, **EQ2),
 "classw2": sc(faults=[F("class", 2.0, cls=4, ramp=500.0)], aff=[4], **EQ2),
 "burst2u": sc(phases=[(0.0, 0.20, MIX0), (45_000.0, 0.40, MIX0), (70_000.0, 0.20, MIX0)], faults=[F("fleet", 0.0, t0=45_000.0, t1=70_000.0)], aff=[], gateways=2, gateway_weights=[.8, .2]),
 "bypass2": sc(faults=CELL, aff=[1], gateways=3, gateway_weights=[.35, .35, .30], native_gw=[2]),
 "capdrop2": sc(capacity_changes=[(50_000.0, 3)], faults=[F("fleet", 0.0, t0=50_000.0, t1=80_000.0)], aff=[], **EQ2),
}
ORDER = list(SC3)
