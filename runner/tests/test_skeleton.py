"""Skeleton check only: confirms the package imports and identifies itself."""

import unittest

import graybench_runner as runner


class SkeletonTest(unittest.TestCase):
    def test_banner_identifies_skeleton(self) -> None:
        b = runner.banner()
        self.assertIn(runner.COMPONENT, b)
        self.assertIn("not implemented", b)


if __name__ == "__main__":
    unittest.main()
