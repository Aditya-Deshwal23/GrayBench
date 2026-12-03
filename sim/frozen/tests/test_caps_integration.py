"""Reference end-to-end state-machine tests for the CAPS control contract."""
import unittest
from caps.controller import CapsController, Certificate, Observation


class CapsIntegrationTests(unittest.TestCase):
    def test_multi_gateway_receipts_capacity_drop_and_fail_open(self):
        c = CapsController(["search"], min_samples=3, bad_epochs=2, cert_ttl_ms=500)
        for b, n in (("a", 2), ("b", 2), ("c", 1)):
            c.update_certificate(Certificate(b, 1_000, 4, n, 7))
        # Gateway identities do not influence receipt validity: shared backend
        # evidence comes from the same backend-issued epoch.
        for _ in range(3):
            for b, done in (("a", 1_100), ("b", 1_100), ("c", 2_000)):
                self.assertTrue(c.observe(Observation(b, "search", 1_000, 1_000, done, 7), 100))
        c.reconcile("search", ["a", "b", "c"], 1_200)
        c.reconcile("search", ["a", "b", "c"], 1_300)
        self.assertIn(("c", "search"), c.excluded)
        # A capacity drop removes all certified headroom; native fallback is
        # selected rather than routing into a saturated peer.
        for b in ("a", "b"):
            c.update_certificate(Certificate(b, 1_350, 4, 3, 8))
        self.assertIsNone(c.choose("search", ["a", "b", "c"], 1_400))
        # After certificate expiry, stale capacity cannot sustain an override.
        self.assertIsNone(c.choose("search", ["a", "b", "c"], 1_900))


if __name__ == "__main__": unittest.main(verbosity=2)
