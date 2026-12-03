import inspect, math, os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from gripsim2 import model as M, engine as E, policies as P, estimators as ES, ml as ML
from gripsim2.engine import Sim2, TIMEOUT_MS

BASE = dict(R=5, C=4, T=100_000.0, lam=0.20, warmup=20_000.0, scrape=1000.0, delay=1000.0, tick=500.0, omega=(1, 1, 1, 1), tnoise=1.0)
def sc(**k): d = dict(BASE); d.update(k); return d
CELL = [dict(kind="cell", sigma=3.0, cls=1, t0=40_000.0, t1=75_000.0, ramp=300.0, rep=2)]

def erlang_c(lam, mu, c):
    a = lam / mu; rho = a / c; s = sum(a ** k / math.factorial(k) for k in range(c)); last = a ** c / (math.factorial(c) * (1 - rho)); return 1 / mu + last / (s + last) / (c * mu - lam)

class MMc(Sim2):
    def __init__(self, *a, **k): self._x = random.Random(5); super().__init__(*a, **k)
    def service_time(self, p, now): return self._x.expovariate(1 / 60.0)

class T(unittest.TestCase):
    def test_mmc_vs_erlang_c(self):
        lam = 0.7 * 4 / 60.0; s = MMc(sc(R=1, C=4, T=2_000_000.0, lam=lam, phases=[(0.0, lam, [1, 0, 0, 0, 0, 0, 0])], warmup=50_000.0), 1, P.RR); s.run()
        so = [s.first_fin[i] - r.t for i, r in enumerate(s.reqs) if r.t >= 50_000.0]; w = sum(so) / len(so); th = erlang_c(lam, 1 / 60.0, 4)
        self.assertLess(abs(w - th) / th, 0.04, f"{w:.2f} vs {th:.2f}")
    def test_invariants_all_policies(self):
        cfg = sc(T=40_000.0, warmup=8_000.0, faults=[dict(kind="cell", sigma=3.0, cls=1, t0=15_000.0, t1=30_000.0, ramp=300.0)], delay=1000.0)
        kinds = [P.RR, P.LOR, P.PeakEWMA, P.Prequal, P.EnvoyPC, P.Ejector, P.HedgeAdaptive, P.MatrixRules, P.CellEWMA, P.ReplicaRatio, P.Polish, P.HCI, P.HeurResource, P.Oracle]
        for Kc in kinds:
            s = Sim2(cfg, 3, Kc); m = s.run()
            self.assertTrue(all(x == 0 for g in s.ginf for x in g), f"{Kc.name}: local inflight leak"); self.assertTrue(all(r.inflight == 0 and r.busy == 0 for r in s.reps))
            self.assertEqual(m["n"], sum(1 for r in s.reqs if r.t >= 8_000.0), f"{Kc.name}: dropped samples")
        for kw in (dict(hard=True, use_bounds=True, probe="voi", guard=True), dict(hard=True, probe="uniform"), dict(wait="count", choice="p2c")):
            s = Sim2(cfg, 3, P.HCI, **kw); s.run(); self.assertTrue(all(x == 0 for g in s.ginf for x in g))
            self.assertTrue(all(abs(w) < 1e-6 for pol in s.pols for w in pol.work), "work accounting leak")
    def test_deterministic(self):
        c = sc(T=40_000.0, warmup=8_000.0, faults=CELL); a = Sim2(c, 4, P.HCI, hard=True, probe="voi").run(); b = Sim2(c, 4, P.HCI, hard=True, probe="voi").run()
        for k in ("p99", "goodput", "extra_load", "exclusions"): self.assertEqual(a[k], b[k])
    def test_crn_workload_faults_telemetry(self):
        c = sc(T=30_000.0, faults=CELL, lie_hot=dict(t0=10_000.0)); s1 = Sim2(c, 9, P.RR); s2 = Sim2(c, 9, P.HCI)
        self.assertEqual([(r.t, r.k, r.x, r.n1, r.n2) for r in s1.reqs], [(r.t, r.k, r.x, r.n1, r.n2) for r in s2.reqs]); self.assertEqual(s1.flist, s2.flist); self.assertEqual(s1.tele.obs, s2.tele.obs)
    def test_fault_semantics(self):
        c = sc(T=30_000.0, faults=[dict(kind="cell", sigma=3.0, cls=1, t0=1000.0, t1=20000.0, ramp=0.0, rep=2), dict(kind="resource", sigma=2.0, res=1, t0=1000.0, t1=20000.0, ramp=0.0, rep=3)])
        s = Sim2(c, 1, P.RR); t = 5000.0
        self.assertAlmostEqual(s.fault_mult(2, 1, t), 4.0); self.assertAlmostEqual(s.fault_mult(2, 0, t), 1.0); self.assertAlmostEqual(s.fault_mult(1, 1, t), 1.0)
        self.assertAlmostEqual(s.fault_mult(3, 1, t), 1 + 0.6 * 2.0); self.assertAlmostEqual(s.fault_mult(3, 0, t), 1 + 0.1 * 2.0); self.assertAlmostEqual(s.fault_mult(2, 1, 25_000.0), 1.0)
    def test_policies_never_see_latent(self):
        for name, cls in inspect.getmembers(P, inspect.isclass):
            if cls is P.Oracle or not issubclass(cls, P.Base): continue
            src = inspect.getsource(cls)
            for bad in ("flist", "fault_mult", "faults", ".n1", ".n2", ".base"): self.assertNotIn(bad, src, f"{name} touches latent '{bad}'")
        o = Sim2(sc(T=20_000.0, faults=CELL), 1, P.RR).tele.get(0, 9_000.0); self.assertEqual(len(o), 5)
    def test_telemetry_delay(self):
        s = Sim2(sc(T=20_000.0, delay=3000.0), 1, P.RR); self.assertIsNone(s.tele.get(0, 2_900.0)); o = s.tele.get(0, 5_500.0); self.assertGreaterEqual(o[4], 3000.0)
    def test_queue_free_filter_is_exact(self):
        s = Sim2(sc(T=30_000.0, warmup=5_000.0), 2, P.LOR); s.run(); ok = 0
        for c in s.copies:
            for p in c:
                if p.n0 < s.C and not p.cancelled and p.t_start >= 0: self.assertAlmostEqual(p.t_start, p.t_disp, places=6); ok += 1
        self.assertGreater(ok, 1000)
    def test_local_queue_free_filter_is_not_exact_with_shared_backends(self):
        """A local count cannot certify a queue shared by two gateways."""
        class Hotspot(P.RR):
            def route(self, now, lid, req): return 0
        c = sc(R=2, C=2, T=30_000.0, lam=.12, warmup=5_000.0, gateways=2)
        s = Sim2(c, 7, Hotspot); s.run()
        bad = [p for copies in s.copies for p in copies
               if p.rep == 0 and not p.cancelled and p.t_start >= 0
               and p.n0 < s.C and p.t_start > p.t_disp + 1e-9]
        self.assertGreater(len(bad), 0)
        self.assertTrue(all(p.backend_n0 >= s.C for p in bad))
    def test_unequal_gateway_traffic_keeps_shared_queue_counter_separate(self):
        class Hotspot(P.RR):
            def route(self, now, lid, req): return 0
        c = sc(R=2, C=2, T=30_000.0, lam=.12, warmup=5_000.0, gateways=2, gateway_weights=[.8, .2], capacity_changes=[(15_000.0, 1), (22_000.0, 2)])
        s = Sim2(c, 11, Hotspot); s.run()
        bad = [p for copies in s.copies for p in copies if p.rep == 0 and not p.cancelled and p.t_start > p.t_disp + 1e-9 and p.n0 < s.C]
        self.assertGreater(len(bad), 0)
        self.assertTrue(all(p.backend_n0 >= p.backend_cap0 for p in bad))
    def test_outage_fail_open_and_cold_restart(self):
        c = sc(T=60_000.0, warmup=5_000.0, faults=[dict(kind='cell', sigma=3.0, cls=1, t0=22_000.0, t1=50_000.0, ramp=300.0, rep=2)], outage=(20_000.0, 35_000.0, 1.0)); s = Sim2(c, 3, P.HCI); m = s.run()
        n_out = sum(1 for r in s.reqs if 20_000.0 <= r.t < 35_000.0); self.assertEqual(s.fallback_routed, n_out); self.assertTrue(s.restarted)
        self.assertTrue(all(x == 0 for g in s.ginf for x in g)); s2 = Sim2(c, 3, P.LOR); s2.run(); self.assertEqual(s2.fallback_routed, 0)      # data-plane policies unaffected
    def test_mirror_never_answers_client(self):
        class Slow(Sim2):
            def service_time(self, p, now): return 1e7 if p.mirror else 50.0
        class Mir(P.Base):
            def route(self, now, lid, req): return 0
            def mirror_targets(self, now, lid, req, rep): return (1,)
        s = Slow(sc(R=2, T=20_000.0, lam=0.01, warmup=0.0), 1, Mir); m = s.run(); self.assertEqual(m["fails"], 0); self.assertLess(m["p99"], 1000.0)
    def test_timeouts_are_failures(self):
        s = Sim2(sc(T=40_000.0, lam=0.6, warmup=5_000.0), 1, P.RR); m = s.run(); self.assertGreater(m["fails"], 0); self.assertEqual(m["p99"], TIMEOUT_MS); self.assertEqual(m["n"], sum(1 for r in s.reqs if r.t >= 5_000.0))
    def test_polish_exact_on_noiseless_additive_data(self):
        R, K = 5, 6; beta = [0.1 * k for k in range(K)]; alpha = [0.0, 0.3, -0.2, 0.0, 0.1]; mean = [beta[j % K] + alpha[j // K] for j in range(R * K)]; mean[2 * K + 4] += 1.2
        mh, var, b, a, g = ES.infer(mean, [10.0] * (R * K), R, K, [0.09] * K, 0.64, 3.0, "polish")
        self.assertAlmostEqual(mh[2 * K + 4], mean[2 * K + 4], places=6)
        for j in range(R * K):
            if j != 2 * K + 4: self.assertAlmostEqual(mh[j], mean[j], places=6)
        self.assertAlmostEqual(b[3], beta[3], places=6); self.assertAlmostEqual(a[1], alpha[1], places=6)
    def test_hci_shrinks_sparse_more_than_dense(self):
        R, K = 5, 6; mean = [0.0] * (R * K); W = [10.0] * (R * K); mean[7] = 1.0; mean[8] = 1.0; W[7] = 1.0; W[8] = 30.0
        mh, var, *_ = ES.infer(mean, W, R, K, [0.09] * K, 0.64, 0.5, "hci"); self.assertLess(mh[7], mh[8]); self.assertGreater(var[7], var[8]); self.assertGreater(mh[8], 0.9)
    def test_hci_class_wide_not_attributed_to_cell(self):
        R, K = 5, 6; mean = [0.0] * (R * K)
        for i in range(R): mean[i * K + 4] = 0.8                      # class 4 slow on EVERY replica
        mh, var, beta, alpha, g = ES.infer(mean, [10.0] * (R * K), R, K, [0.09] * K, 0.64, 3.0, "hci"); self.assertAlmostEqual(beta[4], 0.8, places=6)
        for i in range(R): self.assertAlmostEqual(mean[i * K + 4] - beta[4] - alpha[i], 0.0, places=6)
    def test_feature_columns_consistent(self):
        s = Sim2(sc(T=20_000.0, warmup=2_000.0, faults=[dict(kind='cell', sigma=3.0, cls=1, t0=8_000.0, t1=15_000.0, ramp=300.0, rep=2)]), 2, ML.RandomLog2); s.run(); self.assertGreater(len(s.pols[0].rows), 100)
        self.assertEqual(len(s.pols[0].rows[0][0]), 18); self.assertEqual(len(ML.COLS_NOTELE), 12)

if __name__ == "__main__": unittest.main(verbosity=2)
