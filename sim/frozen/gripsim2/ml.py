"""gripsim2.ml - learned predictors of the per-cell log-slowdown (for the 'linear' and 'gbdt' comparators).
Features are identical at training and serving time (cell_features). Training data come from UNIFORM-RANDOM routing campaigns on a
mixture of fault scenarios (disjoint seeds); in production this is a bounded benchmark/replay campaign, not a log of the router's own choices.
Columns: 0-5 class one-hot | 6 cell mean | 7 log1p(cell weight) | 8 replica pooled mean | 9 class fleet mean | 10 cell minus peer median |
11 n peers with data | 12-15 resource telemetry (cpu,db,cache,ext) | 16 telemetry-weighted class usage | 17 telemetry age (s)."""
import math, random
import numpy as np
from .model import *
from .policies import TablePolicy, tele_pressure

COLS_FULL = list(range(18)); COLS_NOTELE = list(range(12))


def cell_features(pol, now):
    R = pol.R; mean, W = pol.cells.snap(now); rho = []; bar = []
    for i in range(R):
        sw = sum(W[i * K + k] for k in range(K)); rho.append(sum(W[i * K + k] * mean[i * K + k] for k in range(K)) / sw if sw >= 1 else 0.0)
    for k in range(K):
        sw = sum(W[i * K + k] for i in range(R)); bar.append(sum(W[i * K + k] * mean[i * K + k] for i in range(R)) / sw if sw >= 1 else 0.0)
    rows = []
    for i in range(R):
        tel = pol.sim.tele.get(i, now); p = tele_pressure(tel); age = min(10.0, tel[4] / 1000.0) if tel else 10.0
        for k in range(K):
            j = i * K + k; w = W[j]; m = mean[j] if w > 0.3 else 0.0
            peers = sorted(mean[q * K + k] for q in range(R) if q != i and W[q * K + k] >= 1.0); pm = peers[len(peers) // 2] if peers else 0.0
            rel = (m - pm) if (peers and w > 0.3) else 0.0
            oh = [1.0 if kk == k else 0.0 for kk in range(K)]
            rows.append(oh + [m, math.log1p(w), rho[i], bar[k], rel, float(len(peers))] + list(p) + [sum(USE[k][r] * p[r] for r in range(4)), age])
    return rows


class RandomLog2(TablePolicy):
    name = "random_log"
    def __init__(self, sim, g=0, keep=0.15, **kw):
        super().__init__(sim, g, **kw); self.rows = []; self.keep = keep; self.snap = cell_features(self, 0.0)
    def refresh(self, now): self.snap = cell_features(self, now)
    def route(self, now, lid, req): self.n_arr += 1; return self.rng.randrange(self.R)
    def observe(self, i, k, r, now, p):
        if self.rng.random() < self.keep: self.rows.append((self.snap[i * K + k], r))
        self.cells.add(i, k, r, now)


class MLPol(TablePolicy):
    """soft steering driven by a learned predictor of the per-cell log multiplier (no hard actions)."""
    name = "ml"
    def __init__(self, sim, g=0, model=None, cols=None, **kw): self.model, self.cols = model, cols; super().__init__(sim, g, **kw)
    def refresh(self, now):
        X = np.asarray(cell_features(self, now))[:, self.cols]; pr = self.model.predict(X)
        self.mh = [float(min(3.5, max(-1.0, v))) for v in pr]; self.var = [self.tg2] * (self.R * K)
        rho = [float(np.median(X[i * K:(i + 1) * K, 8])) for i in range(self.R)] if 8 in self.cols else [0.0]; self.glob = float(np.median(rho)) if rho else 0.0


def train_scenarios(rng, n, base):
    out = []
    for _ in range(n):
        faults = []
        for _ in range(rng.choice([1, 2, 3])):
            kind = rng.choice(["cell", "cell", "resource", "replica", "class"]); t0 = rng.uniform(25000, 55000)
            f = dict(kind=kind, sigma=rng.choice([1.0, 2.0, 4.0, 7.0]), t0=t0, t1=t0 + rng.uniform(15000, 35000), ramp=rng.choice([500.0, 2000.0, 5000.0]))
            if kind in ("cell", "class"): f["cls"] = rng.choice([0, 1, 2, 3])        # classes 4,5 NEVER faulted in training; severities <= 8x
            if kind == "resource": f["res"] = rng.choice([0, 1, 2])
            faults.append(f)
        sc = dict(base); sc.update(faults=faults, delay=rng.choice([500.0, 1000.0, 2000.0]), omega=rng.choice([(1, 1, 1, 1), (.6, .6, .6, .6)]), lam=rng.uniform(0.16, 0.24))
        out.append(sc)
    return out
