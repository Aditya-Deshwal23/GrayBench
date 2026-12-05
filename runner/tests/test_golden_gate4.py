from __future__ import annotations

import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from graybench_runner.stats import paired_log_ratio, worst_case_regret_bootstrap

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "sim" / "frozen" / "results4"
ORDER = (
    "h2",
    "h4u",
    "cell2",
    "cell4u",
    "fleet2",
    "classw2",
    "burst2u",
    "bypass2",
    "capdrop2",
)
FAULT = ("cell2", "cell4u", "bypass2")
NOHARM = ("h2", "h4u", "fleet2", "classw2", "burst2u", "capdrop2")
SW_ARMS = ("sw_ex_fast", "sw_ex_prom", "sw_pc_fast", "sw_pc_prom")


def _read_inputs() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    # Match the frozen analyzer's CSV float decoding for exact paired-win counts.
    rows = [
        {str(key): value for key, value in row.items()}
        for row in pd.read_csv(RESULTS / "test4_by_seed.csv").to_dict(orient="records")
    ]
    expected = json.loads((RESULTS / "gate4_eval.json").read_text(encoding="utf-8"))
    return rows, expected


def _f(row: dict[str, Any], field: str) -> float:
    value = row[field]
    return float(value) if value is not None else math.nan


def _recompute_gate4(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    cell: dict[tuple[str, str, int], dict[str, Any]] = {}
    for row in rows:
        scenario, arm, seed = str(row["scenario"]), str(row["arm"]), int(row["seed"])
        grouped[(scenario, arm)].append(row)
        cell[(scenario, arm, seed)] = row

    scenarios = tuple(sorted({str(row["scenario"]) for row in rows}))
    arms = tuple(sorted({str(row["arm"]) for row in rows}))
    seeds = tuple(sorted({int(row["seed"]) for row in rows}))

    def mean(scenario: str, arm: str, field: str) -> float:
        values = [_f(row, field) for row in grouped[(scenario, arm)]]
        return float(np.mean(values))

    def means(field: str) -> dict[str, dict[str, float]]:
        return {
            scenario: {arm: mean(scenario, arm, field) for arm in arms} for scenario in scenarios
        }

    means_np99 = means("np99_aff")
    means_goodput = means("good_aff")
    regret = {
        scenario: {arm: value / min(values.values()) for arm, value in values.items()}
        for scenario, values in means_np99.items()
    }
    max_regret = {arm: max(regret[scenario][arm] for scenario in scenarios) for arm in arms}
    goodput_cost = {
        scenario: {arm: 101.0 - value for arm, value in values.items()}
        for scenario, values in means_goodput.items()
    }
    goodput_regret = {
        scenario: {arm: value / min(values.values()) for arm, value in values.items()}
        for scenario, values in goodput_cost.items()
    }
    goodput_max_regret = {
        arm: max(goodput_regret[scenario][arm] for scenario in scenarios) for arm in arms
    }

    bootstrap_samples = {
        scenario: np.asarray(
            [[_f(cell[(scenario, arm, seed)], "np99_aff") for arm in arms] for seed in seeds],
            dtype=np.float64,
        )
        for scenario in ORDER
    }
    estimates = worst_case_regret_bootstrap(
        bootstrap_samples,
        arms,
        ORDER,
        rng=np.random.default_rng(0),
        resamples=2_000,
    )
    confidence_intervals = {arm: [estimates[arm].lower, estimates[arm].upper] for arm in arms}

    def paired(
        scenario: str, arm: str, comparator: str, metric: str = "np99_aff"
    ) -> dict[str, Any]:
        common_seeds = sorted(
            {
                seed
                for row_scenario, row_arm, seed in cell
                if row_scenario == scenario and row_arm in (arm, comparator)
            }
        )
        numerator = [_f(cell[(scenario, arm, seed)], metric) for seed in common_seeds]
        denominator = [_f(cell[(scenario, comparator, seed)], metric) for seed in common_seeds]
        result = paired_log_ratio(numerator, denominator)
        if result is None:
            raise AssertionError(f"insufficient paired data for {scenario}/{arm}/{comparator}")
        return {
            "pct": result.mean_pct,
            "lo": result.lower_pct,
            "hi": result.upper_pct,
            "wins": result.wins,
            "n": result.n,
        }

    def paired_family(
        arm: str,
        comparison_scenarios: tuple[str, ...],
        comparator: str = "lor",
        threshold: float | None = None,
    ) -> dict[str, Any]:
        per = {scenario: paired(scenario, arm, comparator) for scenario in comparison_scenarios}
        if threshold is None:
            passed = all(result["hi"] < 5 for result in per.values())
        else:
            passed = all(
                result["pct"] <= -threshold and result["hi"] < 0 for result in per.values()
            )
        return {"per": per, "passed": passed}

    best_other = min(
        (arm for arm in arms if arm not in SW_ARMS),
        key=lambda arm: max_regret[arm],
    )
    best_overall = min(max_regret.values())
    sw1 = {
        "best_other": best_other,
        "sw_ex_fast": max_regret["sw_ex_fast"],
        "other": max_regret[best_other],
        "ci_sw": confidence_intervals["sw_ex_fast"],
        "ci_other": confidence_intervals[best_other],
        "passed": bool(
            max_regret["sw_ex_fast"] <= best_overall + 1e-12
            and confidence_intervals["sw_ex_fast"][1] < confidence_intervals[best_other][0]
        ),
    }

    def grouped_mean(arm: str, scenario: str, field: str) -> float:
        return mean(scenario, arm, field)

    def safety(arm: str) -> dict[str, Any]:
        actions = {scenario: grouped_mean(arm, scenario, "actions") for scenario in ORDER}
        wrong_class = {
            scenario: grouped_mean(arm, scenario, "wrong_class_actions") for scenario in FAULT
        }
        false_excl = {scenario: grouped_mean(arm, scenario, "false_excl") for scenario in ORDER}
        passed = (
            all(actions[scenario] <= 0.5 for scenario in NOHARM)
            and all(wrong_class[scenario] <= 0.25 for scenario in FAULT)
            and all(false_excl[scenario] <= 0.25 for scenario in ORDER)
        )
        return {
            "actions": actions,
            "wrong_class": wrong_class,
            "false_excl": false_excl,
            "passed": bool(passed),
        }

    def median_field(arm: str, field: str) -> float:
        values = [
            _f(row, field) for row in grouped[("cell2", arm)] if not math.isnan(_f(row, field))
        ]
        return float(statistics.median(values)) if values else math.nan

    sw5: dict[str, Any] = {
        arm: {
            "t_act_median_s": median_field(arm, "t_act_s"),
            "t_revert_median_s": median_field(arm, "t_revert_s"),
            "t_act_missing": sum(math.isnan(_f(row, "t_act_s")) for row in grouped[("cell2", arm)]),
            "t_revert_missing": sum(
                math.isnan(_f(row, "t_revert_s")) for row in grouped[("cell2", arm)]
            ),
        }
        for arm in SW_ARMS
    }
    sw5["passed_fast"] = bool(
        sw5["sw_ex_fast"]["t_act_median_s"] <= 15 and sw5["sw_ex_fast"]["t_revert_median_s"] <= 45
    )
    sw5["passed_prom"] = bool(
        sw5["sw_ex_prom"]["t_act_median_s"] <= 45 and sw5["sw_ex_prom"]["t_revert_median_s"] <= 120
    )

    vs = {
        reference: {
            arm: {scenario: paired(scenario, arm, reference) for scenario in ORDER}
            for arm in ("sw_ex_fast", "sw_pc_fast")
        }
        for reference in ("peakpc", "c3caps", "prequal")
    }
    sw6 = {
        "per": {
            scenario: paired(scenario, "sw_ex_prom", "lor") for scenario in ("cell2", "cell4u")
        },
        "passed": all(
            result["pct"] <= -15 and result["hi"] < 0
            for result in (
                paired("cell2", "sw_ex_prom", "lor"),
                paired("cell4u", "sw_ex_prom", "lor"),
            )
        ),
    }

    d1 = (
        paired_family("sw_ex_fast", FAULT, threshold=30)["passed"]
        and paired_family("sw_ex_fast", NOHARM)["passed"]
        and safety("sw_ex_fast")["passed"]
    )
    d3 = (
        not d1
        and paired_family("sw_pc_fast", FAULT, threshold=30)["passed"]
        and paired_family("sw_pc_fast", NOHARM)["passed"]
        and safety("sw_pc_fast")["passed"]
    )
    decision = "D1" + ("+D2" if sw6["passed"] else "") if d1 else ("D3" if d3 else "D4")

    return {
        "rows": len(rows),
        "requests": sum(int(row["n"]) for row in rows),
        "arms": list(arms),
        "seeds": len(seeds),
        "max_regret": {arm: max_regret[arm] for arm in sorted(arms, key=max_regret.__getitem__)},
        "goodput_max_regret": {
            arm: goodput_max_regret[arm] for arm in sorted(arms, key=goodput_max_regret.__getitem__)
        },
        "max_regret_ci": confidence_intervals,
        "SW1": sw1,
        "SW2_sw_ex_fast": paired_family("sw_ex_fast", FAULT, threshold=30),
        "SW3_sw_ex_fast": paired_family("sw_ex_fast", NOHARM),
        "SW4_sw_ex_fast": safety("sw_ex_fast"),
        "SW2_sw_ex_prom": paired_family("sw_ex_prom", FAULT, threshold=30),
        "SW3_sw_ex_prom": paired_family("sw_ex_prom", NOHARM),
        "SW4_sw_ex_prom": safety("sw_ex_prom"),
        "SW2_sw_pc_fast": paired_family("sw_pc_fast", FAULT, threshold=30),
        "SW3_sw_pc_fast": paired_family("sw_pc_fast", NOHARM),
        "SW4_sw_pc_fast": safety("sw_pc_fast"),
        "SW2_sw_pc_prom": paired_family("sw_pc_prom", FAULT, threshold=30),
        "SW3_sw_pc_prom": paired_family("sw_pc_prom", NOHARM),
        "SW4_sw_pc_prom": safety("sw_pc_prom"),
        "SW5": sw5,
        "SW6": sw6,
        "vs_peakpc": vs["peakpc"],
        "vs_c3caps": vs["c3caps"],
        "vs_prequal": vs["prequal"],
        "decision": decision,
    }


def _assert_tree_matches(actual: Any, expected: Any, path: str = "$") -> None:
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        assert actual == expected, path
    elif isinstance(expected, (int, float)):
        if math.isnan(expected):
            assert math.isnan(actual), path
        else:
            assert actual == pytest.approx(expected, abs=1e-9), path
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected), path
        for index, (actual_item, expected_item) in enumerate(zip(actual, expected, strict=True)):
            _assert_tree_matches(actual_item, expected_item, f"{path}[{index}]")
    elif isinstance(expected, dict):
        assert isinstance(actual, dict) and actual.keys() == expected.keys(), path
        for key in expected:
            _assert_tree_matches(actual[key], expected[key], f"{path}.{key}")
    else:
        raise AssertionError(f"unsupported expected value at {path}: {type(expected).__name__}")


def test_gate4_recomputes_every_stored_analysis_field() -> None:
    rows, expected = _read_inputs()
    actual = _recompute_gate4(rows)
    _assert_tree_matches(actual, expected)
    print(
        "Gate 4 golden: every numeric field in gate4_eval.json matches "
        "test4_by_seed.csv within 1e-9."
    )
