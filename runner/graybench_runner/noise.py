"""AT-R03 slow-noise estimator (P-M2.3a; action plan P0-3; refinement report §3 A-2; R-009).

Reported quantity, as P0-3 and A-2 define it: ``slow_noise_sd = sqrt(max(0, Var_emp(m) −
mean(s²_k/W)))``, the sd of the decayed cell means beyond the i.i.d. prediction. ``m = M/W`` is the
frozen estimator's decayed cell mean (``gripsim2.estimators.Cells``, τ = 4 s) at each 500 ms tick of
the loadgen measured window, ``Var_emp(m)`` its empirical variance over those ticks and ``s²_k/W``
the variance the frozen estimator assigns to m (A-2: "treats a cell's decayed mean as having
variance v = s²/W").

Derivation (report §3 A-2): with an Ornstein–Uhlenbeck residual component of stationary sd σ and
correlation time θ, the exponentially weighted mean ``m = (1/τ)∫ e^{−u/τ} x(t−u) du`` has ``Var(m) =
σ²θ/(θ+τ)``, a term that does not shrink with more receipts and is absent from v. The quantity
therefore targets ``σ·sqrt(θ/(θ+τ))`` when ``s²_k/W`` equals the actual i.i.d. variance of m. The
AT-R03 gate threshold (0.10 log-units, per class and per pod) applies to this quantity.

Implementation:

- only ticks with ``W ≥ W_min`` (3, the frozen backbone threshold) enter, because ``s²/W`` diverges
  as W → 0;
- per run and cell: ``Var_emp`` with ddof = 1 over its included ticks (at least ``MIN_TICKS``) and
  the mean of ``s²_k/W`` over the same ticks; excess = their difference (may be negative);
- per run: the class value is the mean excess over that class's pods, the pod value the mean over
  its classes, ``all`` the mean over all cells;
- across runs (the independent units; ticks are autocorrelated): the estimate is
  ``sqrt(max(0, mean excess))``; the 95 % interval is the 2.5/97.5 percentile of the same statistic
  over seeded bootstrap resamples of runs.
"""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

MIN_TICKS = 20
RESAMPLES = 2_000
CSV_NAME = "slow_noise.csv"
CSV_FIELDS = (
    "scope",
    "name",
    "runs",
    "var_emp",
    "iid_pred",
    "excess_var",
    "slow_noise_sd",
    "lo95",
    "hi95",
)


class NoiseCollector:
    """Tick hook: accumulates m and s²_k/W per cell over [start_ms, end_ms] (Welford)."""

    def __init__(
        self,
        n_pods: int,
        n_classes: int,
        s2: Sequence[float],
        wmin: float,
        start_ms: float,
        end_ms: float,
    ) -> None:
        self.n_pods, self.n_classes = n_pods, n_classes
        self.s2 = [float(v) for v in s2]
        self.wmin, self.start_ms, self.end_ms = wmin, start_ms, end_ms
        n = n_pods * n_classes
        self.count = [0] * n
        self.mean = [0.0] * n
        self.m2 = [0.0] * n
        self.v_sum = [0.0] * n

    def __call__(self, now_ms: float, means: list[float], weights: list[float]) -> None:
        if not self.start_ms <= now_ms <= self.end_ms:
            return
        for j, w in enumerate(weights):
            if w < self.wmin:
                continue
            self.count[j] += 1
            delta = means[j] - self.mean[j]
            self.mean[j] += delta / self.count[j]
            self.m2[j] += delta * (means[j] - self.mean[j])
            self.v_sum[j] += self.s2[j % self.n_classes] / w

    def cells(self) -> list[tuple[float, float] | None]:
        """Per cell (Var_emp, mean s²/W), or None with fewer than MIN_TICKS ticks."""
        out: list[tuple[float, float] | None] = []
        for n, m2, v in zip(self.count, self.m2, self.v_sum, strict=True):
            out.append((m2 / (n - 1), v / n) if n >= MIN_TICKS else None)
        return out


@dataclass(frozen=True)
class NoiseRow:
    scope: str
    name: str
    runs: int
    var_emp: float
    iid_pred: float
    excess_var: float
    slow_noise_sd: float
    lo95: float
    hi95: float


def _sd(excess: float) -> float:
    return math.sqrt(max(0.0, excess))


def _group(
    run_cells: Sequence[Sequence[tuple[float, float] | None]], members: Sequence[int]
) -> tuple[list[float], list[float]]:
    var_emp, iid = [], []
    for cells in run_cells:
        values = [cells[j] for j in members if cells[j] is not None]
        if values:
            var_emp.append(float(np.mean([v[0] for v in values if v is not None])))
            iid.append(float(np.mean([v[1] for v in values if v is not None])))
    return var_emp, iid


def aggregate(
    run_cells: Sequence[Sequence[tuple[float, float] | None]],
    pods: Sequence[str],
    classes: Sequence[str],
    rng: np.random.Generator,
    resamples: int = RESAMPLES,
) -> list[NoiseRow]:
    """Per class, per pod and over all cells; bootstrap over runs."""
    K = len(classes)
    groups = [("all", "all", list(range(len(pods) * K)))]
    groups += [("class", c, [b * K + k for b in range(len(pods))]) for k, c in enumerate(classes)]
    groups += [("pod", p, [b * K + k for k in range(K)]) for b, p in enumerate(pods)]
    rows = []
    for scope, name, members in groups:
        var_emp, iid = _group(run_cells, members)
        n = len(var_emp)
        if n == 0:
            rows.append(NoiseRow(scope, name, 0, *([math.nan] * 6)))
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
                float(np.mean(var_emp)),
                float(np.mean(iid)),
                point,
                _sd(point),
                lo,
                hi,
            )
        )
    return rows


def _fmt(value: float) -> str:
    return "nan" if math.isnan(value) else f"{value:.6f}"


def table(rows: Sequence[NoiseRow]) -> str:
    """slow_noise.csv: all, then classes, then pods (each sorted by name)."""
    order = {"all": 0, "class": 1, "pod": 2}
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for r in sorted(rows, key=lambda r: (order[r.scope], r.name)):
        values = (r.var_emp, r.iid_pred, r.excess_var, r.slow_noise_sd, r.lo95, r.hi95)
        writer.writerow([r.scope, r.name, r.runs, *(_fmt(v) for v in values)])
    return buffer.getvalue()
