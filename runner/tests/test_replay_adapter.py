"""Parity of the replay adapter with EST-2's own path (P-M2.3a, `SIM`).

est2.py is imported read-only through the adapter (no bytecode written under sim/). A short
slice of EST-2's healthy runs (EST-2's seeds 75000+, shorter T) is driven twice: by
``est2.run_healthy`` and by the adapter fed from est2's own generator with the same seed.
Accusation counts must be identical.
"""

from __future__ import annotations

import math
import random
import subprocess
import sys
from typing import Any

import pytest
from graybench_runner import replay_adapter

EST2_SLICE = [
    # (seed, condition, R, T ms, warm ms): EST-2 seeds; T shortened so the test stays fast.
    (75000, "C0_iid", 5, 60_000.0, 10_000.0),
    (75120, "C2c_cellcorr_0.30", 5, 120_000.0, 10_000.0),
    (75160, "C3_podcorr_0.30", 5, 120_000.0, 10_000.0),
    (75180, "C3_podcorr_0.30", 10, 300_000.0, 30_000.0),
    (75240, "C4b_offset_0.30", 5, 90_000.0, 10_000.0),
]


@pytest.fixture(scope="module")
def est2() -> Any:
    return replay_adapter.frozen_module("est2")


def test_constants_equal_est2(est2: Any) -> None:
    c = replay_adapter.frozen_constants()
    assert c.tau_ms == est2.TAU
    assert c.tg2 == est2.TG2
    assert c.tick_ms == est2.TICK
    assert c.threshold == est2.LTH
    assert c.wmin == est2.WMIN
    assert (c.z, c.bad_ticks) == est2.RULES["frozen_z1.645_2t"]
    assert (c.z, c.bad_ticks, round(math.exp(c.threshold), 12)) == (1.645, 2, 1.5)


@pytest.mark.parametrize(("seed", "cond", "pods", "duration", "warm"), EST2_SLICE)
def test_identical_counts_to_est2(
    est2: Any, seed: int, cond: str, pods: int, duration: float, warm: float
) -> None:
    rows = est2.run_healthy((seed, cond, pods, duration, warm))
    expected = next(row for row in rows if row["rule"] == "frozen_z1.645_2t")
    condition = est2.COND[cond]
    rng = random.Random(seed)
    stream = est2.receipts(
        rng, pods, est2.speeds(pods), duration, condition, condition.get("perpod", 40.0)
    )
    policies = replay_adapter.frozen_module("gripsim2.policies")
    replay = replay_adapter.FrozenRuleReplay(pods, 6, policies.S2, warm_ms=warm)
    replay_adapter.replay_stream(stream, replay, duration)
    offset_cell = 1 * 6 + 2 if "offset" in condition else -1
    raw = sum(v for j, v in enumerate(replay.raw) if j != offset_cell)
    guarded = sum(v for j, v in enumerate(replay.guarded) if j != offset_cell)
    offset = replay.raw[offset_cell] if offset_cell >= 0 else 0
    assert (raw, guarded, offset) == (
        expected["acc_raw"],
        expected["acc_guarded"],
        expected["offset_cell_acc"],
    )
    if cond.startswith("C3"):
        assert guarded > 0, "the slice must exercise accusations"


def test_out_of_order_events_rejected() -> None:
    replay = replay_adapter.FrozenRuleReplay(3, 1, [0.1], warm_ms=0.0)
    with pytest.raises(ValueError, match="time order"):
        replay_adapter.replay_stream([(10.0, 0, 0, 0.0), (5.0, 1, 0, 0.0)], replay, 1000.0)


def test_import_writes_no_bytecode_under_sim() -> None:
    code = (
        "import sys; sys.path.insert(0, 'runner');"
        "from graybench_runner import replay_adapter as a;"
        "a.frozen_module('est2'); a.frozen_constants();"
        "assert sys.dont_write_bytecode is False"
    )
    before = _sim_files()
    subprocess.run([sys.executable, "-c", code], check=True, cwd=replay_adapter.ROOT)
    assert _sim_files() == before


def _sim_files() -> set[str]:
    return {str(p) for p in replay_adapter.SIM.rglob("*") if p.is_file()}
