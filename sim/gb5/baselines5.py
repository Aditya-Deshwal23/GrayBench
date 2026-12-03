"""Baselines for PREREG5. The frozen classes are used unchanged; the wrappers below only expose a parameter that the frozen
class hard-codes, so that every competitor gets the same validation tuning budget (PREREG5 section 4)."""
import math
from gripsim2.model import K, KA, MEAN
from gripsim2.policies_post import EnvoyPCEwma
from gripsim2 import policies as P
from c3cg2 import C3CG2


class PeakPC(EnvoyPCEwma):
    """Per-class Peak-EWMA (Envoy contrib peak_ewma over one cluster per request class), decay time tunable (frozen: 10 s)."""
    name = "peakpc"
    def __init__(self, sim, g=0, tau=10_000.0, **kw):
        super().__init__(sim, g, **kw); self.TAU = tau


class OracleEvidence(C3CG2):
    """HEADROOM REFERENCE, not deployable: the v2 actuator and ranking fed with the TRUE latent cell multipliers."""
    name = "oracle_ev"
    def refresh(self, now):
        R = self.R; self.mh = [math.log(self.sim.fault_mult(i, k, now)) for i in range(R) for k in range(K)]; self.var = [1e-4] * (R * K); self.glob = 0.0
