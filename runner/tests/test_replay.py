"""graybench replay (P-M2.3a, `UNIT`): residuals, loadgen-clock order, outputs, determinism."""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

import pytest
from graybench_runner import calibrate, cli, noise, noise_v2, replay, runjoin

from tests.test_runjoin import receipt, request, write_run

PODS = ("pod-a", "pod-b", "pod-c", "pod-d", "pod-e")
CLASSES = {"list": (3.5, 0.5), "read": (2.5, 0.0), "search": (4.2, 0.3)}


def synth_run(
    tmp: Path, name: str, arm: str, seed: int, slow: tuple[str, str, float] | None = None
) -> Path:
    """A healthy run on the real record schemas: 5 pods × 3 classes, 60 req/s for 40 s."""
    rng = random.Random(seed)
    requests, receipts = [], {f"receipts-{p}.jsonl": [] for p in PODS}
    t_us = 2_000
    for i in range(2400):
        t_us += int(rng.expovariate(60.0) * 1e6) + 1
        cls = rng.choice(sorted(CLASSES))
        pod = rng.choice(PODS)
        size = rng.lognormvariate(0.0, 0.5)
        a, b = CLASSES[cls]
        log_ms = a + b * math.log(size) + rng.gauss(0.0, 0.25)
        if slow and (pod, cls) == slow[:2]:
            log_ms += math.log(slow[2])
        lid = f"{seed}-{i}"
        requests.append(request(lid, t_us, cls=cls, size=size))
        row = receipt(lid, pod, 10**9 - i, cls=cls)  # pod clock runs backwards: must not matter
        row["svc_us"] = int(round(1000 * math.exp(log_ms)))
        receipts[f"receipts-{pod}.jsonl"].append(row)
    requests.append(request(f"{seed}-orphan", t_us + 5, cls="read"))  # no receipt
    directory = write_run(tmp / name, requests, receipts, arm=arm, seed=seed)
    summary = {"t0_us": 2_000, "measured_window": {"start_s": 10.0, "end_s": 40.0}}
    (directory / "loadgen_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return directory


@pytest.fixture(scope="module")
def dirs(tmp_path_factory: pytest.TempPathFactory) -> tuple[list[Path], list[Path]]:
    tmp = tmp_path_factory.mktemp("replay")
    cal = [synth_run(tmp, f"cal-{s}", "calibration", s) for s in (90200, 90201)]
    runs = [
        synth_run(tmp, "aa-90100", "aa_a", 90100),
        synth_run(tmp, "aa-90101", "aa_b", 90101, slow=("pod-b", "list", 4.0)),
    ]
    return cal, runs


def test_poisson_interval_matches_est2() -> None:
    lo, hi = replay.poisson_interval(0, 380.0)
    assert (lo, hi) == (0.0, pytest.approx(0.009707577510826145, rel=1e-12))
    lo, hi = replay.poisson_interval(1735, 380.0)  # EST-2 C2c frozen rule
    assert (lo, hi) == (
        pytest.approx(4.353453191116127, rel=1e-12),
        pytest.approx(4.785804051734851, rel=1e-12),
    )


def test_residual_events_follow_the_loadgen_clock(dirs: tuple[list[Path], list[Path]]) -> None:
    cal = calibrate.fit_run_dirs(dirs[0])
    run = runjoin.load_run(dirs[1][0])
    events = replay.residual_events(run, cal)
    times = [t for t, *_ in events]
    assert times == sorted(times)
    assert times[0] == (run.evidence[0].t_done_us - run.t0_us) / 1000.0
    first = run.evidence[0]
    b, k = cal.pods.index(first.pod), cal.classes.index(first.cls)
    assert events[0][3] == replay.residual(first.svc_us, first.size, cal, b, k)
    assert all(-1.2 <= r <= 2.5 for *_, r in events)


def test_slow_cell_is_accused_and_outputs_are_sorted(
    dirs: tuple[list[Path], list[Path]], tmp_path: Path
) -> None:
    cal_dirs, runs = dirs
    replay.run_replay(runs, cal_dirs, tmp_path, 91599)
    rows = list(csv.DictReader((tmp_path / replay.CSV_NAME).open(encoding="utf-8")))
    assert [(r["pod"], r["class"]) for r in rows] == sorted((p, c) for p in PODS for c in CLASSES)
    accused = {(r["pod"], r["class"]): int(r["accusations"]) for r in rows}
    assert accused[("pod-b", "list")] > 0
    assert sum(v for cell, v in accused.items() if cell != ("pod-b", "list")) == 0
    summary = json.loads((tmp_path / replay.SUMMARY_NAME).read_text(encoding="utf-8"))
    assert summary["accusations"] == accused[("pod-b", "list")]
    assert summary["healthy_cell_hours"] == pytest.approx(2 * 15 * 30 / 3600)
    for item in summary["runs"]:
        assert item["join_counts"]["unmatched_request"] == 1
        assert item["join_counts"]["evidence"] == 2400


def test_outputs_are_byte_identical_across_runs(
    dirs: tuple[list[Path], list[Path]], tmp_path: Path
) -> None:
    cal_dirs, runs = dirs
    args = ["replay", *map(str, runs), "--calibration-runs", *map(str, cal_dirs)]
    args += ["--bootstrap-seed", "91599", "--out"]
    assert cli.main([*args, str(tmp_path / "one")]) == 0
    assert cli.main([*args, str(tmp_path / "two")]) == 0
    names = sorted(p.name for p in (tmp_path / "one").iterdir())
    expected = [replay.CSV_NAME, replay.SUMMARY_NAME, replay.CALIBRATION_NAME, noise.CSV_NAME]
    expected.append(noise_v2.CSV_NAME)  # AT-R03 v2 (D-059) beside v1
    assert names == sorted(expected)
    for name in names:
        assert (tmp_path / "one" / name).read_bytes() == (tmp_path / "two" / name).read_bytes()


def test_refusals(dirs: tuple[list[Path], list[Path]], tmp_path: Path) -> None:
    cal_dirs, runs = dirs
    cal = calibrate.fit_run_dirs(cal_dirs)
    with pytest.raises(replay.ReplayError, match="never replayed"):
        replay.replay_run(runjoin.load_run(cal_dirs[0]), cal)
    other = calibrate.Calibration(
        cal.classes, cal.pods[:4], cal.a, cal.b, cal.s2, cal.alpha0[:4], cal.runs
    )
    with pytest.raises(replay.ReplayError, match="not in the calibration"):
        replay.replay_run(runjoin.load_run(runs[0]), other)
    with pytest.raises(calibrate.CalibrationError):
        replay.run_replay(runs, runs, tmp_path, 91599)
    assert cli.main(["replay", str(runs[0])]) == cli.ERROR_EXIT


def test_floor_and_nonpositive_counts(tmp_path: Path) -> None:
    requests = [request(f"x-{i}", 1000 + i) for i in range(4)]
    receipts = [receipt(f"x-{i}", "pod-a", i) for i in range(4)]
    for row, svc in zip(receipts, (0, 300, 499, 2000), strict=True):
        row["svc_us"] = svc
    run = runjoin.load_run(write_run(tmp_path / "r", requests, {"receipts-a.jsonl": receipts}))
    assert replay.svc_counts(run) == ({"read": 1}, {"read": 3})
    cal = calibrate.Calibration(("read",), ("pod-a",), (0.0,), (0.0,), (0.1,), (0.0,))
    # The replay residual keeps the frozen rule's 0.5 ms floor (architecture §6.2).
    assert replay.residual(300, 1.0, cal, 0, 0) == math.log(0.5)
    assert replay.residual(0, 1.0, cal, 0, 0) == math.log(0.5)
    assert replay.residual(2000, 1.0, cal, 0, 0) == math.log(2.0)
    result = replay.RunReplay("r", [0.0], [0], [0], 4, {}, *replay.svc_counts(run))
    report = replay.summary([result], cal, 91599, {"read": 2})
    assert report["svc_us_nonpositive_by_class"] == {
        "calibration": {"read": 2},
        "replay": {"read": 1},
    }
    assert report["svc_below_frozen_0_5ms_floor_by_class"] == {"read": 3}
