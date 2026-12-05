"""AT-R03 slow-noise estimator, D-044 (P-M2.3a): `UNIT` arithmetic plus one small `SIM` recovery.

Seeds 91590–91593 (block 91500–91599, registered for P-M2.3a SIM validation); bootstrap 91599.
"""

from __future__ import annotations

import math
import random
import statistics

import numpy as np
import pytest
from graybench_runner import noise, replay_adapter


def test_collector_matches_the_d044_formula() -> None:
    tau, start, end = 4000.0, 2000.0, 40_000.0
    collector = noise.NoiseCollector(1, 1, tau, wmin=3.0, start_ms=start, end_ms=end)
    replay = replay_adapter.FrozenRuleReplay(3, 1, [0.1], warm_ms=0.0)  # 3 pods: frozen Cells/infer
    rng = random.Random(7)
    events, t = [], 0.0
    while t < end:
        t += rng.expovariate(20 / 1000)  # 20 receipts/s on pod 0
        events.append((t, 0, 0, rng.gauss(0.0, 0.3)))
    ticks: list[tuple[float, float, float]] = []

    def on_tick(now: float, means: list[float], weights: list[float]) -> None:
        collector.on_tick(now, means[:1], weights[:1])
        ticks.append((now, means[0], weights[0]))

    replay_adapter.replay_stream(events, replay, end, on_tick, collector.on_event)
    # Direct recomputation from the events: w_i = exp(−(t−t_i)/τ).
    ms, qw, ws = [], [], []
    for now, mean, w in ticks:
        if not start <= now <= end:
            continue
        ws.append(w)
        if w < 3.0:
            continue
        past = [e for e in events if e[0] <= now]
        weights = [math.exp(-(now - e[0]) / tau) for e in past]
        assert sum(weights) == pytest.approx(w, rel=1e-9)
        assert sum(wi * e[3] for wi, e in zip(weights, past, strict=True)) / w == pytest.approx(
            mean, rel=1e-9, abs=1e-12
        )
        ms.append(mean)
        qw.append(sum(wi * wi for wi in weights) / w**2)
    s2_hat = statistics.variance([e[3] for e in events if start <= e[0] <= end])
    cell = collector.cells()[0]
    assert cell is not None
    assert cell.var_emp == pytest.approx(statistics.pvariance(ms), rel=1e-9)
    assert cell.iid_pred == pytest.approx(s2_hat * statistics.fmean(qw), rel=1e-9)
    assert cell.mean_w == pytest.approx(statistics.fmean(ws), rel=1e-12)
    assert cell.assessed  # mean W ≈ 80 ≥ 10


def test_density_rule_and_aggregation() -> None:
    dense, sparse = noise.CellNoise(0.05, 0.01, 40.0), noise.CellNoise(0.50, 0.01, 9.99)
    runs = [
        [dense, sparse, noise.CellNoise(0.03, 0.01, 12.0), None],
        [noise.CellNoise(0.04, 0.01, 50.0), sparse, noise.CellNoise(0.05, 0.02, 10.0), sparse],
        [noise.CellNoise(0.06, 0.01, 30.0), sparse, noise.CellNoise(0.02, 0.01, 11.0), sparse],
    ]
    rows = noise.aggregate(runs, ["p0", "p1"], ["c0", "c1"], np.random.default_rng(91599))
    by = {(r.scope, r.name): r for r in rows}
    assert not sparse.assessed and dense.assessed
    assert not by[("class", "c1")].assessed  # every c1 cell is sparse
    assert not by[("cell", "p0/c1")].assessed
    c0 = [(0.04 + 0.02) / 2, (0.03 + 0.03) / 2, (0.05 + 0.01) / 2]
    assert by[("class", "c0")].excess_var == pytest.approx(statistics.fmean(c0))
    assert by[("class", "c0")].slow_noise_sd == pytest.approx(math.sqrt(statistics.fmean(c0)))
    # Per-pod values use only that pod's assessed cells: p0 = its c0 cell only.
    assert by[("pod", "p0")].excess_var == pytest.approx(statistics.fmean([0.04, 0.03, 0.05]))
    assert by[("pod", "p0")].assessed_cell_runs == 3
    lo, hi = by[("class", "c0")].lo95, by[("class", "c0")].hi95
    assert lo <= by[("class", "c0")].slow_noise_sd <= hi
    again = noise.aggregate(runs, ["p0", "p1"], ["c0", "c1"], np.random.default_rng(91599))
    assert noise.table(again) == noise.table(rows)
    assert noise.NOT_ASSESSED in noise.table(rows)


def _ou_run(seed: int, sigma: float, theta_ms: float, rate_per_s: float) -> list[object]:
    """Three pods × one class, dense cells, per-cell OU noise plus i.i.d. noise in log space."""
    rng = random.Random(seed)
    pods, duration, warm = 3, 300_000.0, 30_000.0
    events, x, last = [], [rng.gauss(0, sigma) for _ in range(pods)], [0.0] * pods
    t = 0.0
    while True:
        t += rng.expovariate(pods * rate_per_s / 1000.0)
        if t >= duration:
            break
        b = rng.randrange(pods)
        a = math.exp(-(t - last[b]) / theta_ms)
        x[b] = x[b] * a + sigma * math.sqrt(1 - a * a) * rng.gauss(0, 1)
        last[b] = t
        events.append((t, b, 0, x[b] + rng.gauss(0, 0.3)))
    collector = noise.NoiseCollector(pods, 1, 4000.0, 3.0, warm, duration)
    replay = replay_adapter.FrozenRuleReplay(pods, 1, [0.09], warm_ms=warm)
    replay_adapter.replay_stream(events, replay, duration, collector.on_tick, collector.on_event)
    return list(collector.cells())


def test_recovers_dense_cell_ou_noise_sim() -> None:
    sigma, theta = 0.30, 5000.0
    truth = sigma * math.sqrt(theta / (theta + 4000.0))
    runs = [_ou_run(91590 + i, sigma, theta, 20.0) for i in range(4)]
    rows = noise.aggregate(runs, ["a", "b", "c"], ["k"], np.random.default_rng(91599))  # type: ignore[arg-type]
    overall = rows[0]
    assert overall.scope == "all" and overall.assessed
    assert overall.slow_noise_sd == pytest.approx(truth, rel=0.10)
