"""Pure derivations over loadgen request records (no I/O, no clock reads).

Every time here is on ONE clock, the loadgen monotonic clock: t = (t_send_us − t0_us) / 1e6 s with
``t0_us`` from the same run's ``loadgen_summary.json`` (D-038; brief §E9). 2xx latency =
t_done_us − t_send_us. Percentiles use the runner's own nearest rank (``collect._nearest_rank``),
so a whole-run value equals ``summary.json`` exactly.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from graybench_runner.collect import _nearest_rank

US_PER_S = 1_000_000
UNKNOWN_POD = "unknown"
METHOD = " ".join(
    (
        "Bins by send time on the loadgen clock: bin = floor((t_send_us − t0_us) / bin_us);",
        "per bin and class n_2xx, n_non2xx and the nearest-rank percentile of 2xx latency",
        "(t_done_us − t_send_us), exactly as runner/graybench_runner/collect.py;",
        "p99_equals_max when 0 < n_2xx < 100 (nearest rank p99 is then the maximum).",
    )
)
SHARE_METHOD = " ".join(
    (
        "Per window of send time on the loadgen clock and per class: requests per pod",
        "(records with no pod are counted as 'unknown'), fraction of that class's requests in",
        "the window; fair share = 1 / number of distinct pods seen in the run;",
        "deviates_gt_50pct when |frac − fair| > 0.5 × fair.",
    )
)


@dataclass(frozen=True)
class Req:
    cls: str
    t_send_us: int
    t_done_us: int
    status: int
    pod: str


def parse_records(rows: Iterable[Mapping[str, object]]) -> tuple[list[Req], int]:
    """Valid request records and the number of rows that were not."""
    out: list[Req] = []
    bad = 0
    for row in rows:
        cls, pod = row.get("class"), row.get("pod")
        send, done, status = row.get("t_send_us"), row.get("t_done_us"), row.get("status")
        if (
            not isinstance(cls, str)
            or not isinstance(send, int)
            or not isinstance(done, int)
            or not isinstance(status, int)
            or isinstance(status, bool)
            or done < send
        ):
            bad += 1
            continue
        out.append(Req(cls, send, done, status, pod if isinstance(pod, str) else ""))
    return out, bad


def is_2xx(status: int) -> bool:
    return 200 <= status < 300


def nearest_rank(values: list[int], percentile: float) -> int | None:
    return _nearest_rank(values, percentile)


@dataclass(frozen=True)
class Point:
    t_start_s: float
    t_end_s: float
    value_us: int | None
    n_2xx: int
    n_non2xx: int
    p99_equals_max: bool | None


def bins(
    records: list[Req],
    t0_us: int,
    bin_s: int,
    end_s: float,
    metric: str,
    classes: list[str],
) -> dict[str, list[Point]]:
    """Per class, one point per bin from t = 0 to ``end_s`` (empty bins included)."""
    percentile = 0.99 if metric == "p99" else 0.50
    bin_us = bin_s * US_PER_S
    n_bins = max(0, -(-int(end_s * US_PER_S) // bin_us))
    latencies: dict[tuple[str, int], list[int]] = defaultdict(list)
    non2xx: dict[tuple[str, int], int] = defaultdict(int)
    for r in records:
        index = (r.t_send_us - t0_us) // bin_us
        n_bins = max(n_bins, index + 1)
        if is_2xx(r.status):
            latencies[(r.cls, index)].append(r.t_done_us - r.t_send_us)
        else:
            non2xx[(r.cls, index)] += 1
    out: dict[str, list[Point]] = {}
    for cls in classes:
        points: list[Point] = []
        for index in range(n_bins):
            values = latencies.get((cls, index), [])
            n = len(values)
            points.append(
                Point(
                    t_start_s=index * bin_s,
                    t_end_s=(index + 1) * bin_s,
                    value_us=nearest_rank(values, percentile),
                    n_2xx=n,
                    n_non2xx=non2xx.get((cls, index), 0),
                    p99_equals_max=(0 < n < 100) if metric == "p99" and n else None,
                )
            )
        out[cls] = points
    return out


@dataclass(frozen=True)
class Quantiles:
    cls: str
    n_2xx: int
    n_non2xx: int
    p50_us: int | None
    p99_us: int | None


def quantiles(
    records: list[Req],
    classes: list[str],
    t0_us: int | None = None,
    window_s: tuple[float, float] | None = None,
) -> list[Quantiles]:
    """Per-class 2xx p50/p99 over every record (window None) or over a send-time window."""
    out: list[Quantiles] = []
    for cls in classes:
        chosen = [r for r in records if r.cls == cls]
        if window_s is not None and t0_us is not None:
            lo_us, hi_us = window_s[0] * US_PER_S, window_s[1] * US_PER_S
            chosen = [r for r in chosen if lo_us <= r.t_send_us - t0_us < hi_us]
        values = [r.t_done_us - r.t_send_us for r in chosen if is_2xx(r.status)]
        out.append(
            Quantiles(
                cls=cls,
                n_2xx=len(values),
                n_non2xx=sum(1 for r in chosen if not is_2xx(r.status)),
                p50_us=nearest_rank(values, 0.50),
                p99_us=nearest_rank(values, 0.99),
            )
        )
    return out


@dataclass(frozen=True)
class ShareRow:
    cls: str
    total: int
    counts: dict[str, int]


@dataclass(frozen=True)
class ShareResult:
    pods: list[str]
    fair: float | None
    windows: list[tuple[float, float, list[ShareRow]]]
    whole: list[ShareRow]


def share(
    records: list[Req], t0_us: int, window_s: int, end_s: float, classes: list[str]
) -> ShareResult:
    pods = sorted({r.pod for r in records if r.pod})
    fair = 1 / len(pods) if pods else None
    window_us = window_s * US_PER_S
    n_windows = max(0, -(-int(end_s * US_PER_S) // window_us))
    grouped: dict[int, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(dict))
    whole: dict[str, dict[str, int]] = defaultdict(dict)
    for r in records:
        index = (r.t_send_us - t0_us) // window_us
        n_windows = max(n_windows, index + 1)
        pod = r.pod or UNKNOWN_POD
        cell = grouped[index][r.cls]
        cell[pod] = cell.get(pod, 0) + 1
        whole[r.cls][pod] = whole[r.cls].get(pod, 0) + 1

    def rows(table: Mapping[str, dict[str, int]]) -> list[ShareRow]:
        return [
            ShareRow(cls, sum(table.get(cls, {}).values()), dict(table.get(cls, {})))
            for cls in classes
        ]

    windows = [
        (float(i * window_s), float((i + 1) * window_s), rows(grouped.get(i, {})))
        for i in range(n_windows)
    ]
    return ShareResult(pods, fair, windows, rows(whole))


def deviates(frac: float | None, fair: float | None) -> bool | None:
    if frac is None or fair is None or fair == 0:
        return None
    return abs(frac - fair) > 0.5 * fair


@dataclass(frozen=True)
class Window:
    fault: str
    start_s: float
    duration_s: float
    lead_s: float
    lag_s: float
    ramp_ms: int
    params_ref: str
    pod_index: int | None
    pod_index_seed: int | None

    @property
    def window_start_s(self) -> float:
        return self.start_s - self.lead_s

    @property
    def window_end_s(self) -> float:
        return self.start_s + self.duration_s + self.lag_s


def scheduled_faults(scenario: Mapping[str, object]) -> list[Window]:
    """The scenario's fault windows in scenario seconds (the runner's schedule, unaligned)."""
    out: list[Window] = []
    faults = scenario.get("faults")
    for item in faults if isinstance(faults, list) else []:
        if not isinstance(item, dict):
            continue

        def num(key: str, default: float = 0.0, f: dict[str, object] = item) -> float:
            value = f.get(key, default)
            return (
                float(value)
                if isinstance(value, (int, float)) and not isinstance(value, bool)
                else default
            )

        pod_index, pod_seed = item.get("pod_index"), item.get("pod_index_seed")
        ramp = item.get("ramp_ms")
        out.append(
            Window(
                fault=str(item.get("fault")),
                start_s=num("start_s"),
                duration_s=num("duration_s"),
                lead_s=num("lead_s"),
                lag_s=num("lag_s"),
                ramp_ms=ramp if isinstance(ramp, int) and not isinstance(ramp, bool) else 0,
                params_ref=str(item.get("params_ref", "")),
                pod_index=pod_index if isinstance(pod_index, int) else None,
                pod_index_seed=pod_seed if isinstance(pod_seed, int) else None,
            )
        )
    return out
