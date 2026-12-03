import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gripsim2.engine import Sim2
from gripsim2 import policies as P
from gripsim2.caps_policies import OrcaWRR, C3Rank, LeaseLOR, CapsPolicy, C3Class, C3Caps
from gripsim2.model import MIX0
BASE = dict(R=5, C=4, T=60_000.0, lam=0.20, warmup=10_000.0, scrape=1000.0, delay=1000.0, tick=500.0, omega=(1, 1, 1, 1), tnoise=1.0)
BURST = dict(BASE, phases=[(0.0, 0.20, MIX0), (20_000.0, 0.42, MIX0), (45_000.0, 0.20, MIX0)], gateways=2, gateway_weights=[0.8, 0.2])
G3 = dict(hard=True, use_bounds=True, probe="voi", guard=False, tau=4000.0, tg2=0.36, thr_h=1.5)
class Checked(Sim2):                                   # asserts the admission invariants at EVERY admission
    def _dispatch(self, lid, rep, g, ctl, is_hedge=False, mirror=False, retry=False):
        super()._dispatch(lid, rep, g, ctl, is_hedge, mirror, retry)
        if self.adm_mode:
            assert self.reps[rep].inflight <= self.cap_now(self.now), "in-system exceeds backend cap"
            if self.adm_mode == "lease": assert self.native_used[rep] <= self.reserve_now(self.now), "native reserve exceeded"
class T(unittest.TestCase):
    def test_no_admission_overallocates_gate_does_not(self):
        a = Sim2(dict(BURST), 1, P.LOR).run(); self.assertGreater(a["overcap_admits"], 0, "burst should over-allocate without admission")
        b = Checked(dict(BURST, admit=dict(mode="gate")), 1, P.LOR); m = b.run(); self.assertEqual(m["overcap_admits"], 0); self.assertLessEqual(m["peak_sys_max"], b.cap_now(0)); self.assertGreater(m["rejects"], 0)
    def test_lease_invariants_with_bypass_gateway(self):
        sc = dict(BURST, gateways=3, gateway_weights=[0.5, 0.25, 0.25], native_gw=[2], admit=dict(mode="lease"))
        s = Checked(sc, 2, CapsPolicy, cap="lease", **G3); m = s.run()
        self.assertEqual(m["overcap_admits"], 0); self.assertLessEqual(m["quota_excess"], 0, "sum of quotas exceeded budget"); self.assertLessEqual(m["peak_sys_max"], s.cap_now(0))
        self.assertTrue(all(x == 0 for row in s.lease_used for x in row) and all(x == 0 for x in s.native_used), "lease accounting leak")
        self.assertTrue(all(x == 0 for row in s.sys_k for x in row), "class accounting leak")
    def test_accounting_all_new_policies(self):
        for cls, kw, adm in ((OrcaWRR, {}, None), (OrcaWRR, dict(per_class=True), "gate"), (C3Rank, {}, None), (LeaseLOR, {}, "lease"), (CapsPolicy, dict(cap="cert", **G3), "gate"), (CapsPolicy, dict(cap="lease", **G3), "lease"), (CapsPolicy, dict(evidence="local", route="argmin", **G3), None), (C3Class, {}, None), (C3Caps, dict(**G3), "gate")):
            sc = dict(BURST, T=40_000.0, warmup=8_000.0)
            if adm: sc["admit"] = dict(mode=adm)
            s = Sim2(sc, 3, cls, **kw); m = s.run()
            self.assertTrue(all(x == 0 for g in s.ginf for x in g), f"{cls.name}: inflight leak"); self.assertTrue(all(r.inflight == 0 and r.busy == 0 for r in s.reps)); self.assertTrue(all(x == 0 for row in s.sys_k for x in row))
            self.assertEqual(m["n"], sum(1 for r in s.reqs if r.t >= 8_000.0))
    def test_orca_weight_formula(self):
        self.assertAlmostEqual(OrcaWRR.weight(100.0, 0.5), 200.0); self.assertAlmostEqual(OrcaWRR.weight(100.0, 0.5, eps=10.0, penalty=1.0), 100.0 / (0.5 + 0.1)); self.assertGreater(OrcaWRR.weight(0.0, 0.0), 0.0)
    def test_orca_shifts_weight_away_from_a_slow_backend_during_the_fault(self):
        class Rec(OrcaWRR):
            hist = []
            def on_tick(self, now):
                super().on_tick(now)
                if self.g == 0 and 25_000.0 <= now <= 30_000.0 and self.use_w: Rec.hist.append([self.w[b][0] for b in range(self.R)])
        Rec.hist = []
        sc = dict(BASE, T=40_000.0, warmup=8_000.0, faults=[dict(kind="replica", sigma=3.0, t0=10_000.0, t1=90_000.0, ramp=300.0, rep=1)], aff=list(range(6)))
        Sim2(sc, 4, Rec, blackout=2000.0).run(); self.assertGreater(len(Rec.hist), 3)
        import statistics; w = [statistics.mean(h[b] for h in Rec.hist) for b in range(5)]; others = sorted(w[i] for i in (0, 2, 3, 4))
        self.assertLess(w[1], 0.7 * statistics.median(others), f"slow backend weight {w[1]:.2f} vs others {others}")
    def test_determinism_with_admission(self):
        sc = dict(BURST, admit=dict(mode="lease")); a = Sim2(sc, 5, CapsPolicy, cap="lease", **G3).run(); b = Sim2(sc, 5, CapsPolicy, cap="lease", **G3).run()
        for k in ("np99_aff", "rejects", "retries", "goodput", "overcap_admits"): self.assertEqual(a[k], b[k])
if __name__ == "__main__": unittest.main(verbosity=2)
