"""Native-first operator ("route-class guard"): an OUT-OF-BAND controller that never computes per-request routes. It reads backend-side per-request
service durations (all traffic, any gateway, single backend clock), attributes class-specific degradation peer-relatively, and changes only NATIVE
configuration of one route class, after a configuration-propagation delay:
  actuator 'ex' : remove ONE pod from that route class's endpoint set (operator-managed EndpointSlice of a per-class Service); bounded (max 1 pod per class),
                  refused when measured fleet occupancy >= 0.7; timed expiry with exponential backoff (20 s, 40 s, ... max 160 s), no probes.
  actuator 'pc' : switch that route class from least-request to per-class Peak-EWMA (Envoy contrib); all pods stay eligible; revert when healthy.
Gateways run native least-request otherwise. Evidence delay: per-request stream (scrape=1 s, lag=0.5 s) or Prometheus-style scrape (15 s, lag 5 s)."""
import math
from collections import deque
from .model import *
from .policies import Base, mu_log, AL0, S2
from .estimators import Cells, infer


class SwitchOp:
    def __init__(self, sim, actuator="ex", scrape=1000.0, lag=500.0, tg2=0.36, thr_h=1.5, thr_r=1.4, bad_ticks=3, good_ticks=3, min_dwell=10000.0,
                 delay=2000.0, ex_base=20000.0, ex_cap=160000.0, wmin=3.0, occ_gate=0.7):
        self.sim, self.R, self.act, self.scrape, self.lag = sim, sim.R, actuator, scrape, lag
        self.tau = max(4000.0, 2.0 * scrape); self.cells = Cells(self.R, K, self.tau); self.buf = deque()
        self.tg2, self.lth, self.ltr, self.bt, self.gt, self.dwell, self.delay, self.wmin, self.occ_gate = tg2, math.log(thr_h), math.log(thr_r), bad_ticks, good_ticks, min_dwell, delay, wmin, occ_gate
        self.want = [False] * K; self.t_eff = [0.0] * K; self.bad = [0] * K; self.good = [0] * K; self.t_on = [0.0] * K
        self.ex_rep = [-1] * K; self.ex_until = [0.0] * K; self.ex_n = [0] * K; self.t_rest = [-1e18] * K; self.iv = [[] for _ in range(K)]
        self.ex_base, self.ex_cap = ex_base, ex_cap; self.t_last = -1.0; self.occ = 0.0; self.events = []
    def observe(self, b, k, r, now):
        self.buf.append(((math.floor(now / self.scrape) + 1) * self.scrape + self.lag, b, k, r))
    def tick(self, now):
        if now <= self.t_last + 1e-9: return
        self.t_last = now; sim = self.sim
        while self.buf and self.buf[0][0] <= now: rel, b, k, r = self.buf.popleft(); self.cells.add(b, k, r, rel)
        self.occ += 0.3 * (sum(rp.inflight for rp in sim.reps) / (sim.C * self.R) - self.occ)       # backend-reported concurrency
        mean, W = self.cells.snap(now); mh, var, *_ = infer(mean, W, self.R, K, S2, self.tg2, self.wmin, "hci"); R = self.R
        for k in range(K):
            col = [mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2]
            lb = [col[i] - peer - 1.645 * math.sqrt(var[i * K + k]) for i in range(R)]; ub = [col[i] - peer + 1.645 * math.sqrt(var[i * K + k]) for i in range(R)]
            nbad = sum(1 for x in lb if x > self.lth); attributable = 1 <= nbad < (R + 1) // 2; worst = max(range(R), key=lambda i: lb[i])
            if self.act == "pc":
                if not self.want[k]:
                    self.bad[k] = self.bad[k] + 1 if attributable else 0
                    if self.bad[k] >= self.bt: self.want[k] = True; self.t_eff[k] = now + self.delay; self.t_on[k] = now; self.good[k] = 0; self.events.append((now, "SWITCH", worst, k))
                else:
                    self.good[k] = self.good[k] + 1 if (now - self.t_on[k] >= self.dwell and max(ub) < self.ltr) else 0
                    if self.good[k] >= self.gt: self.want[k] = False; self.t_eff[k] = now + self.delay; self.bad[k] = 0; self.events.append((now, "REVERT", -1, k))
            else:
                self.iv[k] = [iv for iv in self.iv[k] if iv[2] > now]
                if self.ex_rep[k] < 0:
                    if now - self.t_rest[k] > 60000.0: self.ex_n[k] = 0
                    self.bad[k] = self.bad[k] + 1 if attributable else 0
                    if self.bad[k] >= self.bt and self.occ < self.occ_gate:
                        self.ex_n[k] += 1; dur = min(self.ex_cap, self.ex_base * 2 ** (self.ex_n[k] - 1)); self.ex_rep[k] = worst
                        self.ex_until[k] = now + self.delay + dur; self.iv[k].append([worst, now + self.delay, float("inf")]); self.bad[k] = 0; self.events.append((now, "EXCL", worst, k))
                elif now >= self.ex_until[k]:
                    for iv in self.iv[k]:
                        if iv[0] == self.ex_rep[k] and iv[2] == float("inf"): iv[2] = now + self.delay
                    self.events.append((now, "RESTORE", self.ex_rep[k], k)); self.ex_rep[k] = -1; self.t_rest[k] = now; self.bad[k] = 0
    def pc_on(self, k, now): return self.want[k] if now >= self.t_eff[k] else (not self.want[k])
    def excluded(self, k, now): return {iv[0] for iv in self.iv[k] if iv[1] <= now < iv[2]}


class SwitchLB(Base):
    """Per-gateway data plane: native least-request on local in-flight counts, or per-class Peak-EWMA for a switched class, or least-request over the
    class's current endpoint set. Reads only the operator's published configuration (never backend receipts directly)."""
    name = "switch"; TAU = 10000.0
    def __init__(self, sim, g=0, actuator="ex", scrape=1000.0, lag=500.0, **kw):
        super().__init__(sim, g, **kw)
        if getattr(sim, "_swop", None) is None: sim._swop = SwitchOp(sim, actuator, scrape, lag)
        self.op = sim._swop; R = self.R; self.pe = [[None] * R for _ in range(KA)]; self.pt = [[0.0] * R for _ in range(KA)]; self.cinf = [[0] * R for _ in range(KA)]; self.last = [False] * KA
    def cost(self, k, i, now):
        v = self.pe[k][i]; c = MEAN[k] if v is None else max(1.0, v * math.exp(-(now - self.pt[k][i]) / self.TAU)); return c * (self.cinf[k][i] + 1)
    def route(self, now, lid, req):
        k = req.k
        if k >= K: return self.lor()
        if self.op.act == "pc":
            on = self.op.pc_on(k, now)
            if on and not self.last[k]: self.pe[k] = [None] * self.R            # a newly configured LB instance starts cold
            self.last[k] = on
            if not on: return self.lor()
            i, j = self.rng.sample(range(self.R), 2); return i if self.cost(k, i, now) <= self.cost(k, j, now) else j
        ex = self.op.excluded(k, now); c = [b for b in range(self.R) if b not in ex]; return self.lor(c if c else None)
    def on_dispatch(self, now, p): self.cinf[p.k][p.rep] += 1
    def on_cancel(self, p): self.cinf[p.k][p.rep] -= 1
    def on_finish(self, now, p, S):
        self.cinf[p.k][p.rep] -= 1; k, i = p.k, p.rep; soj = now - p.t_disp; v = self.pe[k][i]
        cur = None if v is None else v * math.exp(-(now - self.pt[k][i]) / self.TAU)
        self.pe[k][i] = soj if (cur is None or soj > cur) else cur + 0.2 * (soj - cur); self.pt[k][i] = now
    def on_tick(self, now): self.op.tick(now)
