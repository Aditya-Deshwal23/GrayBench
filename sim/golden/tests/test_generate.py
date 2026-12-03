"""P-M0.3 tests for the C3-CG2.1 golden vectors (tracker M0.3 + amendment; AT-U01 inputs).
Evidence level: UNIT checks over SIM output.

1. The generator is deterministic: two runs give byte-identical files.
2. Every vector loads and satisfies schema 1 (sim/golden/schema_v1.json); the index lists each.
3. Every named case shows its expected property (CASE_CHECKS), and every vector satisfies the
   invariants the reference enforces (I1, I3, I4, I5, I6, the probe rule, censoring, and the
   consistency of draws, candidates and decisions).

The vectors checked are sim/golden/vectors/ unless GOLDEN_VECTORS names another directory. The
checks only read what the reference recorded.
"""

from __future__ import annotations

import filecmp
import gzip
import json
import math
import os
import subprocess
import sys
from collections.abc import Iterator
from functools import cache
from typing import Any

import jsonschema
import pytest

sys.dont_write_bytecode = True
GOLDEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VECTORS = os.environ.get("GOLDEN_VECTORS") or os.path.join(GOLDEN, "vectors")
K = 6
FULL, EXCLUDED, STAGE = 0, 1, 2
LTH = math.log(1.5)


def load(path: str) -> Any:
    with open(path, "rb") as f:
        data = f.read()
    if path.endswith(".gz"):
        data = gzip.decompress(data)
    return json.loads(data)


@cache
def index() -> dict[str, Any]:
    return load(os.path.join(VECTORS, "INDEX.json"))  # type: ignore[no-any-return]


@cache
def vector(fname: str) -> dict[str, Any]:
    return load(os.path.join(VECTORS, fname))  # type: ignore[no-any-return]


def runs(case: str) -> dict[int, list[dict[str, Any]]]:
    """seed -> the run's windows in order."""
    out: dict[int, list[dict[str, Any]]] = {}
    for m in index()["vectors"]:
        if m["case"] == case:
            out.setdefault(m["seed"], []).append(vector(m["file"]))
    for ws in out.values():
        ws.sort(key=lambda v: v["window"])
        assert [v["window"] for v in ws] == list(range(ws[0]["windows"]))
    return out


def est_of(ev: dict[str, Any], g: int) -> dict[str, Any]:
    gw = ev["gw"][g]
    est = gw["est"] if "est" in gw else ev["gw"][gw["est_ref"]]["est"]
    return est  # type: ignore[no-any-return]


class Tracker:
    """Per-gateway control state carried between events: state and bad per cell, util_high."""

    def __init__(self, init: dict[str, Any]) -> None:
        self.state = [list(g["state"]) for g in init["gw"]]
        self.bad = [list(g["bad"]) for g in init["gw"]]
        self.util_high = [g["util_high"] for g in init["gw"]]

    def on_receipt(self, ev: dict[str, Any]) -> None:
        if ev["reset"]:
            g, b = ev["g"], ev["b"]
            for k in range(K):
                self.bad[g][b * K + k] = 0
            for i, k, _, to, _ in ev.get("tr", []):
                self.state[g][i * K + k] = to

    def on_tick(self, ev: dict[str, Any]) -> None:
        for g, gw in enumerate(ev["gw"]):
            self.state[g] = list(gw["state"])
            self.bad[g] = list(gw["bad"])
            self.util_high[g] = gw["util_high"]


def walk(v: dict[str, Any]) -> Iterator[tuple[dict[str, Any], Tracker]]:
    """Yield (event, tracker-before-event); the tracker is updated after each yield."""
    tr = Tracker(v["init"])
    for ev in v["events"]:
        yield ev, tr
        if ev["e"] == "r":
            tr.on_receipt(ev)
        elif ev["e"] == "t":
            tr.on_tick(ev)


def run_events(ws: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [ev for v in ws for ev in v["events"]]


def tick_transitions(evs: list[dict[str, Any]]) -> Iterator[tuple[float, int, list[Any]]]:
    for ev in evs:
        if ev["e"] == "t":
            for g, gw in enumerate(ev["gw"]):
                for t in gw["tr"]:
                    yield ev["t"], g, t


def accusations(evs: list[dict[str, Any]]) -> list[tuple[float, int, int, int, float]]:
    return [(t, g, e[0], e[1], e[5]) for t, g, e in tick_transitions(evs) if e[4] == "accuse"]


def faulty_cells(v: dict[str, Any]) -> list[tuple[int, int]]:
    return [(f[1], f[2]) for f in v["model"]["faults"] if f[0] == 0]


def mean_share(ev: dict[str, Any], g: int) -> float:
    s = ev["gw"][g]["load"]["shr"]
    return sum(s) / len(s)


def last_tick_before(evs: list[dict[str, Any]], t: float) -> dict[str, Any]:
    return [ev for ev in evs if ev["e"] == "t" and ev["t"] < t][-1]


# ------------------------------------------------------------------------------------- determinism
def test_generator_is_deterministic(tmp_path: Any) -> None:
    gen = os.path.join(GOLDEN, "generate.py")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for d in ("a", "b"):
        subprocess.run(
            [sys.executable, gen, "--out", str(tmp_path / d)],
            check=True,
            env=env,
            capture_output=True,
        )
    a, b = sorted(os.listdir(tmp_path / "a")), sorted(os.listdir(tmp_path / "b"))
    assert a == b and len(a) > 200
    match, mismatch, errors = filecmp.cmpfiles(tmp_path / "a", tmp_path / "b", a, shallow=False)
    assert mismatch == [] and errors == [] and len(match) == len(a)


# ------------------------------------------------------------------------------------- drift check
def test_compare_tolerances() -> None:
    sys.path.insert(0, GOLDEN)
    import compare

    def diff(a: Any, b: Any) -> list[str]:
        d = compare.Diff()
        d.walk(a, b, "v", False)
        return d.errors

    base = {
        "provenance": {"platform": "x"},
        "events": [{"u": [0.5], "psi": [10.0], "state": [0, 1], "why": "argmin"}],
    }

    def with_(**kw: Any) -> dict[str, Any]:
        ev = dict(base["events"][0], **kw)  # type: ignore[index]
        return {"provenance": {"platform": "y"}, "events": [ev]}

    assert diff(base, with_()) == []  # provenance is not compared
    assert (
        diff(base, with_(psi=[10.0 * (1 + 1e-15)])) == []
    )  # last-place float difference: within 1e-12
    assert diff(base, with_(psi=[10.0 * (1 + 1e-9)]))  # beyond 1e-12 relative
    assert diff(base, with_(u=[math.nextafter(0.5, 1.0)]))  # draws are exact
    assert diff(base, with_(state=[0, 2]))  # states are exact
    assert diff(base, with_(why="argmin_all_pods"))  # reasons are exact
    assert diff(base, with_(psi=[10]))  # types are exact


# -------------------------------------------------------------------------------- schema and index
def test_vectors_satisfy_schema_and_index() -> None:
    with open(os.path.join(GOLDEN, "schema_v1.json"), encoding="utf-8") as f:
        schema = json.load(f)
    validator = jsonschema.Draft202012Validator(schema)
    files = sorted(fn for fn in os.listdir(VECTORS) if fn != "INDEX.json")
    idx = index()
    assert sorted(m["file"] for m in idx["vectors"]) == files
    for m in idx["vectors"]:
        v = vector(m["file"])
        errors = sorted(validator.iter_errors(v), key=lambda e: list(e.path))
        assert not errors, f"{m['file']}: {errors[0].message} at {list(errors[0].path)}"
        assert (v["case"], v["seed"], v["window"]) == (m["case"], m["seed"], m["window"])
        assert v["summary"]["events"] == len(v["events"]) <= idx["window_max"] <= 2000
        assert v["source"]["policy"] == "sim/audit6/c3cg2_1_candidate.py:C3CG2_1"
        assert v["source"]["options"]["expo"] == 1.0 and v["source"]["options"]["load"] == "share"
        assert idx["seed_block"][0] <= v["seed"] <= idx["seed_block"][1]


def test_counts() -> None:
    idx = index()
    assert len(idx["vectors"]) >= 200
    epoch_vectors = [m for m in idx["vectors"] if m["resets"] > 0]
    assert len(epoch_vectors) >= 3
    assert set(idx["cases"]) == {m["case"] for m in idx["vectors"]} == set(CASE_CHECKS)


# ------------------------------------------------------------------------ invariants (all vectors)
def check_invariants(v: dict[str, Any]) -> None:
    R = v["model"]["R"]
    allow = set(v["model"]["allow"])
    tg2 = v["model"]["consts"]["tg2"]
    for ev, tr in walk(v):
        if ev["e"] == "q":
            g, k = ev["g"], ev["k"]
            assert ev["b"] in allow  # I1
            if ev["c"]:
                assert ev["b"] in ev["c"]
                stage = [i for i in range(R) if tr.state[g][i * K + k] == STAGE]
                ns = ev["up"].count("s")
                assert ev["up"] == "s" * ns + "t" * len(ev["c"]) and ns == len(stage)
                passed = [i for i, u in zip(stage, ev["u"][:ns], strict=True) if u < 0.25]
                cand = sorted(i for i in range(R) if tr.state[g][i * K + k] == FULL or i in passed)
                assert ev["c"] == (cand or list(range(R)))
                assert ev["why"] == ("argmin" if cand else "argmin_all_pods")
                keyed = [p * (1.0 + 1e-6 * u) for p, u in zip(ev["psi"], ev["u"][ns:], strict=True)]
                assert ev["b"] == ev["c"][keyed.index(min(keyed))]
            if ev["mir"]:  # probes never while the routing gateway is util_high (I4/I7 side)
                assert not tr.util_high[g] and ev["mir"][0] != ev["b"]
        elif (
            ev["e"] == "x" and ev["r"] is not None
        ):  # censoring: expired before service, primary only
            assert ev["r"] == 2.5 and ev["started"] == 0 and ev["mir"] == 0 and ev["k"] < K
        elif ev["e"] == "r" and ev["reset"]:
            assert ev["cs"] == ev["acnt"] and ev["os"] == ev["own"]  # R-004 re-base
            assert all(to == FULL for (_, _, _, to, _) in ev.get("tr", []))
        elif ev["e"] == "t":
            for g, gw in enumerate(ev["gw"]):
                est = est_of(ev, g)
                for k in range(K):
                    assert (
                        sum(1 for i in range(R) if gw["state"][i * K + k] == EXCLUDED) <= R // 2
                    )  # I3
                    assert est["nbad"][k] == sum(1 for i in range(R) if est["lb"][i * K + k] > LTH)
                    assert (
                        est["nbad"][k] < (R + 1) // 2
                    )  # median attribution: accused_k <= ceil(R/2) - 1
                    if sum(1 for i in range(R) if est["W"][i * K + k] >= 3) < 3:
                        assert est["beta"][k] == 0.0  # backbone needs >= 3 cells with W >= 3
                for j in range(R * K):
                    i, k = divmod(j, K)
                    if est["W"][j] <= 1e-3:
                        assert (
                            est["mu"][j] == est["beta"][k] + est["alpha"][i] and est["V"][j] == tg2
                        )
                    if tr.state[g][j] == FULL and est["lb"][j] > LTH and not gw["fresh"][j]:
                        assert gw["bad"][j] == tr.bad[g][j]  # I6: a stale tick never advances bad
                for i, k, frm, to, why, _gt in gw["tr"]:
                    if why == "accuse":
                        assert frm == FULL and to == EXCLUDED
                        assert not gw["util_high"]  # I4
                        assert est["nbad"][k] < (R + 1) // 2  # I5
                        assert (
                            gw["nex"][k] < R // 2
                        )  # I3 (excluded before this tick's own exclusions)
                        assert (
                            gw["bad"][i * K + k] >= v["model"]["consts"]["bad_ticks"]
                        )  # I6 (2 fresh ticks)


def test_invariants_hold_in_every_vector() -> None:
    for m in index()["vectors"]:
        check_invariants(vector(m["file"]))


# --------------------------------------------------------------------------------- case properties
def p_cell_excluded(case: str, gt_min: float = 1.4) -> None:
    """Case level: the faulty cell is excluded in at least one run (detection in a short run is
    likely, not certain: the ranking can steer traffic off the slow pod first, 05 section 6);
    every exclusion of it, in every run, happens while its true multiplier is > gt_min."""
    hit = 0
    for seed, ws in runs(case).items():
        (cell,) = faulty_cells(ws[0])
        acc = [a for a in accusations(run_events(ws)) if (a[2], a[3]) == cell]
        assert all(a[4] > gt_min for a in acc), f"{case}/{seed}: excluded at multiplier <= {gt_min}"
        hit += 1 if acc else 0
    assert hit >= 1, f"{case}: the faulty cell is never excluded"


def p_no_exclusion(case: str) -> None:
    for seed, ws in runs(case).items():
        assert accusations(run_events(ws)) == [], f"{case}/{seed}"


def p_shared_r3() -> None:
    for seed, ws in runs("shared_r3").items():
        evs = run_events(ws)
        assert ws[0]["model"]["R"] == 3
        for ev in evs:
            if ev["e"] == "t":
                for g, gw in enumerate(ev["gw"]):
                    assert est_of(ev, g)["nbad"][1] < 2
                    assert sum(1 for i in range(3) if gw["state"][i * K + 1] == EXCLUDED) <= 1
        for _, _, i, k, gt in accusations(evs):
            assert k == 1 and i in (0, 1) and gt > 1.4, f"shared_r3/{seed}"


def p_cap_r5() -> None:
    reached = 0
    for seed, ws in runs("cap_r5").items():
        top = 0
        pod2 = []
        for ev in run_events(ws):
            if ev["e"] == "t":
                for gw in ev["gw"]:
                    top = max(top, sum(1 for i in range(5) if gw["state"][i * K + 1] == EXCLUDED))
                    pod2 += [
                        gw["nex"][1]
                        for (i, k, _, _, why, _) in gw["tr"]
                        if (i, k, why) == (2, 1, "accuse")
                    ]
        assert top <= 2 and all(n < 2 for n in pod2), (
            f"cap_r5/{seed}: max {top}, pod 2 exclusions at nex {pod2}"
        )
        reached += 1 if top == 2 else 0
    assert reached >= 1, "cap_r5: excluded_1 never reaches floor(R/2) = 2"


def p_util_high() -> None:
    for seed, ws in runs("util_high").items():
        T = ws[0]["scenario"]["T"]
        flags = [
            gw["util_high"]
            for ev in run_events(ws)
            if ev["e"] == "t" and ev["t"] < T
            for gw in ev["gw"]
        ]
        assert sum(flags) >= 0.5 * len(flags), f"util_high/{seed}: {sum(flags)}/{len(flags)}"
        # no exclusion on a util_high tick, no probe while util_high: check_invariants (all vectors)


def p_sparse() -> None:
    for seed, ws in runs("sparse").items():
        fallback = empty = 0
        for ev in run_events(ws):
            if ev["e"] == "t":
                est = est_of(ev, 0)
                fallback += sum(
                    1 for k in range(K) if sum(1 for i in range(5) if est["W"][i * K + k] >= 3) < 3
                )
                empty += sum(1 for w in est["W"] if w <= 1e-3)
        assert fallback > 0 and empty > 0, f"sparse/{seed}"  # values checked in check_invariants


def p_stage_recovery() -> None:
    ok = 0
    for ws in runs("stage_recovery").values():
        (cell,) = faulty_cells(ws[0])
        seqs: dict[int, list[str]] = {}
        for _, g, e in tick_transitions(run_events(ws)):
            if (e[0], e[1]) == cell:
                seqs.setdefault(g, []).append(e[4])
        ok += 1 if any(s[:3] == ["accuse", "restore", "promote"] for s in seqs.values()) else 0
    assert ok >= 1, "stage_recovery: no run recovers through STAGE"


def p_epoch_restart() -> None:
    for seed, ws in runs("epoch_restart").items():
        evs = run_events(ws)
        restarted = {b for _, b in ws[0]["scenario"]["pod_restarts"]}
        resets = [ev for ev in evs if ev["e"] == "r" and ev["reset"]]
        assert {ev["b"] for ev in resets} == restarted and len(resets) >= 3, f"epoch_restart/{seed}"
        for (
            rs
        ) in resets:  # AT-U02: share updates resume within 8 admissions of the re-based counter
            later = [
                ev
                for ev in evs
                if ev["e"] == "r" and ev["t"] > rs["t"] and (ev["g"], ev["b"]) == (rs["g"], rs["b"])
            ]
            due = next((ev for ev in later if ev["acnt"] - rs["cs"] >= 8), None)
            if due is not None:
                before = [ev for ev in later if ev["t"] < due["t"]]
                prev = before[-1]["shr"] if before else rs["shr"]
                assert due["shr"] != prev, f"epoch_restart/{seed}: no share update after re-base"


def p_shares_unequal() -> None:
    for seed, ws in runs("shares_unequal").items():
        evs = run_events(ws)
        w = ws[0]["scenario"]["gateway_weights"]
        last = last_tick_before(evs, ws[0]["scenario"]["T"])
        for g in range(4):
            assert abs(mean_share(last, g) - w[g]) <= 0.1, f"shares_unequal/{seed} g{g}"


def p_shares_shift() -> None:
    for seed, ws in runs("shares_shift").items():
        evs = run_events(ws)
        t_shift = ws[0]["scenario"]["gateway_weights"][1][0]
        a, b = last_tick_before(evs, t_shift), last_tick_before(evs, ws[0]["scenario"]["T"])
        assert mean_share(a, 0) - mean_share(b, 0) >= 0.15, f"shares_shift/{seed} g0"
        assert mean_share(b, 3) - mean_share(a, 3) >= 0.3, f"shares_shift/{seed} g3"


def p_censor() -> None:
    for seed, ws in runs("censor").items():
        n = sum(1 for ev in run_events(ws) if ev["e"] == "x" and ev["r"] is not None)
        assert n > 0, f"censor/{seed}"


def p_spoof_plaus() -> None:
    p_cell_excluded("spoof_plaus")  # case level
    for seed, ws in runs("spoof_plaus").items():
        active = [
            ev
            for ev in run_events(ws)
            if ev["e"] == "r" and ev["b"] == 2 and ev["L"] - ev["wait"] > ev["svc"]
        ]
        assert active, f"spoof_plaus/{seed}: plausibility bound never active"


def p_stale_i6() -> None:
    stale = 0
    for ws in runs("stale_i6").values():
        for v in ws:
            for ev, tr in walk(v):
                if ev["e"] == "t":
                    for g, gw in enumerate(ev["gw"]):
                        est = est_of(ev, g)
                        stale += sum(
                            1
                            for j in range(len(gw["state"]))
                            if tr.state[g][j] == FULL and est["lb"][j] > LTH and not gw["fresh"][j]
                        )
    assert stale > 0  # and none advanced bad: check_invariants


CASE_CHECKS = {
    "cell_abrupt": lambda: p_cell_excluded("cell_abrupt"),
    "cell_gradual": lambda: p_cell_excluded("cell_gradual"),
    "fleet_wide": lambda: p_no_exclusion("fleet_wide"),
    "class_wide": lambda: p_no_exclusion("class_wide"),
    "shared_r3": p_shared_r3,
    "r2_never": lambda: p_no_exclusion("r2_never"),
    "cap_r5": p_cap_r5,
    "util_high": p_util_high,
    "sparse": p_sparse,
    "stage_recovery": p_stage_recovery,
    "epoch_restart": p_epoch_restart,
    "shares_unequal": p_shares_unequal,
    "shares_shift": p_shares_shift,
    "censor": p_censor,
    "spoof_plaus": p_spoof_plaus,
    "stale_i6": p_stale_i6,
}


@pytest.mark.parametrize("case", sorted(CASE_CHECKS))
def test_case_property(case: str) -> None:
    CASE_CHECKS[case]()
