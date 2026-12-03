"""C3-CG v2 family for PREREG5. Subclasses the FROZEN C3Caps (C3-CG v1) so that the v1 option set reproduces the stored
confirmatory results bit-for-bit (tests/test_parity.py). Every option below defaults to the v1 behaviour.

Options (see 04_FINAL_ALGORITHM_DESIGN.md for the selected combination):
  evidence  'local' (v1: each gateway learns only from its own receipts) | 'bus' (every receipt is delivered to every gateway's
            estimator; xdelay ms of delay for remote receipts; scenario key bus_down=(t0,t1) drops remote delivery)
  load      'gx' (v1: qhat = 1 + G*outstanding_local + qbar) | 'global' (one shared picker: exact outstanding over picker-routed
            traffic) | 'share' (outstanding_local / estimated share of this gateway at that pod, from receipt counters) |
            'backend' (pod-reported in-flight at last receipt + own dispatches/completions since)
  occ       'local' (v1: local in-flight * G, local arrival rate) | 'backend' (pod-reported in-flight, share-corrected rate) | 'global'
  probes    'voi' (v1: tokens to all cells by posterior variance) | 'excl' (only EXCLUDED/STAGE cells) | 'none'
  pbudget   'gw' (v1: 1.5 % of fleet slot capacity PER GATEWAY) | 'fleet' (one 1.5 % bucket shared by all gateways)
  expo      exponent of the C3 queue term (v1: 3)            kappa  UCB penalty on the predicted service time (v1: 0)
  z         one-sided normal quantile for lb/ub (v1: 1.645)  plaus  receipt plausibility bound S_eff = max(S_rep, lat - wait)
  censor    expired-before-start requests enter as censored residual +2.5 (v1: off)
  epoch     reset a pod's cells when its receipt epoch changes (v1: off)
  rank      'c3' (v1) | 'lor' (least-request over non-excluded pods) | 'pe' (per-class Peak-EWMA p2c over non-excluded pods)
  dchoice   0 = rank all candidates (v1); d > 0 = rank d sampled candidates (large fleets)
"""
from __future__ import annotations
import math
import heapq, itertools
from gripsim2.model import K, KA, MEAN, GMEAN
from gripsim2.policies import mu_log, AL0, S2
from gripsim2.caps_policies import C3Caps

G3 = dict(hard=True, use_bounds=True, probe="voi", guard=False, tau=4000.0, tg2=0.36, thr_h=1.5)
V1KW = dict(evidence_src="receipt", route="p2c", cap="none", **G3)
V1 = dict(evidence="local", xdelay=0.0, load="gx", occ="local", probes="voi", pbudget="gw", expo=3.0, kappa=0.0, z=1.645,
          plaus=False, censor=False, epoch=False, rank="c3", dchoice=0, share_floor=0.02, generic=False, fresh=False)


class Hub:
    """Per-simulation shared objects. Models what one picker Deployment (or an evidence exchange between picker replicas) can share."""
    def __init__(self, sim):
        self.subs = []; self.pbud = 1.0; self.pb_t = -1.0; self.restarted = getattr(sim, "restarted", False); self.lam_tot = 0.0; self.lam_t = -1.0


def hub_of(sim):
    h = sim.__dict__.get("_gb5_hub")
    if h is None or h.restarted != getattr(sim, "restarted", False):
        h = Hub(sim); sim._gb5_hub = h
    return h


class C3CG2(C3Caps):
    name = "c3cg2"

    def __init__(self, sim, g=0, **opts):
        o = dict(V1); o.update({k: v for k, v in opts.items() if k in V1}); kw = dict(V1KW)
        kw.update({k: v for k, v in opts.items() if k not in V1})
        kw["evidence"] = kw.pop("evidence_src")
        super().__init__(sim, g, **kw)
        for k_, v_ in o.items(): setattr(self, "o_" + k_, v_)
        R = self.R; self.hub = hub_of(sim); self.hub.subs.append(self); self.pend = []; self._seq = itertools.count(); self._gw_reset_done = False
        self.own = [0] * R; self.own_snap = [0] * R; self.cnt_snap = [0] * R; self.shr = [1.0 / sim.G] * R
        self.irep = [0.0] * R; self.own_since = [0] * R; self.seen_ep = [0] * R; self.max_ex_frac = 0.0
        self.pe = [[None] * R for _ in range(KA)]; self.pt = [[0.0] * R for _ in range(KA)]; self.cinf = [[0] * R for _ in range(KA)]
        self.part_lids = set(); self.fresh_cell = [False] * (R * K)

    # ------------------------------------------------------------------ helpers
    def partitioned(self, now):
        pw = self.sim.sc.get("picker_partition")
        return bool(pw) and pw[0] == self.g and pw[1] <= now < pw[2]

    def ctl_gws(self):
        return [g for g in range(self.sim.G) if g not in self.sim.native]

    def outstanding(self, b):
        m = self.o_load
        if m == "gx": return self.inf[b] * self.sim.G
        if m == "global": return sum(self.sim.ginf[g][b] for g in self.ctl_gws())
        if m == "share": return self.inf[b] / max(self.shr[b], self.o_share_floor)
        if m == "backend": return max(0.0, self.irep[b] + self.own_since[b])
        raise ValueError(m)

    def pred_rank(self, i, req):
        s = self.pred_service(i, req)
        if self.o_kappa > 0 and req.k < K: s *= math.exp(self.o_kappa * math.sqrt(self.var[i * K + req.k]))
        return s

    def pe_cost(self, k, i, now):
        v = self.pe[k][i]; c = MEAN[k] if v is None else max(1.0, v * math.exp(-(now - self.pt[k][i]) / 10000.0)); return c * (self.cinf[k][i] + 1)

    # ------------------------------------------------------------------ routing
    def route(self, now, lid, req):
        if not self.o_generic and self.o_rank == "c3" and self.o_load == "gx" and self.o_expo == 3.0 and self.o_kappa == 0.0 and self.o_dchoice == 0 and not self.sim.sc.get("picker_partition"):
            return super().route(now, lid, req)                                   # exact v1 code path
        self.n_arr += 1; k = req.k
        if self.partitioned(now): self.part_lids.add(lid); return self.lor()     # gateway cannot reach the picker: native fallback
        if k >= K: return self.lor()
        c = self.cands(k)
        if self.o_dchoice and len(c) > self.o_dchoice: c = self.rng.sample(c, self.o_dchoice)
        if self.o_rank == "lor": return self.lor(c)
        if self.o_rank == "pe":
            if len(c) == 1: return c[0]
            i, j = self.rng.sample(c, 2); return i if self.pe_cost(k, i, now) <= self.pe_cost(k, j, now) else j
        x = self.o_expo; sc = []
        for i in c:
            qh = 1.0 + self.outstanding(i) + (self.qq[i] if self.o_load != "backend" else 0.0)
            sc.append((self.ww[i] + (qh ** x) * self.pred_rank(i, req), i))
        return min(sc, key=lambda t: t[0] * (1.0 + 1e-6 * self.rng.random()))[1]

    def on_dispatch(self, now, p):
        super().on_dispatch(now, p); self.own[p.rep] += 1; self.own_since[p.rep] += 1
        if p.k < KA: self.cinf[p.k][p.rep] += 1

    def on_cancel(self, p):
        super().on_cancel(p); self.cinf[p.k][p.rep] -= 1
        if self.o_censor and p.done and not p.cancelled and p.t_start < 0 and p.k < K and not p.mirror:
            self.publish(p.rep, p.k, 2.5, self.sim.now, p)                           # expired before service: censored at the clip maximum

    # ------------------------------------------------------------------ receipts
    def on_finish(self, now, p, S):
        sim = self.sim; b = p.rep; k = p.k
        self.cinf[k][b] -= 1; soj = now - p.t_disp; v = self.pe[k][b]
        cur = None if v is None else v * math.exp(-(now - self.pt[k][b]) / 10000.0)
        self.pe[k][b] = soj if (cur is None or soj > cur) else cur + 0.2 * (soj - cur); self.pt[k][b] = now
        self.own_since[b] = max(0, self.own_since[b] - 1)
        if p.lid in self.part_lids: self.part_lids.discard(p.lid); self.work[b] = max(0.0, self.work[b] - p.pred); return
        lost = hasattr(sim, "receipt_lost") and sim.receipt_lost(p)
        if lost: self.work[b] = max(0.0, self.work[b] - p.pred); return              # rejected/missing header is not evidence
        S_rep = sim.reported_service(p, S, now) if hasattr(sim, "reported_service") else S
        if self.o_plaus: S_rep = max(S_rep, soj - max(0.0, p.t_start - p.t_disp))    # components must explain the latency the picker observed
        if self.o_epoch and hasattr(sim, "epoch") and sim.epoch[b] != self.seen_ep[b]: self.reset_pod(b, sim.epoch[b])
        if hasattr(sim, "arr_cnt"):                                                  # receipt counters: share of this gateway at pod b
            dc = sim.arr_cnt[b] - self.cnt_snap[b]
            if dc >= 8:
                x = (self.own[b] - self.own_snap[b]) / dc; self.shr[b] += 0.3 * (x - self.shr[b]); self.cnt_snap[b] = sim.arr_cnt[b]; self.own_snap[b] = self.own[b]
            self.irep[b] = float(sim.reps[b].inflight); self.own_since[b] = 0
        a = self.ew; self.qq[b] = a * self.qq[b] + (1 - a) * len(sim.reps[b].q); self.ww[b] = a * self.ww[b] + (1 - a) * max(0.0, p.t_start - p.t_disp)
        self.work[b] = max(0.0, self.work[b] - p.pred)
        if k >= K: return
        req = sim.reqs[p.lid]; r = math.log(max(S_rep, 0.5)) - mu_log(k, req.x) - AL0[b]
        self.publish(b, k, -1.2 if r < -1.2 else (2.5 if r > 2.5 else r), now, p)

    def publish(self, b, k, r, now, p):
        rd = self.sim.sc.get("receipt_delay", 0.0)
        if self.o_evidence == "local":
            if rd > 0: heapq.heappush(self.pend, (now + rd, next(self._seq), b, k, r, p))
            else: self.observe(b, k, r, now, p)
            return
        bd = self.sim.sc.get("bus_down")
        for h in self.hub.subs:
            if h is self: d = rd
            elif bd and bd[0] <= now < bd[1]: continue
            else: d = max(rd, self.o_xdelay)
            if d <= 0: h.observe(b, k, r, now, p)
            else: heapq.heappush(h.pend, (now + d, next(h._seq), b, k, r, p))

    def cold_reset(self):
        """Gateway-local picker state lost (gateway or picker-stream restart): evidence, states, EWMAs and share estimates."""
        R = self.R; n = R * K; c = self.cells
        for j in range(n): c.W[j] = 0.0; c.M[j] = 0.0; self.state[j] = 0; self.bad[j] = 0; self.good[j] = 0; self.tok[j] = 0.0
        self.mh = [0.0] * n; self.var = [self.tg2] * n; self.qq = [0.0] * R; self.ww = [0.0] * R; self.shr = [1.0 / self.sim.G] * R
        self.pend = []; self.lam = 0.2; self.occ = 0.0; self.cnt_snap = list(self.sim.arr_cnt) if hasattr(self.sim, "arr_cnt") else [0] * R; self.own_snap = list(self.own)

    def reset_pod(self, b, ep):
        self.seen_ep[b] = ep; c = self.cells
        for k in range(K):
            j = b * K + k; c.W[j] = 0.0; c.M[j] = 0.0; self.state[j] = 0; self.bad[j] = 0; self.good[j] = 0; self.tok[j] = 0.0

    # ------------------------------------------------------------------ control loop
    def on_tick(self, now):
        gr = self.sim.sc.get("gw_restart")
        if gr and gr[0] == self.g and now >= gr[1] and not self._gw_reset_done: self.cold_reset(); self._gw_reset_done = True
        while self.pend and self.pend[0][0] <= now:
            _, _, b, k, r, p = heapq.heappop(self.pend); self.observe(b, k, r, now, p)
        if self.o_occ == "local" and self.o_pbudget == "gw" and not self.o_generic:
            super().on_tick(now)                                                     # exact v1 code path
        else:
            self.refresh(now); dt = max(1.0, now - self.t_last); self.t_last = now; self.lam += 0.3 * (self.n_arr / dt - self.lam); self.n_arr = 0
            R, C = self.R, self.C
            if self.o_occ == "local":
                inst = sum(self.inf) * self.sim.G / (C * R); lam_t = self.lam
            elif self.o_occ == "global":
                inst = sum(self.outstanding_global(b) for b in range(R)) / (C * R); lam_t = self.lam_total(now)
            else:
                inst = sum(self.irep) / (C * R); tot_own = sum(self.own); share = sum(self.shr[b] * self.own[b] for b in range(R)) / tot_own if tot_own else 1.0 / self.sim.G
                lam_t = self.lam / max(share, self.o_share_floor)
            self.occ += 0.3 * (inst - self.occ); util_model = lam_t * GMEAN * math.exp(max(0.0, self.glob)) / (C * R)
            self.util_high = max(util_model, self.occ) > self.util_thr
            if self.o_pbudget == "gw": self.pbud = min(1.0, self.pbud + self.pb_rate * C * R * dt / 1000.0)
            else:
                h = self.hub
                if h.pb_t < now: h.pbud = min(1.0, h.pbud + self.pb_rate * C * R * (dt if h.pb_t >= 0 else dt) / 1000.0); h.pb_t = now
            if self.hard: self.actions(now, dt)
            if self.probe != "none": self.update_tokens(dt)
        ex = max((sum(1 for i in range(self.R) if self.state[i * K + k] == 1) for k in range(K)), default=0)
        self.max_ex_frac = max(self.max_ex_frac, ex / self.R)

    def outstanding_global(self, b): return sum(self.sim.ginf[g][b] for g in self.ctl_gws())

    def lam_total(self, now):
        h = self.hub
        if h.lam_t < now: h.lam_tot = sum(s.lam for s in h.subs); h.lam_t = now
        return h.lam_tot

    def observe(self, i, k, r, now, p):
        super().observe(i, k, r, now, p); self.fresh_cell[i * K + k] = True

    def actions(self, now, dt):
        if self.o_z == 1.645 and not self.o_generic and not self.o_fresh: return super().actions(now, dt)   # exact v1 code path
        R = self.R; lth = math.log(self.thr_h); ltr = math.log(self.thr_r); z = self.o_z
        for k in range(K):
            col = [self.mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2]
            lb = [col[i] - peer - z * math.sqrt(self.var[i * K + k]) for i in range(R)]; ub = [col[i] - peer + z * math.sqrt(self.var[i * K + k]) for i in range(R)]
            nex = sum(1 for i in range(R) if self.state[i * K + k] == 1); nbad = sum(1 for i in range(R) if lb[i] > lth)
            for i in range(R):
                j = i * K + k; st = self.state[j]
                if st == 0:
                    if lb[i] > lth:
                        if self.fresh_cell[j] or not self.o_fresh: self.bad[j] += 1     # I6: only fresh evidence advances the count
                    else: self.bad[j] = 0
                    if self.bad[j] >= self.bad_ticks and not self.util_high and nex < R // 2 and nbad < (R + 1) // 2:
                        self.state[j] = 1; self.t_in[j] = now; self.good[j] = 0; nex += 1; self.events.append((now, "EXCL", i, k))
                elif st == 1:
                    self.good[j] = self.good[j] + 1 if (now - self.t_in[j] >= 2000.0 and ub[i] < ltr) else 0
                    if self.good[j] >= 3: self.state[j] = 2; self.t_in[j] = now; self.n_since[j] = 0
                else:
                    if lb[i] > lth: self.state[j] = 1; self.t_in[j] = now; self.good[j] = 0
                    elif ub[i] < ltr and now - self.t_in[j] >= 1500.0 and self.n_since[j] >= 8: self.state[j] = 0; self.bad[j] = 0
        self.fresh_cell = [False] * (R * K)

    def update_tokens(self, dt):
        if self.o_probes == "voi": return super().update_tokens(dt)
        if self.util_high or self.o_probes == "none": return
        n = self.R * K; wts = [self.var[j] if self.state[j] != 0 else 0.0 for j in range(n)]; tot = sum(wts)
        if tot <= 0: return
        B = 0.03 * self.lam * dt
        for j in range(n):
            if wts[j] > 0: self.tok[j] = min(3.0, self.tok[j] + B * wts[j] / tot)

    def mirror_targets(self, now, lid, req, rep):
        if self.o_pbudget == "gw": return super().mirror_targets(now, lid, req, rep)
        k = req.k
        if k >= K or self.probe == "none" or self.o_probes == "none" or self.util_high or self.partitioned(now): return ()
        best, bt = -1, 1.0
        for i in range(self.R):
            if i != rep and self.tok[i * K + k] >= bt: best, bt = i, self.tok[i * K + k]
        if best >= 0:
            cost = max(0.01, self.pred_service(best, req) / 1000.0); h = self.hub
            if h.pbud >= cost: self.tok[best * K + k] -= 1.0; h.pbud -= cost; return (best,)
        return ()


class C3CapsX(C3CG2):
    """C3-CG v1 exactly as frozen, made robust to the PREREG5 fault injections it would face in a real deployment
    (missing receipts, picker partitions): identical to C3Caps whenever those injections are absent."""
    name = "c3cg_v1"
