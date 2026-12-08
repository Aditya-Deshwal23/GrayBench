"""``graybench replay --selftest-v2``: SIM validation of AT-R03 v2 (D-059). Every result is `SIM`.

Protocol (D-059, fixed before any v2 code): B0-shaped healthy streams
(:func:`graybench_runner.replay_synth.b0_receipts`: est2's healthy model, B0's four classes and mix,
R = 5, 55 req/s, 60 s warm-up + 180 s measured) through the real record schemas, join and frozen
estimator; θ ∈ {2, 5, 30, 60} s × σ ∈ {0, 0.10, 0.15, 0.30}; A/A run counts N ∈ {20, 10}; 20
independent replicate deployments per (N, θ, σ); truth σ·sqrt(θ/(θ+τ)).

Seeds: block base 91900 (development) or 92000 (final). Condition c (N-major, then θ, then σ, all
ascending except N = 20 first) uses seed base + c, c = 0…31; base + 32 / base + 33 are σ 0, N 20 at
60 / 65 req/s (density report only). Run i of replicate d of seed s draws from
``random.Random(f"{s}/{d}/{i}")``.

Acceptance (D-059), for each N and θ: σ > 0 → |median relative bias over assessed cells| ≤ 5 % and
coverage of assessed intervals (cell, class, pod, all rows; an assessed cell without an interval
counts as not covering) ≥ 90 %; σ = 0 → ≥ 90 % of assessed intervals include 0, the median assessed
cell estimate ≤ 0.02 and no assessed cell, class or pod estimate ≥ 0.10. v1 (D-044) runs on the same
streams for comparison only (bootstrap seed ``[s, d]``).
"""

from __future__ import annotations

import io
import json
import math
import random
import statistics
import sys
import time
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from typing import Any, TextIO

import numpy as np

from graybench_runner import noise, noise_v2, replay, replay_adapter, replay_synth

BLOCKS = {"development": 91900, "final": 92000}
RUN_COUNTS = (20, 10)
THETAS_MS = (2000.0, 5000.0, 30000.0, 60000.0)
SIGMAS = (0.0, 0.10, 0.15, 0.30)
REPLICATES = 20
RATE_RPS = 55.0
DENSITY_RATES_RPS = (60.0, 65.0)
N_PODS = 5
BIAS_MAX, COVERAGE_MIN, ZERO_MEDIAN_MAX, GATE = 0.05, 0.90, 0.02, 0.10
TOL = 1e-12


@dataclass(frozen=True)
class Condition:
    seed: int
    n_runs: int
    theta_ms: float
    sigma: float
    rate_rps: float
    report_only: bool = False


def conditions(base: int) -> list[Condition]:
    """The D-059 layout of one seed block (34 seeds: base … base + 33)."""
    out: list[Condition] = []
    for n in RUN_COUNTS:
        for theta in THETAS_MS:
            for sigma in SIGMAS:
                out.append(Condition(base + len(out), n, theta, sigma, RATE_RPS))
    for rate in DENSITY_RATES_RPS:
        out.append(Condition(base + len(out), 20, THETAS_MS[0], 0.0, rate, report_only=True))
    return out


def run_rng(seed: int, replicate: int, run: int) -> random.Random:
    return random.Random(f"{seed}/{replicate}/{run}")


Job = tuple[int, int, int, float, float, float]
"""(seed, replicate, run, θ ms, σ, rate)."""


def _job(job: Job) -> tuple[list[noise_v2.RunCell], list[noise.CellNoise | None]]:
    seed, d, i, theta, sigma, rate = job
    warm_s, measure_s = replay_synth.b0_run_shape_s()
    end_s = warm_s + measure_s
    stream = replay_synth.b0_receipts(
        run_rng(seed, d, i), rate, end_s * 1000.0, sigma, theta, N_PODS
    )
    run = replay_synth.to_run(
        stream,
        run_id=f"atr03v2-{seed}-{d}-{i}",
        seed=seed,
        n_pods=N_PODS,
        window_s=(warm_s, end_s),
        classes=replay_synth.b0_classes(),
    )
    _, collector = replay.replay_with_collector(run, replay_synth.b0_calibration(N_PODS))
    return noise_v2.run_cells(collector), collector.cells()


def truth(sigma: float, theta_ms: float) -> float:
    tau = replay_adapter.frozen_constants().tau_ms
    return sigma * math.sqrt(theta_ms / (theta_ms + tau))


def _covers(lo: float, hi: float, value: float) -> bool:
    return lo <= value + TOL and value - TOL <= hi


@dataclass
class Result:
    cond: Condition
    truth: float
    replicates: int
    rows: list[list[noise_v2.Row]]
    v1_rows: list[list[noise.NoiseRow]]
    mean_w: dict[str, list[float]]
    usable: dict[str, list[bool]]

    def cells(self, cls: str | None = None) -> list[noise_v2.Row]:
        return [
            r
            for rows in self.rows
            for r in rows
            if r.scope == "cell" and r.assessed and (cls is None or r.name.endswith(f"/{cls}"))
        ]

    def bias(self, cls: str | None = None) -> float:
        cells = self.cells(cls)
        if not cells or self.truth == 0:
            return math.nan
        return float(np.median([(r.slow_noise_sd - self.truth) / self.truth for r in cells]))

    def coverage(self, cls: str | None = None) -> tuple[int, int]:
        rows = [
            r
            for rs in self.rows
            for r in rs
            if r.assessed and (cls is None or (r.scope == "cell" and r.name.endswith(f"/{cls}")))
        ]
        hit = sum(r.has_interval and _covers(r.lo95, r.hi95, self.truth) for r in rows)
        return hit, len(rows)

    def assessed_share(self, cls: str) -> tuple[int, int]:
        cells = [
            r for rs in self.rows for r in rs if r.scope == "cell" and r.name.endswith(f"/{cls}")
        ]
        return sum(r.assessed for r in cells), len(cells)

    def zero_checks(self) -> tuple[float, float]:
        """σ = 0: (median assessed cell estimate, max assessed cell/class/pod estimate)."""
        cells = self.cells()
        med = float(np.median([r.slow_noise_sd for r in cells])) if cells else math.nan
        peak = max(
            (r.slow_noise_sd for rs in self.rows for r in rs if r.assessed and r.scope != "all"),
            default=math.nan,
        )
        return med, peak

    def v1(self) -> tuple[float, tuple[int, int]]:
        """v1 (D-044) on the same streams: median relative cell bias, coverage of its rows."""
        cells = [r for rs in self.v1_rows for r in rs if r.scope == "cell" and r.assessed]
        bias = (
            float(np.median([(r.slow_noise_sd - self.truth) / self.truth for r in cells]))
            if cells and self.truth > 0
            else math.nan
        )
        rows = [r for rs in self.v1_rows for r in rs if r.assessed]
        hit = sum(not math.isnan(r.lo95) and _covers(r.lo95, r.hi95, self.truth) for r in rows)
        return bias, (hit, len(rows))

    def verdict(self) -> tuple[bool, str]:
        hit, n = self.coverage()
        cov = hit / n if n else math.nan
        if self.cond.sigma > 0:
            bias = self.bias()
            ok = abs(bias) <= BIAS_MAX and cov >= COVERAGE_MIN
            return ok, f"bias {bias:+.4f} coverage {hit}/{n} = {cov:.3f}"
        med, peak = self.zero_checks()
        ok = cov >= COVERAGE_MIN and med <= ZERO_MEDIAN_MAX and peak < GATE
        return ok, f"includes 0 {hit}/{n} = {cov:.3f}; median {med:.4f}; max {peak:.4f}"


def evaluate(
    cond: Condition,
    per_run: Sequence[Sequence[tuple[list[noise_v2.RunCell], list[noise.CellNoise | None]]]],
) -> Result:
    pods, classes = replay_synth.pod_names(N_PODS), replay_synth.b0_classes()
    rows, v1_rows = [], []
    mean_w: dict[str, list[float]] = defaultdict(list)
    usable: dict[str, list[bool]] = defaultdict(list)
    K = len(classes)
    for d, runs in enumerate(per_run):
        rows.append(noise_v2.aggregate([r[0] for r in runs], pods, classes))
        rng = np.random.default_rng([cond.seed, d])
        v1_rows.append(noise.aggregate([r[1] for r in runs], pods, classes, rng))
        for v2_cells, _ in runs:
            for j, cell in enumerate(v2_cells):
                mean_w[classes[j % K]].append(cell.mean_w)
                usable[classes[j % K]].append(cell.usable)
    return Result(
        cond, truth(cond.sigma, cond.theta_ms), len(per_run), rows, v1_rows, mean_w, usable
    )


def run_block(
    base: int,
    replicates: int,
    workers: int,
    only: Sequence[int] | None = None,
) -> list[Result]:
    conds = [c for i, c in enumerate(conditions(base)) if only is None or i in only]
    jobs: list[Job] = [
        (c.seed, d, i, c.theta_ms, c.sigma, c.rate_rps)
        for c in conds
        for d in range(replicates)
        for i in range(c.n_runs)
    ]
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        out = list(pool.map(_job, jobs, chunksize=8))
    results, at = [], 0
    for c in conds:
        per_rep = []
        for _ in range(replicates):
            per_rep.append(out[at : at + c.n_runs])
            at += c.n_runs
        results.append(evaluate(c, per_rep))
    return results


def report(results: Sequence[Result], out: TextIO) -> tuple[bool, dict[str, Any]]:
    classes = replay_synth.b0_classes()
    tau = replay_adapter.frozen_constants().tau_ms
    data: dict[str, Any] = {"conditions": [], "density": []}
    print(
        "AT-R03 v2 validation [SIM], D-059: B0-shaped streams (R 5, 55 req/s, 60 s + 180 s), "
        f"{results[0].replicates if results else 0} replicate deployments per (N, theta, sigma)",
        file=out,
    )
    print(
        "N theta_s sigma truth | class: bias coverage assessed | ALL: bias coverage | verdict | "
        "v1: bias coverage",
        file=out,
    )
    ok_all = True
    for res in results:
        c = res.cond
        if c.report_only:
            continue
        ok, text = res.verdict()
        ok_all &= ok
        per_class = []
        entry: dict[str, Any] = {
            "seed": c.seed,
            "n_runs": c.n_runs,
            "theta_s": c.theta_ms / 1000,
            "sigma": c.sigma,
            "truth": res.truth,
            "pass": ok,
            "summary": text,
            "classes": {},
        }
        for cls in classes:
            hit, n = res.coverage(cls)
            a, m = res.assessed_share(cls)
            bias = res.bias(cls)
            per_class.append(
                f"{cls}: {bias:+.3f} {hit}/{n} {a}/{m}" if n else f"{cls}: - -/- {a}/{m}"
            )
            entry["classes"][cls] = {
                "bias": None if math.isnan(bias) else bias,
                "covered": hit,
                "intervals": n,
                "assessed": a,
                "cells": m,
            }
        v1_bias, (v1_hit, v1_n) = res.v1()
        entry["v1"] = {
            "bias": None if math.isnan(v1_bias) else v1_bias,
            "covered": v1_hit,
            "intervals": v1_n,
        }
        if c.sigma == 0:
            med, peak = res.zero_checks()
            entry["zero"] = {"median": med, "max_cell_class_pod": peak}
        data["conditions"].append(entry)
        print(
            f"{c.n_runs} {c.theta_ms / 1000:.0f} {c.sigma:.2f} {res.truth:.4f} | "
            + "; ".join(per_class)
            + f" | {text} | {'PASS' if ok else 'FAIL'} | v1 {v1_bias:+.3f} {v1_hit}/{v1_n}",
            file=out,
        )
    print(
        "density (mean W over the window's ticks; usable = W ≥ 10, ≥ 20 ticks, ≥ 2 residuals)",
        file=out,
    )
    by_rate: dict[float, list[Result]] = defaultdict(list)
    for res in results:
        if res.cond.sigma == 0 and res.cond.n_runs == 20:
            by_rate[res.cond.rate_rps].append(res)
    mix = replay_synth.b0_mix()
    for rate in sorted(by_rate):
        for k, cls in enumerate(classes):
            ws = [w for r in by_rate[rate] for w in r.mean_w[cls]]
            us = [u for r in by_rate[rate] for u in r.usable[cls]]
            assessed = sum(r.assessed_share(cls)[0] for r in by_rate[rate])
            cells = sum(r.assessed_share(cls)[1] for r in by_rate[rate])
            expected = rate / N_PODS * mix[k] * tau / 1000
            data["density"].append(
                {
                    "rate_rps": rate,
                    "class": cls,
                    "expected_mean_w": expected,
                    "mean_w": statistics.fmean(ws),
                    "usable_run_cells": sum(us),
                    "run_cells": len(us),
                    "assessed_cells": assessed,
                    "cells": cells,
                }
            )
            print(
                f"{rate:.0f} req/s {cls}: expected W {expected:.2f}, observed mean W "
                f"{statistics.fmean(ws):.2f}, usable run-cells {sum(us)}/{len(us)}, "
                f"assessed cells {assessed}/{cells}",
                file=out,
            )
    print(f"AT-R03 v2 validation: {'PASS' if ok_all else 'FAIL'} (D-059 rule)", file=out)
    data["pass"] = ok_all
    return ok_all, data


def selftest_v2(
    block: str,
    replicates: int = REPLICATES,
    workers: int = 4,
    out_dir: Path | None = None,
    only: Sequence[int] | None = None,
    out: TextIO = sys.stdout,
) -> int:
    if block not in BLOCKS:
        raise ValueError(f"unknown block {block!r}; expected one of {sorted(BLOCKS)}")
    if block == "final" and (replicates != REPLICATES or only is not None):
        raise ValueError(
            "the final validation runs the whole D-059 layout (20 replicates, all seeds)"
        )
    start = time.monotonic()
    results = run_block(BLOCKS[block], replicates, workers, only)
    text = io.StringIO()
    ok, data = report(results, text)
    elapsed = time.monotonic() - start
    print(
        f"selftest-v2 block {block} ({BLOCKS[block]}…) runtime {elapsed:.0f} s, {workers} workers",
        file=text,
    )
    out.write(text.getvalue())
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        data.update({"block": block, "base_seed": BLOCKS[block], "replicates": replicates})
        (out_dir / f"validation-{block}.json").write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (out_dir / f"validation-{block}.txt").write_text(text.getvalue(), encoding="utf-8")
    return 0 if ok else 1
