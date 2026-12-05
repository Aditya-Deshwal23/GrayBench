from __future__ import annotations

import numpy as np
import pytest
from graybench_runner.analysis import (
    AddedLatency,
    ClockDomain,
    ExclusionDecision,
    FaultInterval,
    PodShareBin,
    ProbeCapacityInterval,
    RequestRecord,
    SeedMetric,
    TimeBase,
    Timestamp,
    TimeWindow,
    added_latency,
    false_exclusion_episodes,
    mean_by_scenario_and_arm,
    probe_load,
    regret_table,
    request_metrics,
    time_to_restore,
    time_to_steer,
    worst_case_regret_table,
)

LOADGEN = ClockDomain(TimeBase.LOADGEN_MONO, "loadgen-host-1")
POD = ClockDomain(TimeBase.POD_MONO, "svc-pod-a")


def _ts(value_us: int, domain: ClockDomain = LOADGEN) -> Timestamp:
    return Timestamp(value_us, domain)


def test_request_metrics_use_arrival_window_and_timeout_imputation() -> None:
    requests = [
        RequestRecord(
            "a", 1, "fault", "c3cg", "search", _ts(10_000_000), _ts(10_100_000), 200, 100_000
        ),
        RequestRecord(
            "b", 1, "fault", "c3cg", "search", _ts(11_000_000), None, 0, 100_000, "timeout"
        ),
        RequestRecord(
            "c", 1, "fault", "c3cg", "read", _ts(10_500_000), _ts(10_590_000), 200, 100_000
        ),
        RequestRecord(
            "d", 1, "fault", "c3cg", "search", _ts(12_000_000), _ts(12_050_000), 200, 100_000
        ),
        RequestRecord("e", 1, "fault", "c3cg", "search", None, None, 0, 100_000, "client_overload"),
    ]

    metrics = request_metrics(
        requests,
        TimeWindow(_ts(10_000_000), _ts(12_000_000)),
        frozenset({"search"}),
    )

    assert metrics.np99_aff == 3.0
    assert metrics.good_aff_pct == 50
    assert metrics.n_aff == 2
    assert metrics.np99_unaff == 0.9
    assert metrics.good_unaff_pct == 100
    assert metrics.n_unaff == 1

    healthy = request_metrics(
        requests,
        TimeWindow(_ts(10_000_000), _ts(12_000_000)),
        frozenset(),
        healthy=True,
    )
    assert healthy.n_aff == 3
    assert healthy.n_unaff == 0
    assert healthy.good_aff_pct == pytest.approx(200 / 3)


def test_request_metrics_require_loadgen_clock_for_window() -> None:
    request = RequestRecord("a", 1, "fault", "c3cg", "search", _ts(10), _ts(20), 200, 100)

    with pytest.raises(ValueError, match="loadgen"):
        request_metrics(
            [request],
            TimeWindow(_ts(0, POD), _ts(30, POD)),
            frozenset({"search"}),
        )


def test_time_to_steer_and_restore_require_two_contiguous_bins() -> None:
    bins = [
        PodShareBin(_ts(10_000_000), "pod-a", "search", 0.20, 0.50),
        PodShareBin(_ts(11_000_000), "pod-a", "search", 0.20, 0.50),
        PodShareBin(_ts(13_000_000), "pod-a", "search", 0.20, 0.50),
        PodShareBin(_ts(14_000_000), "pod-a", "search", 0.10, 0.50),
        PodShareBin(_ts(20_000_000), "pod-a", "search", 0.45, 0.50),
        PodShareBin(_ts(21_000_000), "pod-a", "search", 0.45, 0.50),
    ]

    assert time_to_steer(bins, _ts(10_000_000), "pod-a", "search") == 0
    assert time_to_restore(bins, _ts(20_000_000), "pod-a", "search") == 0


def test_time_to_steer_rejects_cross_host_timestamps() -> None:
    bins = [PodShareBin(_ts(10_000_000), "pod-a", "search", 0.1, 0.5)]

    with pytest.raises(ValueError, match="clock domains"):
        time_to_steer(bins, _ts(10_000_000, POD), "pod-a", "search")


def test_time_to_steer_does_not_join_bins_across_a_gap() -> None:
    bins = [
        PodShareBin(_ts(10_000_000), "pod-a", "search", 0.1, 0.5),
        PodShareBin(_ts(12_000_000), "pod-a", "search", 0.1, 0.5),
    ]

    assert time_to_steer(bins, _ts(10_000_000), "pod-a", "search") is None


def test_false_exclusion_counts_one_episode_per_cell_per_ten_seconds() -> None:
    faults = [FaultInterval("pod-a", "search", _ts(5_000_000, POD), _ts(15_000_000, POD))]
    decisions = [
        ExclusionDecision(_ts(6_000_000, POD), "pod-a", "search", True),
        ExclusionDecision(_ts(16_000_000, POD), "pod-a", "search", True),
        ExclusionDecision(_ts(17_000_000, POD), "pod-a", "search", True),
        ExclusionDecision(_ts(22_000_000, POD), "pod-a", "search", True),
        ExclusionDecision(_ts(23_000_000, POD), "pod-a", "search", False),
    ]

    assert false_exclusion_episodes(decisions, faults, _ts(0, POD)) == 2


def test_false_exclusion_rejects_mixed_clock_domains() -> None:
    decisions = [ExclusionDecision(_ts(16_000_000, POD), "pod-a", "search", True)]
    faults = [FaultInterval("pod-a", "search", _ts(5_000_000), _ts(15_000_000))]

    with pytest.raises(ValueError, match="clock domains"):
        false_exclusion_episodes(decisions, faults, _ts(0, POD))


def test_probe_load_uses_probe_slot_seconds_over_fleet_capacity() -> None:
    intervals = [
        ProbeCapacityInterval(_ts(0, POD), _ts(10_000_000, POD), probe_slots=2, fleet_slots=10),
        ProbeCapacityInterval(
            _ts(10_000_000, POD), _ts(20_000_000, POD), probe_slots=1, fleet_slots=10
        ),
    ]

    assert probe_load(intervals) == pytest.approx(0.15)


def test_added_latency_subtracts_per_arm_nearest_rank_percentiles() -> None:
    baseline = [
        RequestRecord(
            str(i), 1, "healthy", "baseline", "search", _ts(i * 100), _ts(i * 100 + i), 200, 100
        )
        for i in range(1, 101)
    ]
    shadow = [
        RequestRecord(
            str(i), 1, "healthy", "shadow", "search", _ts(i * 100), _ts(i * 100 + 101 - i), 200, 100
        )
        for i in range(1, 101)
    ]

    result = added_latency(baseline, shadow)

    assert result == AddedLatency(0, 0, 0, 100)


def test_regret_tables_compute_means_and_paired_worst_case() -> None:
    metrics = [
        SeedMetric(scenario, arm, seed, value)
        for scenario, values in {
            "healthy": {"a": [1.0, 1.2], "b": [2.0, 1.8]},
            "fault": {"a": [3.0, 3.2], "b": [1.0, 1.2]},
        }.items()
        for arm, observations in values.items()
        for seed, value in enumerate(observations)
    ]
    means = mean_by_scenario_and_arm(metrics)

    assert regret_table(means) == {
        "healthy": {"a": 1.0, "b": pytest.approx(1.7272727272727273)},
        "fault": {"a": pytest.approx(2.8181818181818183), "b": 1.0},
    }

    seed_values = {
        scenario: {
            arm: {
                metric.seed: metric.np99_aff
                for metric in metrics
                if metric.scenario == scenario and metric.arm == arm
            }
            for arm in ("a", "b")
        }
        for scenario in ("healthy", "fault")
    }
    worst = worst_case_regret_table(
        seed_values,
        ("a", "b"),
        ("healthy", "fault"),
        rng=np.random.default_rng(0),
        resamples=100,
    )
    assert worst["a"].value > 1
    assert worst["b"].value > 1
