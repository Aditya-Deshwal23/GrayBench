"""The selftest uses EST-2's own seeds (P-M2.3a): its job list equals stored est2_healthy.csv."""

from __future__ import annotations

import csv

from graybench_runner import replay_adapter, replay_selftest, replay_synth


def test_est2_job_list_equals_the_stored_runs() -> None:
    path = replay_adapter.SIM / "audit6" / "results" / "est2_healthy.csv"
    with path.open(encoding="utf-8") as source:
        stored = {
            (int(r["seed"]), r["cond"], int(r["R"]))
            for r in csv.DictReader(source)
            if r["rule"] == "frozen_z1.645_2t"
        }
    jobs = replay_selftest.est2_jobs(list(replay_synth.COND))
    assert len(jobs) == len(stored) == 418
    assert set(jobs) == stored
    gating = replay_selftest.est2_jobs(list(replay_selftest.GATING))
    assert len(gating) == 3 * 38 and set(gating) <= stored


def test_selftest_seed_blocks_are_registered_and_disjoint() -> None:
    noise_seeds = range(replay_selftest.NOISE_SEED0, replay_selftest.NOISE_SEED0 + 80)
    cal_seeds = range(
        replay_selftest.CAL_SEED0, replay_selftest.CAL_SEED0 + replay_selftest.CAL_RUNS
    )
    used = [*noise_seeds, *cal_seeds, replay_selftest.BOOTSTRAP_SEED]
    assert len(set(used)) == len(used)
    assert all(91500 <= seed <= 91599 for seed in used)
    assert len(replay_selftest.SIGMAS) * len(replay_selftest.THETAS_MS) * 10 == 80
