"""Synthetic healthy receipt streams for the replay selftest (P-M2.3a; every result is `SIM`).

:func:`receipts` reproduces ``sim/audit6/est2.py`` ``receipts`` (EST-2's generator, PREREG_AUDIT6)
call for call on the same ``random.Random``, but yields the raw service time S (ms) and the size x
as well as the residual, so a stream can be written in the real loadgen-record and receipt v2
schemas (brief §E9) and pushed through the real join, calibration and replay path. est2.py itself is
not imported at runtime because it imports pandas; ``runner/tests/test_replay_synth.py`` checks that
:data:`COND` equals ``est2.COND`` and that the yielded (t, b, k, r) equal est2's for every
condition. The frozen model (``base_ms``, ``noise``, ``MIX0``, ``SIZE_SIG``, ``SPEED``) and
calibration (``mu_log``, ``AL0``) come read-only through :mod:`graybench_runner.replay_adapter`.
"""

from __future__ import annotations

import gzip
import json
import math
import random
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from graybench_runner import calibrate, replay_adapter, runjoin

# est2.COND, copied (cited above; equality tested).
COND: dict[str, dict[str, Any]] = {
    "C0_iid": {},
    "C1_bursty": {"burst": (5.0, 20000.0, 2000.0)},
    "C2a_cellcorr_0.05": {"cellou": (0.05, 2000.0)},
    "C2b_cellcorr_0.15": {"cellou": (0.15, 2000.0)},
    "C2c_cellcorr_0.30": {"cellou": (0.30, 2000.0)},
    "C3_podcorr_0.30": {"podou": (0.30, 5000.0)},
    "C4a_offset_0.20": {"offset": 0.20},
    "C4b_offset_0.30": {"offset": 0.30},
    "C5_mixshift": {"mixshift": [0.5, 0.5, 3.0, 3.0, 1.0, 1.0]},
    "C6_heavytail": {"strag": (0.02, 8.0)},
    "C7_lowrate": {"perpod": 4.0},
}
OFFSET_CELL = (1, 2)  # est2: pod 1, class 2 carries the C4 offset

Raw = tuple[float, int, int, float, float, float]
"""(t ms, pod, class, S ms, size x, est2 residual r)."""


def _model() -> Any:
    return replay_adapter.frozen_module("gripsim2.model")


def class_names() -> tuple[str, ...]:
    model = _model()
    return tuple(str(name) for name in model.NAMES[: model.K])


def pod_names(n_pods: int) -> tuple[str, ...]:
    return tuple(f"pod-{b:02d}" for b in range(n_pods))


def speeds(n_pods: int) -> list[float]:
    """est2.speeds: frozen SPEED for R ≤ 5, else simx.ensure_pods (extends AL0 in memory)."""
    if n_pods <= 5:
        return [float(v) for v in _model().SPEED]
    simx = replay_adapter.frozen_module("simx")
    return [float(v) for v in simx.ensure_pods(n_pods)]


def frozen_calibration(n_pods: int) -> calibrate.Calibration:
    """EST-2's own calibration constants: policies A, B, S2 and AL0 (pods ≥ 5 via ensure_pods)."""
    speeds(n_pods)
    p = replay_adapter.frozen_module("gripsim2.policies")
    return calibrate.Calibration(
        classes=class_names(),
        pods=pod_names(n_pods),
        a=tuple(float(v) for v in p.A),
        b=tuple(float(v) for v in p.B),
        s2=tuple(float(v) for v in p.S2),
        alpha0=tuple(float(v) for v in p.AL0[:n_pods]),
        runs=("frozen cal.pkl (EST-2 constants)",),
    )


def _ou_step(x: float, sd: float, theta: float, dt: float, rng: random.Random) -> float:
    if dt <= 0:
        return x
    a = math.exp(-dt / theta)
    return x * a + sd * math.sqrt(1.0 - a * a) * rng.gauss(0.0, 1.0)


def receipts(
    rng: random.Random,
    n_pods: int,
    sp: list[float],
    duration_ms: float,
    cond: Mapping[str, Any],
    perpod: float,
) -> Iterator[Raw]:
    """est2.receipts (healthy form, no fault), yielding (t, b, k, S, x, r) in time order."""
    m = _model()
    pol = replay_adapter.frozen_module("gripsim2.policies")
    K = m.K
    mix = [m.MIX0[k] for k in range(K)]
    total = sum(mix)
    mix = [v / total for v in mix]
    ev = []
    burst = cond.get("burst")
    for b in range(n_pods):
        for k in range(K):
            lam = perpod * mix[k] / 1000.0
            shift = max(cond["mixshift"][k], 1.0) if "mixshift" in cond else 1.0
            lam_max = lam * (burst[0] if burst else 1.0) * shift
            t = rng.expovariate(lam_max)
            while t < duration_ms:
                ev.append((t, b, k))
                t += rng.expovariate(lam_max)
    ev.sort()
    bwin = []
    if burst:
        t = rng.expovariate(1.0 / burst[1])
        while t < duration_ms:
            d = rng.expovariate(1.0 / burst[2])
            bwin.append((t, t + d))
            t += d + rng.expovariate(1.0 / burst[1])
    bi = 0
    cell_x: dict[tuple[int, int], float] = {}
    cell_t: dict[tuple[int, int], float] = {}
    pod_x: dict[int, float] = {}
    pod_t: dict[int, float] = {}
    for t, b, k in ev:
        mult = 1.0
        if "mixshift" in cond:
            shift_k = cond["mixshift"][k] if t >= duration_ms / 2 else 1.0
            mult *= shift_k / max(cond["mixshift"][k], 1.0)
        if burst:
            while bi < len(bwin) and bwin[bi][1] < t:
                bi += 1
            inb = bi < len(bwin) and bwin[bi][0] <= t <= bwin[bi][1]
            mult *= 1.0 if inb else 1.0 / burst[0]
        if mult < 1.0 and rng.random() > mult:
            continue
        x = rng.lognormvariate(0, m.SIZE_SIG)
        S = m.base_ms(k, x) * sp[b] * m.noise(rng, k)
        if "strag" in cond and rng.random() < cond["strag"][0]:
            S *= cond["strag"][1]
        if "cellou" in cond:
            sd, th = cond["cellou"]
            j = (b, k)
            start = rng.gauss(0.0, sd)  # est2 evaluates dict.get's default eagerly
            cell_x[j] = _ou_step(cell_x.get(j, start), sd, th, t - cell_t.get(j, t), rng)
            cell_t[j] = t
            S *= math.exp(cell_x[j])
        if "podou" in cond:
            sd, th = cond["podou"]
            start = rng.gauss(0.0, sd)
            pod_x[b] = _ou_step(pod_x.get(b, start), sd, th, t - pod_t.get(b, t), rng)
            pod_t[b] = t
            S *= math.exp(pod_x[b])
        if "offset" in cond and (b, k) == OFFSET_CELL:
            S *= math.exp(cond["offset"])
        r = math.log(max(S, 0.5)) - pol.mu_log(k, x) - pol.AL0[b]
        r = -1.2 if r < -1.2 else (2.5 if r > 2.5 else r)
        yield t, b, k, S, x, r


Records = tuple[list[runjoin.Located], list[list[runjoin.Located]]]


def records(stream: Iterator[Raw], *, seed: int, n_pods: int) -> Records:
    """Loadgen records (time order) and receipts (per pod) in the real schemas (brief §E9).

    Loadgen clock: ``t_done_us = round(t·1000)``, T0 = 0. Receipts carry ``svc_us = round(S·1000)``.
    """
    classes, pods = class_names(), pod_names(n_pods)
    requests: list[runjoin.Located] = []
    by_pod: list[list[runjoin.Located]] = [[] for _ in range(n_pods)]
    for i, (t, b, k, S, x, _) in enumerate(stream):
        lid = f"{seed}-{i}"
        t_done, svc = round(t * 1000), round(S * 1000)
        request = {
            "rid": f"r{i}",
            "lid": lid,
            "class": classes[k],
            "size": x,
            "gateway": "gw0",
            "t_send_us": t_done - svc,
            "t_done_us": t_done,
            "status": 200,
            "pod": pods[b],
            "err": "",
            "feedback_header": False,
        }
        receipt = {
            "v": 2,
            "rid": f"r{i}",
            "pod": pods[b],
            "ep": 1,
            "cls": classes[k],
            "svc_us": svc,
            "wait_us": 0,
            "qlen": 0,
            "inf": 0,
            "acnt": len(by_pod[b]) + 1,
            "out": "ok",
            "lid": lid,
            "t_pod_us": t_done,
        }
        requests.append((lid, request))
        by_pod[b].append((lid, receipt))
    return requests, by_pod


def _meta(
    run_id: str, seed: int, arm: str, window_s: tuple[float, float]
) -> tuple[dict[str, object], dict[str, object]]:
    window = {"start_s": window_s[0], "end_s": window_s[1]}
    return {"run_id": run_id, "arm": arm, "seed": seed}, {"t0_us": 0, "measured_window": window}


def to_run(
    stream: Iterator[Raw],
    *,
    run_id: str,
    seed: int,
    n_pods: int,
    window_s: tuple[float, float],
    arm: str = "selftest",
) -> runjoin.RunData:
    """Join the records in memory with :func:`runjoin.join` (receipts presented pod by pod)."""
    requests, by_pod = records(stream, seed=seed, n_pods=n_pods)
    meta, summary = _meta(run_id, seed, arm, window_s)
    return runjoin.join(meta, summary, requests, (item for rows in by_pod for item in rows))


def write_run_dir(
    stream: Iterator[Raw],
    directory: Path,
    *,
    seed: int,
    n_pods: int,
    window_s: tuple[float, float],
    arm: str = "selftest",
) -> Path:
    """Write the records as a collected run directory (requests.jsonl.gz, receipts-<pod>.jsonl)."""
    requests, by_pod = records(stream, seed=seed, n_pods=n_pods)
    meta, summary = _meta(directory.name, seed, arm, window_s)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    (directory / "loadgen_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    with gzip.open(directory / "requests.jsonl.gz", "wt", encoding="utf-8") as sink:
        for _, request in requests:
            sink.write(json.dumps(request) + "\n")
    for b, rows in enumerate(by_pod):
        lines = "".join(json.dumps(receipt) + "\n" for _, receipt in rows)
        (directory / f"receipts-{pod_names(n_pods)[b]}.jsonl").write_text(lines, encoding="utf-8")
    return directory
