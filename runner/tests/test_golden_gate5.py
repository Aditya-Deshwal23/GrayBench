from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from graybench_runner.stats import paired_log_ratio, worst_case_regret_bootstrap

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "sim" / "gb5" / "results"
PRIMARY = (
    "h2",
    "h4u",
    "cell2",
    "cell4u",
    "fleet2",
    "classw2",
    "burst2u",
    "bypass2",
    "capdrop2",
    "cell4e",
    "cell8z",
    "mild2",
    "two4u",
    "multi4u",
    "shift4",
    "inter4u",
    "cpu4u",
    "pool2",
)
MAIN = (
    "rr",
    "lor",
    "envoy_od",
    "orca_cls",
    "peakpc",
    "c3",
    "c3cls",
    "prequal",
    "c3cg_v1",
    "c3cg2_pg",
    "c3cg2_sh",
)
ABLATIONS = (
    "pg_noBus",
    "pg_gxLoad",
    "pg_localOcc",
    "pg_v1Probes",
    "pg_v1Detect",
    "pg_altExpo",
)
REG_ARMS = MAIN + ABLATIONS


def _read_rows() -> dict[tuple[str, str, int], dict[str, str]]:
    with (RESULTS / "conf.csv").open(newline="", encoding="utf-8") as source:
        rows = [row for row in csv.DictReader(source) if row["status"] == "ok"]
    return {(row["scenario"], row["arm"], int(row["seed"])): row for row in rows}


def _expected() -> dict[str, object]:
    return json.loads((RESULTS / "gate5_eval.json").read_text(encoding="utf-8"))


def test_gate5_worst_case_regret_reproduces_all_registered_arms() -> None:
    rows = _read_rows()
    expected = _expected()["worst_case_regret"]
    seed_ids = sorted(
        {seed for scenario, arm, seed in rows if scenario in PRIMARY and arm in REG_ARMS}
    )
    samples = {
        scenario: np.asarray(
            [
                [float(rows[(scenario, arm, seed)]["np99_aff"]) for arm in REG_ARMS]
                for seed in seed_ids
            ],
            dtype=np.float64,
        )
        for scenario in PRIMARY
    }
    estimates = worst_case_regret_bootstrap(
        samples,
        REG_ARMS,
        PRIMARY,
        rng=np.random.default_rng(0),
        resamples=2_000,
    )

    assert set(estimates) == set(expected)
    for arm, result in estimates.items():
        target = expected[arm]
        assert result.value == pytest.approx(target["value"], abs=1e-9)
        assert result.lower == pytest.approx(target["ci"][0], abs=1e-9)
        assert result.upper == pytest.approx(target["ci"][1], abs=1e-9)
        assert result.worst_scenario == target["worst_scenario"]

    c3 = estimates["c3cg2_pg"]
    assert c3.value == pytest.approx(1.096347134438934, abs=1e-9)
    assert (c3.lower, c3.upper) == pytest.approx(
        (1.0653091508766523, 1.2018905562452715),
        abs=1e-9,
    )
    print(f"Gate 5 WCR c3cg2_pg: {c3.value:.15f}, [{c3.lower:.15f}, {c3.upper:.15f}]")
    print(
        "Gate 5 WCR Peak-EWMA / LeastRequest: "
        f"{estimates['peakpc'].value:.15f} / {estimates['lor'].value:.15f}"
    )


def test_gate5_h5_reproduces_every_scenario_effect() -> None:
    rows = _read_rows()
    expected = _expected()["H5"]["results"]
    expected_by_scenario = {result["scenario"]: result for result in expected}

    assert tuple(expected_by_scenario) == PRIMARY
    upper_bounds: list[float] = []
    for scenario in PRIMARY:
        seed_ids = sorted(
            {
                seed
                for candidate_scenario, arm, seed in rows
                if candidate_scenario == scenario and arm in ("c3cg2_pg", "lor")
            }
        )
        numerator = [float(rows[(scenario, "c3cg2_pg", seed)]["np99_aff"]) for seed in seed_ids]
        denominator = [float(rows[(scenario, "lor", seed)]["np99_aff"]) for seed in seed_ids]
        actual = paired_log_ratio(numerator, denominator)
        target = expected_by_scenario[scenario]

        assert actual is not None
        assert actual.n == target["n"]
        assert actual.wins == target["wins"]
        assert actual.mean_pct == pytest.approx(target["pct"], abs=1e-9)
        assert actual.lower_pct == pytest.approx(target["lo"], abs=1e-9)
        assert actual.upper_pct == pytest.approx(target["hi"], abs=1e-9)
        assert actual.mean_log == pytest.approx(target["mean_log"], abs=1e-9)
        assert actual.sd_log == pytest.approx(target["sd_log"], abs=1e-9)
        assert actual.p_two_sided == pytest.approx(target["p"], abs=1e-9)
        assert actual.cohen_dz == pytest.approx(target["dz"], abs=1e-9)
        upper_bounds.append(actual.upper_pct)

    print("Gate 5 H5 upper bounds:", ", ".join(f"{value:.12f}" for value in upper_bounds))
