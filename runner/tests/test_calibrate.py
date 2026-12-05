"""Calibration fit (P-M2.3a, `UNIT`): recovery, trimming, frozen parity, calibration-run rule."""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
import pytest
from graybench_runner import calibrate, replay, replay_adapter, runjoin
from numpy.typing import NDArray

from tests.test_runjoin import receipt, request, write_run

TRUE_A = (2.5, 3.5)
TRUE_B = (0.0, 0.5)
OFFSETS = (-0.10, 0.0, 0.05, 0.05)  # mean 0, so α⁰_b estimates them directly
SIGMA = 0.30


def synthetic(seed: int, n: int, outlier_p: float = 0.0) -> tuple[list[int], ...]:
    rng = np.random.default_rng(seed)
    cls = rng.integers(0, 2, n)
    pod = rng.integers(0, 4, n)
    log_size = rng.normal(0.0, 0.5, n)
    y = (
        np.take(TRUE_A, cls)
        + np.take(TRUE_B, cls) * log_size
        + np.take(OFFSETS, pod)
        + rng.normal(0.0, SIGMA, n)
    )
    outliers = rng.random(n) < outlier_p
    y = y + 3.0 * outliers
    return cls, pod, log_size, y, outliers


def test_recovers_known_parameters() -> None:
    cls, pod, log_size, y, _ = synthetic(91000 + 1, 40_000)
    result = calibrate.fit(cls, pod, log_size, y, 2, 4)
    assert result.a == pytest.approx(TRUE_A, abs=0.01)
    assert result.b == pytest.approx(TRUE_B, abs=0.01)
    # Frozen robust variance: (1.25·MAD)², MAD ≈ sd of the class-fit residual (noise + pod offsets).
    expected_s2 = (1.25**2) * (SIGMA**2 + float(np.var(OFFSETS)))
    assert result.s2 == pytest.approx((expected_s2, expected_s2), rel=0.04)
    assert result.alpha0 == pytest.approx(OFFSETS, abs=0.01)


def test_trimming_removes_injected_outliers() -> None:
    cls, pod, log_size, y, outliers = synthetic(91000 + 2, 40_000, outlier_p=0.05)
    result = calibrate.fit(cls, pod, log_size, y, 2, 4)
    assert result.a == pytest.approx(TRUE_A, abs=0.02)
    assert result.alpha0 == pytest.approx(OFFSETS, abs=0.02)
    assert sum(result.kept) <= len(y) - int(outliers.sum())
    naive = np.linalg.lstsq(np.vstack([np.ones(len(y)), log_size]).T[cls == 0], y[cls == 0])[0]
    assert naive[0] - TRUE_A[0] > 0.1  # untrimmed OLS is pulled up by the outliers


def test_reproduces_the_frozen_calibration() -> None:
    """The frozen sample of model.calibrate(seed=11, n=6000), regenerated here (cited, read-only),
    must give the stored cal.pkl values (policies.A, B, S2, AL0)."""
    model = replay_adapter.frozen_module("gripsim2.model")
    policies = replay_adapter.frozen_module("gripsim2.policies")
    rng = random.Random(11)
    cls, pod, xs, ys = [], [], [], []
    for k in range(model.K):
        for _ in range(6000):
            i = rng.randrange(model.R_DEF)
            x = rng.lognormvariate(0, model.SIZE_SIG)
            cls.append(k)
            pod.append(i)
            xs.append(math.log(x))
            svc_ms = model.base_ms(k, x) * model.SPEED[i] * model.noise(rng, k)
            assert svc_ms >= calibrate.FROZEN_FLOOR_MS  # so the floored transform equals log()
            ys.append(calibrate.floored_log_ms(svc_ms))
    result = calibrate.fit(cls, pod, xs, ys, model.K, model.R_DEF)
    assert result.a == pytest.approx(policies.A, abs=1e-9)
    assert result.b == pytest.approx(policies.B, abs=1e-9)
    assert result.s2 == pytest.approx(policies.S2, abs=1e-9)
    assert result.alpha0 == pytest.approx(policies.AL0[: model.R_DEF], abs=1e-9)


def _run(tmp_path: Path, name: str, arm: str, seed: int) -> Path:
    rng = random.Random(seed)
    requests, receipts = [], []
    for i in range(400):
        lid = f"{seed}-{i}"
        cls = "read" if i % 2 else "list"
        size = rng.lognormvariate(0, 0.5)
        requests.append(request(lid, 10_000 + i, cls=cls, size=size))
        row = receipt(lid, f"pod{i % 3}", i, cls=cls)
        row["svc_us"] = int(1000 * math.exp(2.0 + 0.5 * math.log(size) + rng.gauss(0, 0.2)))
        receipts.append(row)
    return write_run(tmp_path / name, requests, {"receipts-x.jsonl": receipts}, arm=arm, seed=seed)


def test_fits_only_calibration_runs(tmp_path: Path) -> None:
    good = [_run(tmp_path, f"cal-{s}", "calibration", s) for s in (90200, 90204)]
    result = calibrate.fit_run_dirs(good)
    assert result.classes == ("list", "read")
    assert result.pods == ("pod0", "pod1", "pod2")
    assert result.runs == ("cal-90200", "cal-90204")
    assert calibrate.Calibration.from_json(result.to_json()) == result
    for arm, seed in (("aa_a", 90100), ("calibration", 90100), ("baseline", 90200)):
        bad = _run(tmp_path, f"{arm}-{seed}", arm, seed)
        with pytest.raises(calibrate.CalibrationError, match="not a B0 calibration run"):
            calibrate.fit_run_dirs([*good, bad])
    with pytest.raises(calibrate.CalibrationError, match="no calibration runs"):
        calibrate.fit_runs([])
    assert isinstance(runjoin.load_run(good[0]), runjoin.RunData)


def test_service_time_uses_the_frozen_floor_and_a_resolution_guard() -> None:
    assert calibrate.FROZEN_FLOOR_MS == 0.5  # architecture §6.2
    assert calibrate.log_service_ms(300) == math.log(0.5)  # below 0.5 ms: floored, as the rule
    assert calibrate.log_service_ms(1234) == math.log(1.234)
    assert calibrate.log_service_ms(0) == calibrate.log_service_ms(-5) == math.log(0.5)


def _kept(
    cls: NDArray[np.int64], log_size: NDArray[np.float64], y: NDArray[np.float64]
) -> NDArray[np.bool_]:
    """The final-trim mask of calibrate.fit, recomputed per class (test helper)."""
    kept = np.zeros(len(y), dtype=bool)
    for k in np.unique(cls):
        idx = np.flatnonzero(cls == k)
        design = np.vstack([np.ones(len(idx)), log_size[idx]]).T
        keep = np.ones(len(idx), dtype=bool)
        for _ in range(calibrate.TRIM_ROUNDS + 1):
            coef = np.linalg.lstsq(design[keep], y[idx][keep], rcond=None)[0]
            r = y[idx] - design @ coef
            med = float(np.median(r))
            mad = calibrate.MAD_SCALE * float(np.median(np.abs(r - med)))
            keep = np.abs(r - med) < calibrate.TRIM_K * mad
        kept[idx] = keep
    return kept


@pytest.mark.parametrize(("read_base_ms", "check_all_points"), [(0.7, True), (0.55, False)])
def test_calibration_and_replay_residuals_share_the_floored_transform(
    read_base_ms: float, check_all_points: bool
) -> None:
    """Many read service times below 0.5 ms (≈ 21 % and ≈ 41 %): after fitting on the shared
    transform, replay residuals have mean ≈ 0 per class; an unfloored fit biases read upwards."""
    rng = np.random.default_rng(91000 + 3)
    n = 40_000
    cls = rng.integers(0, 2, n)
    pod = rng.integers(0, 4, n)
    log_size = rng.normal(0.0, 0.5, n)
    log_ms = (
        np.take((math.log(read_base_ms), math.log(30.0)), cls)
        + np.take((0.3, 0.5), cls) * log_size
        + np.take((-0.05, 0.0, 0.02, 0.03), pod)
        + rng.normal(0.0, 0.4, n)
    )
    svc_us = np.round(np.exp(log_ms) * 1000).astype(np.int64)
    assert np.mean(svc_us[cls == 0] < 500) > 0.2

    def replay_means(y: NDArray[np.float64]) -> tuple[list[float], list[float]]:
        f = calibrate.fit(cls, pod, log_size, y, 2, 4)
        cal = calibrate.Calibration(
            ("read", "list"), ("p0", "p1", "p2", "p3"), f.a, f.b, f.s2, f.alpha0
        )
        r = np.array(
            [
                replay.residual(int(u), math.exp(x), cal, int(b), int(k))
                for u, x, b, k in zip(svc_us, log_size, pod, cls, strict=True)
            ]
        )
        kept = _kept(cls, log_size, y)
        return (
            [float(np.mean(r[cls == k])) for k in (0, 1)],
            [float(np.mean(r[(cls == k) & kept])) for k in (0, 1)],
        )

    floored = np.array([calibrate.log_service_ms(int(u)) for u in svc_us])
    all_points, kept_points = replay_means(floored)
    assert max(abs(m) for m in kept_points) <= 0.01
    if check_all_points:
        assert max(abs(m) for m in all_points) <= 0.01
    unfloored = np.log(np.maximum(svc_us, 1) / 1000.0)
    all_unfloored, kept_unfloored = replay_means(unfloored)
    assert kept_unfloored[0] > 0.04  # the inconsistency this test guards against
    assert all_unfloored[0] > all_points[0] + 0.04
