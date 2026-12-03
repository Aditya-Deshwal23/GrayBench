"""Baselines discovered DURING the prior-art audit, i.e. AFTER the design freeze. Kept in a separate file so no frozen file changes; results are
reported separately and were NOT used for hyper-parameter tuning or for the frozen best-non-ML selection."""
import math
from .model import *
from .policies import Base

class EnvoyPCEwma(Base):
    """Envoy contrib Peak-EWMA load balancer (peak_ewma.v3alpha) over one cluster PER REQUEST CLASS (same endpoints): per-(class,replica)
    peak-EWMA of response time (rises instantly, decays with tau=10 s), class-local active requests, power-of-two choices. The strongest
    NATIVE way to obtain cell-level latency awareness without a custom controller. No error-based ejection (see EnvoyPC for that)."""
    name = "envoy_pc_ewma"; TAU = 10_000.0
    def __init__(self, sim, g=0, **kw):
        super().__init__(sim, g, **kw); R = self.R; self.pe = [[None] * R for _ in range(KA)]; self.pt = [[0.0] * R for _ in range(KA)]; self.cinf = [[0] * R for _ in range(KA)]
    def cost(self, k, i, now):
        v = self.pe[k][i]; c = MEAN[k] if v is None else max(1.0, v * math.exp(-(now - self.pt[k][i]) / self.TAU)); return c * (self.cinf[k][i] + 1)
    def route(self, now, lid, req):
        k = req.k; i, j = self.rng.sample(range(self.R), 2); return i if self.cost(k, i, now) <= self.cost(k, j, now) else j
    def on_dispatch(self, now, p): self.cinf[p.k][p.rep] += 1
    def on_cancel(self, p): self.cinf[p.k][p.rep] -= 1
    def on_finish(self, now, p, S):
        self.cinf[p.k][p.rep] -= 1; k, i = p.k, p.rep; soj = now - p.t_disp; v = self.pe[k][i]
        cur = None if v is None else v * math.exp(-(now - self.pt[k][i]) / self.TAU)
        self.pe[k][i] = soj if (cur is None or soj > cur) else cur + 0.2 * (soj - cur); self.pt[k][i] = now
