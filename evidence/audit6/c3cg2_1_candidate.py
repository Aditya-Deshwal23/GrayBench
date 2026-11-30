"""CANDIDATE fix (not adopted; not used for any claim). Refinement finding A-3: the frozen C3-CG2 share estimator keeps its
per-pod counter snapshot across a pod restart. A real pod's admission counter restarts at 0 with the process, so the
delta (counter - snapshot) stays negative and the gateway's share estimate for that pod freezes until the new counter
passes the old snapshot (hours to days for a long-lived pod). The simulator never reset counters, so PREREG5 never saw it.

Fix: when a receipt shows a new pod epoch, re-base that pod's counter snapshots (and this gateway's own-dispatch snapshot).
SimXCounterReset makes the simulator behave like real pods (counter restarts with the epoch); it is test-only.
"""
from __future__ import annotations
import common6  # noqa: F401
from c3cg2 import C3CG2
from simx import SimX


class C3CG2_1(C3CG2):
    name = "c3cg2_1_candidate"

    def reset_pod(self, b, ep):
        super().reset_pod(b, ep)
        if hasattr(self.sim, "arr_cnt"):
            self.cnt_snap[b] = self.sim.arr_cnt[b]; self.own_snap[b] = self.own[b]


class SimXCounterReset(SimX):
    """Test-only simulator variant: a pod restart also restarts that pod's admission counter (as a real process would)."""

    def service_time(self, p, now):
        before = list(self.epoch)
        S = super().service_time(p, now)
        for b, (e0, e1) in enumerate(zip(before, self.epoch)):
            if e1 != e0: self.arr_cnt[b] = 0
        return S
