import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from run4 import SimSW, SW
from gripsim2.switch_policies import SwitchLB
from scen3 import SC3
class Checked(SimSW):
    def _dispatch(self, lid, rep, g, ctl, is_hedge=False, mirror=False, retry=False):
        op = getattr(self, "_swop", None); k = self.reqs[lid].k
        if op is not None and op.act == "ex" and ctl and k < 6 and not mirror: assert rep not in op.excluded(k, self.now) or len(op.excluded(k, self.now)) >= self.R, "routed to an excluded endpoint"
        super()._dispatch(lid, rep, g, ctl, is_hedge, mirror, retry)
class T(unittest.TestCase):
    def test_exclusion_bounded_and_respected(self):
        s = Checked(dict(SC3["cell4u"]), 7, SwitchLB, **SW["sw_ex_fast"]); s.run(); op = s._swop
        for k in range(6): self.assertLessEqual(len({iv[0] for iv in op.iv[k] if iv[2] == float("inf")}), 1)
        self.assertTrue(any(e[1] == "EXCL" and e[3] == 1 for e in op.events), "class-1 cell fault never acted on")
        self.assertTrue(all(x == 0 for g in s.ginf for x in g)); self.assertTrue(all(x == 0 for p in s.pols for row in p.cinf for x in row))
    def test_no_action_on_fleetwide_or_classwide_slowdown(self):
        for scn in ("fleet2", "classw2", "h2", "burst2u"):
            s = SimSW(dict(SC3[scn]), 3, SwitchLB, **SW["sw_ex_fast"]); s.run(); n = sum(1 for e in s._swop.events if e[1] in ("EXCL", "SWITCH")); self.assertLessEqual(n, 1, f"{scn}: {s._swop.events}")
    def test_switch_and_revert(self):
        s = SimSW(dict(SC3["cell2"]), 5, SwitchLB, **SW["sw_pc_fast"]); s.run(); ev = [e[1] for e in s._swop.events if e[3] == 1]
        self.assertIn("SWITCH", ev); self.assertIn("REVERT", ev)
    def test_evidence_delay_respected(self):
        s = SimSW(dict(SC3["cell2"]), 5, SwitchLB, **SW["sw_ex_prom"]); op = s._swop; op.observe(0, 1, 0.5, 31_200.0); self.assertAlmostEqual(op.buf[-1][0], 50_000.0)
    def test_deterministic(self):
        a = SimSW(dict(SC3["cell2"]), 9, SwitchLB, **SW["sw_ex_fast"]).run(); b = SimSW(dict(SC3["cell2"]), 9, SwitchLB, **SW["sw_ex_fast"]).run(); self.assertEqual(a["np99_aff"], b["np99_aff"])
if __name__ == "__main__": unittest.main(verbosity=2)
