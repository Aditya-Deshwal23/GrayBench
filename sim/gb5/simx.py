"""SimX: behaviour-preserving extension of the FROZEN gripsim2.engine.Sim2 for PREREG5 (GrayBench v2 study).

Nothing in the frozen package is modified. With none of the extension keys set, SimX dispatches, serves and measures exactly
like Sim2 (tested bit-for-bit in tests/test_parity.py). Extensions (all OFF by default):
  * R > 5 pods: deterministic extra pod speeds and calibrated static offsets (pods 0..4 unchanged);
  * backend counters a receipt may legitimately carry: cumulative admitted requests per pod (arr_cnt) and in-flight at completion;
  * receipt faults: loss probability, spoofed service time from one pod (lying "fast"), pod restart epochs;
  * probe accounting: service time consumed by mirrored (probe) copies, as a fraction of fleet slot capacity;
  * workload variants: heavier-tailed request sizes and more stragglers;
  * per-gateway picker partitions and evidence-bus outages are read by the policies (scenario keys, see scen5.py).
Latent state (faults, epochs, spoofing) is never read by a policy except through what a receipt would carry.
"""
from __future__ import annotations
import math, random
from gripsim2 import engine as E
from gripsim2 import policies as P
from gripsim2.model import KA, MIX0, K
from gripsim2 import model as M

_EXTRA_DONE = {"n": 5}


def ensure_pods(R):
    """Pods 0..4 keep the frozen speeds and calibrated offsets; pods >= 5 get deterministic speeds in [0.94, 1.06] and the
    matching log offset (what an offline healthy calibration would estimate). Extends the shared AL0 list in place."""
    while _EXTRA_DONE["n"] < R:
        i = _EXTRA_DONE["n"]; sp = 0.94 + 0.12 * random.Random(900000 + i).random()
        P.AL0.append(math.log(sp)); _EXTRA_DONE["n"] += 1
    return [M.SPEED[i] if i < 5 else math.exp(P.AL0[i]) for i in range(R)]


def heavy_workload(seed, sc, size_sig=1.0, strag_p=0.02, strag_x=8.0):
    rng = random.Random(100000 + seed); T = sc["T"]
    phases = sc.get("phases") or [(0.0, sc["lam"], MIX0)]
    import itertools
    from bisect import bisect_right
    cum = [list(itertools.accumulate(m)) for (_, _, m) in phases]; pi = 0; t = 0.0; out = []
    def nz(k):
        n = math.exp(rng.gauss(-0.5 * M.SIG[k] ** 2, M.SIG[k])); return n * (strag_x if rng.random() < strag_p else 1.0)
    while True:
        while pi + 1 < len(phases) and t >= phases[pi + 1][0]: pi += 1
        t += rng.expovariate(phases[pi][1])
        if t >= T: break
        while pi + 1 < len(phases) and t >= phases[pi + 1][0]: pi += 1
        c = cum[pi]; k = min(bisect_right(c, rng.random() * c[-1]), KA - 1)
        r = E.Req(); r.t = t; r.k = k; x = rng.lognormvariate(0, size_sig); r.x = x
        r.base = M.MEAN[k] * x ** M.EXPO[k] / math.exp(0.5 * size_sig ** 2 * M.EXPO[k] ** 2)
        r.n1 = nz(k); r.n2 = nz(k); out.append(r)
    return out


class SimX(E.Sim2):
    def __init__(self, sc, seed, policy_cls, **pkw):
        R = sc.get("R", M.R_DEF)
        if R > 5: ensure_pods(R)
        self.arr_cnt = [0] * R; self._arr_tot = 0; self.epoch = [0] * R; self.mirror_ms = 0.0; self.all_ms = 0.0
        self.rx = random.Random(700000 + seed); self.loss = sc.get("receipt_loss", 0.0); self.spoof = sc.get("spoof")
        self.restarts = sorted(sc.get("pod_restarts", ())); self._ri = 0
        super().__init__(sc, seed, policy_cls, **pkw)
        if R > 5: self.speed = ensure_pods(R)
        wl = sc.get("workload")
        if wl == "heavy":
            self.reqs = heavy_workload(seed, sc); N = len(self.reqs); self.first_fin = [E.INF] * N; self.copies = [[] for _ in range(N)]

    # receipts may carry: pod epoch, cumulative admitted counter, in-flight at completion (backend facts, one clock)
    def _dispatch(self, lid, rep, g, ctl, is_hedge=False, mirror=False, retry=False):
        n0 = len(self.copies[lid]); tot0 = self._arr_tot
        super()._dispatch(lid, rep, g, ctl, is_hedge, mirror, retry)
        if len(self.copies[lid]) > n0 and self._arr_tot == tot0:          # admitted here (a nested retry counts itself)
            self.arr_cnt[self.copies[lid][-1].rep] += 1; self._arr_tot += 1

    def service_time(self, p, now):
        while self._ri < len(self.restarts) and self.restarts[self._ri][0] <= now:
            self.epoch[self.restarts[self._ri][1]] += 1; self._ri += 1
        S = super().service_time(p, now); self.all_ms += S
        if p.mirror: self.mirror_ms += S
        return S

    def receipt_lost(self, p):
        return self.loss > 0.0 and self.rx.random() < self.loss

    def reported_service(self, p, S, now):
        sp = self.spoof
        if sp and p.rep == sp["pod"] and sp["t0"] <= now <= sp["t1"]: return S * sp["factor"]
        return S

    def metrics(self):
        m = super().metrics(); T = self.sc["T"]
        m["probe_load_frac"] = self.mirror_ms / (self.C * self.R * T); m["probe_share_of_work"] = self.mirror_ms / max(1.0, self.all_ms)
        fe_run = 0; ex_uni = set(); fe_uni = set()
        for pol in self.pols:
            for (t, kind, i, k) in getattr(pol, "events", []):
                if kind != "EXCL": continue
                ok = (self.fault_mult(i, k, t) > 1.4) if k >= 0 else (max(self.fault_mult(i, kk, t) for kk in range(K)) > 1.4)
                key = (i, k, int(t // 10000)); ex_uni.add(key)
                if not ok: fe_uni.add(key); fe_run = 1
        m["excl_episodes"] = len(ex_uni); m["false_excl_episodes"] = len(fe_uni); m["any_false_excl"] = fe_run
        m["max_excluded_frac"] = max((getattr(pol, "max_ex_frac", 0.0) for pol in self.pols), default=0.0)
        return m
