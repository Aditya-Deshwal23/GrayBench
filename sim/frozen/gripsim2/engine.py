"""gripsim2.engine - event-driven FCFS multi-server replicas behind one or more gateways.

Information discipline:
  * latent state (faults, noise draws, true speeds) lives in Sim2 and is NEVER passed to policies;
  * a policy sees: its own dispatches/completions (gateway-measured latency), its own local in-flight counts,
    the request's (class, size), delayed/noisy replica telemetry via Tele2, and offline healthy calibration (model.calibrate).
  * `p.n0` (local in-flight at dispatch) lets a policy identify QUEUE-FREE samples (latency == service time).
Timeouts are failures that enter the percentiles at the timeout value (censoring); nothing is dropped.
"""
from __future__ import annotations
import heapq, itertools, math, random
from bisect import bisect_right
from collections import deque
from .model import *

INF = float("inf"); TIMEOUT_MS = 3000.0; BIN_MS = 1000.0
KIND = {"cell": 0, "replica": 1, "class": 2, "fleet": 3, "resource": 4}


class Req:
    __slots__ = ("t", "k", "x", "base", "n1", "n2")


def make_workload(seed, sc):
    rng = random.Random(100000 + seed); T = sc["T"]
    phases = sc.get("phases") or [(0.0, sc["lam"], MIX0)]
    cum = [list(itertools.accumulate(m)) for (_, _, m) in phases]; pi = 0; t = 0.0; out = []
    while True:
        while pi + 1 < len(phases) and t >= phases[pi + 1][0]: pi += 1
        t += rng.expovariate(phases[pi][1])
        if t >= T: break
        while pi + 1 < len(phases) and t >= phases[pi + 1][0]: pi += 1
        c = cum[pi]; k = min(bisect_right(c, rng.random() * c[-1]), KA - 1)
        r = Req(); r.t = t; r.k = k; x = rng.lognormvariate(0, SIZE_SIG); r.x = x; r.base = base_ms(k, x)
        r.n1 = noise(rng, k); r.n2 = noise(rng, k); out.append(r)
    return out


def build_faults(seed, sc, R):
    rng = random.Random(200000 + seed); out = []
    for f in sc.get("faults", []):
        rep = f.get("rep", "rand"); rep = rng.randrange(R) if rep == "rand" else rep
        out.append((KIND[f["kind"]], rep, f.get("cls", -1), f.get("res", -1), f["sigma"], f["t0"], f["t1"], f.get("ramp", 500.0)))
    return out


class Tele2:
    """Replica-side resource-pressure telemetry (cpu, db, cache, ext): scraped every `scrape` ms, visible `delay` ms later,
    noisy, may be lost, may lie. Cell/class faults are DARK (no resource signature) by construction."""
    def __init__(self, seed, sc, flist, R):
        rng = random.Random(300000 + seed); self.step, self.delay = sc.get("scrape", 1000.0), sc.get("delay", 1000.0)
        T = sc["T"]; n = int(T / self.step) + 4; self.n = n; om = sc.get("omega", (1.0, 1.0, 1.0, 1.0)); ns = sc.get("tnoise", 1.0)
        lie = sc.get("lie_hot"); lie_j = random.Random(310000 + seed).randrange(R) if lie else -1
        self.obs = [[None] * n for _ in range(R)]
        for i in range(R):
            for q in range(n):
                tk = q * self.step
                if rng.random() < sc.get("loss", 0.0): continue
                s = [0.0, 0.0, 0.0, 0.0]
                for (kd, rep, ck, res, sg, t0, t1, rp) in flist:
                    if kd not in (1, 4) or (rep != i and rep != -1) or tk < t0 or tk > t1 + rp: continue
                    f = min(1.0, (tk - t0) / rp) if (rp > 0 and tk < t0 + rp) else (1.0 if tk <= t1 else max(0.0, 1 - (tk - t1) / rp))
                    if kd == 1: s[0] = max(s[0], 0.8 * sg * f)
                    else: s[res] = max(s[res], sg * f)
                o = tuple(min(1.0, max(0.0, 0.05 + om[r] * 0.9 * min(1.0, s[r] / 3.0) + rng.gauss(0, 0.06 * ns))) for r in range(4))
                if i == lie_j and tk >= lie.get("t0", 40_000.0): o = (0.95, 0.9, 0.9, 0.9)
                self.obs[i][q] = o
    def get(self, i, now):
        x = now - self.delay
        if x < 0: return None
        q = min(int(x / self.step), self.n - 1); o = self.obs[i]
        for z in range(q, max(-1, q - 12), -1):
            if o[z] is not None: return o[z] + (now - z * self.step,)          # (cpu, db, cache, ext, age_ms)
        return None


class Preq:
    # `n0` is intentionally gateway-local: it records what the legacy policy
    # could observe.  `backend_n0` is retained only for audit/ground truth; it
    # must not be used by a gateway-local policy as a deployable signal.
    __slots__ = ("lid", "rep", "t_disp", "t_start", "is_hedge", "cancelled", "done", "pred", "n0", "backend_n0", "backend_cap0", "mirror", "gw", "ctl", "k", "leased")

class Rep:
    __slots__ = ("busy", "q", "inflight")
    def __init__(self): self.busy = 0; self.q = deque(); self.inflight = 0


class Sim2:
    def __init__(self, sc, seed, policy_cls, **pkw):
        self.sc, self.seed = sc, seed; self.R, self.C, self.G = sc.get("R", R_DEF), sc.get("C", C_DEF), sc.get("gateways", 1)
        self.speed = list(SPEED[: self.R]); self.reqs = make_workload(seed, sc); self.flist = build_faults(seed, sc, self.R)
        self.tele = Tele2(seed, sc, self.flist, self.R); self.reps = [Rep() for _ in range(self.R)]
        self.ginf = [[0] * self.R for _ in range(self.G)]
        N = len(self.reqs); self.first_fin = [INF] * N; self.copies = [[] for _ in range(N)]
        self.ev, self._s = [], itertools.count(); self.now = 0.0; self.tick_ms = sc.get("tick", 500.0)
        self.phys = self.hedges = self.dropped = 0; self.nb = int(sc["T"] / BIN_MS) + 3
        self.disp = [0] * (self.nb * self.R * KA); self.rng = random.Random(400000 + seed)
        sch = sc.get("speed_change")                                    # (t, replica, factor): permanent capacity change
        self.spc = (sch[0], (self.rng.randrange(self.R) if sch[1] == "rand" else sch[1]), sch[2]) if sch else None
        self.pkw = pkw; self.policy_cls = policy_cls
        # ---- backend admission boundary / lease authority (experiment extension; OFF unless sc['admit'] is set) ----
        adm = sc.get("admit") or {}
        self.adm_mode = adm.get("mode"); self.adm_ratio = adm.get("cap_ratio", 1.5); self.adm_reserve_frac = adm.get("reserve_frac", 0.15)
        self.notional_ratio = sc.get("notional_cap_ratio", 1.5)
        self.rejects = self.retries = self.overcap_admits = self.admitted = 0; self.peak_sys = [0] * self.R; self.max_quota_sum_excess = 0
        self.sys_k = [[0] * KA for _ in range(self.R)]; self.busy_k = [[0] * KA for _ in range(self.R)]; self.done_k = [[0] * KA for _ in range(self.R)]
        self.quota = [[0] * self.R for _ in range(self.G)]; self.quota_view = [[0] * self.R for _ in range(self.G)]
        self.lease_used = [[0] * self.R for _ in range(self.G)]; self.native_used = [0] * self.R; self.adm_cnt = [[0.0] * self.R for _ in range(self.G)]
        self.native = set(sc.get("native_gw", ())); self.idle_quota_ms = 0.0
        from .policies import LOR
        self.pols = [LOR(self, g=g) if g in self.native else policy_cls(self, g=g, **pkw) for g in range(self.G)]; self.fbs = [LOR(self, g=g) for g in range(self.G)]
        if self.adm_mode == "lease": self.lease_tick(0.0); self.lease_tick(0.0)
        self.out = sc.get("outage"); self.restarted = False; self.fallback_routed = 0
        self.fault_win = (min(f[5] for f in self.flist), max(f[6] + f[7] for f in self.flist)) if self.flist else None

    def capacity_at(self, now):
        """Actual shared backend concurrency.  A scenario may change it at a
        timestamp; policies do not receive this latent value."""
        cap = self.C
        for t, value in self.sc.get("capacity_changes", ()):
            if now >= t: cap = value
        return cap

    def gateway_for(self, now, arrival_index):
        """Deterministic gateway assignment for asymmetric-traffic tests."""
        weights = self.sc.get("gateway_weights")
        if not weights: return arrival_index % self.G
        # Optional schedule: (start_ms, weights), last applicable period wins.
        if isinstance(weights[0], tuple):
            weights = next((w for t, w in reversed(weights) if now >= t), weights[0][1])
        u = ((arrival_index * 1103515245 + self.seed * 12345) & 0x7fffffff) / 0x80000000
        total = float(sum(weights)); acc = 0.0
        for g, weight in enumerate(weights):
            acc += weight / total
            if u < acc: return g
        return self.G - 1

    # ---- ground truth (analysis + oracle ablation ONLY) ----
    def fault_mult(self, i, k, t):
        m = 1.0
        for (kd, rep, ck, res, sg, t0, t1, rp) in self.flist:
            if t < t0 or t > t1 + rp: continue
            f = min(1.0, (t - t0) / rp) if (rp > 0 and t < t0 + rp) else (1.0 if t <= t1 else max(0.0, 1 - (t - t1) / rp))
            if kd == 0:
                if rep == i and ck == k: m *= 1 + sg * f
            elif kd == 1:
                if rep == i: m *= 1 + sg * f
            elif kd == 2:
                if ck == k: m *= 1 + sg * f
            elif kd == 3: m *= 1 + sg * f
            else:
                if (rep == i or rep == -1) and k < K: m *= 1 + USE[k][res] * sg * f
        return m

    def service_time(self, p, now):
        req = self.reqs[p.lid]; i = p.rep; sp = self.speed[i]
        if self.spc and now >= self.spc[0] and i == self.spc[1]: sp *= self.spc[2]
        return req.base * sp * self.fault_mult(i, req.k, now) * (req.n2 if (p.is_hedge or p.mirror) else req.n1)

    def in_outage(self, now):
        o = self.out
        return bool(o) and o[0] <= now < o[1] and (o[2] >= 1.0 or self.rng.random() < o[2])

    # ---- backend admission (atomic check-and-account at the backend boundary) ----
    def cap_now(self, now): return max(1, int(self.adm_ratio * self.capacity_at(now)))
    def reserve_now(self, now): return max(1, int(round(self.adm_reserve_frac * self.cap_now(now))))
    def _admit(self, g, rep, p):
        mode = self.adm_mode; r = self.reps[rep]
        if mode is None: return True
        if r.inflight >= self.cap_now(self.now): return False                      # hard cap on in-system requests, whoever sent them
        if mode == "gate": return True
        if g not in self.native and self.lease_used[g][rep] < self.quota[g][rep]: p.leased = True; return True
        if self.native_used[rep] < self.reserve_now(self.now): p.leased = False; return True   # unleased traffic may only use the protected native reserve
        return False
    def lease_tick(self, t):
        """Reference lease authority: per backend, DISJOINT integer quotas for CAPS gateways, proportional to observed per-gateway demand,
        sum(quota) <= cap_now - reserve. Gateways see the PREVIOUS tick's quotas (propagation delay); the backend enforces the CURRENT ones."""
        self.quota_view = [row[:] for row in self.quota]; gs = [g for g in range(self.G) if g not in self.native]
        for b in range(self.R):
            budget = max(0, self.cap_now(t) - self.reserve_now(t)); dem = [self.adm_cnt[g][b] + 1e-3 for g in gs]; tot = sum(dem)
            q = [int(budget * d / tot) for d in dem]
            for i in sorted(range(len(q)), key=lambda j: -dem[j]):
                if sum(q) < budget and q[i] == 0: q[i] = 1
            while sum(q) > budget and any(q): i = max(range(len(q)), key=lambda j: q[j]); q[i] -= 1
            for g, v in zip(gs, q): self.quota[g][b] = v; self.adm_cnt[g][b] *= 0.5
            self.max_quota_sum_excess = max(self.max_quota_sum_excess, sum(self.quota[g][b] for g in gs) - budget)
    def _adm_free(self, p):
        self.sys_k[p.rep][p.k] -= 1
        if self.adm_mode == "lease":
            if p.leased: self.lease_used[p.gw][p.rep] -= 1
            else: self.native_used[p.rep] -= 1

    # ---- engine ----
    def _dispatch(self, lid, rep, g, ctl, is_hedge=False, mirror=False, retry=False):
        pol = self.pols[g]; req = self.reqs[lid]; p = Preq(); p.leased = False
        p.lid, p.rep, p.t_disp, p.t_start, p.is_hedge, p.cancelled, p.done, p.mirror = lid, rep, self.now, -1.0, is_hedge, False, False, mirror
        p.gw, p.ctl, p.k = g, ctl, req.k; p.n0 = self.ginf[g][rep]
        r = self.reps[rep]; p.backend_n0 = r.inflight; p.backend_cap0 = self.capacity_at(self.now)
        if self.adm_mode is not None and not self._admit(g, rep, p):
            self.rejects += 1
            if mirror: return
            if not retry:
                alt = pol.on_reject(self.now, lid, rep) if ctl else self.fbs[g].on_reject(self.now, lid, rep)
                if alt is not None and alt != rep: self.retries += 1; return self._dispatch(lid, alt, g, ctl, is_hedge, mirror, True)
            return
        p.pred = pol.pred_service(rep, req) if ctl else 0.0
        if p.backend_n0 >= int(self.notional_ratio * self.capacity_at(self.now)): self.overcap_admits += 1
        self.sys_k[rep][req.k] += 1; self.admitted += 1
        if self.adm_mode == "lease":
            if p.leased: self.lease_used[g][rep] += 1
            else: self.native_used[rep] += 1
        if self.adm_mode is not None: self.adm_cnt[g][rep] += 1
        self.ginf[g][rep] += 1; r.inflight += 1; self.peak_sys[rep] = max(self.peak_sys[rep], r.inflight); self.phys += 1; self.copies[lid].append(p)
        if ctl: pol.on_dispatch(self.now, p)
        if not (is_hedge or mirror): self.disp[(int(self.now / BIN_MS) * self.R + rep) * KA + req.k] += 1
        if r.busy < self.capacity_at(self.now): self._start(p, rep)
        else: r.q.append(p)

    def _release(self, p):
        self.ginf[p.gw][p.rep] -= 1; self.reps[p.rep].inflight -= 1; self._adm_free(p)
        if p.ctl: self.pols[p.gw].on_cancel(p)

    def _start(self, p, rep):
        now, r = self.now, self.reps[rep]
        if now - self.reqs[p.lid].t > TIMEOUT_MS:                       # server skips already-expired requests
            p.done = True; self.dropped += 1; self._release(p); return False
        r.busy += 1; self.busy_k[rep][p.k] += 1; p.t_start = now; S = self.service_time(p, now)
        heapq.heappush(self.ev, (now + S, next(self._s), 0, p, S)); return True

    def _finish(self, p, S):
        now = self.now; r = self.reps[p.rep]; r.busy -= 1; p.done = True; lid = p.lid
        self.ginf[p.gw][p.rep] -= 1; r.inflight -= 1; self._adm_free(p); self.busy_k[p.rep][p.k] -= 1; self.done_k[p.rep][p.k] += 1
        if not p.mirror and now < self.first_fin[lid]: self.first_fin[lid] = now
        if p.ctl and not (self.pols[p.gw].external and self.in_outage(now)): self.pols[p.gw].on_finish(now, p, S)
        elif p.ctl: self.pols[p.gw].on_cancel(p)
        if not p.mirror:
            for q in self.copies[lid]:
                if q is not p and not q.mirror and not q.done and not q.cancelled and q.t_start < 0:
                    q.cancelled = True; self._release(q)
        while r.q and r.busy < self.capacity_at(now):
            q = r.q.popleft()
            if q.cancelled: continue
            self._start(q, p.rep)

    def run(self):
        reqs, ev = self.reqs, self.ev; N = len(reqs); ai = 0; end_tick = self.sc["T"] + TIMEOUT_MS
        heapq.heappush(ev, (0.0, next(self._s), 2, None, None))
        while True:
            ta = reqs[ai].t if ai < N else INF; te = ev[0][0] if ev else INF
            if ta == INF and te == INF: break
            if ta <= te:
                self.now = ta; req = reqs[ai]; g = self.gateway_for(ta, ai); pol = self.pols[g]
                if pol.external and self.out and self.in_outage(ta):          # decision service down: gateway fails open to LOR
                    self.fallback_routed += 1; self._dispatch(ai, self.fbs[g].route(ta, ai, req), g, False)
                else:
                    if pol.external and self.out and ta >= self.out[1] and not self.restarted and self.sc.get("cold_restart", True):
                        self.restarted = True; self.pols = [self.policy_cls(self, g=gg, **self.pkw) for gg in range(self.G)]; pol = self.pols[g]
                    rep = pol.route(ta, ai, req); self._dispatch(ai, rep, g, True)
                    for mt in pol.mirror_targets(ta, ai, req, rep): self._dispatch(ai, mt, g, True, mirror=True)
                    d = pol.hedge_delay(ta, ai, req, rep)
                    if d is not None: heapq.heappush(ev, (ta + d, next(self._s), 1, ai, (rep, g)))
                ai += 1
            else:
                t, _, kind, a, b = heapq.heappop(ev); self.now = t
                if kind == 0: self._finish(a, b)
                elif kind == 1:
                    rep, g = b
                    if self.first_fin[a] == INF and t - reqs[a].t < TIMEOUT_MS:
                        tgt = self.pols[g].hedge_target(t, a, rep)
                        if tgt is not None: self.hedges += 1; self._dispatch(a, tgt, g, True, is_hedge=True)
                else:
                    if self.adm_mode == "lease": self.lease_tick(t)
                    for g, pol in enumerate(self.pols):
                        if not (pol.external and self.out and self.in_outage(t)): pol.on_tick(t)
                    if t < end_tick: heapq.heappush(ev, (t + self.tick_ms, next(self._s), 2, None, None))
        return self.metrics()

    # ---- metrics (ground truth used for MEASUREMENT only) ----
    def _pct(self, lat, q):
        if len(lat) < 15: return float("nan")
        s = sorted(lat); return s[min(len(s) - 1, int(q * len(s)))]

    def metrics(self):
        warm = self.sc.get("warmup", 20_000.0); fw = self.fault_win; per = [[] for _ in range(KA)]; perw = [[] for _ in range(KA)]; fails = 0; nfw = 0
        good = [0] * KA; goodw = [0] * KA; cnt = [0] * KA; cntw = [0] * KA
        for lid, rq in enumerate(self.reqs):
            if rq.t < warm: continue
            l = self.first_fin[lid] - rq.t; k = rq.k
            if l > TIMEOUT_MS: l = TIMEOUT_MS; fails += 1
            per[k].append(l); cnt[k] += 1; g = 1 if l <= SLO[k] else 0; good[k] += g
            if fw and fw[0] <= rq.t <= fw[1]: perw[k].append(l); cntw[k] += 1; goodw[k] += g
        aff = set(self.sc.get("aff") or range(K)); win = fw if fw else (warm, self.sc["T"]); A, U = [], []; ag = ug = 0
        for lid, rq in enumerate(self.reqs):
            if rq.t < warm or not (win[0] <= rq.t <= win[1]) or rq.k >= K: continue
            l = min(self.first_fin[lid] - rq.t, TIMEOUT_MS); nl = l / SLO[rq.k]
            if rq.k in aff: A.append(nl); ag += (nl <= 1.0)
            else: U.append(nl); ug += (nl <= 1.0)
        allv = [x for v in per for x in v]; n = len(allv)
        if n == 0: return dict(n=0, fails=0, fail_pct=float('nan'), p50=float('nan'), p95=float('nan'), p99=float('nan'), goodput=float('nan'), extra_load=float('nan'), hedges=0, dropped=0, fallback_routed=0)
        out = dict(n=n, fails=fails, fail_pct=100.0 * fails / n, p50=self._pct(allv, .5),
            p95=self._pct(allv, .95), p99=self._pct(allv, .99), goodput=100.0 * sum(good) / n)
        for k in range(KA):
            out[f"p99_c{k}"] = self._pct(per[k], .99); out[f"good_c{k}"] = 100.0 * good[k] / cnt[k] if cnt[k] else float("nan"); out[f"n_c{k}"] = cnt[k]
            out[f"fw_p99_c{k}"] = self._pct(perw[k], .99); out[f"fw_good_c{k}"] = 100.0 * goodw[k] / cntw[k] if cntw[k] >= 15 else float("nan"); out[f"fw_n_c{k}"] = cntw[k]
        started = sum(1 for c in self.copies for p in c if p.t_start >= 0 and self.reqs[p.lid].t >= warm)
        out.update(np99_aff=self._pct(A, .99), good_aff=100.0 * ag / len(A) if len(A) >= 15 else float("nan"), n_aff=len(A),
                   np99_unaff=self._pct(U, .99), good_unaff=100.0 * ug / len(U) if len(U) >= 15 else float("nan"), n_unaff=len(U))
        out.update(rejects=self.rejects, retries=self.retries, overcap_admits=self.overcap_admits, admitted=self.admitted, overcap_frac=self.overcap_admits / max(1, self.admitted), peak_sys_max=max(self.peak_sys), quota_excess=self.max_quota_sum_excess)
        out.update(extra_load=started / n, hedges=self.hedges, dropped=self.dropped, fallback_routed=self.fallback_routed)
        out.update(self._share_metrics()); out.update(self._action_metrics()); return out

    def _share(self, b, i, k):                                          # (count of class k to replica i, fair share) in 1-s bin b
        tot = sum(self.disp[(b * self.R + j) * KA + k] for j in range(self.R)); return self.disp[(b * self.R + i) * KA + k], tot / self.R, tot

    def _share_metrics(self):
        """Policy-agnostic healing behaviour from dispatch logs: time until the affected cell's share of its class falls below
        50% of fair share (ttd), time after the fault ends until it is back above 80% (rec), and the fraction of UNAFFECTED classes
        wrongly diverted from the faulty replica (collat). Windows are sized so the fair-share count is >= 6."""
        res = dict(ttd_s=float("nan"), rec_s=float("nan"), collat_frac=float("nan"), window_s=float("nan"))
        cells = [f for f in self.flist if f[0] == 0]; reps = [f for f in self.flist if f[0] == 1]; tgt = (cells or reps or [None])[0]
        if tgt is None: return res
        kd, i, ck, _, sg, t0, t1, rp = tgt; ks = [ck] if kd == 0 else list(range(K)); Tsec = self.sc["T"] / 1000.0
        cnt = [0] * KA
        for r in self.reqs: cnt[r.k] += 1
        rate = sum(cnt[k] for k in ks) / Tsec / self.R; L = next((l for l in (2, 4, 8, 16) if rate * l >= 6), 16); res["window_s"] = float(L)
        def agg(b0_):
            c = f = 0.0
            for b in range(b0_, b0_ + L):
                for k in ks: a_, ff, _ = self._share(b, i, k); c += a_; f += ff
            return c, f
        b0, b1 = min(int(t0 / BIN_MS), self.nb - L - 3), min(int(t1 / BIN_MS), self.nb - L - 3)
        for b in range(b0, min(b1, self.nb - L - 1)):
            c, f = agg(b)
            if f >= 6 and c < 0.5 * f: res["ttd_s"] = max(0.0, (b + L) * BIN_MS - t0) / 1000.0; break
        for b in range(b1 + 1, self.nb - L - 1):
            c, f = agg(b)
            if f >= 6 and c >= 0.8 * f: res["rec_s"] = max(0.0, (b + L) * BIN_MS - t1) / 1000.0; break
        if kd == 0:
            fr = []
            for k in range(K):
                if k == ck: continue
                wins = []
                for bb in range(b0 + 2, b1 - 4, 5):
                    c = f = tot = 0.0
                    for b in range(bb, bb + 5): a_, ff, tt = self._share(b, i, k); c += a_; f += ff; tot += tt
                    if tot >= 40: wins.append(c < 0.5 * f)
                if wins: fr.append(sum(wins) / len(wins))
            if fr: res["collat_frac"] = sum(fr) / len(fr)
        return res

    def _action_metrics(self):
        fe = ne = 0
        for pol in self.pols:
            for (t, kind, i, k) in getattr(pol, "events", []):
                if kind != "EXCL": continue
                ne += 1; ok = (self.fault_mult(i, k, t) > 1.4) if k >= 0 else (max(self.fault_mult(i, kk, t) for kk in range(K)) > 1.4)
                fe += 0 if ok else 1
        return dict(exclusions=ne, false_exclusions=fe)
