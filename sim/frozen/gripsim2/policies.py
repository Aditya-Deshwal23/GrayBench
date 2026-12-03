"""gripsim2.policies. See engine.py for the information discipline. 'external' policies model an out-of-process decision
service (subject to outage -> fail-open to least-request); data-plane algorithms (rr, lor, peak_ewma, prequal, envoy_pc, ejector,
hedge) run inside the proxy."""
from __future__ import annotations
import math, random
from collections import deque
from .model import *
from .estimators import Cells, infer, wmedian

CAL = calibrate(); A = [float(v) for v in CAL["a"]]; B = [float(v) for v in CAL["b"]]; S2 = [float(v) for v in CAL["s2"]]; AL0 = [float(v) for v in CAL["alpha0"]]
INF = float("inf"); TO_ROUTE = [min(3000.0, 3.0 * s) for s in SLO]


def mu_log(k, x): return A[k] + B[k] * math.log(x)


class Base:
    name = "base"; external = False
    def __init__(self, sim, g=0, **kw):
        self.sim, self.g, self.R, self.C = sim, g, sim.R, sim.C; self.inf = sim.ginf[g]
        self.rng = random.Random(500000 + sim.seed * 7 + g); self.kw = kw; self.events = []
    def pred_service(self, i, req): return 0.0
    def route(self, now, lid, req): raise NotImplementedError
    def mirror_targets(self, now, lid, req, rep): return ()
    def hedge_delay(self, now, lid, req, rep): return None
    def hedge_target(self, now, lid, prim): return None
    def on_dispatch(self, now, p): pass
    def on_cancel(self, p): pass
    def on_reject(self, now, lid, rep):
        c = [i for i in range(self.R) if i != rep]; return self.lor(c) if c else None
    def on_finish(self, now, p, S):
        if p.k >= K or p.n0 >= self.C: return                 # unknown class, or sample may include queueing -> not used as evidence
        req = self.sim.reqs[p.lid]; y = now - p.t_disp
        r = math.log(max(y, 0.5)) - mu_log(p.k, req.x) - AL0[p.rep]
        self.observe(p.rep, p.k, -1.2 if r < -1.2 else (2.5 if r > 2.5 else r), now, p)
    def observe(self, i, k, r, now, p): pass
    def on_tick(self, now): pass
    def lor(self, cands=None):
        c = cands if cands is not None else range(self.R); c = list(c)
        if len(c) == 1: return c[0]
        i, j = self.rng.sample(c, 2); a, b = self.inf[i], self.inf[j]
        return i if (a < b or (a == b and self.rng.random() < 0.5)) else j


# ------------------------------------------------------------------ data-plane baselines
class RR(Base):
    name = "rr"
    def __init__(self, sim, g=0, **kw): super().__init__(sim, g, **kw); self.n = g
    def route(self, now, lid, req): self.n += 1; return self.n % self.R

class LOR(Base):
    """Envoy least_request, choice_count=2, on the gateway's local in-flight counts."""
    name = "lor"
    def route(self, now, lid, req): return self.lor()

class PeakEWMA(Base):
    name = "peak_ewma"; TAU = 10_000.0
    def __init__(self, sim, g=0, **kw): super().__init__(sim, g, **kw); self.pe = [50.0] * self.R; self.pt = [0.0] * self.R
    def cost(self, i, now): return self.pe[i] * math.exp(-(now - self.pt[i]) / self.TAU) * (self.inf[i] + 1)
    def route(self, now, lid, req):
        i, j = self.rng.sample(range(self.R), 2); return i if self.cost(i, now) <= self.cost(j, now) else j
    def on_finish(self, now, p, S):
        i = p.rep; soj = now - p.t_disp; cur = self.pe[i] * math.exp(-(now - self.pt[i]) / self.TAU)
        self.pe[i] = soj if soj > cur else cur + 0.2 * (soj - cur); self.pt[i] = now

class Prequal(Base):
    """Approximation of Prequal's HCL rule (Wydrowski et al., NSDI'24) with async probes returning server-side RIF and a latency
    estimate conditioned on RIF. Optimistic for the baseline (free, exact probes). Class-agnostic by construction."""
    name = "prequal"; MAX_AGE = 1000.0; NPROBE = 2; NR = 13
    def __init__(self, sim, g=0, q_rif=0.34, **kw):
        super().__init__(sim, g, **kw); self.pool = [None] * self.R; self.Q = q_rif; self.lat = [50.0] * self.R
        self.lr = [[None] * self.NR for _ in range(self.R)]; self.lastp = {}
    def lat_at(self, i, rif):
        row = self.lr[i]; k = min(rif, self.NR - 1)
        if row[k] is not None: return row[k]
        for d in range(1, self.NR):
            for kk in (k - d, k + d):
                if 0 <= kk < self.NR and row[kk] is not None: return row[kk]
        return self.lat[i]
    def route(self, now, lid, req):
        ent = [(i, e) for i, e in enumerate(self.pool) if e is not None and now - e[2] <= self.MAX_AGE]
        if len(ent) < 2: ch = self.rng.randrange(self.R)
        else:
            rifs = sorted(e[0] for _, e in ent); thr = rifs[min(len(rifs) - 1, int(self.Q * len(rifs)))]
            cold = [(i, e) for i, e in ent if e[0] <= thr]
            ch = min(cold, key=lambda x: (x[1][1], self.rng.random()))[0] if cold else min(ent, key=lambda x: (x[1][0], self.rng.random()))[0]
            e = self.pool[ch]; self.pool[ch] = (e[0] + 1, self.lat_at(ch, e[0] + 1), e[2])
        self.lastp[lid] = self.sim.reps[ch].inflight
        for _ in range(self.NPROBE):
            j = self.rng.randrange(self.R); rif = self.sim.reps[j].inflight; self.pool[j] = (rif, self.lat_at(j, rif), now)
        return ch
    def on_finish(self, now, p, S):
        i = p.rep; soj = now - p.t_disp; self.lat[i] += 0.1 * (soj - self.lat[i]); rif = self.lastp.pop(p.lid, None)
        if rif is not None and not p.mirror:
            k = min(rif, self.NR - 1); cur = self.lr[i][k]; self.lr[i][k] = soj if cur is None else cur + 0.2 * (soj - cur)

class EnvoyPC(Base):
    """Envoy's NATIVE workaround for class-specific degradation: one cluster per request class over the same endpoints, each with
    least_request on CLASS-LOCAL active requests and error-based outlier detection (consecutive gateway failures, 504s at the route
    timeout = 3x SLO), ejection 30 s x n, max_ejection_percent 50. Blind to slowdowns that stay under the timeout."""
    name = "envoy_pc"
    def __init__(self, sim, g=0, consec=5, base_ej=30_000.0, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.cinf = [[0] * R for _ in range(KA)]; self.cons = [[0] * R for _ in range(KA)]
        self.ejt = [[0.0] * R for _ in range(KA)]; self.nej = [[0] * R for _ in range(KA)]; self.live = {}; self.flag = set(); self.consec = consec; self.ej_base = base_ej
    def route(self, now, lid, req):
        k = req.k; c = [i for i in range(self.R) if self.ejt[k][i] <= now] or list(range(self.R))
        if len(c) == 1: return c[0]
        i, j = self.rng.sample(c, 2); a, b = self.cinf[k][i], self.cinf[k][j]; return i if (a < b or (a == b and self.rng.random() < 0.5)) else j
    def on_dispatch(self, now, p): self.cinf[p.k][p.rep] += 1; self.live[id(p)] = p
    def on_cancel(self, p): self.cinf[p.k][p.rep] -= 1; self.live.pop(id(p), None); self.flag.discard(id(p))
    def _fail(self, k, i, now):
        self.cons[k][i] += 1
        if self.cons[k][i] >= self.consec and self.ejt[k][i] <= now and sum(1 for z in range(self.R) if self.ejt[k][z] > now) < 0.5 * self.R:
            self.nej[k][i] += 1; self.ejt[k][i] = now + self.ej_base * self.nej[k][i]; self.cons[k][i] = 0; self.events.append((now, "EXCL", i, k))
    def on_finish(self, now, p, S):
        self.cinf[p.k][p.rep] -= 1; self.live.pop(id(p), None); pid = id(p)
        if pid in self.flag: self.flag.discard(pid); return
        if now - p.t_disp > TO_ROUTE[p.k]: self._fail(p.k, p.rep, now)
        else: self.cons[p.k][p.rep] = 0
    def on_tick(self, now):
        for pid, p in list(self.live.items()):
            if pid not in self.flag and now - p.t_disp > TO_ROUTE[p.k]: self.flag.add(pid); self._fail(p.k, p.rep, now)

class Ejector(Base):
    """Strongest practical CLASS-AGNOSTIC healer: replica-level latency-outlier ejection on class-normalised residuals (mix-corrected),
    ejects a replica whose pooled slowdown is >2x the fleet median for 3 ticks (max 40% ejected), mirrored probes verify recovery."""
    name = "ejector"
    def __init__(self, sim, g=0, thr=2.0, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.W = [0.0] * R; self.M = [0.0] * R; self.T = [0.0] * R; self.ej = [False] * R
        self.bad = [0] * R; self.good = [0] * R; self.t_in = [0.0] * R; self.tok = [0.0] * R; self.thr = thr
    def observe(self, i, k, r, now, p):
        f = math.exp(-(now - self.T[i]) / 8000.0) if self.W[i] > 0 else 0.0; self.W[i] = self.W[i] * f + 1; self.M[i] = self.M[i] * f + r; self.T[i] = now
    def route(self, now, lid, req):
        c = [i for i in range(self.R) if not self.ej[i]] or list(range(self.R)); return self.lor(c)
    def mirror_targets(self, now, lid, req, rep):
        for i in range(self.R):
            if self.ej[i] and i != rep and self.tok[i] >= 1.0: self.tok[i] -= 1.0; return (i,)
        return ()
    def on_tick(self, now):
        R = self.R; m = []
        for i in range(R):
            w = self.W[i] * math.exp(-(now - self.T[i]) / 8000.0) if self.W[i] > 0 else 0.0; m.append((self.M[i] / self.W[i], w) if w >= 3 else (None, w))
        vals = sorted(v for v, w in m if v is not None)
        if len(vals) < 3: return
        med = vals[len(vals) // 2]
        for i in range(R):
            if self.ej[i]: self.tok[i] = min(3.0, self.tok[i] + 0.5 * 2.0)                  # 2 probes / s (tick = 0.5 s)
            if m[i][0] is None: continue
            ratio = math.exp(m[i][0] - med)
            if not self.ej[i]:
                self.bad[i] = self.bad[i] + 1 if ratio > self.thr else 0
                if self.bad[i] >= 3 and sum(self.ej) < 0.4 * R: self.ej[i] = True; self.t_in[i] = now; self.good[i] = 0; self.events.append((now, "EXCL", i, -1))
            else:
                self.good[i] = self.good[i] + 1 if (now - self.t_in[i] >= 5000.0 and ratio < 1.3) else 0
                if self.good[i] >= 3: self.ej[i] = False; self.bad[i] = 0

class HedgeAdaptive(Base):
    """LOR + per-class adaptive hedging (rolling p95 of observed latency, 10% budget): the practical tail-latency incumbent."""
    name = "hedge_adaptive"
    def __init__(self, sim, g=0, **kw):
        super().__init__(sim, g, **kw); self.win = [deque(maxlen=60) for _ in range(KA)]; self.p95 = [None] * KA; self.cnt = [0] * KA; self.tok = 5.0
    def route(self, now, lid, req): return self.lor()
    def hedge_delay(self, now, lid, req, rep):
        self.tok = min(10.0, self.tok + 0.10); v = self.p95[req.k]; return max(25.0, v) if v is not None else 2.5 * MEAN[req.k]
    def hedge_target(self, now, lid, prim):
        if self.tok < 1.0: return None
        self.tok -= 1.0; return self.lor([i for i in range(self.R) if i != prim])
    def on_finish(self, now, p, S):
        if p.mirror: return
        k = p.k; w = self.win[k]; w.append(now - self.sim.reqs[p.lid].t); self.cnt[k] += 1
        if len(w) >= 12 and self.cnt[k] % 6 == 0: self.p95[k] = sorted(w)[int(0.95 * len(w))]

class MatrixRules(Base):
    """Approximation of the repo's DOCUMENTED behaviour: route x instance health matrix, absolute slowdown thresholds, SHARED failure
    classification (no action when >= half of a class's replicas are bad), quarantine, probes, staged reintegration (25% -> 100%)."""
    name = "matrix_rules"; external = True
    def __init__(self, sim, g=0, thr=2.5, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.cells = Cells(R, K, 8000.0); self.st = [0] * (R * K); self.bad = [0] * (R * K); self.good = [0] * (R * K)
        self.t_in = [0.0] * (R * K); self.n_since = [0] * (R * K); self.tok = [0.0] * (R * K); self.thr = thr
    def observe(self, i, k, r, now, p):
        j = i * K + k; self.cells.add(i, k, r, now)
        if self.st[j] == 2: self.n_since[j] += 1
    def route(self, now, lid, req):
        k = req.k
        if k >= K: return self.lor()
        c = [i for i in range(self.R) if self.st[i * K + k] == 0 or (self.st[i * K + k] == 2 and self.rng.random() < 0.25)] or list(range(self.R)); return self.lor(c)
    def mirror_targets(self, now, lid, req, rep):
        k = req.k
        if k >= K: return ()
        for i in range(self.R):
            j = i * K + k
            if self.st[j] == 1 and i != rep and self.tok[j] >= 1.0: self.tok[j] -= 1.0; return (i,)
        return ()
    def on_tick(self, now):
        R = self.R; mean, W = self.cells.snap(now); lth = math.log(self.thr)
        for k in range(K):
            nbad = sum(1 for i in range(R) if W[i * K + k] >= 5 and mean[i * K + k] > lth)
            for i in range(R):
                j = i * K + k; w = W[j]; m = mean[j]
                if self.st[j] == 1: self.tok[j] = min(3.0, self.tok[j] + 0.5 * 1.0)
                if self.st[j] == 0:
                    self.bad[j] = self.bad[j] + 1 if (w >= 5 and m > lth) else 0
                    if self.bad[j] >= 3 and nbad < (R + 1) // 2 and sum(1 for q in range(R) if self.st[q * K + k] == 1) < R // 2:
                        self.st[j] = 1; self.t_in[j] = now; self.good[j] = 0; self.events.append((now, "EXCL", i, k))
                elif self.st[j] == 1:
                    self.good[j] = self.good[j] + 1 if (now - self.t_in[j] >= 3000.0 and w >= 2 and m < math.log(1.4)) else 0
                    if self.good[j] >= 3: self.st[j] = 2; self.t_in[j] = now; self.n_since[j] = 0
                else:
                    if w >= 3 and m > lth: self.st[j] = 1; self.t_in[j] = now; self.good[j] = 0
                    elif m < math.log(1.4) and now - self.t_in[j] >= 1500.0 and self.n_since[j] >= 8: self.st[j] = 0; self.bad[j] = 0


# ------------------------------------------------------------------ control-plane policies: predicted multiplier table + work-aware steering
class TablePolicy(Base):
    """score_i = expected wait (work-aware) + predicted service time for THIS request on replica i. Subclasses fill self.mh (log multiplier
    vs healthy baseline) and self.var each tick. hard=True adds capacity-protected cell exclusion with staged recovery; probe in
    {'none','uniform','voi'}; guard=True adds calibration monitoring with per-class fallback to least-request."""
    name = "table"; external = True
    def __init__(self, sim, g=0, tau=8000.0, hard=False, use_bounds=False, probe="none", guard=False, attr=True, capchk=True, wait="work",
                 thr_h=2.2, thr_r=1.4, bad_ticks=3, wmin=3.0, tg2=0.64, choice="argmin", **kw):
        super().__init__(sim, g, **kw); R = self.R; n = R * K
        self.cells = Cells(R, K, tau); self.mh = [0.0] * n; self.var = [tg2] * n; self.work = [0.0] * R; self.glob = 0.0
        self.state = [0] * n; self.bad = [0] * n; self.good = [0] * n; self.t_in = [0.0] * n; self.n_since = [0] * n; self.tok = [0.0] * n
        self.hard, self.use_bounds, self.probe, self.guard, self.attr, self.capchk, self.wait = hard, use_bounds, probe, guard, attr, capchk, wait
        self.thr_h, self.thr_r, self.bad_ticks, self.wmin, self.tg2, self.choice = thr_h, thr_r, bad_ticks, wmin, tg2, choice
        self.lam = 0.2; self.n_arr = 0; self.t_last = 0.0; self.util_high = False; self.occ = 0.0; self.pbud = 1.0; self.pb_rate = kw.get('pb_rate', 0.015); self.util_thr = kw.get('util_thr', 0.7)
        self.e2 = [1.0] * K; self.bias = [0.0] * K; self.nobs = [0] * K; self.untr = [False] * K; self.nflag = [0] * K
    # --- evidence ---
    def observe(self, i, k, r, now, p):
        j = i * K + k
        z = (r - self.mh[j]) / math.sqrt(S2[k] + self.var[j]); self.e2[k] += 0.03 * (z * z - self.e2[k]); self.bias[k] += 0.03 * (z - self.bias[k]); self.nobs[k] += 1
        if self.guard:
            if not self.untr[k]:
                if self.nobs[k] >= 60 and (self.e2[k] > 2.6 or abs(self.bias[k]) > 0.7):
                    self.untr[k] = True; self.nflag[k] = 0; self.events.append((now, "FALLBACK", -1, k))
                    for q in range(self.R): self.state[q * K + k] = 0
            else:
                self.nflag[k] += 1
                if self.nflag[k] >= 60 and self.e2[k] < 1.7 and abs(self.bias[k]) < 0.35: self.untr[k] = False
        if self.state[j] == 2: self.n_since[j] += 1
        self.cells.add(i, k, r, now)
    # --- decisions ---
    def pred_service(self, i, req):
        k = req.k
        return 0.0 if k >= K else math.exp(mu_log(k, req.x) + AL0[i] + self.mh[i * K + k] + 0.5 * S2[k])
    def cands(self, k):
        out = [i for i in range(self.R) if self.state[i * K + k] == 0 or (self.state[i * K + k] == 2 and self.rng.random() < 0.25)]
        return out or list(range(self.R))
    def route(self, now, lid, req):
        self.n_arr += 1; k = req.k
        if k >= K or (self.guard and self.untr[k]): return self.lor()
        C, inf, work = self.C, self.inf, self.work; sc = []
        for i in self.cands(k):
            s = self.pred_service(i, req); n = inf[i]
            if self.wait == "work": w = ((n - C + 1) * (work[i] / n) / C) if (n >= C and n > 0) else 0.0
            else: w = max(0, n - C + 1) * s / C
            sc.append((w + s, i))
        if self.choice == "p2c" and len(sc) >= 2:
            a, b = self.rng.sample(sc, 2); return a[1] if a[0] <= b[0] else b[1]
        return min(sc, key=lambda x: x[0] * (1.0 + 1e-6 * self.rng.random()))[1]
    def on_dispatch(self, now, p): self.work[p.rep] += p.pred
    def on_cancel(self, p): self.work[p.rep] = max(0.0, self.work[p.rep] - p.pred)
    def on_finish(self, now, p, S): self.work[p.rep] = max(0.0, self.work[p.rep] - p.pred); super().on_finish(now, p, S)
    def mirror_targets(self, now, lid, req, rep):
        k = req.k
        if k >= K or self.probe == "none" or self.util_high: return ()
        best, bt = -1, 1.0
        for i in range(self.R):
            if i != rep and self.tok[i * K + k] >= bt: best, bt = i, self.tok[i * K + k]
        if best >= 0:
            cost = max(0.01, self.pred_service(best, req) / 1000.0)
            if self.pbud >= cost: self.tok[best * K + k] -= 1.0; self.pbud -= cost; return (best,)
        return ()
    # --- control loop ---
    def refresh(self, now): raise NotImplementedError
    def on_tick(self, now):
        self.refresh(now); dt = max(1.0, now - self.t_last); self.t_last = now; self.lam += 0.3 * (self.n_arr / dt - self.lam); self.n_arr = 0
        self.occ += 0.3 * (sum(self.inf) * self.sim.G / (self.C * self.R) - self.occ)       # directly MEASURED occupancy (assumes symmetric gateways)
        util_model = self.lam * GMEAN * math.exp(max(0.0, self.glob)) / (self.C * self.R)
        self.util_high = max(util_model, self.occ) > self.util_thr
        self.pbud = min(1.0, self.pbud + self.pb_rate * self.C * self.R * dt / 1000.0)           # probe budget in slot-seconds
        if self.hard: self.actions(now, dt)
        if self.probe != "none": self.update_tokens(dt)
    def update_tokens(self, dt):
        if self.util_high: return
        n = self.R * K
        if self.probe == "uniform":
            for j in range(n):
                if self.state[j] != 0: self.tok[j] = min(3.0, self.tok[j] + dt / 1000.0)
        else:                                                           # value-of-information: probe budget 3% of arrivals, allocated by posterior variance
            wts = [self.var[j] * (1.0 + 3.0 * (self.state[j] != 0)) for j in range(n)]; tot = sum(wts); B = 0.03 * self.lam * 1000.0 * dt / 1000.0
            for j in range(n): self.tok[j] = min(3.0, self.tok[j] + B * wts[j] / tot)
    def actions(self, now, dt):
        R = self.R; lth = math.log(self.thr_h); ltr = math.log(self.thr_r)
        for k in range(K):
            col = [self.mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2] if self.attr else 0.0
            def lb(i): return col[i] - peer - (1.645 * math.sqrt(self.var[i * K + k]) if self.use_bounds else 0.0)
            def ub(i): return col[i] - peer + (1.645 * math.sqrt(self.var[i * K + k]) if self.use_bounds else 0.0)
            nex = sum(1 for i in range(R) if self.state[i * K + k] == 1); nbad = sum(1 for i in range(R) if lb(i) > lth)
            for i in range(R):
                j = i * K + k; st = self.state[j]
                if st == 0:
                    self.bad[j] = self.bad[j] + 1 if lb(i) > lth else 0
                    if self.bad[j] >= self.bad_ticks:
                        ok = True if not self.capchk else (not self.util_high and nex < R // 2 and nbad < (R + 1) // 2)
                        if ok: self.state[j] = 1; self.t_in[j] = now; self.good[j] = 0; nex += 1; self.events.append((now, "EXCL", i, k))
                elif st == 1:
                    self.good[j] = self.good[j] + 1 if (now - self.t_in[j] >= 2000.0 and ub(i) < ltr) else 0
                    if self.good[j] >= 3: self.state[j] = 2; self.t_in[j] = now; self.n_since[j] = 0
                else:
                    if lb(i) > lth: self.state[j] = 1; self.t_in[j] = now; self.good[j] = 0
                    elif ub(i) < ltr and now - self.t_in[j] >= 1500.0 and self.n_since[j] >= 8: self.state[j] = 0; self.bad[j] = 0


class CellEWMA(TablePolicy):
    """non-pooled per-cell estimate (what a per-route x per-instance moving average gives you); sparse cells fall back to 'healthy'."""
    name = "cell_ewma"
    def refresh(self, now):
        mean, W = self.cells.snap(now); self.mh = [mean[j] if W[j] >= 0.5 else 0.0 for j in range(self.R * K)]
        self.var = [S2[j % K] / W[j] if W[j] >= 0.5 else self.tg2 for j in range(self.R * K)]
        v = [mean[j] for j in range(self.R * K) if W[j] >= self.wmin]; self.glob = wmedian(v, [1.0] * len(v)) if v else 0.0

class ReplicaRatio(TablePolicy):
    """class-agnostic replica-level slowdown (mix-corrected): the 'tuned latency EWMA' reference for replica-level healers."""
    name = "replica_ratio"
    def refresh(self, now):
        mean, W = self.cells.snap(now); R = self.R; rho = []
        for i in range(R):
            sw = sum(W[i * K + k] for k in range(K)); sm = sum(W[i * K + k] * mean[i * K + k] for k in range(K)); rho.append(sm / sw if sw >= 3 else 0.0)
        self.mh = [rho[j // K] for j in range(R * K)]; self.var = [self.tg2] * (R * K); self.glob = sorted(rho)[R // 2]

class Polish(TablePolicy):
    """strongest DETERMINISTIC cell-level policy: robust additive decomposition (median polish), raw cell deviations, same actuator."""
    name = "polish"
    def refresh(self, now):
        mean, W = self.cells.snap(now); self.mh, self.var, self.beta, self.alpha, self.glob = infer(mean, W, self.R, K, S2, self.tg2, self.wmin, "polish")

class HCI(TablePolicy):
    """hierarchical cell inference: robust additive backbone + empirical-Bayes shrinkage of cell deviations (partial pooling)."""
    name = "hci"
    def refresh(self, now):
        mean, W = self.cells.snap(now); self.mh, self.var, self.beta, self.alpha, self.glob = infer(mean, W, self.R, K, S2, self.tg2, self.wmin, "hci")

def tele_pressure(tel, max_age=10_000.0):
    if tel is None or tel[4] > max_age: return (0.0, 0.0, 0.0, 0.0)
    return tuple(min(1.0, max(0.0, (tel[r] - 0.05) / 0.9)) for r in range(4))

class HeurResource(ReplicaRatio):
    """deterministic pressure-aware heuristic using every legitimate signal: replica slowdown from gateway evidence AND resource
    telemetry mapped through the (operator-known) class resource-usage profile."""
    name = "heur_resource"
    def __init__(self, sim, g=0, theta=1.0, **kw): self.theta = theta; super().__init__(sim, g, **kw)
    def refresh(self, now):
        super().refresh(now); R = self.R; mh = list(self.mh)
        for i in range(R):
            p = tele_pressure(self.sim.tele.get(i, now))
            for k in range(K): mh[i * K + k] = max(mh[i * K + k], math.log(1.0 + self.theta * 3.0 * sum(USE[k][r] * p[r] for r in range(4))))
        self.mh = mh

class Oracle(TablePolicy):
    """UPPER BOUND: reads the true latent fault multiplier. Not a deployable policy."""
    name = "oracle"
    def refresh(self, now): self.mh = [math.log(self.sim.fault_mult(i, k, now)) for i in range(self.R) for k in range(K)]; self.var = [0.01] * (self.R * K)
