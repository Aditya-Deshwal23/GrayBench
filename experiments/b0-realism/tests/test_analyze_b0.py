"""Tests of analyze_b0.py against SYNTHETIC (fake) fixtures only. No real B0 data exists."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import analyze_b0 as b0

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures"
REAL_CONFIG = HERE.parent / "B0-CONFIG.json"


def load_cfg():
    return json.loads((FIX / "test_config.json").read_text(encoding="utf-8"))


def analyse_fixture(name):
    rows, synthetic = b0.read_rows(str(FIX / name), allow_synthetic=True)
    assert synthetic
    return b0.analyse(rows, load_cfg())


class FrozenValues(unittest.TestCase):
    """The real config must carry the frozen thresholds exactly (matrix AT-R01, AT-R02, §8)."""

    def test_real_config_thresholds_are_the_frozen_ones(self):
        ft = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))["frozen_thresholds"]
        self.assertEqual(ft["affected_class_min_ratio"], 2.0)
        self.assertEqual(ft["other_class_max_ratio"], 1.25)
        self.assertEqual(ft["fault_types_required_to_pass"], 3)
        self.assertEqual(ft["fault_types_total"], 5)
        self.assertEqual(ft["aa_ci_level"], 0.95)

    def test_real_config_fault_set_is_revision_5(self):
        # prereg.md §13.3 (D-027): H1 set and affected classes from architecture.md §10.
        cfg = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))
        self.assertEqual(cfg["fault_types"], ["F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE"])
        self.assertEqual(
            cfg["affected_class"],
            {
                "F-CPU": "search",
                "F-POOL": "list",
                "F-LOCK": "export",
                "F-DEP": "export",
                "F-CACHE": "read",
            },
        )
        self.assertEqual(cfg["control_fault_types"], ["F-MEM"])
        self.assertEqual(cfg["classes"], ["read", "list", "search", "export"])
        self.assertEqual((cfg["warmup_s"], cfg["measure_s"]), (60, 180))

    def test_test_config_uses_the_same_thresholds(self):
        real = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))["frozen_thresholds"]
        self.assertEqual(load_cfg()["frozen_thresholds"], real)


class Statistics(unittest.TestCase):
    def test_t_quantile_matches_published_table(self):
        table = {
            1: 12.706,
            2: 4.303,
            5: 2.571,
            9: 2.262,
            10: 2.228,
            20: 2.086,
            29: 2.045,
            30: 2.042,
        }
        for df, want in table.items():
            self.assertAlmostEqual(b0.t_quantile(0.975, df), want, places=3, msg=f"df={df}")

    def test_t_quantile_is_symmetric(self):
        self.assertAlmostEqual(b0.t_quantile(0.025, 7), -b0.t_quantile(0.975, 7), places=9)

    def test_nearest_rank_p99(self):
        self.assertEqual(b0.p_nearest_rank(list(range(1, 101)), 0.99), 99)
        self.assertEqual(b0.p_nearest_rank(list(range(1, 201)), 0.99), 198)
        self.assertEqual(b0.p_nearest_rank([5.0], 0.99), 5.0)
        with self.assertRaises(b0.AnalysisError):
            b0.p_nearest_rank([], 0.99)


class SyntheticOutcomes(unittest.TestCase):
    def test_all_five_class_specific_and_aa_passes(self):
        r = analyse_fixture("synthetic_pass.csv")
        self.assertEqual(r["H1"]["fault_types_class_specific"], 5)
        self.assertTrue(r["H1"]["passed"])
        self.assertTrue(r["AA"]["passed"])
        self.assertEqual(r["B0_decision"], "PASS")
        self.assertAlmostEqual(r["faults"]["F-CPU"]["classes"]["search"]["gm_ratio"], 3.0, places=9)
        self.assertAlmostEqual(r["faults"]["F-CPU"]["classes"]["read"]["gm_ratio"], 1.10, places=9)

    def test_two_of_five_fails_h1(self):
        r = analyse_fixture("synthetic_fail_two_of_five.csv")
        self.assertEqual(r["H1"]["fault_types_class_specific"], 2)
        self.assertFalse(r["H1"]["passed"])
        self.assertFalse(r["faults"]["F-LOCK"]["class_specific"])  # affected 1.8x
        self.assertFalse(r["faults"]["F-DEP"]["class_specific"])  # other class 1.40x
        self.assertFalse(r["faults"]["F-CACHE"]["class_specific"])  # affected 1.99x
        self.assertEqual(r["B0_decision"], "FAIL")

    def test_shifted_aa_fails(self):
        r = analyse_fixture("synthetic_aa_shifted.csv")
        self.assertTrue(r["H1"]["passed"])
        self.assertFalse(r["AA"]["passed"])
        self.assertEqual(r["B0_decision"], "FAIL")

    def test_warmup_and_non_2xx_rows_are_excluded(self):
        # Each fixture run contains 1e9 µs outliers in the warm-up and as 503s; if either were
        # counted, p99 would be about 1e9.
        rows, _ = b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=True)
        p99 = b0.run_p99(rows, load_cfg())
        self.assertLess(max(p99.values()), 1e6)

    def test_control_fault_reported_not_counted(self):
        for name in ("synthetic_pass.csv", "synthetic_fail_two_of_five.csv"):
            r = analyse_fixture(name)
            self.assertNotIn("F-MEM", r["faults"])
            ctl = r["controls"]["F-MEM"]
            self.assertEqual(ctl["role"], "control, not counted in H1")
            for k in load_cfg()["classes"]:
                self.assertAlmostEqual(ctl["classes"][k]["gm_ratio"], 1.5, places=9)
        self.assertEqual(
            analyse_fixture("synthetic_pass.csv")["H1"]["fault_types_class_specific"], 5
        )

    def test_noise_gate_reported_not_computed(self):
        r = analyse_fixture("synthetic_pass.csv")
        self.assertEqual(r["noise_gate"], {"AT-R03": "NOT COMPUTED", "AT-R04": "NOT COMPUTED"})


class Boundaries(unittest.TestCase):
    """Inclusive bounds: exactly 2.0x and exactly 1.25x satisfy "≥ 2×" and "≤ 1.25×"."""

    def _rows(self, affected_mult, other_mult):
        cfg = load_cfg()
        rows = []
        for s in cfg["pair_seeds"] + cfg["aa_seeds"]:
            arms = (
                [("baseline", "none")]
                + [("fault", f) for f in cfg["fault_types"] + cfg["control_fault_types"]]
                if s in cfg["pair_seeds"]
                else [("aa_a", "none"), ("aa_b", "none")]
            )
            for arm, f in arms:
                for k in cfg["classes"]:
                    mult = 1.0
                    if arm == "fault" and f in cfg["affected_class"]:  # controls stay at 1.0
                        mult = affected_mult if k == cfg["affected_class"][f] else other_mult
                    eps = {11: 0.01, 12: -0.01, 13: 0.005}.get(s, 0.0) if arm == "aa_a" else 0.0
                    for i in range(100):
                        lat = (i + 1) * 10.0 * mult * (1 + eps)
                        rows.append(b0.Row(arm, f, s, k, 100.0, lat, 200))
        return rows, cfg

    def test_exact_thresholds_pass(self):
        rows, cfg = self._rows(2.0, 1.25)
        r = b0.analyse(rows, cfg)
        self.assertEqual(r["H1"]["fault_types_class_specific"], 5)

    def test_just_outside_thresholds_fail(self):
        rows, cfg = self._rows(2.0 * (1 - 1e-6), 1.25)
        self.assertEqual(b0.analyse(rows, cfg)["H1"]["fault_types_class_specific"], 0)
        rows, cfg = self._rows(2.0, 1.25 * (1 + 1e-6))
        self.assertEqual(b0.analyse(rows, cfg)["H1"]["fault_types_class_specific"], 0)


class Safeguards(unittest.TestCase):
    def test_synthetic_file_refused_without_flag(self):
        with self.assertRaises(b0.AnalysisError):
            b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=False)

    def test_cli_labels_synthetic_output(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = b0.main(
                [
                    "--config",
                    str(FIX / "test_config.json"),
                    "--requests",
                    str(FIX / "synthetic_pass.csv"),
                    "--allow-synthetic",
                ]
            )
        self.assertEqual(rc, 0)
        self.assertIs(json.loads(out.getvalue())["synthetic"], True)

    def test_cli_refuses_synthetic_without_flag(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = b0.main(
                [
                    "--config",
                    str(FIX / "test_config.json"),
                    "--requests",
                    str(FIX / "synthetic_pass.csv"),
                ]
            )
        self.assertEqual(rc, 2)
        self.assertIn("SYNTHETIC", err.getvalue())

    def test_real_draft_config_is_refused_as_incomplete(self):
        cfg = json.loads(REAL_CONFIG.read_text(encoding="utf-8"))
        rows, _ = b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=True)
        with self.assertRaises(b0.AnalysisError) as ctx:
            b0.analyse(rows, cfg)
        self.assertIn("incomplete", str(ctx.exception))
        self.assertIn("R_B0_rps", str(ctx.exception))
        self.assertIn("target_pods", str(ctx.exception))

    def test_control_counted_as_h1_fault_is_refused(self):
        cfg = load_cfg()
        cfg["control_fault_types"] = ["F-CPU"]
        rows, _ = b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=True)
        with self.assertRaises(b0.AnalysisError):
            b0.analyse(rows, cfg)

    def test_undecided_c1_is_reported(self):
        cfg = load_cfg()
        cfg["noise_gate_in_b0"] = None
        rows, _ = b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=True)
        self.assertEqual(b0.analyse(rows, cfg)["B0_decision"], "UNDECIDED (C1)")

    def test_missing_run_is_an_error(self):
        cfg = load_cfg()
        rows, _ = b0.read_rows(str(FIX / "synthetic_pass.csv"), allow_synthetic=True)
        rows = [
            r for r in rows if not (r.arm == "fault" and r.fault_type == "F-CPU" and r.seed == 2)
        ]
        with self.assertRaises(b0.AnalysisError):
            b0.analyse(rows, cfg)

    def test_every_fixture_is_marked_synthetic(self):
        for p in FIX.glob("*.csv"):
            first = p.read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("SYNTHETIC", first, p.name)


if __name__ == "__main__":
    unittest.main()
