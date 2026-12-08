"""AT-R03 v2 estimator, D-059: `UNIT` arithmetic plus small `SIM` recoveries.

Seeds 91990–91999 (development block 91900–91999, registered for AT-R03 v2; D-059).
"""

from __future__ import annotations

import math
import random
import statistics

import pytest
from graybench_runner import noise, noise_v2, replay_adapter
from scipy.stats import t as student_t  # type: ignore[import-untyped]


def _cell(
    ms: list[float], qs: list[float], rs: list[float], mean_w: float = 20.0
) -> noise_v2.RunCell:
    return noise_v2.RunCell(
        ticks=len(ms),
        m_mean=statistics.fmean(ms),
        m_within=statistics.pvariance(ms),
        q_mean=statistics.fmean(qs),
        residuals=len(rs),
        r_mean=statistics.fmean(rs),
        r_within=statistics.pvariance(rs),
        mean_w=mean_w,
    )


def test_centring_is_on_the_pooled_cell_mean() -> None:
    rng = random.Random(91990)
    runs = [[rng.gauss(off, 0.1) for _ in range(40)] for off in (-0.2, 0.0, 0.1, 0.3)]
    cells = [_cell(ms, [0.0] * 40, [0.0, 1.0]) for ms in runs]
    est = noise_v2.estimate(cells)
    assert est is not None
    pooled = statistics.fmean(statistics.fmean(ms) for ms in runs)
    around_pooled = statistics.fmean(statistics.fmean((m - pooled) ** 2 for m in ms) for ms in runs)
    s2_b = statistics.variance([statistics.fmean(ms) for ms in runs])
    # V̂ = mean over runs of mean_t (m − m̄_pool)² + s²_b/N (analysis-of-variance form, D-059).
    assert est.var_emp == pytest.approx(around_pooled + s2_b / len(runs), rel=1e-12)
    assert est.var_emp == pytest.approx(
        statistics.fmean(statistics.pvariance(ms) for ms in runs) + s2_b, rel=1e-12
    )


def test_between_run_offsets_count_as_variance() -> None:
    # Flat within each run: the run's own mean (v1) sees nothing; the pooled mean sees the offsets.
    offsets = [-0.1, 0.05, 0.2, -0.05]
    cells = [_cell([o] * 30, [0.0] * 30, [o, o]) for o in offsets]
    est = noise_v2.estimate(cells)
    assert est is not None
    assert est.var_emp == pytest.approx(statistics.variance(offsets), rel=1e-12)
    assert est.s2 == pytest.approx(statistics.variance(offsets), rel=1e-12)


def test_iid_part_is_the_pooled_total_variance_with_the_q_factor() -> None:
    rs = [[0.1, -0.3, 0.2, 0.0], [0.4, 0.1, -0.1, 0.2], [-0.2, 0.0, 0.3, 0.1]]
    ms = [[0.02, 0.05, -0.01], [0.04, 0.0, 0.03], [-0.03, 0.01, 0.0]]
    qs = [[0.03, 0.04, 0.05], [0.02, 0.03, 0.04], [0.05, 0.05, 0.05]]
    est = noise_v2.estimate([_cell(m, q, r) for m, q, r in zip(ms, qs, rs, strict=True)])
    assert est is not None
    s2 = statistics.fmean(statistics.pvariance(r) for r in rs) + statistics.variance(
        [statistics.fmean(r) for r in rs]
    )
    q = statistics.fmean(statistics.fmean(v) for v in qs)
    assert est.s2 == pytest.approx(s2, rel=1e-12)
    assert est.q_mean == pytest.approx(q, rel=1e-12)
    assert est.iid_pred == pytest.approx(s2 * q, rel=1e-12)
    assert est.excess == pytest.approx((est.var_emp - s2 * q) / (1 - q), rel=1e-12)


def test_run_cells_match_a_direct_recomputation() -> None:
    tau, start, end = 4000.0, 2000.0, 40_000.0
    collector = noise.NoiseCollector(1, 1, tau, wmin=3.0, start_ms=start, end_ms=end)
    replay = replay_adapter.FrozenRuleReplay(3, 1, [0.1], warm_ms=0.0)
    rng = random.Random(91991)
    events, t = [], 0.0
    while t < end:
        t += rng.expovariate(20 / 1000)
        events.append((t, 0, 0, rng.gauss(0.0, 0.3)))
    ticks: list[tuple[float, float, float]] = []

    def on_tick(now: float, means: list[float], weights: list[float]) -> None:
        collector.on_tick(now, means[:1], weights[:1])
        ticks.append((now, means[0], weights[0]))

    replay_adapter.replay_stream(events, replay, end, on_tick, collector.on_event)
    ms, qs, ws = [], [], []
    for now, mean, w in ticks:
        if not start <= now <= end:
            continue
        ws.append(w)
        if w < 3.0:
            continue
        weights = [math.exp(-(now - e[0]) / tau) for e in events if e[0] <= now]
        ms.append(mean)
        qs.append(sum(v * v for v in weights) / w**2)
    rs = [e[3] for e in events if start <= e[0] <= end]
    cell = noise_v2.run_cells(collector)[0]
    assert cell.ticks == len(ms)
    assert cell.m_mean == pytest.approx(statistics.fmean(ms), rel=1e-9)
    assert cell.m_within == pytest.approx(statistics.pvariance(ms), rel=1e-9)
    assert cell.q_mean == pytest.approx(statistics.fmean(qs), rel=1e-9)
    assert cell.residuals == len(rs)
    assert cell.r_mean == pytest.approx(statistics.fmean(rs), rel=1e-9)
    assert cell.r_within == pytest.approx(statistics.pvariance(rs), rel=1e-9)
    assert cell.mean_w == pytest.approx(statistics.fmean(ws), rel=1e-12)
    assert cell.usable


def test_jackknife_of_a_mean_is_the_t_interval() -> None:
    xs = [0.012, 0.020, 0.007, 0.031, 0.015, 0.018]
    full = statistics.fmean(xs)
    loo = [statistics.fmean(xs[:i] + xs[i + 1 :]) for i in range(len(xs))]
    lo, hi = noise_v2.jackknife(full, loo)
    half = float(student_t.ppf(0.975, len(xs) - 1)) * statistics.stdev(xs) / math.sqrt(len(xs))
    assert lo == pytest.approx(full - half, rel=1e-12)
    assert hi == pytest.approx(full + half, rel=1e-12)
    assert all(math.isnan(v) for v in noise_v2.jackknife(0.1, [0.1, 0.2]))


def test_cell_interval_is_the_leave_one_run_out_jackknife() -> None:
    rng = random.Random(91992)
    cells = [
        _cell(
            [rng.gauss(0, 0.1) for _ in range(30)],
            [0.03] * 30,
            [rng.gauss(0, 0.3) for _ in range(50)],
        )
        for _ in range(5)
    ]
    rows = noise_v2.aggregate([[c] for c in cells], ["p"], ["k"])
    cell = next(r for r in rows if r.scope == "cell")
    full = noise_v2.estimate(cells)
    assert full is not None
    loo = []
    for i in range(5):
        rest = noise_v2.estimate(cells[:i] + cells[i + 1 :])
        assert rest is not None
        loo.append(rest.excess)
    lo, hi = noise_v2.jackknife(full.excess, loo)
    assert cell.excess_var == pytest.approx(full.excess, rel=1e-12)
    assert (cell.lo_excess, cell.hi_excess) == pytest.approx((lo, hi), rel=1e-12)
    assert cell.lo95 == math.sqrt(max(0.0, lo)) and cell.hi95 == math.sqrt(max(0.0, hi))


def test_not_assessed_rules_and_group_membership() -> None:
    rng = random.Random(91993)

    def dense() -> noise_v2.RunCell:
        ms = [rng.gauss(0, 0.1) for _ in range(30)]
        return _cell(ms, [0.03] * 30, [rng.gauss(0, 0.3) for _ in range(40)], 20.0)

    sparse = _cell([0.0] * 30, [0.1] * 30, [0.0, 0.1], 9.99)
    few_ticks = _cell([0.0] * 5, [0.1] * 5, [0.0, 0.1], 12.0)
    # Cells (pod p0, p1) × (class a, b): p0/a dense in 4 runs, p0/b dense in 2 runs only,
    # p1/a sparse everywhere, p1/b dense but too few ticks in 3 runs and dense in 1.
    runs = [
        [dense(), dense(), sparse, few_ticks],
        [dense(), dense(), sparse, few_ticks],
        [dense(), sparse, sparse, few_ticks],
        [dense(), sparse, sparse, dense()],
    ]
    rows = {(r.scope, r.name): r for r in noise_v2.aggregate(runs, ["p0", "p1"], ["a", "b"])}
    assert rows[("cell", "p0/a")].status == "yes" and rows[("cell", "p0/a")].runs == 4
    two = rows[("cell", "p0/b")]
    assert two.status == noise_v2.NO_INTERVAL and two.assessed and not two.has_interval
    assert rows[("cell", "p1/a")].status == noise_v2.NOT_ASSESSED_DENSITY
    assert rows[("cell", "p1/b")].status == noise_v2.NOT_ASSESSED_RUNS
    # Groups use cells with ≥ 3 runs only: p0/b (2 runs) is left out.
    assert rows[("class", "b")].status == noise_v2.NOT_ASSESSED_GROUP
    assert rows[("pod", "p0")].cells == 1
    assert rows[("pod", "p0")].excess_var == pytest.approx(rows[("cell", "p0/a")].excess_var)
    assert not rows[("pod", "p1")].assessed
    assert rows[("all", "all")].cells == 1
    only_ticks = noise_v2.aggregate([[few_ticks], [few_ticks]], ["p"], ["k"])
    assert next(r for r in only_ticks if r.scope == "cell").status == noise_v2.NOT_ASSESSED_TICKS
    text = noise_v2.table(noise_v2.aggregate(runs, ["p0", "p1"], ["a", "b"]))
    assert text == noise_v2.table(list(rows.values()))
    assert noise_v2.NOT_ASSESSED_DENSITY in text and noise_v2.NO_INTERVAL in text


def test_group_jackknife_keeps_a_members_value_without_that_run() -> None:
    rng = random.Random(91994)

    def dense() -> noise_v2.RunCell:
        ms = [rng.gauss(0, 0.1) for _ in range(30)]
        return _cell(ms, [0.03] * 30, [rng.gauss(0, 0.3) for _ in range(40)])

    sparse = _cell([0.0] * 30, [0.1] * 30, [0.0, 0.1], 5.0)
    runs = [[dense(), dense()], [dense(), dense()], [dense(), dense()], [dense(), sparse]]
    rows = {(r.scope, r.name): r for r in noise_v2.aggregate(runs, ["p"], ["a", "b"])}
    a = [c[0] for c in runs]
    b = [c[1] for c in runs[:3]]
    full_a, full_b = noise_v2.estimate(a), noise_v2.estimate(b)
    assert full_a is not None and full_b is not None
    loo = []
    for r in range(4):
        rest_a = noise_v2.estimate(a[:r] + a[r + 1 :])
        rest_b = noise_v2.estimate(b[:r] + b[r + 1 :]) if r < 3 else full_b
        assert rest_a is not None and rest_b is not None
        loo.append((rest_a.excess + rest_b.excess) / 2)
    full = (full_a.excess + full_b.excess) / 2
    lo, hi = noise_v2.jackknife(full, loo)
    group = rows[("pod", "p")]
    assert group.runs == 4 and group.cells == 2
    assert group.excess_var == pytest.approx(full, rel=1e-12)
    assert (group.lo_excess, group.hi_excess) == pytest.approx((lo, hi), rel=1e-12)


def _deployment(
    seed: int, n_runs: int, sigma: float, theta_ms: float | None, pods: int = 4
) -> list[list[noise_v2.RunCell]]:
    """n_runs runs of `pods` dense cells (one class, 20 receipts/s each), i.i.d. sd 0.3 plus
    per-cell OU noise of sd sigma (theta_ms None: a constant offset per run and cell)."""
    out = []
    duration, warm = 120_000.0, 20_000.0
    for i in range(n_runs):
        rng = random.Random(f"{seed}/{i}")
        x, last = [rng.gauss(0, sigma) if sigma else 0.0 for _ in range(pods)], [0.0] * pods
        events, t = [], 0.0
        while True:
            t += rng.expovariate(pods * 20 / 1000.0)
            if t >= duration:
                break
            b = rng.randrange(pods)
            if sigma and theta_ms is not None:
                a = math.exp(-(t - last[b]) / theta_ms)
                x[b] = x[b] * a + sigma * math.sqrt(1 - a * a) * rng.gauss(0, 1)
            last[b] = t
            events.append((t, b, 0, x[b] + rng.gauss(0, 0.3)))
        collector = noise.NoiseCollector(pods, 1, 4000.0, 3.0, warm, duration)
        replay = replay_adapter.FrozenRuleReplay(pods, 1, [0.09], warm_ms=warm)
        replay_adapter.replay_stream(
            events, replay, duration, collector.on_tick, collector.on_event
        )
        out.append(noise_v2.run_cells(collector))
    return out


def test_recovers_run_level_offsets_that_v1_cannot_see_sim() -> None:
    # θ → ∞: the slow part is constant within a run, so truth = σ (θ/(θ+τ) → 1).
    sigma = 0.2
    runs = _deployment(91995, 12, sigma, None, pods=5)
    rows = noise_v2.aggregate(runs, [f"p{b}" for b in range(5)], ["k"])
    overall = next(r for r in rows if r.scope == "all")
    assert overall.slow_noise_sd == pytest.approx(sigma, rel=0.30)
    assert overall.lo95 <= sigma <= overall.hi95


def test_sigma_zero_stays_near_zero_sim() -> None:
    runs = _deployment(91996, 10, 0.0, 2000.0)
    rows = noise_v2.aggregate(runs, [f"p{b}" for b in range(4)], ["k"])
    for row in rows:
        assert row.assessed and row.slow_noise_sd < 0.05
    overall = next(r for r in rows if r.scope == "all")
    assert overall.lo95 == 0.0


def test_recovers_dense_cell_ou_noise_sim() -> None:
    sigma, theta = 0.30, 5000.0
    truth = sigma * math.sqrt(theta / (theta + 4000.0))
    runs = _deployment(91997, 8, sigma, theta)
    rows = noise_v2.aggregate(runs, [f"p{b}" for b in range(4)], ["k"])
    overall = next(r for r in rows if r.scope == "all")
    assert overall.slow_noise_sd == pytest.approx(truth, rel=0.10)
    assert overall.lo95 <= truth <= overall.hi95


def test_selftest_v2_layout_follows_d059() -> None:
    from graybench_runner import noise_v2_selftest as st

    for block, base in st.BLOCKS.items():
        conds = st.conditions(base)
        assert len(conds) == 34
        assert [c.seed for c in conds] == list(range(base, base + 34))
        assert all(91900 <= c.seed <= 91999 for c in conds) == (block == "development")
        assert all(92000 <= c.seed <= 92099 for c in conds) == (block == "final")
        main = [c for c in conds if not c.report_only]
        assert len(main) == 32 and all(c.rate_rps == 55.0 for c in main)
        assert [(c.n_runs, c.theta_ms, c.sigma) for c in main] == [
            (n, th, s)
            for n in (20, 10)
            for th in (2000.0, 5000.0, 30000.0, 60000.0)
            for s in (0.0, 0.10, 0.15, 0.30)
        ]
        extra = [c for c in conds if c.report_only]
        assert [(c.rate_rps, c.sigma, c.n_runs) for c in extra] == [
            (60.0, 0.0, 20),
            (65.0, 0.0, 20),
        ]
    assert st.run_rng(92000, 3, 7).random() == random.Random("92000/3/7").random()
    with pytest.raises(ValueError, match="whole D-059 layout"):
        st.selftest_v2("final", replicates=2)
    with pytest.raises(ValueError, match="whole D-059 layout"):
        st.selftest_v2("final", only=[0])


def test_b0_stream_shape() -> None:
    from graybench_runner import replay_synth

    assert replay_synth.b0_classes() == ("read", "list", "search", "export")
    assert replay_synth.b0_mix() == (0.38, 0.38, 0.22, 0.02)
    assert replay_synth.b0_run_shape_s() == (60.0, 180.0)
    cal = replay_synth.b0_calibration()
    frozen = replay_synth.frozen_calibration(5)
    names = replay_synth.class_names()
    for i, cls in enumerate(cal.classes):
        k = names.index(replay_synth.B0_FROZEN_CLASS[cls])
        assert (cal.a[i], cal.b[i], cal.s2[i]) == (frozen.a[k], frozen.b[k], frozen.s2[k])
    assert cal.alpha0 == frozen.alpha0
    stream = list(replay_synth.b0_receipts(random.Random(91998), 55.0, 240_000.0, 0.0, 2000.0))
    assert [e[0] for e in stream] == sorted(e[0] for e in stream)
    counts = [sum(1 for e in stream if e[2] == c) for c in range(4)]
    for count, share in zip(counts, replay_synth.b0_mix(), strict=True):
        expected = 55.0 * 240 * share
        assert abs(count - expected) <= 4 * math.sqrt(expected)
    again = list(replay_synth.b0_receipts(random.Random(91998), 55.0, 240_000.0, 0.0, 2000.0))
    assert again == stream
