"""Invariant and mechanism tests for C3-CG v2 (seeds 69000-69099: test-only, disjoint from dev/val/conf/stress seeds)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common  # noqa: F401
from simx import SimX
from scen5 import SC5
from c3cg2 import C3CG2
from gripsim2.model import K
from run5 import V2S, V2G

V2 = dict(V2S, fresh=True)


def run(scn, seed, **kw):
    s = SimX(dict(SC5[scn]), seed, C3CG2, **kw); m = s.run(); return s, m


def test_I3_excluded_fraction_bounded():
    for scn in ("two4u", "major2", "multi4u", "cell8z"):
        for sd in (69000, 69001):
            s, m = run(scn, sd, **V2)
            assert m["max_excluded_frac"] <= (s.R // 2) / s.R + 1e-12, (scn, sd, m["max_excluded_frac"])


def test_I4_I5_guards_block_exclusion():
    s = SimX(dict(SC5["h2"]), 69002, C3CG2, **V2); p = s.pols[0]; R = p.R; k = 1
    for i in range(R):                                    # pod 0 clearly slow for class 1, tiny variance
        p.mh[i * K + k] = 2.0 if i == 0 else 0.0; p.var[i * K + k] = 1e-4; p.fresh_cell[i * K + k] = True
    p.util_high = True
    for t in range(6): p.fresh_cell[0 * K + k] = True; p.actions(1000.0 + 500 * t, 500.0)
    assert p.state[0 * K + k] == 0, "I4: exclusion while util_high"
    p.util_high = False
    for i in range(3): p.mh[i * K + k] = 2.0                # 3 of 5 pods accused: shared-failure guard (accused >= ceil(R/2))
    for t in range(6):
        for i in range(R): p.fresh_cell[i * K + k] = True
        p.actions(5000.0 + 500 * t, 500.0)
    assert all(p.state[i * K + k] == 0 for i in range(R)), "I5: exclusion with accused >= ceil(R/2)"


def test_I6_stale_evidence_never_excludes():
    s = SimX(dict(SC5["h2"]), 69003, C3CG2, **V2); p = s.pols[0]; R = p.R; k = 1
    for i in range(R): p.mh[i * K + k] = 2.0 if i == 0 else 0.0; p.var[i * K + k] = 1e-4
    p.fresh_cell = [False] * (R * K); p.util_high = False
    for t in range(10): p.actions(1000.0 + 500 * t, 500.0)
    assert p.state[0 * K + k] == 0, "I6: ticks without new receipts must not advance the bad count"
    p.fresh_cell[0 * K + k] = True; p.actions(7000.0, 500.0); p.fresh_cell[0 * K + k] = True; p.actions(7500.0, 500.0)
    p.fresh_cell[0 * K + k] = True; p.actions(8000.0, 500.0)
    assert p.state[0 * K + k] == 1, "fresh evidence for 3 ticks should exclude"


def test_I7_fleet_probe_budget():
    for scn in ("cell4u", "cell8z", "inter4u"):
        s, m = run(scn, 69004, **V2)
        assert m["probe_load_frac"] <= 0.015 + 1e-3, (scn, m["probe_load_frac"])


def test_share_estimator_tracks_gateway_shares():
    s, m = run("h4u", 69005, **V2); w = [.55, .25, .15, .05]
    for g, pol in enumerate(s.pols):
        est = sum(pol.shr) / len(pol.shr)
        assert abs(est - w[g]) < 0.06, (g, est, w[g])


def test_plausibility_bound_defeats_fast_lying_pod():
    s1, m1 = run("spoof2", 69006)                                          # v1: believes the lying receipts
    s2, m2 = run("spoof2", 69006, **V2)
    ex2 = [e for pol in s2.pols for e in pol.events if e[1] == "EXCL" and e[2] == 2 and e[3] == 1]
    ex1 = [e for pol in s1.pols for e in pol.events if e[1] == "EXCL" and e[2] == 2 and e[3] == 1]
    assert len(ex2) >= 1 and len(ex1) == 0, (len(ex1), len(ex2))


def test_epoch_reset_restores_restarted_pod():
    s, m = run("restart2", 69007, **V2)
    for pol in s.pols:
        assert pol.seen_ep[2] == 1
        assert all(pol.state[2 * K + k] == 0 for k in range(K)) or any(e[0] > 55000 and e[1] == "EXCL" and e[2] == 2 for e in pol.events)


def test_fail_open_when_picker_partitioned():
    s, m = run("part2", 69008, **V2)
    assert m["fail_pct"] < 1.0 and s.pols[0].part_lids is not None
