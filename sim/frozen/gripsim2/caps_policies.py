"""Policies added for the CAPS-LB decision experiment. Information discipline as in policies.py (no latent state).
 OrcaWRR   - model of Envoy Gateway BackendUtilization: backend reports (utilisation, qps) every `period`; gateway weights = qps/(util + eps/qps*penalty);
             blackout/expiration/update-period as in Envoy's client_side_weighted_round_robin docs; weighted-random stands in for EDF WRR (APPROXIMATION).
             per_class=True models a route-specific policy with a per-class named metric (needs the backend to emit per-class ORCA metrics).
 C3Rank    - C3 replica ranking (Suresh et al., NSDI'15): psi = R - 1/mu + qhat^3/mu with concurrency compensation; NO cubic rate control (APPROXIMATION).
 LeaseLOR  - least-request restricted to backends where this gateway holds unused lease quota (native fallback otherwise).
 CapsPolicy- GRIP-3 estimator/actuator with switchable evidence source (backend RECEIPT = exact service duration from one backend clock vs gateway-local
             queue-free filter), routing rule (argmin | p2c) and capacity mechanism (none | cert snapshot | lease).
 C3Class   - NEW candidate 1: C3 ranking made class-conditioned (added after validation, before the confirmatory run).
 C3Caps    - NEW candidate 2: GRIP-3 estimator + exclusion + probes with a C3 cubic queue term (added after validation, before the confirmatory run)."""
import math
from .model import *
from .policies import Base, HCI, TablePolicy, mu_log, AL0, K as _K

INF = float("inf")


class OrcaWRR(Base):
    name = "orca"
    def __init__(self, sim, g=0, per_class=False, period=1000.0, blackout=10000.0, update=1000.0, expire=180000.0, penalty=1.0, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.pc = per_class; self.period, self.blackout, self.update, self.expire, self.penalty = period, blackout, update, expire, penalty
        self.nk = K if per_class else 1; self.samp = [[[] for _ in range(self.nk)] for _ in range(R)]; self.rep = [[None] * self.nk for _ in range(R)]
        self.first = [None] * R; self.done0 = [[0] * self.nk for _ in range(R)]; self.t_rep = 0.0; self.t_w = 0.0; self.w = [[1.0] * self.nk for _ in range(R)]; self.use_w = False
    @staticmethod
    def weight(qps, util, eps=0.0, penalty=1.0):
        """Envoy CSWRR: weight = qps / (utilization + eps/qps * error_utilization_penalty)  (floors avoid division by zero)"""
        qps = max(qps, 0.05); util = max(util + (eps / qps) * penalty, 0.02); return qps / util
    def _util(self, b, j): return (self.sim.sys_k[b][j] if self.pc else self.sim.reps[b].inflight) / self.C
    def on_tick(self, now):
        sim = self.sim
        for b in range(self.R):
            for j in range(self.nk): self.samp[b][j].append(self._util(b, j))
        if now - self.t_rep >= self.period - 1e-9:                               # backend -> gateway ORCA report (out-of-band)
            dt = max(1.0, now - self.t_rep) / 1000.0
            for b in range(self.R):
                for j in range(self.nk):
                    sm = self.samp[b][j]; u = sum(sm) / len(sm) if sm else 0.0; dn = sum(sim.done_k[b]) if not self.pc else sim.done_k[b][j]
                    self.rep[b][j] = (u, (dn - self.done0[b][j]) / dt, now); self.done0[b][j] = dn; self.samp[b][j] = []
                if self.first[b] is None: self.first[b] = now
            self.t_rep = now
        if now - self.t_w >= self.update - 1e-9:                                 # gateway recomputes endpoint weights
            self.t_w = now
            for j in range(self.nk):
                ws = []
                for b in range(self.R):
                    r = self.rep[b][j]
                    ws.append(None if (r is None or now - r[2] > self.expire or now - self.first[b] < self.blackout) else self.weight(r[1], r[0], 0.0, self.penalty))
                valid = sorted(w for w in ws if w is not None)
                if valid:
                    med = valid[len(valid) // 2]
                    for b in range(self.R): self.w[b][j] = ws[b] if ws[b] is not None else med
                    self.use_w = True
    def route(self, now, lid, req):
        k = req.k
        if not self.use_w or (self.pc and k >= K): return self.lor()
        j = k if self.pc else 0; ws = [self.w[b][j] for b in range(self.R)]; x = self.rng.random() * sum(ws); acc = 0.0
        for b, w in enumerate(ws):
            acc += w
            if x <= acc: return b
        return self.R - 1


class C3Rank(Base):
    name = "c3"
    def __init__(self, sim, g=0, alpha=0.9, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.q = [0.0] * R; self.s = [40.0] * R; self.rt = [40.0] * R; self.a = alpha
    def route(self, now, lid, req):
        G = self.sim.G; best, bs = 0, INF
        for b in range(self.R):
            qh = 1.0 + self.inf[b] * G + self.q[b]; mu = 1.0 / max(self.s[b], 0.5); psi = (self.rt[b] - 1.0 / mu + (qh ** 3) / mu) * (1.0 + 1e-6 * self.rng.random())
            if psi < bs: bs, best = psi, b
        return best
    def on_finish(self, now, p, S):
        b = p.rep; a = self.a; self.q[b] = a * self.q[b] + (1 - a) * len(self.sim.reps[b].q); self.s[b] = a * self.s[b] + (1 - a) * S; self.rt[b] = a * self.rt[b] + (1 - a) * (now - p.t_disp)


class LeaseLOR(Base):
    name = "lease_lor"
    def route(self, now, lid, req):
        qv = self.sim.quota_view[self.g]; c = [b for b in range(self.R) if self.inf[b] < qv[b]]; return self.lor(c if c else None)


class CapsPolicy(HCI):
    name = "caps"
    def __init__(self, sim, g=0, evidence="receipt", route="p2c", cap="none", cert_period=500.0, cert_reserve=1, **kw):
        kw["choice"] = route; super().__init__(sim, g, **kw); self.evidence, self.capmode = evidence, cap
        self.cert_head = [99] * self.R; self.sent = [0] * self.R; self.cert_t = -1e9; self.cert_period = cert_period; self.cert_reserve = cert_reserve
    def on_dispatch(self, now, p): super().on_dispatch(now, p); self.sent[p.rep] += 1
    def on_tick(self, now):
        if now - self.cert_t >= self.cert_period - 1e-9:                         # backend headroom certificate (snapshot)
            self.cert_t = now; cap = self.sim.cap_now(now) if self.sim.adm_mode else int(self.sim.notional_ratio * self.sim.capacity_at(now))
            for b in range(self.R): self.cert_head[b] = cap - self.sim.reps[b].inflight; self.sent[b] = 0
        super().on_tick(now)
    def cands(self, k):
        base = super().cands(k)
        if self.capmode == "cert": out = [i for i in base if self.cert_head[i] - self.sent[i] > self.cert_reserve]; return out or base
        if self.capmode == "lease": qv = self.sim.quota_view[self.g]; out = [i for i in base if self.inf[i] < qv[i]]; return out or base
        return base
    def on_finish(self, now, p, S):
        if self.evidence == "receipt":                                           # backend-attested service duration (single backend clock), no queue filter needed
            self.work[p.rep] = max(0.0, self.work[p.rep] - p.pred)
            if p.k >= K: return
            req = self.sim.reqs[p.lid]; r = math.log(max(S, 0.5)) - mu_log(p.k, req.x) - AL0[p.rep]; self.observe(p.rep, p.k, -1.2 if r < -1.2 else (2.5 if r > 2.5 else r), now, p)
        else: super().on_finish(now, p, S)


class C3Class(Base):
    """NEW candidate 1: psi(b,k) = W_b + qhat_b^3 * S_hat(b,k); S_hat = baseline(k,size) * cell multiplier (EWMA of receipt service-time ratio, decays to 1 when unobserved)."""
    name = "c3cls"
    def __init__(self, sim, g=0, alpha=0.9, a_cell=0.25, tau=8000.0, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.q = [0.0] * R; self.w = [0.0] * R; self.m = [[0.0] * K for _ in range(R)]; self.t = [[0.0] * K for _ in range(R)]
        self.alpha, self.a_cell, self.tau = alpha, a_cell, tau
    def mult(self, b, k, now): return self.m[b][k] * math.exp(-(now - self.t[b][k]) / self.tau)
    def route(self, now, lid, req):
        G = self.sim.G; k = req.k; best, bs = 0, INF
        for b in range(self.R):
            shat = math.exp(mu_log(k, req.x) + AL0[b] + self.mult(b, k, now)) if k < K else 40.0
            qh = 1.0 + self.inf[b] * G + self.q[b]; psi = (self.w[b] + (qh ** 3) * shat) * (1.0 + 1e-6 * self.rng.random())
            if psi < bs: bs, best = psi, b
        return best
    def on_finish(self, now, p, S):
        b = p.rep; a = self.alpha; self.q[b] = a * self.q[b] + (1 - a) * len(self.sim.reps[b].q); self.w[b] = a * self.w[b] + (1 - a) * max(0.0, p.t_start - p.t_disp)
        if p.k >= K: return
        req = self.sim.reqs[p.lid]; r = math.log(max(S, 0.5)) - mu_log(p.k, req.x) - AL0[b]; r = -1.2 if r < -1.2 else (2.5 if r > 2.5 else r)
        cur = self.mult(b, p.k, now); self.m[b][p.k] = cur + self.a_cell * (r - cur); self.t[b][p.k] = now


class C3Caps(CapsPolicy):
    """NEW candidate 2: GRIP-3 estimator + exclusion + budgeted probes with a C3-style load term psi = W_b + (1 + G*outstanding_b + qbar_b)^3 * S_hat(b,k)."""
    name = "c3caps"
    def __init__(self, sim, g=0, ew=0.9, **kw):
        super().__init__(sim, g, **kw); self.qq = [0.0] * self.R; self.ww = [0.0] * self.R; self.ew = ew
    def route(self, now, lid, req):
        self.n_arr += 1; k = req.k
        if k >= K: return self.lor()
        G = self.sim.G; sc = []
        for i in self.cands(k):
            qh = 1.0 + self.inf[i] * G + self.qq[i]; sc.append((self.ww[i] + (qh ** 3) * self.pred_service(i, req), i))
        return min(sc, key=lambda x: x[0] * (1.0 + 1e-6 * self.rng.random()))[1]
    def on_finish(self, now, p, S):
        b = p.rep; a = self.ew; self.qq[b] = a * self.qq[b] + (1 - a) * len(self.sim.reps[b].q); self.ww[b] = a * self.ww[b] + (1 - a) * max(0.0, p.t_start - p.t_disp)
        super().on_finish(now, p, S)
