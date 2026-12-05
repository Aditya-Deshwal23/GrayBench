"""``graybench replay --selftest``: SIM validation of the AT-R03/R04 tooling (P-M2.3a).

Every result is `SIM`.

Streams come from :mod:`graybench_runner.replay_synth` (est2's generator, R pods × 6 frozen classes,
600 s, first 30 s excluded) and go through the real record schemas, join, calibration, frozen-rule
replay and slow-noise estimator.

(i) Noise recovery (D-044 estimator): per-cell OU noise σ ∈ {0, 0.10, 0.15, 0.30} × θ ∈ {2 s, 5 s},
R = 5, 40 receipts/s per pod, EST-2's own calibration constants; 10 runs per pair, seeds
91500–91579; bootstrap seed 91599. Pass (user, 2026-12-06): σ = 0 → every assessed interval
includes 0; σ > 0 → ≥ 90 % of assessed intervals cover σ·sqrt(θ/(θ+τ)) and the median relative
bias over assessed cells is within ±10 %.

(ii) EST-2 reproduction: every EST-2 healthy run (EST-2's seeds from 75000, R = 5/10/30 × 20/12/6
runs per condition) with EST-2's calibration constants. Pass: C0, C2c and C3 rates inside the stored
EST-2 95 % intervals.

(iii) Fitted calibration: C0, C2c, C3 on the same seeds with :func:`graybench_runner.calibrate.fit`
fitted on 5 separate healthy calibration streams (R = 30, seeds 91580–91584). Reported, not gating.
"""

from __future__ import annotations

import csv
import math
import random
import sys
import time
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from typing import Any, TextIO

import numpy as np

from graybench_runner import calibrate, noise, replay, replay_adapter, replay_synth

NOISE_SEED0, NOISE_RUNS = 91500, 10
CAL_SEED0, CAL_RUNS = 91580, 5
BOOTSTRAP_SEED = 91599
SIGMAS = (0.0, 0.10, 0.15, 0.30)
THETAS_MS = (2000.0, 5000.0)
T_MS, WARM_MS, PERPOD = 600_000.0, 30_000.0, 40.0
EST2_SEED0 = 75000
EST2_DESIGN = ((5, 20), (10, 12), (30, 6))
GATING = ("C0_iid", "C2c_cellcorr_0.30", "C3_podcorr_0.30")


def _run(seed: int, cond: str | dict[str, Any], n_pods: int, arm: str = "selftest") -> Any:
    condition = replay_synth.COND[cond] if isinstance(cond, str) else cond
    stream = replay_synth.receipts(
        random.Random(seed),
        n_pods,
        replay_synth.speeds(n_pods),
        T_MS,
        condition,
        condition.get("perpod", PERPOD),
    )
    return replay_synth.to_run(
        stream,
        run_id=f"selftest-{seed}",
        seed=seed,
        n_pods=n_pods,
        window_s=(WARM_MS / 1000, T_MS / 1000),
        arm=arm,
    )


def _noise_job(job: tuple[int, float, float]) -> list[noise.CellNoise | None]:
    seed, sigma, theta = job
    cond = {"cellou": (sigma, theta)} if sigma > 0 else {}
    run = _run(seed, cond, 5)
    _, cells = replay.replay_with_noise(run, replay_synth.frozen_calibration(5))
    return cells


def _est2_job(
    job: tuple[int, str, int, calibrate.Calibration | None],
) -> tuple[int, int, int, float]:
    """(guarded, raw, offset-cell accusations, healthy cell-hours) of one EST-2 run."""
    seed, cond, n_pods, fitted = job
    cal = replay_synth.frozen_calibration(n_pods) if fitted is None else _slice(fitted, n_pods)
    result = replay.replay_run(_run(seed, cond, n_pods), cal)
    K = len(cal.classes)
    offset_cell = replay_synth.OFFSET_CELL[0] * K + replay_synth.OFFSET_CELL[1]
    off = offset_cell if "offset" in replay_synth.COND[cond] else -1
    guarded = sum(v for j, v in enumerate(result.guarded) if j != off)
    raw = sum(v for j, v in enumerate(result.raw) if j != off)
    hours = sum(v for j, v in enumerate(result.cell_hours) if j != off)
    return guarded, raw, result.raw[off] if off >= 0 else 0, hours  # est2: offset cell unguarded


def _cal_job(seed: int) -> tuple[list[int], list[int], list[float], list[float]]:
    run = _run(seed, "C0_iid", 30, arm="calibration")
    classes, pods = replay_synth.class_names(), replay_synth.pod_names(30)
    k_index = {name: i for i, name in enumerate(classes)}
    p_index = {name: i for i, name in enumerate(pods)}
    ev = run.evidence
    return (
        [k_index[e.cls] for e in ev],
        [p_index[e.pod] for e in ev],
        [math.log(e.size) for e in ev],
        [calibrate.log_service_ms(e.svc_us) for e in ev],
    )


def _slice(cal: calibrate.Calibration, n_pods: int) -> calibrate.Calibration:
    return calibrate.Calibration(
        cal.classes, cal.pods[:n_pods], cal.a, cal.b, cal.s2, cal.alpha0[:n_pods], cal.runs
    )


def est2_jobs(conditions: Sequence[str]) -> list[tuple[int, str, int]]:
    """EST-2's healthy job list (est2.py __main__): seeds from 75000 in COND × design order."""
    jobs, seed = [], EST2_SEED0
    for cond in replay_synth.COND:
        for n_pods, reps in EST2_DESIGN:
            for _ in range(reps):
                if cond in conditions:
                    jobs.append((seed, cond, n_pods))
                seed += 1
    return jobs


def _stored(name: str) -> list[dict[str, str]]:
    with (replay_adapter.SIM / "audit6" / "results" / name).open(encoding="utf-8") as source:
        return list(csv.DictReader(source))


def _map(pool: ProcessPoolExecutor, fn: Any, jobs: Sequence[Any]) -> list[Any]:
    return list(pool.map(fn, jobs, chunksize=1))


def part_noise(pool: ProcessPoolExecutor, out: TextIO) -> bool:
    """D-044 acceptance: σ = 0 → every assessed interval includes 0; σ > 0 → ≥ 90 % of assessed
    intervals (all, class, pod and cell rows) cover the truth, and the median relative bias over
    assessed cells is within ±10 % for every (σ, θ)."""
    tau = replay_adapter.frozen_constants().tau_ms
    jobs, seed = [], NOISE_SEED0
    for sigma in SIGMAS:
        for theta in THETAS_MS:
            for _ in range(NOISE_RUNS):
                jobs.append((seed, sigma, theta))
                seed += 1
    cells = _map(pool, _noise_job, jobs)
    pods, classes = replay_synth.pod_names(5), replay_synth.class_names()
    print(
        "(i) noise recovery [SIM], D-044 (R = 5, 40 receipts/s per pod, 600 s, 10 runs/row)",
        file=out,
    )
    print("sigma theta_s scope name assessed truth estimate lo95 hi95 covered", file=out)
    zero_ok, covered_n, assessed_n, bias_ok, i = True, 0, 0, True, 0
    summaries = []
    for sigma in SIGMAS:
        for theta in THETAS_MS:
            group = cells[i : i + NOISE_RUNS]
            i += NOISE_RUNS
            truth = sigma * math.sqrt(theta / (theta + tau))
            rows = noise.aggregate(group, pods, classes, np.random.default_rng(BOOTSTRAP_SEED))
            pair_cov = pair_n = 0
            for row in rows:
                if not row.assessed:
                    if row.scope != "cell":
                        print(
                            f"{sigma:.2f} {theta / 1000:.0f} {row.scope} {row.name} "
                            f"{noise.NOT_ASSESSED.replace(' ', '_')} {truth:.4f} - - - -",
                            file=out,
                        )
                    continue
                covered = row.lo95 <= truth + 1e-12 and truth - 1e-12 <= row.hi95
                pair_n += 1
                pair_cov += covered
                if row.scope != "cell":
                    print(
                        f"{sigma:.2f} {theta / 1000:.0f} {row.scope} {row.name} yes {truth:.4f} "
                        f"{row.slow_noise_sd:.4f} {row.lo95:.4f} {row.hi95:.4f} "
                        f"{'yes' if covered else 'NO'}",
                        file=out,
                    )
            cell_rows = [r for r in rows if r.scope == "cell" and r.assessed]
            if sigma == 0:
                zero_ok &= pair_cov == pair_n
                bias = math.nan
            else:
                covered_n += pair_cov
                assessed_n += pair_n
                bias = float(np.median([(r.slow_noise_sd - truth) / truth for r in cell_rows]))
                bias_ok &= abs(bias) <= 0.10
            not_assessed = sum(1 for r in rows if r.scope == "cell" and not r.assessed)
            summaries.append(
                f"{sigma:.2f} {theta / 1000:.0f}: assessed intervals covering {pair_cov}/{pair_n}; "
                f"assessed cells {len(cell_rows)}, not assessed {not_assessed}; "
                f"median relative bias {bias:+.3f}"
            )
    for line in summaries:
        print(line, file=out)
    coverage = covered_n / assessed_n if assessed_n else math.nan
    print(f"sigma=0: every assessed interval includes 0: {'yes' if zero_ok else 'NO'}", file=out)
    print(
        f"sigma>0: coverage {covered_n}/{assessed_n} = {coverage:.3f} (need ≥ 0.90); "
        f"|median bias| ≤ 10 % for every pair: {'yes' if bias_ok else 'NO'}",
        file=out,
    )
    ok = zero_ok and coverage >= 0.90 and bias_ok
    print(f"(i) {'PASS' if ok else 'FAIL'}", file=out)
    return ok


def _est2_table(
    pool: ProcessPoolExecutor,
    conditions: Sequence[str],
    fitted: calibrate.Calibration | None,
    out: TextIO,
) -> bool:
    jobs = est2_jobs(conditions)
    order = sorted(range(len(jobs)), key=lambda i: -jobs[i][2])  # large R first
    results = _map(pool, _est2_job, [(*jobs[i], fitted) for i in order])
    by_job = dict(zip(order, results, strict=True))
    stored = {
        (r["cond"], r["metric"]): r
        for r in _stored("est2_summary.csv")
        if r["rule"] == "frozen_z1.645_2t"
    }
    per_seed = {
        int(r["seed"]): int(r["acc_guarded"])
        for r in _stored("est2_healthy.csv")
        if r["rule"] == "frozen_z1.645_2t"
    }
    totals: dict[str, list[float]] = defaultdict(lambda: [0, 0, 0, 0.0, 0, 0])
    for i, (seed, cond, _) in enumerate(jobs):
        guarded, raw, offset, hours = by_job[i]
        t = totals[cond]
        t[0] += guarded
        t[1] += raw
        t[2] += offset
        t[3] += hours
        t[4] += 1
        t[5] += int(per_seed.get(seed) == guarded)
    print(
        "cond runs cell_hours accusations rate lo95 hi95 est2_rate est2_lo est2_hi inside "
        "same_count_runs",
        file=out,
    )
    ok = True
    for cond in conditions:
        guarded, _, offset, hours, n, same = totals[cond]
        lo, hi = replay.poisson_interval(int(guarded), hours)
        rate = guarded / hours
        ref = stored[(cond, "acc_guarded")]
        r_lo, r_hi = float(ref["lo"]), float(ref["hi"])
        inside = r_lo - 1e-12 <= rate <= r_hi + 1e-12
        if cond in GATING:
            ok &= inside
        print(
            f"{cond} {int(n)} {hours:.1f} {int(guarded)} {rate:.4f} {lo:.4f} {hi:.4f} "
            f"{float(ref['rate']):.4f} {r_lo:.4f} {r_hi:.4f} {'yes' if inside else 'NO'} "
            f"{int(same)}/{int(n)}" + (f" offset_cell_acc={int(offset)}" if offset else ""),
            file=out,
        )
    return ok


def part_est2(pool: ProcessPoolExecutor, out: TextIO) -> bool:
    print("(ii) EST-2 reproduction [SIM], EST-2 calibration constants and seeds", file=out)
    ok = _est2_table(pool, list(replay_synth.COND), None, out)
    print(
        f"(ii) {'PASS' if ok else 'FAIL'}: C0, C2c, C3 inside the stored EST-2 intervals", file=out
    )
    return ok


def part_fitted(pool: ProcessPoolExecutor, out: TextIO) -> None:
    samples = _map(pool, _cal_job, [CAL_SEED0 + i for i in range(CAL_RUNS)])
    cls, pod, xs, ys = ([v for s in samples for v in s[i]] for i in range(4))
    fit = calibrate.fit(cls, pod, xs, ys, len(replay_synth.class_names()), 30)
    seeds = f"{CAL_SEED0}–{CAL_SEED0 + CAL_RUNS - 1}"
    fitted = calibrate.Calibration(
        replay_synth.class_names(),
        replay_synth.pod_names(30),
        fit.a,
        fit.b,
        fit.s2,
        fit.alpha0,
        (f"synthetic calibration streams {seeds}",),
    )
    frozen = replay_synth.frozen_calibration(30)

    def worst(x: Sequence[float], y: Sequence[float]) -> float:
        return max(abs(u - v) for u, v in zip(x, y, strict=True))

    ratios = [u / v for u, v in zip(fit.s2, frozen.s2, strict=True)]
    print("(iii) fitted calibration [SIM] (report only)", file=out)
    print(
        f"fitted vs frozen: max |Δa| {worst(fit.a, frozen.a):.4f}, "
        f"max |Δb| {worst(fit.b, frozen.b):.4f}, s2 ratio {min(ratios):.3f}–{max(ratios):.3f}, "
        f"max |Δα0| {worst(fit.alpha0, frozen.alpha0):.4f}",
        file=out,
    )
    _est2_table(pool, list(GATING), fitted, out)


def selftest(workers: int = 4, out: TextIO = sys.stdout) -> int:
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        stamps = [time.monotonic()]
        ok_noise = part_noise(pool, out)
        stamps.append(time.monotonic())
        ok_est2 = part_est2(pool, out)
        stamps.append(time.monotonic())
        part_fitted(pool, out)
        stamps.append(time.monotonic())
    parts = ", ".join(f"{b - a:.0f} s" for a, b in zip(stamps, stamps[1:], strict=False))
    print(
        f"selftest runtime {time.monotonic() - start:.0f} s (parts {parts}; {workers} workers)",
        file=out,
    )
    return 0 if ok_noise and ok_est2 else 1
