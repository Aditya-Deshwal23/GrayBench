"""Recording subclasses for the C3-CG2.1 reference (P-M0.3; brief §C4; sim/golden/DESIGN.md).

The reference is `sim/audit6/c3cg2_1_candidate.py:C3CG2_1` (C3-CG2 of `sim/gb5/c3cg2.py` plus the
R-004 share re-base), run with the PG options and expo 1.0 inside the frozen simulator
(`sim/gb5/simx.py:SimX`, or the test-only `SimXCounterReset` for pod restarts). Nothing here decides
anything: every hook calls the reference through `super()` and records its inputs and outputs.

Values that the reference keeps only in local variables (ψ per candidate, lb/ub/peer/accused per
class, the occupancy and arrival-rate terms of a tick) are read from the reference's own frames with
a scoped `sys.settrace`, so the recorder never recomputes them. Random draws are recorded by a
`random.Random` subclass that continues the policy RNG from its exact state (`setstate`), so the
draw stream is unchanged. Frozen files are imported read-only; no bytecode is written.
"""

from __future__ import annotations

import inspect
import os
import random
import sys
from collections.abc import Callable
from typing import Any

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))
_AUDIT6 = os.path.normpath(os.path.join(_HERE, "..", "audit6"))
if _AUDIT6 not in sys.path:
    sys.path.insert(0, _AUDIT6)
import common6  # noqa: E402,F401  (adds sim/frozen and sim/gb5 to sys.path; read-only)
from c3cg2 import C3CG2  # noqa: E402
from c3cg2_1_candidate import C3CG2_1, SimXCounterReset  # noqa: E402
from gripsim2.model import K  # noqa: E402
from gripsim2.policies import TablePolicy  # noqa: E402
from simx import SimX  # noqa: E402

FULL, EXCLUDED, STAGE = 0, 1, 2
# Transition reasons, keyed by (from, to), for transitions made in the tick (C3CG2.actions).
TICK_REASON = {
    (FULL, EXCLUDED): "accuse",  # lb > ln 1.5 on bad_ticks fresh ticks, guards passed
    (EXCLUDED, STAGE): "restore",  # >= 2 s and ub < ln 1.4 for 3 ticks
    (STAGE, FULL): "promote",  # >= 1.5 s, >= 8 fresh receipts, ub < ln 1.4
    (STAGE, EXCLUDED): "stage_fail",  # lb > ln 1.5 while in STAGE
}

# Code objects of the reference functions whose locals are read (never modified).
_ROUTE = C3CG2.route.__code__
_TICK = C3CG2.on_tick.__code__
_ACTIONS = C3CG2.actions.__code__
_CANDS = TablePolicy.cands.__code__


def _line_of(func: Callable[..., Any], text: str) -> int:
    lines, first = inspect.getsourcelines(func)
    hits = [first + n for n, ln in enumerate(lines) if ln.strip() == text]
    if len(hits) != 1:
        raise RuntimeError(f"expected one line {text!r} in {func.__qualname__}, found {len(hits)}")
    return hits[0]


# In C3CG2.actions the first line event on this line, per class k, sees peer, lb, ub, nex and nbad.
_ACTIONS_LOOP_LINE = _line_of(C3CG2.actions, "for i in range(R):")

Handler = tuple[Callable[[Any], None] | None, Callable[[Any], None] | None]


def run_traced(handlers: dict[Any, Handler], fn: Callable[..., Any], *args: Any) -> Any:
    """Call fn(*args); frames of the given code objects go to their (on_return, on_line)."""

    def local_for(
        on_return: Callable[[Any], None] | None, on_line: Callable[[Any], None] | None
    ) -> Any:
        def local(frame: Any, event: str, arg: Any) -> Any:
            if event == "return" and on_return is not None:
                on_return(frame)
            elif event == "line" and on_line is not None:
                on_line(frame)
            return local

        return local

    def glob(frame: Any, event: str, arg: Any) -> Any:
        if event == "call":
            h = handlers.get(frame.f_code)
            if h is not None:
                return local_for(*h)
        return None

    old = sys.gettrace()
    sys.settrace(glob)
    try:
        return fn(*args)
    finally:
        sys.settrace(old)


class RecRandom(random.Random):
    """Same stream as random.Random: random() and getrandbits() are both overridden, so _randbelow
    keeps its getrandbits method. Every top-level call goes to `sink(fn, value)`; calls nested in
    sample() etc. do not."""

    sink: Callable[[str, Any], None] | None = None
    _depth = 0

    def _top(self, fn: str, call: Callable[[], Any]) -> Any:
        self._depth += 1
        try:
            v = call()
        finally:
            self._depth -= 1
        if self._depth == 0 and self.sink is not None:
            self.sink(fn, v)
        return v

    def random(self) -> float:
        return self._top("random", super().random)  # type: ignore[no-any-return]

    def getrandbits(self, k: int) -> int:
        v = self._top("getrandbits", lambda: super(RecRandom, self).getrandbits(k))
        return v  # type: ignore[no-any-return]

    def sample(self, population: Any, k: int, *, counts: Any = None) -> list[Any]:
        return self._top(
            "sample", lambda: super(RecRandom, self).sample(population, k, counts=counts)
        )  # type: ignore[no-any-return]

    def choice(self, seq: Any) -> Any:
        return self._top("choice", lambda: super(RecRandom, self).choice(seq))

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        v = self._top("randrange", lambda: super(RecRandom, self).randrange(start, stop, step))
        return v  # type: ignore[no-any-return]

    def shuffle(self, x: Any) -> None:
        self._top("shuffle", lambda: super(RecRandom, self).shuffle(x))


class Gold:
    """Per-run recording context: the event list and the window start snapshots."""

    def __init__(self, boundaries: frozenset[int]) -> None:
        self.boundaries = boundaries  # event indices at which a window starts (0 always)
        self.events: list[dict[str, Any]] = []
        self.windows: list[tuple[int, dict[str, Any]]] = []
        self.pols: list[RecC3CG2_1] = []
        self.cur: dict[str, Any] | None = None
        self.last_lost: bool | None = None

    def begin(self, kind: str, t: float) -> dict[str, Any]:
        if len(self.events) in self.boundaries:
            self.windows.append((len(self.events), self.snapshot()))
        ev: dict[str, Any] = {"e": kind, "t": t}
        self.events.append(ev)
        self.cur = ev
        return ev

    def snapshot(self) -> dict[str, Any]:
        hub = self.pols[0].hub
        return {
            "hub": {"pbud": hub.pbud, "pb_t": hub.pb_t},
            "gw": [p.state_snapshot() for p in self.pols],
        }


class _RecSimMixin:
    """Simulator side: makes the recording context before the policies; records lost receipts."""

    _gold: Gold

    def __init__(
        self,
        sc: dict[str, Any],
        seed: int,
        policy_cls: Any,
        boundaries: frozenset[int] = frozenset({0}),
        **pkw: Any,
    ) -> None:
        self._gold = Gold(boundaries | {0})
        super().__init__(sc, seed, policy_cls, **pkw)  # type: ignore[call-arg]

    def receipt_lost(self, p: Any) -> bool:
        v = bool(super().receipt_lost(p))  # type: ignore[misc]
        self._gold.last_lost = v
        return v


class RecSimX(_RecSimMixin, SimX):
    pass


class RecSimXCounterReset(_RecSimMixin, SimXCounterReset):
    pass


def _cell_state(pol: Any) -> list[int]:
    return list(pol.state)


class RecC3CG2_1(C3CG2_1):
    """C3CG2_1 with recording hooks; every hook calls super() and only records."""

    name = "c3cg2_1_golden"

    def __init__(self, sim: Any, g: int = 0, **opts: Any) -> None:
        super().__init__(sim, g, **opts)
        self.gold: Gold = sim._gold
        self.gold.pols.append(self)
        if len(self.gold.pols) != g + 1:
            raise RuntimeError("policies must be created in gateway order")
        rr = RecRandom()
        rr.setstate(self.rng.getstate())  # continue the exact policy stream
        rr.sink = self._on_draw
        self.rng = rr
        self._purpose: str | None = None
        self._draws: list[list[Any]] = []
        self._stage_pods: list[int] = []
        self._tick_rec: dict[str, Any] | None = None
        self._pub: list[tuple[int, int, float]] = []
        self._reset_tr: list[list[Any]] = []
        self._reset = False

    # ------------------------------------------------------------------ helpers
    def _on_draw(self, fn: str, value: Any) -> None:
        if self._purpose is None:
            raise RuntimeError(f"unlabelled draw {fn} (gateway {self.g})")
        self._draws.append([self._purpose, fn, value])

    def consts(self) -> dict[str, Any]:
        return {
            "tau_ms": self.cells.tau,
            "tg2": self.tg2,
            "wmin": self.wmin,
            "thr_h": self.thr_h,
            "thr_r": self.thr_r,
            "bad_ticks": self.bad_ticks,
            "z": self.o_z,
            "expo": self.o_expo,
            "share_floor": self.o_share_floor,
            "ew": self.ew,
            "pb_rate": self.pb_rate,
            "util_thr": self.util_thr,
        }

    def state_snapshot(self) -> dict[str, Any]:
        if self.pend or self.part_lids:
            raise RuntimeError(
                "pending evidence or partitioned requests are not recorded (unused cases)"
            )
        c = self.cells
        return {
            "o": list(self.inf),
            "own": list(self.own),
            "own_snap": list(self.own_snap),
            "cnt_snap": list(self.cnt_snap),
            "shr": list(self.shr),
            "irep": list(self.irep),
            "own_since": list(self.own_since),
            "seen_ep": list(self.seen_ep),
            "qq": list(self.qq),
            "ww": list(self.ww),
            "lam": self.lam,
            "n_arr": self.n_arr,
            "t_last": self.t_last,
            "occ": self.occ,
            "util_high": self.util_high,
            "glob": self.glob,
            "W": list(c.W),
            "M": list(c.M),
            "T": list(c.T),
            "mu": list(self.mh),
            "V": list(self.var),
            "state": list(self.state),
            "bad": list(self.bad),
            "good": list(self.good),
            "t_in": list(self.t_in),
            "n_since": list(self.n_since),
            "tok": list(self.tok),
            "fresh": [1 if f else 0 for f in self.fresh_cell],
        }

    # ------------------------------------------------------------------ requests
    def route(self, now: float, lid: int, req: Any) -> int:
        ev = self.gold.begin("q", now)
        k = req.k
        ev.update(g=self.g, lid=lid, k=k, x=req.x, o=list(self.inf))
        self._draws = []
        self._stage_pods = [i for i in range(self.R) if k < K and self.state[i * K + k] == STAGE]
        self._purpose = "route"
        cap: dict[str, Any] = {}

        def route_ret(frame: Any) -> None:
            loc = frame.f_locals
            cap["sc"] = list(loc["sc"]) if "sc" in loc else None

        def cands_ret(frame: Any) -> None:
            cap["out"] = list(frame.f_locals["out"])

        b = run_traced(
            {_ROUTE: (route_ret, None), _CANDS: (cands_ret, None)}, super().route, now, lid, req
        )
        self._purpose = None
        sc = cap.get("sc")
        if sc is None:  # reference fell back to least-request (unknown class / partition)
            if "out" in cap:
                raise RuntimeError("candidate list without a score list")
            ev.update(c=[], psi=[], why="lor_unknown_class" if k >= K else "lor_partitioned")
            u = [list(v) if fn == "sample" else v for _, fn, v in self._draws]
            up = "l" * len(u)
        else:
            cands = [i for _, i in sc]
            stage = [d for d in self._draws if d[0] == "stage"]
            tie = [d for d in self._draws if d[0] == "tie"]
            if (
                len(stage) != len(self._stage_pods)
                or len(tie) != len(cands)
                or stage + tie != self._draws
                or any(d[1] != "random" for d in self._draws)
            ):
                raise RuntimeError(f"unexpected draw pattern at t={now}: {self._draws}")
            # draws: one per STAGE pod of class k (ascending), then one per candidate (in order)
            u = [d[2] for d in self._draws]
            up = "s" * len(stage) + "t" * len(tie)
            ev.update(
                c=cands, psi=[s for s, _ in sc], why="argmin" if cap["out"] else "argmin_all_pods"
            )
        ev.update(u=u, up=up, b=b, mir=[])
        self._draws = []
        return b  # type: ignore[no-any-return]

    def cands(self, k: int) -> list[int]:
        self._purpose = "stage"
        try:
            return super().cands(k)  # type: ignore[no-any-return]
        finally:
            self._purpose = "tie"

    def lor(self, cands: Any = None) -> int:
        prev = self._purpose
        self._purpose = "lor"
        try:
            return super().lor(cands)  # type: ignore[no-any-return]
        finally:
            self._purpose = prev

    def on_dispatch(self, now: float, p: Any) -> None:
        ev = self.gold.cur
        if ev is None or ev["e"] != "q" or ev["lid"] != p.lid:
            raise RuntimeError("dispatch outside its request event")
        expect = ev["b"] if not p.mirror else (ev["mir"][0] if ev["mir"] else None)
        if p.rep != expect:
            raise RuntimeError("dispatched pod differs from the recorded decision")
        super().on_dispatch(now, p)

    def mirror_targets(self, now: float, lid: int, req: Any, rep: int) -> Any:
        ev = self.gold.cur
        if ev is None or ev["e"] != "q" or ev["lid"] != lid:
            raise RuntimeError("mirror decision outside its request event")
        out = super().mirror_targets(now, lid, req, rep)
        ev["mir"] = list(out)
        if out:
            ev["pb"] = self.hub.pbud
            ev["tok"] = self.tok[out[0] * K + req.k]
        return out

    # ------------------------------------------------------------------ receipts
    def publish(self, b: int, k: int, r: float, now: float, p: Any) -> None:
        self._pub.append((b, k, r))
        super().publish(b, k, r, now, p)

    def reset_pod(self, b: int, ep: int) -> None:
        before = list(self.state)
        super().reset_pod(b, ep)
        self._reset = True
        for kk in range(K):
            j = b * K + kk
            if before[j] != self.state[j]:
                self._reset_tr.append([b, kk, before[j], self.state[j], "epoch_reset"])

    def on_finish(self, now: float, p: Any, S: float) -> None:
        sim = self.sim
        b = p.rep
        ev = self.gold.begin("r", now)
        ev.update(
            g=self.g,
            lid=p.lid,
            b=b,
            k=p.k,
            x=sim.reqs[p.lid].x,
            mir=1 if p.mirror else 0,
            svc=sim.reported_service(p, S, now),
            wait=max(0.0, p.t_start - p.t_disp),
            L=now - p.t_disp,
            qlen=len(sim.reps[b].q),
            inf=sim.reps[b].inflight,
            acnt=sim.arr_cnt[b],
            ep=sim.epoch[b],
        )
        self.gold.last_lost = None
        self._pub, self._reset, self._reset_tr = [], False, []
        super().on_finish(now, p, S)
        if len(self._pub) > 1:
            raise RuntimeError("more than one publish for one receipt")
        ev["lost"] = 1 if self.gold.last_lost else 0
        ev["r"] = self._pub[0][2] if self._pub else None
        ev["reset"] = 1 if self._reset else 0
        if self._reset:
            ev.update(cs=self.cnt_snap[b], os=self.own_snap[b], own=self.own[b])
        if self._reset_tr:
            ev["tr"] = self._reset_tr
        ev.update(shr=self.shr[b], qq=self.qq[b], ww=self.ww[b])
        self._pub, self._reset_tr = [], []

    def on_cancel(self, p: Any) -> None:
        ev = self.gold.begin("x", self.sim.now)
        ev.update(
            g=self.g,
            lid=p.lid,
            b=p.rep,
            k=p.k,
            mir=1 if p.mirror else 0,
            started=1 if p.t_start >= 0 else 0,
        )
        self._pub = []
        super().on_cancel(p)
        if len(self._pub) > 1:
            raise RuntimeError("more than one publish for one cancellation")
        ev["r"] = self._pub[0][2] if self._pub else None
        self._pub = []

    # ------------------------------------------------------------------ control loop
    def actions(self, now: float, dt: float) -> None:
        rec = self._tick_rec
        if rec is None:
            raise RuntimeError("actions outside a tick")
        rec["fresh"] = [1 if f else 0 for f in self.fresh_cell]
        before = list(self.state)
        n_events = len(self.events)
        super().actions(now, dt)
        tr = []
        for j, (s0, s1) in enumerate(zip(before, self.state, strict=True)):
            if s0 != s1:
                reason = TICK_REASON.get((s0, s1))
                if reason is None:
                    raise RuntimeError(f"unexpected transition {s0}->{s1}")
                i, kk = divmod(j, K)
                tr.append([i, kk, s0, s1, reason, self.sim.fault_mult(i, kk, now)])
        tr.sort(key=lambda e: (e[1], e[0]))  # the reference's evaluation order: class, then pod
        excl = [[i, kk] for (_, kind, i, kk) in self.events[n_events:] if kind == "EXCL"]
        if excl != [[e[0], e[1]] for e in tr if e[4] == "accuse"]:
            raise RuntimeError("recorded exclusions differ from the reference's own EXCL log")
        rec["tr"] = tr

    def on_tick(self, now: float) -> None:
        if self.g == 0:
            ev = self.gold.begin("t", now)
            ev["gw"] = []
        else:
            ev = self.gold.cur  # type: ignore[assignment]
            if ev is None or ev["e"] != "t" or ev["t"] != now or len(ev["gw"]) != self.g:
                raise RuntimeError("gateway ticks out of order")
        rec: dict[str, Any] = {}
        self._tick_rec = rec
        tick_loc: dict[str, Any] = {}
        percls: dict[int, tuple[Any, ...]] = {}

        def tick_ret(frame: Any) -> None:
            loc = frame.f_locals
            for name in ("dt", "inst", "lam_t", "share", "util_model"):
                tick_loc[name] = loc[name]

        def act_line(frame: Any) -> None:
            if frame.f_lineno == _ACTIONS_LOOP_LINE:
                loc = frame.f_locals
                k = loc["k"]
                if k not in percls:
                    percls[k] = (
                        loc["peer"],
                        list(loc["lb"]),
                        list(loc["ub"]),
                        loc["nbad"],
                        loc["nex"],
                    )

        run_traced({_TICK: (tick_ret, None), _ACTIONS: (None, act_line)}, super().on_tick, now)
        self._tick_rec = None
        if sorted(percls) != list(range(K)) or "tr" not in rec:
            raise RuntimeError("tick capture incomplete")
        R = self.R
        _, W = self.cells.snap(now)  # pure; the decayed weights refresh() used this tick
        lb = [0.0] * (R * K)
        ub = [0.0] * (R * K)
        for k, (_, lbk, ubk, _, _) in percls.items():
            for i in range(R):
                lb[i * K + k] = lbk[i]
                ub[i * K + k] = ubk[i]
        est = {
            "W": W,
            "mu": list(self.mh),
            "V": list(self.var),
            "beta": list(self.beta),
            "alpha": list(self.alpha),
            "glob": self.glob,
            "peer": [percls[k][0] for k in range(K)],
            "lb": lb,
            "ub": ub,
            "nbad": [percls[k][3] for k in range(K)],
        }
        out: dict[str, Any] = {
            "dt": tick_loc["dt"],
            "lam": self.lam,
            "inst": tick_loc["inst"],
            "share": tick_loc["share"],
            "lam_t": tick_loc["lam_t"],
            "util_model": tick_loc["util_model"],
            "occ": self.occ,
            "util_high": self.util_high,
            "pb": self.hub.pbud,
        }
        if self.g > 0 and est == ev["gw"][0].get("est"):
            out["est_ref"] = 0
        else:
            out["est"] = est
        out.update(
            nex=[percls[k][4] for k in range(K)],
            fresh=rec["fresh"],
            state=list(self.state),
            bad=list(self.bad),
            good=list(self.good),
            t_in=list(self.t_in),
            n_since=list(self.n_since),
            tok=list(self.tok),
            load={
                "own": list(self.own),
                "own_snap": list(self.own_snap),
                "cnt_snap": list(self.cnt_snap),
                "shr": list(self.shr),
                "irep": list(self.irep),
                "own_since": list(self.own_since),
                "qq": list(self.qq),
                "ww": list(self.ww),
            },
            tr=rec["tr"],
        )
        ev["gw"].append(out)
