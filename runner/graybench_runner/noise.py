"""AT-R03 slow-noise estimator (P-M2.3a; D-044; action plan P0-3; refinement report §3 A-2; R-009).

Operational definition (D-044), per cell (pod × class) and run:

    slow_noise_sd = sqrt(max(0, mean_t[(m_t − m̄)²] − mean_t[ŝ²·Σw²/W²]))

m_t is the frozen decayed cell mean M/W (``gripsim2.estimators.Cells``, τ = 4 s) at each 500 ms tick
of the loadgen measured window with W ≥ 3, m̄ its mean over those ticks, w_i = e^{−(t−t_i)/τ} the
frozen estimator's weights (W = Σw, Σw² decays as e^{−2Δt/τ}), and ŝ² the run's own unbiased
(ddof 1) per-request variance of the cell's residuals (as fed to the estimator) inside the measured
window. ŝ²·Σw²/W² is the exact i.i.d. variance of a decayed mean. The calibration s²_k = (1.25·MAD)²
is not used: it is the frozen estimator's deliberately inflated budget (with s²_k/W it overstates
the i.i.d. variance about 2.7–3.1×; P-M2.3a selftest, HANDOFF 2026-12-06).

Derivation (report §3 A-2): an Ornstein–Uhlenbeck residual component of stationary sd σ and
correlation time θ adds ``Var(m) = σ²θ/(θ+τ)`` to the decayed mean, a term that does not shrink with
more receipts. The estimate targets ``σ·sqrt(θ/(θ+τ))``, the quantity the AT-R03 threshold 0.10
(per class and per pod) was derived on; R-009 and the thresholds are unchanged.

Density rule (D-044, a priori): a cell whose mean W over the window's ticks is < 10 (≈ 2.5
receipts/s at τ 4 s) is "not assessed (insufficient density)" in that run and is excluded from the
AT-R03 values; per-pod values use only that pod's assessed cells. AT-R04 replay covers every cell.

Aggregation: per run, a group's value (class, pod, all, or one cell) is the mean excess over its
assessed cells. Runs are the independent units (ticks are autocorrelated): the estimate is
``sqrt(max(0, mean over runs))`` and the 95 % interval the 2.5/97.5 percentile of the same statistic
over seeded bootstrap resamples of the runs that have assessed cells in the group.
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

MIN_TICKS = 20
DENSITY_MIN_W = 10.0
RESAMPLES = 2_000
CSV_NAME = "slow_noise.csv"
NOT_ASSESSED = "not assessed (insufficient density)"
CSV_FIELDS = (
    "scope",
    "name",
    "assessed",
    "runs",
    "assessed_cell_runs",
    "var_emp",
    "iid_pred",
    "excess_var",
    "slow_noise_sd",
    "lo95",
    "hi95",
)


@dataclass(frozen=True)
class CellNoise:
    var_emp: float
    iid_pred: float
    mean_w: float

    @property
    def assessed(self) -> bool:
        return self.mean_w >= DENSITY_MIN_W

    @property
    def excess(self) -> float:
        return self.var_emp - self.iid_pred


class NoiseCollector:
    """Event and tick hooks of one replay; accumulates the D-044 quantities per cell."""

    def __init__(
        self,
        n_pods: int,
        n_classes: int,
        tau_ms: float,
        wmin: float,
        start_ms: float,
        end_ms: float,
    ) -> None:
        self.n_classes = n_classes
        self.tau_ms, self.wmin, self.start_ms, self.end_ms = tau_ms, wmin, start_ms, end_ms
        n = n_pods * n_classes
        self.q = [0.0] * n  # Σw² at t_q
        self.t_q = [0.0] * n
        self.r_n, self.r_mean, self.r_m2 = [0] * n, [0.0] * n, [0.0] * n
        self.ticks = 0
        self.w_sum = [0.0] * n
        self.m_n, self.m_mean, self.m_m2 = [0] * n, [0.0] * n, [0.0] * n
        self.qw_sum = [0.0] * n

    def on_event(self, t_ms: float, pod: int, cls: int, residual: float) -> None:
        j = pod * self.n_classes + cls
        self.q[j] = self.q[j] * math.exp(-2.0 * (t_ms - self.t_q[j]) / self.tau_ms) + 1.0
        self.t_q[j] = t_ms
        if self.start_ms <= t_ms <= self.end_ms:
            self.r_n[j] += 1
            delta = residual - self.r_mean[j]
            self.r_mean[j] += delta / self.r_n[j]
            self.r_m2[j] += delta * (residual - self.r_mean[j])

    def on_tick(self, now_ms: float, means: list[float], weights: list[float]) -> None:
        if not self.start_ms <= now_ms <= self.end_ms:
            return
        self.ticks += 1
        for j, w in enumerate(weights):
            self.w_sum[j] += w
            if w < self.wmin:
                continue
            q = self.q[j] * math.exp(-2.0 * (now_ms - self.t_q[j]) / self.tau_ms)
            self.m_n[j] += 1
            delta = means[j] - self.m_mean[j]
            self.m_mean[j] += delta / self.m_n[j]
            self.m_m2[j] += delta * (means[j] - self.m_mean[j])
            self.qw_sum[j] += q / (w * w)

    def cells(self) -> list[CellNoise | None]:
        """Per cell, or None with fewer than MIN_TICKS ticks at W ≥ W_min or < 2 residuals."""
        out: list[CellNoise | None] = []
        for j in range(len(self.q)):
            n, k = self.m_n[j], self.r_n[j]
            if n < MIN_TICKS or k < 2:
                out.append(None)
                continue
            s2_hat = self.r_m2[j] / (k - 1)
            out.append(
                CellNoise(
                    var_emp=self.m_m2[j] / n,
                    iid_pred=s2_hat * self.qw_sum[j] / n,
                    mean_w=self.w_sum[j] / max(self.ticks, 1),
                )
            )
        return out


@dataclass(frozen=True)
class NoiseRow:
    scope: str
    name: str
    runs: int
    assessed_cell_runs: int
    var_emp: float
    iid_pred: float
    excess_var: float
    slow_noise_sd: float
    lo95: float
    hi95: float

    @property
    def assessed(self) -> bool:
        return self.assessed_cell_runs > 0


def aggregate(
    run_cells: Sequence[Sequence[CellNoise | None]],
    pods: Sequence[str],
    classes: Sequence[str],
    rng: np.random.Generator,
    resamples: int = RESAMPLES,
) -> list[NoiseRow]:
    """All cells, each class, each pod and each cell; assessed cells only; bootstrap over runs."""
    K = len(classes)
    groups = [("all", "all", list(range(len(pods) * K)))]
    groups += [("class", c, [b * K + k for b in range(len(pods))]) for k, c in enumerate(classes)]
    groups += [("pod", p, [b * K + k for k in range(K)]) for b, p in enumerate(pods)]
    groups += [
        ("cell", f"{p}/{c}", [b * K + k]) for b, p in enumerate(pods) for k, c in enumerate(classes)
    ]
    rows = []
    for scope, name, members in groups:
        var_emp, iid, used = [], [], 0
        for cells in run_cells:
            values = [c for j in members if (c := cells[j]) is not None and c.assessed]
            if values:
                used += len(values)
                var_emp.append(float(np.mean([c.var_emp for c in values])))
                iid.append(float(np.mean([c.iid_pred for c in values])))
        n = len(var_emp)
        if n == 0:
            rows.append(NoiseRow(scope, name, 0, 0, *([math.nan] * 6)))
            continue
        excess = np.asarray(var_emp) - np.asarray(iid)
        point = float(excess.mean())
        boot = excess[rng.integers(0, n, (resamples, n))].mean(axis=1)
        sds = np.sqrt(np.clip(boot, 0.0, None))
        lo, hi = (float(v) for v in np.percentile(sds, [2.5, 97.5])) if n > 1 else (math.nan,) * 2
        rows.append(
            NoiseRow(
                scope,
                name,
                n,
                used,
                float(np.mean(var_emp)),
                float(np.mean(iid)),
                point,
                math.sqrt(max(0.0, point)),
                lo,
                hi,
            )
        )
    return rows


def _fmt(value: float) -> str:
    return "nan" if math.isnan(value) else f"{value:.6f}"


def table(rows: Sequence[NoiseRow]) -> str:
    """slow_noise.csv: all, classes, pods, cells (each sorted by name)."""
    order = {"all": 0, "class": 1, "pod": 2, "cell": 3}
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for r in sorted(rows, key=lambda r: (order[r.scope], r.name)):
        values = (r.var_emp, r.iid_pred, r.excess_var, r.slow_noise_sd, r.lo95, r.hi95)
        status = "yes" if r.assessed else NOT_ASSESSED
        writer.writerow(
            [r.scope, r.name, status, r.runs, r.assessed_cell_runs, *(_fmt(v) for v in values)]
        )
    return buffer.getvalue()
