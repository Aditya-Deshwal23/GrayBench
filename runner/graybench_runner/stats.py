"""Pure statistical helpers ported from the frozen PREREG5 analysis."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats as scipy_stats  # type: ignore[import-untyped]

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class TInterval:
    mean: float
    lower: float
    upper: float
    sd: float
    n: int


@dataclass(frozen=True)
class PairedLogRatio:
    mean_pct: float
    lower_pct: float
    upper_pct: float
    wins: int
    n: int
    mean_log: float
    sd_log: float
    p_two_sided: float
    cohen_dz: float


@dataclass(frozen=True)
class ConfirmatorySeedCount:
    n_power: float
    n: int


@dataclass(frozen=True)
class RegretEstimate:
    value: float
    lower: float
    upper: float
    worst_scenario: str


def _vector(values: ArrayLike, name: str) -> FloatArray:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    return array


def mean_t_interval(values: ArrayLike, confidence_level: float = 0.95) -> TInterval:
    """Return a sample mean and two-sided Student-t interval (df = n - 1)."""
    sample = _vector(values, "values")
    if sample.size < 2:
        raise ValueError("a confidence interval needs at least 2 values")
    if not np.all(np.isfinite(sample)):
        raise ValueError("values must be finite")
    if not math.isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be in (0, 1)")
    n = int(sample.size)
    mean = float(sample.mean())
    sd = float(sample.std(ddof=1))
    half_width = float(scipy_stats.t.ppf(0.5 + confidence_level / 2.0, n - 1)) * (sd / math.sqrt(n))
    return TInterval(mean, mean - half_width, mean + half_width, sd, n)


def paired_log_ratio(
    numerator: ArrayLike,
    denominator: ArrayLike,
    confidence_level: float = 0.95,
) -> PairedLogRatio | None:
    """Compare paired positive values on the log scale, back-transforming the t interval to %."""
    a = _vector(numerator, "numerator")
    b = _vector(denominator, "denominator")
    if a.size != b.size:
        raise ValueError("paired inputs must have equal lengths")
    if not math.isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be in (0, 1)")
    valid = (a > 0) & (b > 0) & np.isfinite(a) & np.isfinite(b)
    log_ratios = np.log(a[valid] / b[valid])
    n = int(log_ratios.size)
    if n < 3:
        return None
    interval = mean_t_interval(log_ratios, confidence_level)
    standard_error = interval.sd / math.sqrt(n)
    t_statistic = interval.mean / standard_error if interval.sd > 0 else 0.0
    p_value = float(2.0 * scipy_stats.t.sf(abs(t_statistic), n - 1))
    cohen_dz = interval.mean / interval.sd if interval.sd > 0 else 0.0
    return PairedLogRatio(
        mean_pct=100.0 * (math.exp(interval.mean) - 1.0),
        lower_pct=100.0 * (math.exp(interval.lower) - 1.0),
        upper_pct=100.0 * (math.exp(interval.upper) - 1.0),
        wins=int(np.count_nonzero(log_ratios < 0)),
        n=n,
        mean_log=interval.mean,
        sd_log=interval.sd,
        p_two_sided=p_value,
        cohen_dz=cohen_dz,
    )


def noninferiority_p(result: PairedLogRatio, margin_pct: float = 5.0) -> float:
    """One-sided t p-value for H0: true log change is at least the percentage margin."""
    if not math.isfinite(margin_pct) or margin_pct <= -100:
        raise ValueError("margin_pct must be finite and greater than -100")
    margin_log = math.log(1.0 + margin_pct / 100.0)
    standard_error = result.sd_log / math.sqrt(result.n)
    if standard_error > 0:
        return float(
            scipy_stats.t.cdf(
                (result.mean_log - margin_log) / standard_error,
                result.n - 1,
            )
        )
    return 0.0 if result.mean_log < margin_log else 1.0


def holm_bonferroni(p_values: Sequence[float]) -> tuple[float, ...]:
    """Return Holm-Bonferroni adjusted p-values in their input order."""
    p = np.asarray(p_values, dtype=np.float64)
    if p.ndim != 1 or not np.all(np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError("p_values must be a one-dimensional sequence in [0, 1]")
    adjusted = np.empty(p.size, dtype=np.float64)
    running = 0.0
    for rank, index in enumerate(np.argsort(p)):
        running = max(running, (int(p.size) - rank) * float(p[index]))
        adjusted[index] = min(1.0, running)
    return tuple(float(value) for value in adjusted)


def worst_case_regret_bootstrap(
    samples: Mapping[str, ArrayLike],
    arms: Sequence[str],
    scenarios: Sequence[str],
    *,
    rng: np.random.Generator,
    resamples: int = 2_000,
) -> dict[str, RegretEstimate]:
    """Compute max regret and percentile intervals with shared seed draws per resample."""
    if not arms or len(set(arms)) != len(arms):
        raise ValueError("arms must be non-empty and unique")
    if not scenarios or len(set(scenarios)) != len(scenarios):
        raise ValueError("scenarios must be non-empty and unique")
    if resamples < 1:
        raise ValueError("resamples must be positive")

    arrays: list[FloatArray] = []
    n_seeds: int | None = None
    for scenario in scenarios:
        if scenario not in samples:
            raise ValueError(f"missing samples for scenario {scenario!r}")
        values = np.asarray(samples[scenario], dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != len(arms):
            raise ValueError(f"samples for {scenario!r} must have shape (seeds, arms)")
        if n_seeds is None:
            n_seeds = int(values.shape[0])
        elif values.shape[0] != n_seeds:
            raise ValueError("each scenario must have the same paired seed rows")
        if values.shape[0] == 0 or not np.all(np.isfinite(values)) or np.any(values <= 0):
            raise ValueError(f"samples for {scenario!r} must be finite and positive")
        arrays.append(values)
    if n_seeds is None:
        raise ValueError("scenarios must be non-empty")

    means = np.vstack([values.mean(axis=0) for values in arrays])
    regrets = means / means.min(axis=1, keepdims=True)
    point_values = regrets.max(axis=0)
    worst_indices = regrets.argmax(axis=0)
    bootstrap = np.empty((resamples, len(arms)), dtype=np.float64)
    for index in range(resamples):
        seed_indices = rng.integers(0, n_seeds, n_seeds)
        resampled_means = np.vstack([values[seed_indices].mean(axis=0) for values in arrays])
        bootstrap[index] = (resampled_means / resampled_means.min(axis=1, keepdims=True)).max(
            axis=0
        )

    estimates: dict[str, RegretEstimate] = {}
    for index, arm in enumerate(arms):
        lower, upper = np.percentile(bootstrap[:, index], (2.5, 97.5))
        estimates[arm] = RegretEstimate(
            value=float(point_values[index]),
            lower=float(lower),
            upper=float(upper),
            worst_scenario=scenarios[int(worst_indices[index])],
        )
    return estimates


def confirmatory_seed_count(
    sd_d: float,
    n_comparisons: int,
    alpha: float = 0.05,
    power: float = 0.8,
    mde: float = 0.20,
) -> ConfirmatorySeedCount:
    """Return the R-016 z-based confirmatory count and its uncapped power estimate."""
    if not math.isfinite(sd_d) or sd_d < 0:
        raise ValueError("sd_d must be finite and non-negative")
    if not isinstance(n_comparisons, int) or isinstance(n_comparisons, bool) or n_comparisons < 1:
        raise ValueError("n_comparisons must be a positive integer")
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    if not math.isfinite(power) or not 0 < power < 1:
        raise ValueError("power must be in (0, 1)")
    if not math.isfinite(mde) or not 0 < mde < 1:
        raise ValueError("mde must be in (0, 1)")

    alpha_h = alpha / n_comparisons
    effect_log = math.log(1.0 / (1.0 - mde))
    n_power = (
        (float(scipy_stats.norm.ppf(1.0 - alpha_h / 2.0)) + float(scipy_stats.norm.ppf(power)))
        * sd_d
        / effect_log
    ) ** 2
    n = min(30, max(10, math.ceil(n_power)))
    return ConfirmatorySeedCount(n_power=n_power, n=n)


def seeds_needed_t_refined(
    sd_log: float,
    effect_pct: float,
    alpha: float = 0.05,
    power: float = 0.8,
    k_tests: int = 1,
) -> int:
    """GB5 simulator reference helper — NOT the R-016 confirmatory rule."""
    if not math.isfinite(sd_log) or sd_log < 0:
        raise ValueError("sd_log must be finite and non-negative")
    if not math.isfinite(effect_pct) or effect_pct <= -100:
        raise ValueError("effect_pct must be finite and greater than -100")
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    if not math.isfinite(power) or not 0 < power < 1:
        raise ValueError("power must be in (0, 1)")
    if k_tests < 1:
        raise ValueError("k_tests must be positive")
    if sd_log <= 0:
        return 2
    effect_log = abs(math.log(1.0 + effect_pct / 100.0))
    if effect_log == 0:
        raise ValueError("effect_pct must be non-zero")
    adjusted_alpha = alpha / k_tests
    z_critical = float(scipy_stats.norm.ppf(1.0 - adjusted_alpha / 2.0))
    z_power = float(scipy_stats.norm.ppf(power))
    n = ((z_critical + z_power) * sd_log / effect_log) ** 2
    for _ in range(20):
        df = max(2.0, n - 1.0)
        t_critical = float(scipy_stats.t.ppf(1.0 - adjusted_alpha / 2.0, df))
        t_power = float(scipy_stats.t.ppf(power, df))
        n = max(
            3.0,
            ((t_critical + t_power) * sd_log / effect_log) ** 2,
        )
    return math.ceil(n)
