"""Read-only access to the frozen estimator and the frozen C3-CG2 accusation rule.

P-M2.3a (action plan P0-3; R-009).

This is the only module of ``graybench_runner`` that imports code from ``sim/``. It uses the path
setup of ``sim/audit6/common6.py`` (``sim/frozen``, ``sim/gb5`` and ``sim/audit6`` prepended to
``sys.path``) and imports with ``sys.dont_write_bytecode = True``, so no file is ever written under
``sim/``. Nothing is reimplemented: the decayed cell statistics and the inference are
``gripsim2.estimators.Cells`` and ``infer`` (frozen); the rule constants are read from the reference
code (``sim/gb5/c3cg2.py`` ``G3``/``V1``, ``sim/gb5/prereg5_config.py`` ``COMMON_V2``, the frozen
``TablePolicy`` default ``wmin``).

The per-tick loop in :meth:`FrozenRuleReplay.tick` is ``sim/audit6/est2.py`` ``run_healthy`` for the
frozen rule (z 1.645, lb > ln 1.5 on ``bad_ticks`` = 2 consecutive fresh ticks, the counter reset
after each accusation, and the shared-failure guard ``accused_k < ceil(R/2)``) exactly as EST-2
drives the estimator. That loop exists only inline in ``est2.py``;
``runner/tests/test_replay_adapter.py`` checks identical accusation counts against
``est2.run_healthy`` on est2's own synthetic streams and seeds. Like EST-2 this is estimator only:
no exclusion cap, util_high, state machine or probes.
"""

from __future__ import annotations

import importlib
import inspect
import math
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "sim"
# Same folders and insertion order as sim/audit6/common6.py.
_SIM_PATHS = (SIM / "frozen", SIM / "gb5", SIM / "audit6")
# Tick period (brief §C1). The frozen engine's default ``sc.get("tick", 500.0)`` is not
# importable as a value; the parity test checks it against ``est2.TICK``.
TICK_MS = 500.0

Event = tuple[float, int, int, float]
"""(t_ms on one clock, pod index, class index, clipped residual), in time order."""


@contextmanager
def _no_bytecode() -> Iterator[None]:
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        yield
    finally:
        sys.dont_write_bytecode = previous


def frozen_module(name: str) -> ModuleType:
    """Import a frozen module (e.g. ``gripsim2.estimators``, ``c3cg2``, ``est2``) read-only."""
    with _no_bytecode():
        for path in _SIM_PATHS:
            entry = str(path)
            if entry not in sys.path:
                sys.path.insert(0, entry)
        return importlib.import_module(name)


@dataclass(frozen=True)
class RuleConstants:
    tau_ms: float
    tg2: float
    threshold: float
    z: float
    bad_ticks: int
    wmin: float
    tick_ms: float


def frozen_constants() -> RuleConstants:
    """The frozen C3-CG2 constants, read from the reference code."""
    c3cg2 = frozen_module("c3cg2")
    config = frozen_module("prereg5_config")
    policies = frozen_module("gripsim2.policies")
    wmin = inspect.signature(policies.TablePolicy.__init__).parameters["wmin"].default
    return RuleConstants(
        tau_ms=float(c3cg2.G3["tau"]),
        tg2=float(c3cg2.G3["tg2"]),
        threshold=math.log(float(c3cg2.G3["thr_h"])),
        z=float(c3cg2.V1["z"]),
        bad_ticks=int(config.COMMON_V2["bad_ticks"]),
        wmin=float(wmin),
        tick_ms=TICK_MS,
    )


EventHook = Callable[[float, int, int, float], None]
"""Called for each event fed to the estimator: (t ms, pod, class, residual)."""
TickHook = Callable[[float, list[float], list[float]], None]
"""After each tick: (tick ms, decayed cell means, decayed weights W); cell j = pod·K + class."""


class FrozenRuleReplay:
    """Frozen estimator + frozen rule over one run's residual events (est2.run_healthy loop)."""

    def __init__(
        self,
        n_pods: int,
        n_classes: int,
        s2: Sequence[float],
        *,
        warm_ms: float,
        constants: RuleConstants | None = None,
    ) -> None:
        if n_pods < 1 or n_classes < 1 or len(s2) != n_classes:
            raise ValueError("replay needs ≥ 1 pod, ≥ 1 class and one s² per class")
        estimators = frozen_module("gripsim2.estimators")
        self.constants = constants or frozen_constants()
        self.n_pods, self.n_classes = n_pods, n_classes
        self.s2 = [float(v) for v in s2]
        self.warm_ms = warm_ms
        self._cells = estimators.Cells(n_pods, n_classes, self.constants.tau_ms)
        self._infer = estimators.infer
        n = n_pods * n_classes
        self.bad = [0] * n
        self.fresh = [False] * n
        self.raw = [0] * n
        self.guarded = [0] * n
        self.ticks = 0

    def observe(self, t_ms: float, pod: int, cls: int, residual: float) -> None:
        self._cells.add(pod, cls, residual, t_ms)
        self.fresh[pod * self.n_classes + cls] = True

    def tick(self, now_ms: float) -> tuple[list[float], list[float]]:
        c, R, K = self.constants, self.n_pods, self.n_classes
        mean, weights = self._cells.snap(now_ms)
        mh, var, *_ = self._infer(mean, weights, R, K, self.s2, c.tg2, c.wmin, "hci")
        for k in range(K):
            col = [mh[i * K + k] for i in range(R)]
            peer = sorted(col)[R // 2]
            lb = [col[i] - peer - c.z * math.sqrt(var[i * K + k]) for i in range(R)]
            nbad = sum(1 for v in lb if v > c.threshold)
            for i in range(R):
                j = i * K + k
                if lb[i] > c.threshold:
                    if self.fresh[j]:
                        self.bad[j] += 1
                else:
                    self.bad[j] = 0
                if self.bad[j] >= c.bad_ticks:
                    if now_ms >= self.warm_ms:
                        self.raw[j] += 1
                        if nbad < (R + 1) // 2:
                            self.guarded[j] += 1
                    self.bad[j] = 0
        self.fresh = [False] * (R * K)
        self.ticks += 1
        return [float(v) for v in mean], [float(v) for v in weights]


def replay_stream(
    events: Iterable[Event],
    replay: FrozenRuleReplay,
    duration_ms: float,
    on_tick: TickHook | None = None,
    on_event: EventHook | None = None,
) -> FrozenRuleReplay:
    """Feed time-ordered events; tick every ``tick_ms`` up to ``duration_ms`` (the est2 loop)."""
    iterator = iter(events)
    step = replay.constants.tick_ms
    tick = step
    nxt = next(iterator, None)
    last = -math.inf
    while tick <= duration_ms:
        while nxt is not None and nxt[0] <= tick:
            if nxt[0] < last:
                raise ValueError("replay events are not in time order")
            last = nxt[0]
            replay.observe(*nxt)
            if on_event is not None:
                on_event(*nxt)
            nxt = next(iterator, None)
        mean, weights = replay.tick(tick)
        if on_tick is not None:
            on_tick(tick, mean, weights)
        tick += step
    return replay
