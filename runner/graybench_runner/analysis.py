"""Pure per-run metrics; timestamps are comparable only within one labeled clock domain.

The current runner has no fault-onset timestamp on the loadgen clock, so callers cannot compute
loadgen-clock time-to-steer/restore from live records without a future synchronization input.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from graybench_runner.stats import RegretEstimate, worst_case_regret_bootstrap

MICROSECONDS_PER_SECOND = 1_000_000
TEN_SECONDS_US = 10 * MICROSECONDS_PER_SECOND


class TimeBase(StrEnum):
    LOADGEN_MONO = "loadgen_mono_us"
    RUNNER_MONO = "runner_mono_us"
    POD_MONO = "pod_mono_us"
    PICKER_MONO = "picker_mono_us"


@dataclass(frozen=True)
class ClockDomain:
    time_base: TimeBase
    host_id: str

    def __post_init__(self) -> None:
        if not self.host_id:
            raise ValueError("host_id must be non-empty")


@dataclass(frozen=True)
class Timestamp:
    value_us: int
    domain: ClockDomain

    def __post_init__(self) -> None:
        if (
            isinstance(self.value_us, bool)
            or not isinstance(self.value_us, int)
            or self.value_us < 0
        ):
            raise ValueError("value_us must be a non-negative integer")


@dataclass(frozen=True)
class TimeWindow:
    start: Timestamp
    end: Timestamp

    def __post_init__(self) -> None:
        _require_same_domain(self.start, self.end)
        if self.end.value_us < self.start.value_us:
            raise ValueError("window end precedes start")


@dataclass(frozen=True)
class RequestRecord:
    request_id: str
    seed: int
    scenario: str
    arm: str
    class_name: str
    t_send: Timestamp | None
    t_done: Timestamp | None
    status: int
    slo_us: int
    error: str = ""

    def __post_init__(self) -> None:
        if not self.request_id or not self.scenario or not self.arm or not self.class_name:
            raise ValueError("request identity, scenario, arm, and class must be non-empty")
        if self.seed < 0 or self.status < 0 or self.slo_us <= 0:
            raise ValueError("seed/status must be non-negative and slo_us must be positive")
        if self.t_send is None and self.t_done is not None:
            raise ValueError("an unsent request cannot have t_done")
        if (
            self.t_send is not None
            and 200 <= self.status < 300
            and not self.error
            and self.t_done is None
        ):
            raise ValueError("a successful sent request must have t_done")
        if self.t_send is not None and self.t_done is not None:
            _require_same_domain(self.t_send, self.t_done)
            if self.t_done.value_us < self.t_send.value_us:
                raise ValueError("t_done precedes t_send")


@dataclass(frozen=True)
class RunRequestMetrics:
    np99_aff: float | None
    good_aff_pct: float | None
    n_aff: int
    np99_unaff: float | None
    good_unaff_pct: float | None
    n_unaff: int


@dataclass(frozen=True)
class PodShareBin:
    bin_start: Timestamp
    pod: str
    class_name: str
    share: float
    fair_share: float

    def __post_init__(self) -> None:
        if not self.pod or not self.class_name:
            raise ValueError("pod and class_name must be non-empty")
        if not math.isfinite(self.share) or not 0 <= self.share <= 1:
            raise ValueError("share must be in [0, 1]")
        if not math.isfinite(self.fair_share) or not 0 < self.fair_share <= 1:
            raise ValueError("fair_share must be in (0, 1]")


@dataclass(frozen=True)
class FaultInterval:
    pod: str
    class_name: str
    start: Timestamp
    end: Timestamp

    def __post_init__(self) -> None:
        if not self.pod or not self.class_name:
            raise ValueError("pod and class_name must be non-empty")
        _require_same_domain(self.start, self.end)
        if self.end.value_us < self.start.value_us:
            raise ValueError("fault end precedes start")


@dataclass(frozen=True)
class ExclusionDecision:
    time: Timestamp
    pod: str
    class_name: str
    excluded: bool

    def __post_init__(self) -> None:
        if not self.pod or not self.class_name:
            raise ValueError("pod and class_name must be non-empty")


@dataclass(frozen=True)
class ProbeCapacityInterval:
    start: Timestamp
    end: Timestamp
    probe_slots: int
    fleet_slots: int

    def __post_init__(self) -> None:
        _require_same_domain(self.start, self.end)
        if self.end.value_us <= self.start.value_us:
            raise ValueError("probe interval must have positive duration")
        if self.probe_slots < 0 or self.fleet_slots <= 0:
            raise ValueError("probe_slots must be non-negative and fleet_slots positive")
        if self.probe_slots > self.fleet_slots:
            raise ValueError("probe_slots cannot exceed fleet_slots")


@dataclass(frozen=True)
class AddedLatency:
    p50_us: float
    p99_us: float
    p999_us: float
    n: int


@dataclass(frozen=True)
class SeedMetric:
    scenario: str
    arm: str
    seed: int
    np99_aff: float


def _require_same_domain(*timestamps: Timestamp) -> ClockDomain:
    domain = timestamps[0].domain
    if any(timestamp.domain != domain for timestamp in timestamps[1:]):
        raise ValueError("timestamps from different clock domains cannot be compared")
    return domain


def _nearest_rank(values: Sequence[float], percentile: float) -> float | None:
    if not values:
        return None
    if not 0 < percentile <= 1:
        raise ValueError("percentile must be in (0, 1]")
    ordered = sorted(values)
    return float(ordered[math.ceil(percentile * len(ordered)) - 1])


def _request_latency_us(request: RequestRecord) -> int:
    if request.t_send is None:
        raise ValueError("an unsent request has no client latency")
    if request.t_done is None:
        return 3 * request.slo_us
    _require_same_domain(request.t_send, request.t_done)
    return request.t_done.value_us - request.t_send.value_us


def _normalized_latency(request: RequestRecord) -> float:
    if not 200 <= request.status < 300 or request.error:
        return 3.0
    return _request_latency_us(request) / request.slo_us


def request_metrics(
    requests: Sequence[RequestRecord],
    window: TimeWindow,
    affected_classes: frozenset[str],
    *,
    healthy: bool = False,
) -> RunRequestMetrics:
    """Compute normalized p99 and good-request shares using arrival time in [start, end)."""
    if not healthy and not affected_classes:
        raise ValueError("affected_classes must be non-empty for a fault scenario")
    if window.start.domain.time_base is not TimeBase.LOADGEN_MONO:
        raise ValueError("request windows must use the loadgen monotonic clock")

    affected: list[RequestRecord] = []
    unaffected: list[RequestRecord] = []
    for request in requests:
        if request.t_send is None:
            continue
        _require_same_domain(window.start, request.t_send)
        if not window.start.value_us <= request.t_send.value_us < window.end.value_us:
            continue
        if healthy or request.class_name in affected_classes:
            affected.append(request)
        else:
            unaffected.append(request)

    def summarize(records: Sequence[RequestRecord]) -> tuple[float | None, float | None]:
        if not records:
            return None, None
        normalized = [_normalized_latency(record) for record in records]
        good = sum(
            200 <= record.status < 300
            and not record.error
            and _request_latency_us(record) <= record.slo_us
            for record in records
        )
        return _nearest_rank(normalized, 0.99), 100.0 * good / len(records)

    np99_aff, good_aff_pct = summarize(affected)
    np99_unaff, good_unaff_pct = summarize(unaffected)
    return RunRequestMetrics(
        np99_aff=np99_aff,
        good_aff_pct=good_aff_pct,
        n_aff=len(affected),
        np99_unaff=np99_unaff,
        good_unaff_pct=good_unaff_pct,
        n_unaff=len(unaffected),
    )


def _time_to_share_threshold(
    bins: Sequence[PodShareBin],
    event_time: Timestamp,
    pod: str,
    class_name: str,
    *,
    threshold: float,
    below: bool,
) -> float | None:
    for item in bins:
        _require_same_domain(event_time, item.bin_start)
    selected = [
        item
        for item in bins
        if item.pod == pod
        and item.class_name == class_name
        and item.bin_start.value_us >= event_time.value_us
    ]
    selected.sort(key=lambda item: item.bin_start.value_us)
    if any(
        left.bin_start.value_us == right.bin_start.value_us
        for left, right in zip(selected, selected[1:], strict=False)
    ):
        raise ValueError("share bins contain duplicate timestamps for the pod/class")

    streak = 0
    previous_us: int | None = None
    streak_start_us: int | None = None
    for item in selected:
        qualifies = (
            item.share < threshold * item.fair_share
            if below
            else item.share >= threshold * item.fair_share
        )
        if previous_us is not None and item.bin_start.value_us - previous_us != (
            MICROSECONDS_PER_SECOND
        ):
            streak = 0
            streak_start_us = None
        if qualifies and streak == 0:
            streak_start_us = item.bin_start.value_us
        streak = streak + 1 if qualifies else 0
        if streak == 2:
            if streak_start_us is None:
                raise AssertionError("a qualifying streak must have a start")
            return (streak_start_us - event_time.value_us) / MICROSECONDS_PER_SECOND
        if not qualifies:
            streak_start_us = None
        previous_us = item.bin_start.value_us
    return None


def time_to_steer(
    bins: Sequence[PodShareBin],
    fault_onset: Timestamp,
    faulty_pod: str,
    affected_class: str,
) -> float | None:
    """Return seconds to two consecutive 1 s bins below half the declared fair share."""
    return _time_to_share_threshold(
        bins,
        fault_onset,
        faulty_pod,
        affected_class,
        threshold=0.5,
        below=True,
    )


def time_to_restore(
    bins: Sequence[PodShareBin],
    fault_end: Timestamp,
    faulty_pod: str,
    affected_class: str,
) -> float | None:
    """Return seconds to two consecutive 1 s bins at or above 80% of fair share."""
    return _time_to_share_threshold(
        bins,
        fault_end,
        faulty_pod,
        affected_class,
        threshold=0.8,
        below=False,
    )


def false_exclusion_episodes(
    decisions: Sequence[ExclusionDecision],
    faults: Sequence[FaultInterval],
    run_start: Timestamp,
) -> int:
    """Count false exclusions once per run-relative pod/class/10 s bucket."""
    timestamps = [item.time for item in decisions]
    timestamps.extend(point for fault in faults for point in (fault.start, fault.end))
    _require_same_domain(run_start, *timestamps)
    episodes: set[tuple[str, str, int]] = set()
    for decision in decisions:
        if not decision.excluded:
            continue
        if decision.time.value_us < run_start.value_us:
            raise ValueError("exclusion decision precedes run_start")
        active = any(
            fault.pod == decision.pod
            and fault.class_name == decision.class_name
            and fault.start.value_us <= decision.time.value_us < fault.end.value_us
            for fault in faults
        )
        if not active:
            bucket_start = (decision.time.value_us - run_start.value_us) // TEN_SECONDS_US
            episodes.add((decision.pod, decision.class_name, bucket_start))
    return len(episodes)


def probe_load(intervals: Sequence[ProbeCapacityInterval]) -> float:
    """Return probe slot-seconds divided by fleet slot capacity over the supplied intervals."""
    if not intervals:
        raise ValueError("probe capacity intervals must be non-empty")
    _require_same_domain(*(point for item in intervals for point in (item.start, item.end)))
    probe_slot_us = sum(
        (item.end.value_us - item.start.value_us) * item.probe_slots for item in intervals
    )
    fleet_slot_us = sum(
        (item.end.value_us - item.start.value_us) * item.fleet_slots for item in intervals
    )
    if fleet_slot_us <= 0:
        raise ValueError("fleet slot capacity must be positive")
    return probe_slot_us / fleet_slot_us


def added_latency(
    baseline: Sequence[RequestRecord],
    shadow: Sequence[RequestRecord],
) -> AddedLatency:
    """Return shadow-minus-baseline client latency percentiles for identical request IDs."""
    if not baseline or not shadow:
        raise ValueError("baseline and shadow request sets must be non-empty")
    baseline_by_id = {request.request_id: request for request in baseline if request.t_send}
    shadow_by_id = {request.request_id: request for request in shadow if request.t_send}
    if len(baseline_by_id) != sum(request.t_send is not None for request in baseline):
        raise ValueError("baseline request IDs must be unique")
    if len(shadow_by_id) != sum(request.t_send is not None for request in shadow):
        raise ValueError("shadow request IDs must be unique")
    if baseline_by_id.keys() != shadow_by_id.keys():
        raise ValueError("baseline and shadow must contain the same sent request IDs")

    baseline_latencies: list[float] = []
    shadow_latencies: list[float] = []
    for request_id, base_request in baseline_by_id.items():
        shadow_request = shadow_by_id[request_id]
        if (
            base_request.seed != shadow_request.seed
            or base_request.scenario != shadow_request.scenario
            or base_request.class_name != shadow_request.class_name
            or base_request.slo_us != shadow_request.slo_us
        ):
            raise ValueError("paired requests must have the same seed, scenario, class, and SLO")
        if base_request.t_send is None or shadow_request.t_send is None:
            raise ValueError("paired sent requests must have send timestamps")
        _require_same_domain(base_request.t_send, shadow_request.t_send)
        baseline_latencies.append(_request_latency_us(base_request))
        shadow_latencies.append(_request_latency_us(shadow_request))
    baseline_p50 = _nearest_rank(baseline_latencies, 0.50)
    baseline_p99 = _nearest_rank(baseline_latencies, 0.99)
    baseline_p999 = _nearest_rank(baseline_latencies, 0.999)
    shadow_p50 = _nearest_rank(shadow_latencies, 0.50)
    shadow_p99 = _nearest_rank(shadow_latencies, 0.99)
    shadow_p999 = _nearest_rank(shadow_latencies, 0.999)
    if (
        baseline_p50 is None
        or baseline_p99 is None
        or baseline_p999 is None
        or shadow_p50 is None
        or shadow_p99 is None
        or shadow_p999 is None
    ):
        raise ValueError("paired latency samples are empty")
    return AddedLatency(
        shadow_p50 - baseline_p50,
        shadow_p99 - baseline_p99,
        shadow_p999 - baseline_p999,
        len(baseline_latencies),
    )


def regret_table(
    scenario_arm_means: Mapping[str, Mapping[str, float]],
) -> dict[str, dict[str, float]]:
    """Return mean-relative regret by scenario and arm."""
    if not scenario_arm_means:
        raise ValueError("scenario_arm_means must be non-empty")
    result: dict[str, dict[str, float]] = {}
    expected_arms: set[str] | None = None
    for scenario, means in scenario_arm_means.items():
        if not means:
            raise ValueError(f"{scenario}: arm means must be non-empty")
        arms = set(means)
        if expected_arms is None:
            expected_arms = arms
        elif arms != expected_arms:
            raise ValueError("each scenario must contain the same arms")
        if any(not math.isfinite(value) or value <= 0 for value in means.values()):
            raise ValueError("scenario means must be finite and positive")
        best_mean = min(means.values())
        result[scenario] = {arm: value / best_mean for arm, value in means.items()}
    return result


def worst_case_regret_table(
    seed_metrics: Mapping[str, Mapping[str, Mapping[int, float]]],
    arms: Sequence[str],
    scenarios: Sequence[str],
    *,
    rng: np.random.Generator,
    resamples: int = 2_000,
) -> dict[str, RegretEstimate]:
    """Bootstrap worst-case regret after aligning identical successful seeds across all cells."""
    if not arms or not scenarios:
        raise ValueError("arms and scenarios must be non-empty")
    try:
        seed_sets = [set(seed_metrics[scenario][arm]) for scenario in scenarios for arm in arms]
    except KeyError as error:
        raise ValueError(f"missing scenario or arm metrics: {error.args[0]}") from None
    common_seeds = sorted(set.intersection(*seed_sets))
    if not common_seeds:
        raise ValueError("no common successful seeds across scenarios and arms")
    samples = {
        scenario: np.asarray(
            [[seed_metrics[scenario][arm][seed] for arm in arms] for seed in common_seeds],
            dtype=np.float64,
        )
        for scenario in scenarios
    }
    return worst_case_regret_bootstrap(
        samples,
        arms,
        scenarios,
        rng=rng,
        resamples=resamples,
    )


def mean_by_scenario_and_arm(
    metrics: Sequence[SeedMetric],
) -> dict[str, dict[str, float]]:
    """Aggregate successful per-seed np99_aff observations into scenario/arm means."""
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    seen: set[tuple[str, str, int]] = set()
    for metric in metrics:
        if (
            not metric.scenario
            or not metric.arm
            or metric.seed < 0
            or not math.isfinite(metric.np99_aff)
            or metric.np99_aff <= 0
        ):
            raise ValueError("metric rows need valid scenario, arm, seed, and positive value")
        key = (metric.scenario, metric.arm, metric.seed)
        if key in seen:
            raise ValueError("metric rows contain duplicate scenario/arm/seed keys")
        seen.add(key)
        grouped[(metric.scenario, metric.arm)].append(metric.np99_aff)
    means: dict[str, dict[str, float]] = defaultdict(dict)
    for (scenario, arm), values in grouped.items():
        means[scenario][arm] = float(np.mean(values))
    return dict(means)
