"""Refinement-audit tests (2026-11-29). They characterise the FROZEN C3-CG2 reference on edge cases PREREG5 did not test.
A test marked xfail(strict=True) states the DESIRED behaviour and is expected to fail on the frozen code; it must flip to
a pass only through a new, documented algorithm version. Seeds 69100-69199 (test-only)."""
import hashlib, json, math, os, sys
import pytest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import common6  # noqa: F401
from simx import SimX
from scen5 import SC5
from c3cg2 import C3CG2
from run5 import conf_arms
from c3cg2_1_candidate import C3CG2_1, SimXCounterReset
from gripsim2.model import K

PG = conf_arms()["c3cg2_pg"][1]
ROOT = os.path.normpath(os.path.join(HERE, ".."))


def test_frozen_and_prereg5_files_unchanged():
    for man in ("gb5/PREREG5_STAMP.json", "gb5/FREEZE5_MANIFEST.json"):
        m = json.load(open(os.path.join(ROOT, man))); h = m.get("sha256", m)
        bad = [f for f, v in h.items() if hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest() != v]
        assert not bad, (man, bad)


def _restart_scn():
    sc = dict(SC5["restart2"]); sc["faults"] = []; sc["aff"] = [1]; return sc     # pod 2 restarts at 55 s, no fault


def _share_updates_after_restart(policy_cls, sim_cls):
    s = sim_cls(_restart_scn(), 69100, policy_cls, **PG); s.run()
    # after the restart at 55 s the pod-2 counter snapshot must have moved again (share estimate still tracking)
    return [pol.cnt_snap[2] for pol in s.pols], [s.arr_cnt[2]] * len(s.pols)


@pytest.mark.xfail(strict=True, reason="finding A-3: frozen C3-CG2 freezes the share estimate after a counter reset")
def test_frozen_share_estimator_resumes_after_counter_reset():
    snaps, cnt = _share_updates_after_restart(C3CG2, SimXCounterReset)
    assert all(sn <= c for sn, c in zip(snaps, cnt)), (snaps, cnt)     # snapshot re-based below the restarted counter


def test_candidate_share_estimator_resumes_after_counter_reset():
    snaps, cnt = _share_updates_after_restart(C3CG2_1, SimXCounterReset)
    assert all(sn <= c for sn, c in zip(snaps, cnt)), (snaps, cnt)
    assert all(c - sn < 8 + 50 for sn, c in zip(snaps, cnt)), (snaps, cnt)   # updates continue (gap small)


@pytest.mark.parametrize("scn", ["cell4u", "h4u", "two4u"])
def test_candidate_identical_to_frozen_without_epoch_changes(scn):
    m0 = SimX(dict(SC5[scn]), 69101, C3CG2, **PG).run(); m1 = SimX(dict(SC5[scn]), 69101, C3CG2_1, **PG).run()
    assert m0["np99_aff"] == m1["np99_aff"] and m0["n"] == m1["n"]


def _pol(R, seed):
    sc = dict(SC5["h2"]); sc["R"] = R; s = SimX(sc, seed, C3CG2, **PG); p = s.pols[0]; p.util_high = False; return p


def _ticks(p, k, slow, n=6, t0=1000.0):
    for t in range(n):
        for i in range(p.R):
            p.mh[i * K + k] = 2.0 if i in slow else 0.0; p.var[i * K + k] = 1e-4; p.fresh_cell[i * K + k] = True
        p.actions(t0 + 500.0 * t, 500.0)


def test_two_pods_never_exclude():
    p = _pol(2, 69102); _ticks(p, 1, {0})
    assert all(p.state[i * K + 1] == 0 for i in range(2)), "R=2: shared-failure guard (accused >= ceil(R/2)) must block"


def test_three_pods_at_most_one_excluded():
    p = _pol(3, 69103); _ticks(p, 1, {0, 1})
    assert all(p.state[i * K + 1] == 0 for i in range(3)), "2 of 3 accused is a shared failure"
    _ticks(p, 1, {0}, t0=5000.0); assert p.state[0 * K + 1] == 1
    _ticks(p, 1, {0, 2}, t0=9000.0); assert p.state[2 * K + 1] == 0, "second exclusion blocked (guard: 2 of 3 accused; cap: floor(3/2) = 1)"


def test_excluded_cell_never_recovers_from_evidence_decay_alone():
    sc = dict(SC5["h2"]); s = SimX(sc, 69104, C3CG2, **PG); p = s.pols[0]; p.util_high = False; k = 1
    for i in range(p.R):
        for kk in range(K):
            j = i * K + kk; p.cells.W[j] = 40.0; p.cells.M[j] = (2.08 if (i == 0 and kk == k) else 0.0) * 40.0; p.cells.T[j] = 0.0
    p.state[0 * K + k] = 1; p.t_in[0 * K + k] = 0.0
    for t in range(1, 241):                                     # 120 s of ticks, no new receipts at all
        now = 500.0 * t; p.refresh(now); p.fresh_cell = [False] * (p.R * K); p.actions(now, 500.0)
        assert p.state[0 * K + k] == 1, ("left EXCLUDED without fresh evidence", now)


def test_util_high_blocks_probes_for_excluded_cells():
    s = SimX(dict(SC5["h2"]), 69105, C3CG2, **PG); p = s.pols[0]; k = 1; j = 0 * K + k
    p.state[j] = 1; p.var[j] = 0.3; p.tok[j] = 0.0; p.util_high = True; p.update_tokens(500.0)
    assert p.tok[j] == 0.0, "documented behaviour: no probe tokens while util_high (recovery evidence stops)"
