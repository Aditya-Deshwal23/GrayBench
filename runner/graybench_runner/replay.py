"""Frozen-rule replay of healthy receipt streams: false accusations per healthy cell-hour (AT-R04).

P-M2.3a (action plan P0-3; R-009; refinement report §3 A-2). Steps per run:

1. join receipts to loadgen records by ``lid`` (:mod:`graybench_runner.runjoin`; unmatched records
   are counted and reported, never dropped silently);
2. place each event on the loadgen clock, ``t = (t_done_us − t0_us)/1000`` ms (one clock domain;
   A3, D-038);
3. residual ``r = clip(log max(svc_us/1000, 0.5) − (a_k + b_k·log size) − α⁰_b, −1.2, 2.5)`` with
   the calibration fitted on B0 calibration runs only (:mod:`graybench_runner.calibrate`); the
   0.5 ms floor is the frozen rule's own (architecture §6.2, brief §C2 step 6, ``c3cg2.on_finish``)
   and stays; svc_us ≤ 0 is read as 1 µs first; both are counted per class in ``summary.json``.
   The transform is :func:`graybench_runner.calibrate.log_service_ms`, the same one the
   calibration is fitted on (P-M3 Phase 0a);
4. feed the frozen estimator and the frozen accusation rule (:mod:`graybench_runner.replay_adapter`,
   the est2 loop): evidence from loadgen T0, ticks every 500 ms, accusations counted inside the
   loadgen measured window only.

Cells are pod × class of the calibration; a cell's healthy cell-hours are the measured window of
each run in which the cell has evidence. An accusation is the frozen rule's (lb > ln 1.5 on 2
consecutive fresh ticks, shared-failure guard ``accused_k < ceil(R/2)``); ``accusations_unguarded``
drops the guard. Interval: exact Poisson 95 %, ``[χ²(0.025; 2x)/2, χ²(0.975; 2x+2)/2] / cell-hours``
(as ``sim/audit6/analyze_est2.py``).
"""

from __future__ import annotations

import csv
import io
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.stats import chi2  # type: ignore[import-untyped]

from graybench_runner import calibrate, noise, noise_v2, replay_adapter, runjoin

CLIP_LOW, CLIP_HIGH = -1.2, 2.5
CSV_NAME = "replay_false_accusations.csv"
SUMMARY_NAME = "summary.json"
CALIBRATION_NAME = "calibration.json"
CSV_FIELDS = (
    "pod",
    "class",
    "healthy_cell_hours",
    "accusations",
    "rate_per_cell_hour",
    "lo95",
    "hi95",
    "accusations_unguarded",
)


class ReplayError(ValueError):
    """Replay inputs are inconsistent with the calibration or not allowed."""


@dataclass
class RunReplay:
    run_id: str
    cell_hours: list[float]
    guarded: list[int]
    raw: list[int]
    events: int
    counts: dict[str, int] = field(default_factory=dict)
    svc_nonpositive: dict[str, int] = field(default_factory=dict)
    svc_below_floor: dict[str, int] = field(default_factory=dict)


TickHook = replay_adapter.TickHook


def poisson_interval(events: int, exposure: float) -> tuple[float, float]:
    """Exact 95 % Poisson interval for a rate (events / exposure)."""
    if exposure <= 0:
        return math.nan, math.nan
    lo = 0.0 if events == 0 else float(chi2.ppf(0.025, 2 * events)) / 2
    hi = float(chi2.ppf(0.975, 2 * (events + 1))) / 2
    return lo / exposure, hi / exposure


def residual(svc_us: int, size: float, cal: calibrate.Calibration, pod: int, cls: int) -> float:
    r = (
        calibrate.log_service_ms(svc_us)
        - (cal.a[cls] + cal.b[cls] * math.log(size))
        - cal.alpha0[pod]
    )
    return CLIP_LOW if r < CLIP_LOW else (CLIP_HIGH if r > CLIP_HIGH else r)


def residual_events(run: runjoin.RunData, cal: calibrate.Calibration) -> list[replay_adapter.Event]:
    """(t ms on the loadgen clock from T0, pod index, class index, residual), in loadgen order."""
    pods = {name: i for i, name in enumerate(cal.pods)}
    classes = {name: i for i, name in enumerate(cal.classes)}
    missing_pods = sorted({e.pod for e in run.evidence} - pods.keys())
    missing_classes = sorted({e.cls for e in run.evidence} - classes.keys())
    if missing_pods or missing_classes:
        raise ReplayError(
            f"{run.run_id}: not in the calibration: pods {missing_pods}, classes {missing_classes}"
        )
    out: list[replay_adapter.Event] = []
    for e in run.evidence:
        b, k = pods[e.pod], classes[e.cls]
        t_ms = (e.t_done_us - run.t0_us) / 1000.0
        out.append((t_ms, b, k, residual(e.svc_us, e.size, cal, b, k)))
    return out


def svc_counts(run: runjoin.RunData) -> tuple[dict[str, int], dict[str, int]]:
    """Per class: receipts with svc_us ≤ 0, and receipts below the frozen 0.5 ms residual floor."""
    nonpositive: dict[str, int] = {}
    below: dict[str, int] = {}
    for e in run.evidence:
        if e.svc_us <= 0:
            nonpositive[e.cls] = nonpositive.get(e.cls, 0) + 1
        if e.svc_us < calibrate.FROZEN_FLOOR_MS * 1000:
            below[e.cls] = below.get(e.cls, 0) + 1
    return dict(sorted(nonpositive.items())), dict(sorted(below.items()))


def replay_run(
    run: runjoin.RunData,
    cal: calibrate.Calibration,
    on_tick: Callable[[float, list[float], list[float]], None] | None = None,
    on_event: Callable[[float, int, int, float], None] | None = None,
) -> RunReplay:
    if run.arm == calibrate.CALIBRATION_ARM:
        raise ReplayError(f"{run.run_id}: calibration runs are fitted, never replayed")
    events = residual_events(run, cal)
    n_pods, n_classes = len(cal.pods), len(cal.classes)
    replay = replay_adapter.FrozenRuleReplay(
        n_pods, n_classes, cal.s2, warm_ms=run.window_start_s * 1000.0
    )
    replay_adapter.replay_stream(events, replay, run.window_end_s * 1000.0, on_tick, on_event)
    hours = (run.window_end_s - run.window_start_s) / 3600.0
    seen = {b * n_classes + k for _, b, k, _ in events}
    return RunReplay(
        run_id=run.run_id,
        cell_hours=[hours if j in seen else 0.0 for j in range(n_pods * n_classes)],
        guarded=list(replay.guarded),
        raw=list(replay.raw),
        events=len(events),
        counts=dict(run.counts),
        svc_nonpositive=svc_counts(run)[0],
        svc_below_floor=svc_counts(run)[1],
    )


def _fmt(value: float) -> str:
    return "nan" if math.isnan(value) else f"{value:.6f}"


def accusation_table(results: Sequence[RunReplay], cal: calibrate.Calibration) -> str:
    """replay_false_accusations.csv: one row per cell, sorted by (pod, class)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    rows = []
    for b, pod in enumerate(cal.pods):
        for k, cls in enumerate(cal.classes):
            j = b * len(cal.classes) + k
            hours = sum(r.cell_hours[j] for r in results)
            x = sum(r.guarded[j] for r in results)
            lo, hi = poisson_interval(x, hours)
            rate = x / hours if hours > 0 else math.nan
            raw = sum(r.raw[j] for r in results)
            rows.append((pod, cls, _fmt(hours), x, _fmt(rate), _fmt(lo), _fmt(hi), raw))
    writer.writerows(sorted(rows))
    return buffer.getvalue()


def _sum_by_class(parts: Sequence[dict[str, int]]) -> dict[str, int]:
    total: dict[str, int] = {}
    for part in parts:
        for cls, n in part.items():
            total[cls] = total.get(cls, 0) + n
    return dict(sorted(total.items()))


def summary(
    results: Sequence[RunReplay],
    cal: calibrate.Calibration,
    bootstrap_seed: int | None = None,
    calibration_nonpositive: dict[str, int] | None = None,
) -> dict[str, object]:
    hours = sum(sum(r.cell_hours) for r in results)
    x = sum(sum(r.guarded) for r in results)
    lo, hi = poisson_interval(x, hours)
    return {
        "method": (
            "frozen C3-CG2 rule via the est2 loop (z 1.645, ln 1.5, 2 fresh ticks, guard "
            "accused_k < ceil(R/2)); exact Poisson 95 % interval via chi2"
        ),
        "evidence_level": "as labelled by the caller (SIM for --selftest)",
        "calibration_runs": list(cal.runs),
        "runs": [
            {"run_id": r.run_id, "events": r.events, "join_counts": r.counts}
            for r in sorted(results, key=lambda r: r.run_id)
        ],
        "healthy_cell_hours": round(hours, 9),
        "accusations": x,
        "accusations_unguarded": sum(sum(r.raw) for r in results),
        "rate_per_cell_hour": round(x / hours, 9) if hours > 0 else None,
        "rate_lo95": round(lo, 9) if hours > 0 else None,
        "rate_hi95": round(hi, 9) if hours > 0 else None,
        "at_r04_threshold_per_cell_hour": 0.02,
        "slow_noise": "slow_noise.csv (AT-R03, D-044; threshold 0.10 per class and per pod)",
        "slow_noise_v2": (
            "slow_noise_v2.csv (AT-R03 v2, D-059; all runs = one deployment; threshold 0.10 per "
            "class and per pod)"
        ),
        "svc_us_nonpositive_by_class": {
            "calibration": calibration_nonpositive or {},
            "replay": _sum_by_class([r.svc_nonpositive for r in results]),
        },
        "svc_below_frozen_0_5ms_floor_by_class": _sum_by_class(
            [r.svc_below_floor for r in results]
        ),
        "bootstrap_seed": bootstrap_seed,
    }


def write_outputs(
    out_dir: Path,
    results: Sequence[RunReplay],
    cal: calibrate.Calibration,
    extra: dict[str, str] | None = None,
    bootstrap_seed: int | None = None,
    calibration_nonpositive: dict[str, int] | None = None,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = summary(results, cal, bootstrap_seed, calibration_nonpositive)
    files = {
        CSV_NAME: accusation_table(results, cal),
        SUMMARY_NAME: json.dumps(report, indent=2, sort_keys=True) + "\n",
        CALIBRATION_NAME: cal.to_json(),
        **(extra or {}),
    }
    paths = []
    for name, text in sorted(files.items()):
        path = out_dir / name
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    return paths


def replay_with_collector(
    run: runjoin.RunData, cal: calibrate.Calibration
) -> tuple[RunReplay, noise.NoiseCollector]:
    """One pass: accusations (AT-R04) and the slow-noise collector (AT-R03 v1 and v2 inputs)."""
    constants = replay_adapter.frozen_constants()
    collector = noise.NoiseCollector(
        len(cal.pods),
        len(cal.classes),
        constants.tau_ms,
        constants.wmin,
        run.window_start_s * 1000.0,
        run.window_end_s * 1000.0,
    )
    result = replay_run(run, cal, collector.on_tick, collector.on_event)
    return result, collector


def replay_with_noise(
    run: runjoin.RunData, cal: calibrate.Calibration
) -> tuple[RunReplay, list[noise.CellNoise | None]]:
    """One pass: accusations (AT-R04) and the D-044 slow-noise statistics (AT-R03 v1)."""
    result, collector = replay_with_collector(run, cal)
    return result, collector.cells()


def run_replay(
    run_dirs: Sequence[Path], calibration_dirs: Sequence[Path], out_dir: Path, bootstrap_seed: int
) -> list[Path]:
    """``graybench replay``: fit on calibration runs, replay the healthy runs, write the outputs.

    ``slow_noise.csv`` is AT-R03 v1 (D-044, for comparison); ``slow_noise_v2.csv`` is AT-R03 v2
    (D-059), which treats ``run_dirs`` as the A/A runs of ONE deployment (same svc pods, no restart
    between them): the caller passes exactly those runs.
    """
    calibration_runs = []
    for directory in calibration_dirs:
        run = runjoin.load_run(directory)
        calibrate.check_calibration_run(run)
        calibration_runs.append(run)
    cal = calibrate.fit_runs(calibration_runs)
    cal_nonpositive = _sum_by_class([svc_counts(run)[0] for run in calibration_runs])
    results, cells, cells_v2 = [], [], []
    for directory in sorted(run_dirs):
        result, collector = replay_with_collector(runjoin.load_run(directory), cal)
        results.append(result)
        cells.append(collector.cells())
        cells_v2.append(noise_v2.run_cells(collector))
    rows = noise.aggregate(cells, cal.pods, cal.classes, np.random.default_rng(bootstrap_seed))
    rows_v2 = noise_v2.aggregate(cells_v2, cal.pods, cal.classes)
    extra = {noise.CSV_NAME: noise.table(rows), noise_v2.CSV_NAME: noise_v2.table(rows_v2)}
    return write_outputs(out_dir, results, cal, extra, bootstrap_seed, cal_nonpositive)
