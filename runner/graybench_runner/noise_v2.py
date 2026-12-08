"""AT-R03 v2 slow-noise estimator (D-059; D-044 kept where D-059 says so; R-009; report §3 A-2).

Every quantity below is per cell (pod × class). One **deployment** is the set of A/A runs that share
the same svc pods (same pod UIDs, no restart between them); the caller passes exactly those runs.

Per run r (from :class:`graybench_runner.noise.NoiseCollector`, unchanged from v1): the frozen
decayed cell means m_{r,t} at the 500 ms ticks of the measured window with W ≥ 3, their mean m̄_r
and within-run mean square w_r = mean_t (m_{r,t} − m̄_r)²; Q̄_r = mean_t Σw²/W² (the frozen
weights, τ 4 s); the cell's residuals in the measured window, their mean r̄_r and
v_r = mean_i (r_i − r̄_r)². A run's cell is *usable* if its mean W over the window's ticks is ≥ 10
(D-044 density rule), it has ≥ 20 ticks with W ≥ 3 and ≥ 2 residuals (v1 code). U_j is the set of
runs in which cell j is usable, N_j = |U_j|.

D-059 estimator (N_j ≥ 2; otherwise "not assessed"):

    V̂  = mean_U w_r + s²_b(m̄_r)          pooled centring: deviations from the pooled cell mean
    Ŝ² = mean_U v_r + s²_b(r̄_r)          per-request residual variance around the pooled mean
    Q̄  = mean_U Q̄_r
    excess = (V̂ − Ŝ²·Q̄) / (1 − Q̄),      slow_noise_sd = sqrt(max(0, excess))

with s²_b the ddof-1 variance of the run means. V̂ equals mean over runs of
mean_t (m_{r,t} − m̄)² + s²_b/N (m̄ = mean_U m̄_r), the analysis-of-variance form that is unbiased for
Var(m) when the runs are independent with a common cell mean. Each request's own deviation (slow
part included) enters the decayed mean with weight w_i², so Var(m) = σ²θ/(θ+τ)·(1 − Q) + (s²+σ²)·Q
for an Ornstein–Uhlenbeck component of sd σ and correlation time θ plus i.i.d. noise of variance s²;
hence ``excess`` is unbiased for σ²θ/(θ+τ) to first order in Q.

Groups (class, pod, all): the mean excess over member cells with N_j ≥ 3; per-pod values use only
that pod's cells (D-044). Interval: delete-one-run jackknife over the runs that enter the estimate
(for a group, the union of its members' U_j; a member cell that does not use run r keeps its value):
pseudo-values p_r = N·E − (N−1)·E_(−r), se = sd(p)/√N, 95 % interval E ± t_{0.975, N−1}·se on the
excess, mapped to sd as sqrt(max(0, ·)). A cell with N_j = 2 has a point estimate, no interval, and
is left out of groups.
"""

from __future__ import annotations

import csv
import io
import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

from scipy.stats import t as student_t  # type: ignore[import-untyped]

from graybench_runner import noise

MIN_RUNS = 2
MIN_RUNS_INTERVAL = 3
CSV_NAME = "slow_noise_v2.csv"
NOT_ASSESSED_DENSITY = noise.NOT_ASSESSED
NOT_ASSESSED_TICKS = "not assessed (too few ticks or residuals)"
NOT_ASSESSED_RUNS = "not assessed (fewer than 2 runs)"
NO_INTERVAL = "yes, no interval (2 runs)"
NOT_ASSESSED_GROUP = "not assessed (no cell with 3 or more runs)"
CSV_FIELDS = (
    "scope",
    "name",
    "assessed",
    "runs",
    "cells",
    "var_emp",
    "iid_pred",
    "q_mean",
    "excess_var",
    "slow_noise_sd",
    "lo95",
    "hi95",
)


@dataclass(frozen=True)
class RunCell:
    """One run's statistics for one cell (inputs of D-059)."""

    ticks: int
    m_mean: float
    m_within: float
    q_mean: float
    residuals: int
    r_mean: float
    r_within: float
    mean_w: float

    @property
    def dense(self) -> bool:
        return self.mean_w >= noise.DENSITY_MIN_W

    @property
    def usable(self) -> bool:
        return self.dense and self.ticks >= noise.MIN_TICKS and self.residuals >= 2


def run_cells(collector: noise.NoiseCollector) -> list[RunCell]:
    """The D-059 per-run statistics of every cell, from a v1 collector after its replay."""
    out = []
    for j in range(len(collector.q)):
        n, k = collector.m_n[j], collector.r_n[j]
        out.append(
            RunCell(
                ticks=n,
                m_mean=collector.m_mean[j],
                m_within=collector.m_m2[j] / n if n else math.nan,
                q_mean=collector.qw_sum[j] / n if n else math.nan,
                residuals=k,
                r_mean=collector.r_mean[j],
                r_within=collector.r_m2[j] / k if k else math.nan,
                mean_w=collector.w_sum[j] / max(collector.ticks, 1),
            )
        )
    return out


@dataclass(frozen=True)
class Estimate:
    runs: int
    var_emp: float
    s2: float
    q_mean: float

    @property
    def iid_pred(self) -> float:
        return self.s2 * self.q_mean

    @property
    def excess(self) -> float:
        return (self.var_emp - self.s2 * self.q_mean) / (1.0 - self.q_mean)


def estimate(cells: Sequence[RunCell]) -> Estimate | None:
    """D-059 point estimate from the usable runs of one cell; None with fewer than 2 runs."""
    if len(cells) < MIN_RUNS:
        return None
    return Estimate(
        runs=len(cells),
        var_emp=statistics.fmean(c.m_within for c in cells)
        + statistics.variance([c.m_mean for c in cells]),
        s2=statistics.fmean(c.r_within for c in cells)
        + statistics.variance([c.r_mean for c in cells]),
        q_mean=statistics.fmean(c.q_mean for c in cells),
    )


def jackknife(full: float, leave_one_out: Sequence[float]) -> tuple[float, float]:
    """95 % delete-one jackknife t-interval around ``full``; needs ≥ 3 values (else NaN)."""
    n = len(leave_one_out)
    if n < MIN_RUNS_INTERVAL:
        return math.nan, math.nan
    pseudo = [n * full - (n - 1) * v for v in leave_one_out]
    se = statistics.stdev(pseudo) / math.sqrt(n)
    half = float(student_t.ppf(0.975, n - 1)) * se
    return full - half, full + half


def _sd(excess: float) -> float:
    return math.sqrt(max(0.0, excess)) if not math.isnan(excess) else math.nan


@dataclass(frozen=True)
class Row:
    scope: str
    name: str
    status: str
    runs: int
    cells: int
    var_emp: float
    iid_pred: float
    q_mean: float
    excess_var: float
    lo_excess: float
    hi_excess: float

    @property
    def assessed(self) -> bool:
        return not math.isnan(self.excess_var)

    @property
    def has_interval(self) -> bool:
        return not math.isnan(self.lo_excess)

    @property
    def slow_noise_sd(self) -> float:
        return _sd(self.excess_var)

    @property
    def lo95(self) -> float:
        return _sd(self.lo_excess)

    @property
    def hi95(self) -> float:
        return _sd(self.hi_excess)


@dataclass(frozen=True)
class _Cell:
    usable: list[int]
    status: str
    full: Estimate | None
    loo: dict[int, float]


def _cell(deployment: Sequence[Sequence[RunCell | None]], j: int) -> _Cell:
    present = [(r, cells[j]) for r, cells in enumerate(deployment) if cells[j] is not None]
    usable = [r for r, c in present if c is not None and c.usable]
    stats = [c for _, c in present if c is not None and c.usable]
    full = estimate(stats)
    if full is None:
        if len(usable) == 1 or any(c is not None and c.dense for _, c in present):
            status = NOT_ASSESSED_RUNS if len(usable) == 1 else NOT_ASSESSED_TICKS
        else:
            status = NOT_ASSESSED_DENSITY
        return _Cell(usable, status, None, {})
    loo: dict[int, float] = {}
    if len(usable) >= MIN_RUNS_INTERVAL:
        for i, r in enumerate(usable):
            rest = estimate(stats[:i] + stats[i + 1 :])
            assert rest is not None
            loo[r] = rest.excess
    return _Cell(usable, "yes" if loo else NO_INTERVAL, full, loo)


def aggregate(
    deployment: Sequence[Sequence[RunCell | None]], pods: Sequence[str], classes: Sequence[str]
) -> list[Row]:
    """All cells, each class, each pod and each cell of one deployment (D-059)."""
    K = len(classes)
    n_cells = len(pods) * K
    if any(len(cells) != n_cells for cells in deployment):
        raise ValueError("every run needs one entry per cell (pods × classes)")
    cells = [_cell(deployment, j) for j in range(n_cells)]
    rows = []
    for b, p in enumerate(pods):
        for k, c in enumerate(classes):
            cell = cells[b * K + k]
            if cell.full is None:
                rows.append(
                    Row("cell", f"{p}/{c}", cell.status, len(cell.usable), 1, *[math.nan] * 6)
                )
                continue
            lo, hi = jackknife(cell.full.excess, list(cell.loo.values()))
            rows.append(
                Row(
                    "cell",
                    f"{p}/{c}",
                    cell.status,
                    cell.full.runs,
                    1,
                    cell.full.var_emp,
                    cell.full.iid_pred,
                    cell.full.q_mean,
                    cell.full.excess,
                    lo,
                    hi,
                )
            )
    groups = [("all", "all", list(range(n_cells)))]
    groups += [("class", c, [b * K + k for b in range(len(pods))]) for k, c in enumerate(classes)]
    groups += [("pod", p, [b * K + k for k in range(K)]) for b, p in enumerate(pods)]
    for scope, name, members in groups:
        used = [j for j in members if cells[j].loo]
        if not used:
            rows.append(Row(scope, name, NOT_ASSESSED_GROUP, 0, 0, *[math.nan] * 6))
            continue
        fulls = [cells[j].full for j in used]
        excess = statistics.fmean(f.excess for f in fulls if f is not None)
        runs = sorted({r for j in used for r in cells[j].usable})
        loo = [
            statistics.fmean(
                cells[j].loo.get(r, cells[j].full.excess)  # type: ignore[union-attr]
                for j in used
            )
            for r in runs
        ]
        lo, hi = jackknife(excess, loo)
        rows.append(
            Row(
                scope,
                name,
                "yes",
                len(runs),
                len(used),
                statistics.fmean(f.var_emp for f in fulls if f is not None),
                statistics.fmean(f.iid_pred for f in fulls if f is not None),
                statistics.fmean(f.q_mean for f in fulls if f is not None),
                excess,
                lo,
                hi,
            )
        )
    return rows


def _fmt(value: float) -> str:
    return "nan" if math.isnan(value) else f"{value:.6f}"


def table(rows: Sequence[Row]) -> str:
    """slow_noise_v2.csv: all, classes, pods, cells (each sorted by name)."""
    order = {"all": 0, "class": 1, "pod": 2, "cell": 3}
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for r in sorted(rows, key=lambda r: (order[r.scope], r.name)):
        values = (
            r.var_emp,
            r.iid_pred,
            r.q_mean,
            r.excess_var,
            r.slow_noise_sd,
            r.lo95,
            r.hi95,
        )
        writer.writerow([r.scope, r.name, r.status, r.runs, r.cells, *(_fmt(v) for v in values)])
    return buffer.getvalue()
