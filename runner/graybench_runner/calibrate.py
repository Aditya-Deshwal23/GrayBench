"""Healthy-baseline residual calibration for the AT-R03/AT-R04 replay (P-M2.3a).

Definition: architecture.md §6.1 (per class ``log S = a_k + b_k·log size`` by OLS with three rounds
of 3-MAD trimming, robust residual variance ``s²_k``, per-pod static offset ``α⁰_b``; from healthy
calibration runs only) and B0 prereg §13.7 (D-027), which fixes the estimators as "the quantities of
``model.py`` ``calibrate()``". That frozen function (``sim/frozen/gripsim2/model.py``) is followed
exactly:

- per class, four OLS fits of log S_ms on (1, log size); before fits 2–4 the class's points are
  trimmed to ``|r − median(r)| < 3·MAD`` with ``MAD = 1.4826·median|r − median(r)|`` over all of the
  class's points, where r are the residuals of the previous fit (three trimming rounds; ``a_k, b_k``
  = the fourth fit);
- ``s²_k = (1.25·MAD)²`` of the fourth fit's residuals (the frozen robust variance; for Gaussian
  noise of sd σ it is ``(1.25σ)²``);
- ``α⁰_b`` = the mean of pod b's fourth-fit residuals kept by a fourth trim, pooled over all
  classes.

Service time S is ``svc_us/1000`` in ms without a floor, as in the frozen ``calibrate()``; only
``svc_us ≤ 0`` (below the receipt's 1 µs resolution) is read as 1 µs before the log, and such
receipts are counted per class by ``graybench replay`` (D-044 task, user 2026-12-06).
``runner/tests/test_calibrate.py`` checks that :func:`fit` reproduces the stored frozen calibration
(``cal.pkl``) from the frozen calibration sample.

Fitting refuses every run that is not a B0 calibration-arm run (arm ``calibration``, seed
90200–90204; D-027).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from graybench_runner import runjoin

CALIBRATION_ARM = "calibration"
CALIBRATION_SEEDS = range(90200, 90205)
SVC_MIN_US = 1
TRIM_ROUNDS = 3
MAD_SCALE = 1.4826
TRIM_K = 3.0
S2_SCALE = 1.25


class CalibrationError(ValueError):
    """Calibration input is not allowed or not sufficient."""


@dataclass(frozen=True)
class Calibration:
    classes: tuple[str, ...]
    pods: tuple[str, ...]
    a: tuple[float, ...]
    b: tuple[float, ...]
    s2: tuple[float, ...]
    alpha0: tuple[float, ...]
    runs: tuple[str, ...] = ()

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Calibration:
        data = json.loads(text)
        return cls(**{key: tuple(value) for key, value in data.items()})


@dataclass(frozen=True)
class Fit:
    a: tuple[float, ...]
    b: tuple[float, ...]
    s2: tuple[float, ...]
    alpha0: tuple[float, ...]
    kept: tuple[int, ...]
    """Points kept by the final trim, per class."""


def fit(
    cls: Sequence[int] | NDArray[np.int64],
    pod: Sequence[int] | NDArray[np.int64],
    log_size: Sequence[float] | NDArray[np.float64],
    log_svc_ms: Sequence[float] | NDArray[np.float64],
    n_classes: int,
    n_pods: int,
) -> Fit:
    """Pure fit of (a_k, b_k, s²_k, α⁰_b) from per-request samples (frozen ``calibrate()``)."""
    k_arr = np.asarray(cls, dtype=np.int64)
    p_arr = np.asarray(pod, dtype=np.int64)
    x_all = np.asarray(log_size, dtype=np.float64)
    y_all = np.asarray(log_svc_ms, dtype=np.float64)
    if not len(k_arr) == len(p_arr) == len(x_all) == len(y_all):
        raise CalibrationError("sample arrays differ in length")
    a, b, s2, kept = [0.0] * n_classes, [0.0] * n_classes, [0.0] * n_classes, [0] * n_classes
    by_pod: list[list[NDArray[np.float64]]] = [[] for _ in range(n_pods)]
    for k in range(n_classes):
        mask = k_arr == k
        x, y, pods = x_all[mask], y_all[mask], p_arr[mask]
        if len(x) < 3 or np.ptp(x) == 0.0:
            raise CalibrationError(f"class {k}: needs ≥ 3 samples with varying size")
        design = np.vstack([np.ones_like(x), x]).T
        keep = np.ones(len(x), dtype=bool)
        coef = np.zeros(2)
        mad = 0.0
        for _ in range(TRIM_ROUNDS + 1):
            coef = np.linalg.lstsq(design[keep], y[keep], rcond=None)[0]
            r = y - design @ coef
            med = float(np.median(r))
            mad = MAD_SCALE * float(np.median(np.abs(r - med)))
            keep = np.abs(r - med) < TRIM_K * mad
        a[k], b[k] = float(coef[0]), float(coef[1])
        s2[k] = (S2_SCALE * mad) ** 2
        kept[k] = int(keep.sum())
        for i in range(n_pods):
            by_pod[i].append(r[(pods == i) & keep])
    alpha0 = []
    for i, parts in enumerate(by_pod):
        values = np.concatenate(parts) if parts else np.zeros(0)
        if len(values) == 0:
            raise CalibrationError(f"pod {i}: no kept calibration samples")
        alpha0.append(float(np.mean(values)))
    return Fit(tuple(a), tuple(b), tuple(s2), tuple(alpha0), tuple(kept))


def log_service_ms(svc_us: int) -> float:
    """log of the service time in ms; svc_us ≤ 0 is read as 1 µs (receipt resolution)."""
    return math.log(max(svc_us, SVC_MIN_US) / 1000.0)


def check_calibration_run(run: runjoin.RunData) -> None:
    if run.arm != CALIBRATION_ARM or run.seed not in CALIBRATION_SEEDS:
        raise CalibrationError(
            f"{run.run_id}: arm={run.arm!r} seed={run.seed} is not a B0 calibration run "
            f"(arm {CALIBRATION_ARM!r}, seeds "
            f"{CALIBRATION_SEEDS.start}–{CALIBRATION_SEEDS.stop - 1}); "
            "calibration is never fitted on test, A/A or H1 runs"
        )


def fit_runs(runs: Sequence[runjoin.RunData]) -> Calibration:
    """Fit on joined calibration runs only; classes and pods are ordered by name."""
    if not runs:
        raise CalibrationError("no calibration runs given")
    for run in runs:
        check_calibration_run(run)
    evidence = [e for run in runs for e in run.evidence]
    classes = tuple(sorted({e.cls for e in evidence}))
    pods = tuple(sorted({e.pod for e in evidence}))
    k_index = {name: i for i, name in enumerate(classes)}
    p_index = {name: i for i, name in enumerate(pods)}
    result = fit(
        [k_index[e.cls] for e in evidence],
        [p_index[e.pod] for e in evidence],
        [math.log(e.size) for e in evidence],
        [log_service_ms(e.svc_us) for e in evidence],
        len(classes),
        len(pods),
    )
    return Calibration(
        classes, pods, result.a, result.b, result.s2, result.alpha0, tuple(r.run_id for r in runs)
    )


def fit_run_dirs(run_dirs: Sequence[Path]) -> Calibration:
    """Thin loader: join each directory (refusing non-calibration runs first) and fit."""
    runs = []
    for directory in run_dirs:
        run = runjoin.load_run(directory)
        check_calibration_run(run)
        runs.append(run)
    return fit_runs(runs)
