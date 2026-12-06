"""Pure derivations on SYNTHETIC request records (not real data)."""

from __future__ import annotations

from graybench_runner.collect import _nearest_rank

from console.api.derive import (
    Req,
    bins,
    deviates,
    nearest_rank,
    parse_records,
    quantiles,
    scheduled_faults,
    share,
)

T0 = 25  # SYNTHETIC loadgen t0_us


def req(cls: str, t_rel_s: float, latency_us: int, status: int = 200, pod: str = "p1") -> Req:
    send = T0 + int(t_rel_s * 1_000_000)
    return Req(cls, send, send + latency_us, status, pod)


def test_nearest_rank_is_collect_semantics() -> None:
    values = list(range(1, 101))
    assert nearest_rank(values, 0.99) == _nearest_rank(values, 0.99) == 99
    assert nearest_rank(values, 0.50) == 50
    assert nearest_rank(list(range(1, 51)), 0.99) == 50  # n < 100: p99 is the maximum
    assert nearest_rank([], 0.99) is None


def test_bins_assign_by_send_time_and_keep_empty_bins() -> None:
    records = [
        req("read", 0.0, 1000),
        req("read", 0.999999, 3000),
        req("read", 1.0, 5000),
        req("read", 1.5, 7000, status=503),
        req("list", 2.2, 9000),
    ]
    out = bins(records, T0, 1, 3.0, "p99", ["read", "list"])
    read = out["read"]
    assert [(p.t_start_s, p.value_us, p.n_2xx, p.n_non2xx) for p in read] == [
        (0, 3000, 2, 0),
        (1, 5000, 1, 1),
        (2, None, 0, 0),
    ]
    assert read[0].p99_equals_max is True and read[2].p99_equals_max is None
    assert [p.value_us for p in out["list"]] == [None, None, 9000]
    p50 = bins(records, T0, 1, 3.0, "p50", ["read"])["read"]
    assert p50[0].value_us == 1000 and p50[0].p99_equals_max is None


def test_p99_equals_max_false_from_100_samples() -> None:
    records = [req("search", 0.001 * i, 1000 + i) for i in range(100)]
    point = bins(records, T0, 1, 1.0, "p99", ["search"])["search"][0]
    assert point.n_2xx == 100 and point.p99_equals_max is False
    assert point.value_us == 1000 + 98


def test_quantiles_whole_run_and_window() -> None:
    records = [req("read", 5.0, 100), req("read", 15.0, 300), req("read", 25.0, 200)]
    whole = quantiles(records, ["read"])[0]
    assert (whole.n_2xx, whole.p50_us, whole.p99_us) == (3, 200, 300)
    window = quantiles(records, ["read"], T0, (10.0, 30.0))[0]
    assert (window.n_2xx, window.p50_us, window.p99_us) == (2, 200, 300)


def test_share_counts_unknown_pods_and_fair_share() -> None:
    records = [
        req("read", 0.1, 1, pod="a"),
        req("read", 0.2, 1, pod="a"),
        req("read", 0.3, 1, pod="b"),
        req("read", 0.4, 1, status=0, pod=""),
        req("read", 6.0, 1, pod="b"),
    ]
    result = share(records, T0, 5, 10.0, ["read"])
    assert result.pods == ["a", "b"] and result.fair == 0.5
    first = result.windows[0][2][0]
    assert (first.total, first.counts) == (4, {"a": 2, "b": 1, "unknown": 1})
    assert result.windows[1][2][0].counts == {"b": 1}
    assert (
        deviates(0.5, 0.5) is False and deviates(0.8, 0.5) is True and deviates(None, 0.5) is None
    )


def test_parse_records_rejects_invalid_rows() -> None:
    rows: list[dict[str, object]] = [
        {"class": "read", "t_send_us": 10, "t_done_us": 20, "status": 200, "pod": "x"},
        {"class": "read", "t_send_us": 30, "t_done_us": 20, "status": 200, "pod": "x"},
        {"class": "read", "t_send_us": "10", "t_done_us": 20, "status": 200},
        {"class": "read", "t_send_us": 10, "t_done_us": 20, "status": True},
    ]
    records, bad = parse_records(rows)
    assert len(records) == 1 and bad == 3


def test_scheduled_fault_windows_include_lead_and_lag() -> None:
    windows = scheduled_faults(
        {
            "faults": [
                {
                    "fault": "F-CPU",
                    "pod_index": 0,
                    "start_s": 20,
                    "ramp_ms": 300,
                    "duration_s": 20,
                    "params_ref": "cpu",
                    "lead_s": 1.5,
                    "lag_s": 0.5,
                }
            ]
        }
    )
    assert len(windows) == 1
    w = windows[0]
    assert (w.window_start_s, w.window_end_s, w.ramp_ms, w.pod_index) == (18.5, 40.5, 300, 0)
