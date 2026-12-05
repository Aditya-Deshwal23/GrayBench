from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
from graybench_runner.stats import (
    confirmatory_seed_count,
    holm_bonferroni,
    mean_t_interval,
    noninferiority_p,
    paired_log_ratio,
    seeds_needed_t_refined,
)

ROOT = Path(__file__).resolve().parents[2]


def _b0_reference() -> ModuleType:
    path = ROOT / "experiments" / "b0-realism" / "analyze_b0.py"
    spec = importlib.util.spec_from_file_location("graybench_b0_reference", path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"could not load read-only B0 reference at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_paired_log_ratio_matches_b0_synthetic_fixture() -> None:
    reference = _b0_reference()
    fixtures = ROOT / "experiments" / "b0-realism" / "tests" / "fixtures"
    config = reference.json.loads((fixtures / "test_config.json").read_text(encoding="utf-8"))
    rows, synthetic = reference.read_rows(
        str(fixtures / "synthetic_pass.csv"), allow_synthetic=True
    )
    assert synthetic
    p99 = reference.run_p99(rows, config)
    fault = [p99[("fault", "F-CPU", seed, "search")] for seed in config["pair_seeds"]]
    baseline = [p99[("baseline", "none", seed, "search")] for seed in config["pair_seeds"]]

    actual = paired_log_ratio(fault, baseline)
    expected = reference.paired_ratios(p99, "F-CPU", config)["search"]

    assert actual is not None
    assert abs(1 + actual.mean_pct / 100 - expected["gm_ratio"]) <= 1e-9
    assert abs(1 + actual.lower_pct / 100 - expected["ci95"][0]) <= 1e-9
    assert abs(1 + actual.upper_pct / 100 - expected["ci95"][1]) <= 1e-9


def test_paired_log_ratio_matches_b0_t_intervals_for_200_seeded_samples() -> None:
    reference = _b0_reference()
    rng = np.random.default_rng(42)
    for _ in range(200):
        n = int(rng.integers(3, 41))
        numerator = rng.lognormal(mean=1.2, sigma=0.8, size=n)
        denominator = rng.lognormal(mean=1.0, sigma=0.7, size=n)
        logs = np.log(numerator / denominator).tolist()
        expected = reference.mean_ci(logs, 0.95)

        actual = paired_log_ratio(numerator, denominator)

        assert actual is not None
        assert abs(actual.mean_log - expected[0]) <= 1e-9
        assert abs(actual.lower_pct - 100 * (math.exp(expected[1]) - 1)) <= 1e-9
        assert abs(actual.upper_pct - 100 * (math.exp(expected[2]) - 1)) <= 1e-9


def test_student_t_interval_normal_coverage() -> None:
    rng = np.random.default_rng(5_438_012)
    true_mean = 1.7
    covered = 0
    trials = 1_000
    for _ in range(trials):
        interval = mean_t_interval(rng.normal(loc=true_mean, scale=0.8, size=12))
        covered += interval.lower <= true_mean <= interval.upper
    coverage = covered / trials
    print(f"Student-t normal-mean coverage: {covered}/{trials} = {coverage:.3%}")
    assert coverage >= 0.93


def test_paired_log_ratio_filters_invalid_pairs_and_handles_zero_variance() -> None:
    result = paired_log_ratio([1.0, 2.0, 0.0, 4.0, math.nan], [1.0, 2.0, 3.0, 4.0, 5.0])

    assert result is not None
    assert result.n == 3
    assert result.wins == 0
    assert result.mean_pct == 0
    assert result.lower_pct == 0
    assert result.upper_pct == 0
    assert result.p_two_sided == 1
    assert result.cohen_dz == 0


def test_holm_noninferiority_and_confirmatory_seed_count() -> None:
    assert holm_bonferroni([0.01, 0.04, 0.03]) == (0.03, 0.06, 0.06)

    effect = paired_log_ratio([0.90, 0.91, 0.95, 0.89, 0.90], [1, 1, 1, 1, 1])
    assert effect is not None
    assert noninferiority_p(effect) < 0.05

    low_variance = confirmatory_seed_count(0.15, n_comparisons=12)
    assert math.ceil(low_variance.n_power) == 7
    assert low_variance.n == 10

    moderate_variance = confirmatory_seed_count(0.30, n_comparisons=12)
    assert math.ceil(moderate_variance.n_power) == 25
    assert moderate_variance.n == 25

    assert confirmatory_seed_count(1_000_000.0, n_comparisons=12).n == 30
    assert seeds_needed_t_refined(0.30, -20.0, k_tests=12) == 29
