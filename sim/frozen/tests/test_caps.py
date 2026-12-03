import unittest
from caps.controller import CapsController, Certificate, Observation


class CapsTests(unittest.TestCase):
    def setUp(self):
        self.b = ["a", "b", "c"]
        self.c = CapsController(["search", "list"], min_samples=3, bad_epochs=2)
        for i, b in enumerate(self.b): self.c.update_certificate(Certificate(b, 100, 8, i, 1))
    def obs(self, backend, cls="search", t=100, start=100, done=200, epoch=1):
        return self.c.observe(Observation(backend, cls, t, start, done, epoch), 100)
    def test_rejects_queued_unattested_and_wrong_epoch_samples(self):
        self.assertFalse(self.obs("a", start=110))
        self.assertFalse(self.obs("a", epoch=2))
        self.assertEqual(self.c.count[("a", "search")], 0)
    def test_requires_certified_receivers_and_fails_open_when_stale(self):
        self.assertEqual(self.c.choose("search", self.b, 500), "a")
        self.assertIsNone(self.c.choose("search", self.b, 2_101))
    def test_exclusion_is_peer_relative_bounded_and_reintegrates(self):
        for _ in range(3):
            self.obs("a", done=200); self.obs("b", done=200); self.obs("c", done=1_200)
        self.c.reconcile("search", self.b, 500); self.c.reconcile("search", self.b, 600)
        self.assertIn(("c", "search"), self.c.excluded)
        self.assertNotIn(("c", "list"), self.c.excluded)
        for _ in range(6): self.obs("c", done=200)
        self.c.reconcile("search", self.b, 700)
        self.assertNotIn(("c", "search"), self.c.excluded)
    def test_fleet_wide_slowdown_does_not_exclude(self):
        for b in self.b:
            for _ in range(3): self.obs(b, done=400)
        self.c.reconcile("search", self.b, 500); self.c.reconcile("search", self.b, 600)
        self.assertFalse(self.c.excluded)
    def test_capacity_reservation_blocks_saturated_backend(self):
        self.c.update_certificate(Certificate("a", 100, 8, 7, 2))
        self.assertNotIn("a", self.c.eligible("search", self.b, 500))


if __name__ == "__main__": unittest.main(verbosity=2)
