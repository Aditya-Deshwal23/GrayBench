"""AT-R03 slow-noise estimator (P-M2.3a): `UNIT` arithmetic plus one small `SIM` recovery check.

Seeds 91590–91593 (block 91500–91599, registered for P-M2.3a SIM validation); bootstrap 91599.
"""

from __future__ import annotations

import math
import random
import statistics

import numpy as np
import pytest
from graybench_runner import noise, replay_adapter


def test_collector_matches_direct_formulas() -> None:
    collector = noise.NoiseCollector(1, 2, [0.2, 0.5], wmin=3.0, start_ms=1000.0, end_ms=30_000.0)
    rng = random.Random(1)
    ms, vs = [], []
    for tick in range(1, 80):
        now = tick * 500.0
        means = [rng.gauss(0, 0.1), rng.gauss(0, 0.1)]
        weights = [rng.uniform(1.0, 10.0), 0.5]  # class 1 never reaches W_min
        collector(now, means, weights)
        if 1000.0 <= now <= 30_000.0 and weights[0] >= 3.0:
            ms.append(means[0])
            vs.append(0.2 / weights[0])
    cells = collector.cells()
    assert cells[1] is None
    assert cells[0] == (
        pytest.approx(statistics.variance(ms), rel=1e-12),
        pytest.approx(statistics.fmean(vs), rel=1e-12),
    )


def test_aggregate_groups_and_bootstrap_determinism() -> None:
    # Two pods × two classes; per-run excess is var_emp − iid.
    runs = [
        [(0.05, 0.01), (0.02, 0.02), (0.03, 0.01), None],
        [(0.04, 0.01), (0.01, 0.02), (0.05, 0.01), (0.02, 0.01)],
        [(0.06, 0.01), (0.02, 0.03), (0.04, 0.01), (0.01, 0.02)],
    ]
    rows = noise.aggregate(runs, ["p0", "p1"], ["c0", "c1"], np.random.default_rng(91599))
    by = {(r.scope, r.name): r for r in rows}
    c0 = [(0.05 - 0.01 + 0.03 - 0.01) / 2, (0.03 + 0.04) / 2, (0.05 + 0.03) / 2]
    assert by[("class", "c0")].excess_var == pytest.approx(statistics.fmean(c0))
    assert by[("class", "c0")].slow_noise_sd == pytest.approx(math.sqrt(statistics.fmean(c0)))
    c1 = [0.0, (-0.01 + 0.01) / 2, (-0.01 - 0.01) / 2]
    assert by[("class", "c1")].excess_var == pytest.approx(statistics.fmean(c1))
    assert by[("class", "c1")].slow_noise_sd == 0.0
    assert by[("pod", "p1")].runs == 3 and by[("all", "all")].runs == 3
    lo, hi = by[("class", "c0")].lo95, by[("class", "c0")].hi95
    assert lo <= by[("class", "c0")].slow_noise_sd <= hi
    again = noise.aggregate(runs, ["p0", "p1"], ["c0", "c1"], np.random.default_rng(91599))
    assert noise.table(again) == noise.table(rows)
    single = noise.aggregate(runs[:1], ["p0", "p1"], ["c0", "c1"], np.random.default_rng(1))
    assert math.isnan(single[0].lo95) and single[0].runs == 1


def _ou_run(seed: int, sigma: float, theta_ms: float, rate_per_s: float) -> object:
    """Three pods × one class, dense cells (100 receipts/s each), per-cell OU noise in log space."""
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
    collector = noise.NoiseCollector(pods, 1, [0.09], 3.0, warm, duration)
    replay = replay_adapter.FrozenRuleReplay(pods, 1, [0.09], warm_ms=warm)
    replay_adapter.replay_stream(events, replay, duration, collector)
    return collector.cells()


def test_recovers_dense_cell_ou_noise_sim() -> None:
    sigma, theta = 0.30, 5000.0
    truth = sigma * math.sqrt(theta / (theta + 4000.0))
    runs = [_ou_run(91590 + i, sigma, theta, 100.0) for i in range(4)]
    rows = noise.aggregate(runs, ["a", "b", "c"], ["k"], np.random.default_rng(91599))  # type: ignore[arg-type]
    overall = rows[0]
    assert overall.scope == "all"
    assert overall.slow_noise_sd == pytest.approx(truth, rel=0.15)
