"""The selftest generator equals est2's (P-M2.3a, `SIM`): same conditions, same streams per seed."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import pytest
from graybench_runner import replay, replay_adapter, replay_synth, runjoin


@pytest.fixture(scope="module")
def est2() -> Any:
    return replay_adapter.frozen_module("est2")


def test_conditions_equal_est2(est2: Any) -> None:
    assert replay_synth.COND == est2.COND


@pytest.mark.parametrize("cond", sorted(replay_synth.COND))
def test_stream_equals_est2(est2: Any, cond: str) -> None:
    pods, duration = (10, 20_000.0) if cond.startswith("C3") else (5, 40_000.0)
    condition = est2.COND[cond]
    perpod = condition.get("perpod", 40.0)
    seed = 75000 + sorted(replay_synth.COND).index(cond)  # an EST-2 seed
    expected = list(
        est2.receipts(random.Random(seed), pods, est2.speeds(pods), duration, condition, perpod)
    )
    ours = list(
        replay_synth.receipts(
            random.Random(seed), pods, replay_synth.speeds(pods), duration, condition, perpod
        )
    )
    assert [(t, b, k, r) for t, b, k, _, _, r in ours] == expected
    assert len(expected) > 100


def test_records_join_and_residuals(tmp_path: Path) -> None:
    rng = random.Random(75000)
    stream = list(replay_synth.receipts(rng, 5, replay_synth.speeds(5), 20_000.0, {}, 40.0))
    run = replay_synth.to_run(iter(stream), run_id="s", seed=75000, n_pods=5, window_s=(5.0, 20.0))
    assert run.counts == {"evidence": len(stream), "unmatched_request": 0}
    assert [e.t_done_us for e in run.evidence] == sorted(round(t * 1000) for t, *_ in stream)
    cal = replay_synth.frozen_calibration(5)
    events = replay.residual_events(run, cal)
    by_time = sorted(stream, key=lambda e: (round(e[0] * 1000), e[0]))
    worst = max(abs(ev[3] - raw[5]) for ev, raw in zip(events, by_time, strict=True))
    assert worst < 2e-3  # svc_us is an integer: S is rounded to 1 µs

    # The same records through real files (requests.jsonl.gz + receipts-<pod>.jsonl).
    directory = replay_synth.write_run_dir(
        iter(stream), tmp_path / "s", seed=75000, n_pods=5, window_s=(5.0, 20.0)
    )
    assert runjoin.load_run(directory) == run
