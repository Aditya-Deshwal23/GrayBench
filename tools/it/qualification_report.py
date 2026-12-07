"""Host qualification report for P-M1.7c (D-053, deploy/TESTBED.md §12.0). Standard library only.

  qualification_report.py use <run_dir> [<fixed_cpu> <shared_cpu>]
  qualification_report.py series <series_dir> <powermetrics.txt> [<out.json>]

`use` (budget v3 rule, §12.0): mean CPU use per role over the run's measured window from the
sampler v2 node logs (container cgroups for svc / toxiproxy / postgres, pod cgroups for the
rest), the per-second p99 of every pod, and the split of <shared_cpu> (default 2.0) between the
five svc containers and Postgres in proportion to their mean use:
svc container = floor(shared × u_svc / (u_svc + u_pg) / 5) to 10m, Postgres = shared − 5 × svc.

`series` (D-053 verdict): reads <series_dir>/series.tsv (tools/it/stability_series.sh) and each
run's outputs, then applies
  (a) every run's svc_healthy verdict is "PASS 6/6 checks" (20/20 for D-053);
  (b) c_w = Σ_svc pods [U_p(t_e) − U_p(t_s)] ÷ measured_window.sent, U_p = pod cgroup
      cpu.stat usage_usec linearly interpolated at the VM times t_s = t_ready + warmup_s and
      t_e = t_ready + duration_s (t_ready = loadgen "schedule ready" time); max/min ≤ 1.15. If any
      run lacks c_w, (b) uses the IT's whole-run svc_cpu_per_request_ms for all runs (stated).
Report-only per run: powermetrics thermal pressure levels and E-/S-cluster active residency and
frequency (samples whose host time stamp lies in [t_s, t_e]), CPU power, VM busy cores (median,
max of timeline.json bins in the window), CFS throttling of the svc containers and the Postgres
container over the window, macOS load1; per class the sample sd of ln(p99 ms); first half vs
second half of the series. Writes <out.json> (default <series_dir>/qualification_report.json)
and prints markdown.
"""

from __future__ import annotations

import json
import math
import os
import re
import statistics
import sys
from datetime import datetime
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import stall_timeline as st  # noqa: E402

RATIO_MAX = 1.15
PASS_TEXT = "PASS 6/6 checks"
SVC_PODS = 5
CLASSES = ("read", "list", "search", "export")


# --- counters ------------------------------------------------------------------------------------


def interp(series: list[tuple[float, float]], t: float) -> float | None:
    """Linear interpolation of a cumulative counter at time t; None outside the sampled span."""
    if not series or t < series[0][0] or t > series[-1][0]:
        return None
    for (t0, v0), (t1, v1) in zip(series, series[1:], strict=False):
        if t0 <= t <= t1:
            return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return series[-1][1] if t == series[-1][0] else None


def counter_series(
    recs: list[dict[str, Any]], scope: str, key: str, field: str
) -> list[tuple[float, float]]:
    """(vm_time, value) of one pod ("pods") or container ("containers") counter, time-ordered."""
    out = [
        (float(r["vm_time"]), float(r[scope][key][field]))
        for r in recs
        if r.get("kind") == "node" and key in r.get(scope, {}) and field in r[scope][key]
    ]
    return sorted(out)


def window_delta(
    recs: list[dict[str, Any]], scope: str, key: str, field: str, t_s: float, t_e: float
) -> float | None:
    s = counter_series(recs, scope, key, field)
    a, b = interp(s, t_s), interp(s, t_e)
    return None if a is None or b is None else b - a


def per_second_cores(
    recs: list[dict[str, Any]], scope: str, key: str, t_s: float, t_e: float
) -> list[float]:
    s = counter_series(recs, scope, key, "usage_usec")
    return [
        (v1 - v0) / 1e6 / (t1 - t0)
        for (t0, v0), (t1, v1) in zip(s, s[1:], strict=False)
        if t1 > t0 and t_s <= (t0 + t1) / 2 < t_e
    ]


# --- one run ----------------------------------------------------------------------------------


def load_run(run_dir: str) -> dict[str, Any]:
    """Inputs of one svc_healthy run directory (sampler v2 required for the window quantities)."""
    summary = json.load(open(f"{run_dir}/loadgen_summary.json", encoding="utf-8"))
    pods_ps = [f"{run_dir}/{n}" for n in ("pods_before.json", "pods_after.json")]
    pods_ps = [p for p in pods_ps if os.path.exists(p)]
    sampler = f"{run_dir}/sampler"
    recs: list[dict[str, Any]] = []
    if os.path.exists(f"{sampler}/meta.json"):
        recs, _ = st.load_samples(sampler)
    t_ready = st.schedule_ready_time(f"{run_dir}/loadgen.log")
    mw = summary["measured_window"]
    return {
        "summary": summary,
        "pods": st.load_pods(pods_ps),
        "ctrs": st.load_containers(pods_ps),
        "recs": recs,
        "t_ready": t_ready,
        "t_s": t_ready + float(mw["start_s"]),
        "t_e": t_ready + float(mw["end_s"]),
        "n_w": int(mw["sent"]),
    }


def svc_cpu_per_request_window(run: dict[str, Any]) -> float | None:
    """c_w in ms (rule (b)); None if no svc pod has samples on both sides of the window."""
    total, n = 0.0, 0
    for uid, meta in run["pods"].items():
        if meta["role"] != "svc":
            continue
        d = window_delta(run["recs"], "pods", uid, "usage_usec", run["t_s"], run["t_e"])
        if d is not None:
            total += d
            n += 1
    if n == 0 or run["n_w"] <= 0:
        return None
    return total / 1e3 / run["n_w"]


def container_window(run: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Per container "<pod>/<container>": role, mean cores and CFS throttling over the window."""
    out: dict[str, dict[str, float]] = {}
    keys = {k for r in run["recs"] if r.get("kind") == "node" for k in r.get("containers", {})}
    dur = run["t_e"] - run["t_s"]
    for cid in sorted(keys):
        meta = run["ctrs"].get(cid)
        if not meta:
            continue
        pod = run["pods"].get(meta["pod_uid"], {"name": meta["pod_uid"][:8], "role": "unknown"})
        use = window_delta(run["recs"], "containers", cid, "usage_usec", run["t_s"], run["t_e"])
        if use is None:
            continue
        row: dict[str, Any] = {"role": pod["role"], "container": meta["container"]}
        row["cores"] = use / 1e6 / dur
        for f in ("nr_throttled", "nr_periods", "throttled_usec"):
            d = window_delta(run["recs"], "containers", cid, f, run["t_s"], run["t_e"])
            row[f] = d if d is not None else math.nan
        out[f"{pod['name']}/{meta['container']}"] = row
    return out


def pod_window(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Per pod: role, mean cores over the window and the p99 of its 1 s samples."""
    out: dict[str, dict[str, Any]] = {}
    dur = run["t_e"] - run["t_s"]
    for uid, meta in run["pods"].items():
        use = window_delta(run["recs"], "pods", uid, "usage_usec", run["t_s"], run["t_e"])
        if use is None:
            continue
        sec = per_second_cores(run["recs"], "pods", uid, run["t_s"], run["t_e"])
        out[meta["name"]] = {
            "role": meta["role"],
            "ns": meta["ns"],
            "cores": use / 1e6 / dur,
            "p99_1s": st.pct(sec, 99),
            "n_1s": len(sec),
        }
    return out


def split_budget(u_svc: float, u_pg: float, shared: float) -> tuple[int, int]:
    """Budget v3 rule: (svc container millicores, Postgres millicores)."""
    svc_m = int(math.floor(shared * 1000 * u_svc / (u_svc + u_pg) / SVC_PODS / 10)) * 10
    return svc_m, int(round(shared * 1000)) - SVC_PODS * svc_m


def cmd_use(argv: list[str]) -> None:
    run_dir = argv[0]
    fixed = float(argv[1]) if len(argv) > 1 else 1.6
    shared = float(argv[2]) if len(argv) > 2 else 2.0
    run = load_run(run_dir)
    if not run["recs"]:
        raise SystemExit(f"{run_dir}: no sampler v2 data")
    ctr = container_window(run)
    pods = pod_window(run)
    u_svc = sum(v["cores"] for v in ctr.values() if v["role"] == "svc" and v["container"] == "svc")
    u_tox = sum(
        v["cores"] for v in ctr.values() if v["role"] == "svc" and v["container"] == "toxiproxy"
    )
    u_pg = sum(
        v["cores"] for v in ctr.values() if v["role"] == "postgres" and v["container"] == "postgres"
    )
    svc_m, pg_m = split_budget(u_svc, u_pg, shared)
    out = {
        "run_dir": run_dir,
        "window_vm": [run["t_s"], run["t_e"]],
        "u_svc_containers": u_svc,
        "u_toxiproxy_containers": u_tox,
        "u_postgres_container": u_pg,
        "fixed_cpu": fixed,
        "shared_cpu": shared,
        "svc_container_m": svc_m,
        "postgres_m": pg_m,
        "containers": ctr,
        "pods": pods,
    }
    json.dump(out, open(f"{run_dir}/budget_use.json", "w", encoding="utf-8"), indent=1)
    dur = run["t_e"] - run["t_s"]
    print(f"measured window {dur:.1f} s (VM {run['t_s']:.3f} … {run['t_e']:.3f})")
    print("\n| pod | role | mean cores | p99 of 1 s samples | 1 s samples |\n|---|---|---|---|---|")
    for name, v in sorted(pods.items(), key=lambda kv: (kv[1]["role"], kv[0])):
        print(f"| {name} | {v['role']} | {v['cores']:.4f} | {v['p99_1s']:.4f} | {v['n_1s']} |")
    print(
        "\n| container | role | mean cores | throttled periods / periods | throttled s |\n"
        "|---|---|---|---|---|"
    )
    for name, v in sorted(ctr.items()):
        if v["role"] in ("svc", "postgres"):
            print(
                f"| {name} | {v['role']} | {v['cores']:.4f} | "
                f"{v['nr_throttled']:.0f} / {v['nr_periods']:.0f} | "
                f"{v['throttled_usec'] / 1e6:.2f} |"
            )
    share = u_svc / (u_svc + u_pg) if u_svc + u_pg > 0 else math.nan
    print(
        f"\nu_svc (5 svc containers) {u_svc:.4f} cores, u_pg (postgres container) {u_pg:.4f} cores "
        f"→ svc share {share:.4f}; toxiproxy containers {u_tox:.4f} cores"
    )
    print(
        f"budget v3 split of {shared:g} CPU: svc container {svc_m}m × {SVC_PODS} = "
        f"{svc_m * SVC_PODS}m, postgres {pg_m}m; with the fixed {fixed:g} CPU: "
        f"{fixed + shared:g} CPU (+ 0.4 reserve)"
    )


# --- powermetrics -----------------------------------------------------------------------------

_HDR = re.compile(r"^\*\*\* Sampled system activity \((.+?)\) \(([\d.]+)ms elapsed\) \*\*\*")
_CL = re.compile(r"^([A-Z])-Cluster HW active (residency|frequency):\s+([\d.]+)")
_PRESS = re.compile(r"^Current pressure level:\s+(\S+)")
_CPU_W = re.compile(r"^CPU Power:\s+([\d.]+) mW")


def parse_powermetrics(path: str) -> list[dict[str, Any]]:
    """One record per sample: t (epoch s, the header time = end of the sample), elapsed_ms,
    pressure, cluster residency (%) and frequency (MHz) by cluster letter, cpu_mw."""
    out: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        m = _HDR.match(line)
        if m:
            stamp = " ".join(m.group(1).split())
            t = datetime.strptime(stamp, "%a %b %d %H:%M:%S %Y %z").timestamp()
            cur = {"t": t, "elapsed_ms": float(m.group(2)), "res": {}, "freq": {}}
            out.append(cur)
            continue
        if cur is None:
            continue
        if m := _CL.match(line):
            cur["res" if m.group(2) == "residency" else "freq"][m.group(1)] = float(m.group(3))
        elif m := _PRESS.match(line):
            cur["pressure"] = m.group(1)
        elif m := _CPU_W.match(line):
            cur["cpu_mw"] = float(m.group(1))
    return out


def thermal_window(samples: list[dict[str, Any]], t_s: float, t_e: float) -> dict[str, Any]:
    sel = [s for s in samples if t_s <= s["t"] <= t_e]
    levels: dict[str, int] = {}
    for s in sel:
        lv = s.get("pressure", "missing")
        levels[lv] = levels.get(lv, 0) + 1

    def mean(xs: list[float]) -> float:
        return statistics.fmean(xs) if xs else math.nan

    clusters = sorted({c for s in sel for c in s["res"]})
    return {
        "samples": len(sel),
        "pressure": levels,
        "non_nominal": sum(v for k, v in levels.items() if k != "Nominal"),
        "residency": {c: mean([s["res"][c] for s in sel if c in s["res"]]) for c in clusters},
        "freq_mhz": {c: mean([s["freq"][c] for s in sel if c in s["freq"]]) for c in clusters},
        "cpu_mw": mean([s["cpu_mw"] for s in sel if "cpu_mw" in s]),
    }


# --- series -----------------------------------------------------------------------------------


def read_tsv(path: str) -> list[dict[str, str]]:
    lines = [x.rstrip("\n").split("\t") for x in open(path, encoding="utf-8") if x.strip()]
    head = lines[0]
    return [dict(zip(head, x, strict=False)) for x in lines[1:]]


def run_row(row: dict[str, str], pm: list[dict[str, Any]]) -> dict[str, Any]:
    d = row["run_dir"]
    out: dict[str, Any] = {
        "seed": int(row["seed"]),
        "run_dir": d,
        "result": row.get("result", ""),
        "pass": PASS_TEXT in row.get("result", ""),
    }
    rep = json.load(open(f"{d}/svc_report.json", encoding="utf-8"))
    out["p99_ms"] = {c["class"]: c["p99_ms"] for c in rep["classes"]}
    out["non2xx"] = sum(c["non2xx"] for c in rep["classes"])
    out["c_run_ms"] = rep.get("svc_cpu_per_request_ms", math.nan)
    run = load_run(d)
    out["n_w"] = run["n_w"]
    out["window_vm"] = [run["t_s"], run["t_e"]]
    out["c_w_ms"] = svc_cpu_per_request_window(run) if run["recs"] else None
    ctr = container_window(run) if run["recs"] else {}

    def thr(role: str, name: str) -> dict[str, float]:
        rows = [v for v in ctr.values() if v["role"] == role and v["container"] == name]
        return {
            "containers": len(rows),
            "throttled": sum(v["nr_throttled"] for v in rows),
            "periods": sum(v["nr_periods"] for v in rows),
            "throttled_s": sum(v["throttled_usec"] for v in rows) / 1e6,
            "cores": sum(v["cores"] for v in rows),
        }

    out["svc_ctr"] = thr("svc", "svc")
    out["pg_ctr"] = thr("postgres", "postgres")
    busy: list[float] = []
    load: list[float] = []
    tl_p = f"{d}/timeline.json"
    if os.path.exists(tl_p):
        tl = json.load(open(tl_p, encoding="utf-8"))
        k0 = float(run["summary"]["measured_window"]["start_s"])
        k1 = float(run["summary"]["measured_window"]["end_s"])
        for b in tl.get("bins", []):
            if k0 <= b["k"] < k1:
                if "vm_busy_cores" in b:
                    busy.append(float(b["vm_busy_cores"]))
                if "host_load1" in b:
                    load.append(float(b["host_load1"]))
    out["vm_busy_median"] = statistics.median(busy) if busy else math.nan
    out["vm_busy_max"] = max(busy) if busy else math.nan
    out["host_load1_median"] = statistics.median(load) if load else math.nan
    qm_p = f"{d}/quiet_machine.json"
    if os.path.exists(qm_p):
        qm = json.load(open(qm_p, encoding="utf-8"))
        la = qm.get("macos_loadavg_before", "")
        nums = re.findall(r"[\d.]+", la)
        out["host_load1_before"] = float(nums[0]) if nums else math.nan
    out["thermal"] = thermal_window(pm, run["t_s"], run["t_e"])
    return out


def log_p99_stats(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    res: dict[str, dict[str, float]] = {}
    for c in CLASSES:
        v = [math.log(r["p99_ms"][c]) for r in rows if r["p99_ms"].get(c, 0) > 0]
        if not v:
            continue
        res[c] = {
            "n": len(v),
            "median": statistics.median(v),
            "min": min(v),
            "max": max(v),
            "sd": statistics.stdev(v) if len(v) > 1 else math.nan,
        }
    return res


def verdict(rows: list[dict[str, Any]], expected_runs: int) -> dict[str, Any]:
    n_pass = sum(1 for r in rows if r["pass"])
    a_ok = len(rows) == expected_runs and n_pass == expected_runs
    cw = [r["c_w_ms"] for r in rows]
    quantity = "c_w_ms"
    if any(x is None or not math.isfinite(x) for x in cw):
        quantity = "c_run_ms"
        cw = [r["c_run_ms"] for r in rows]
    vals = [float(x) for x in cw if x is not None]
    ratio = max(vals) / min(vals) if vals and min(vals) > 0 else math.nan
    b_ok = len(vals) == expected_runs and math.isfinite(ratio) and ratio <= RATIO_MAX
    return {
        "runs": len(rows),
        "expected_runs": expected_runs,
        "pass_runs": n_pass,
        "a": a_ok,
        "b_quantity": quantity,
        "b_min_ms": min(vals) if vals else math.nan,
        "b_max_ms": max(vals) if vals else math.nan,
        "b_ratio": ratio,
        "b": b_ok,
        "verdict": "PASS" if a_ok and b_ok else "FAIL",
    }


def half_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cw = [r["c_w_ms"] for r in rows if r["c_w_ms"] is not None]
    lv: dict[str, int] = {}
    for r in rows:
        for k, v in r["thermal"]["pressure"].items():
            lv[k] = lv.get(k, 0) + v
    res: dict[str, list[float]] = {}
    for r in rows:
        for c, x in r["thermal"]["residency"].items():
            if math.isfinite(x):
                res.setdefault(c, []).append(x)
    return {
        "runs": len(rows),
        "pass": sum(1 for r in rows if r["pass"]),
        "c_w_mean": statistics.fmean(cw) if cw else math.nan,
        "c_w_min": min(cw) if cw else math.nan,
        "c_w_max": max(cw) if cw else math.nan,
        "median_p99_ms": {
            c: statistics.median([r["p99_ms"][c] for r in rows if c in r["p99_ms"]])
            for c in CLASSES
            if any(c in r["p99_ms"] for r in rows)
        },
        "pressure": lv,
        "residency_mean": {c: statistics.fmean(v) for c, v in sorted(res.items())},
    }


def fmt(x: Any, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def cmd_series(argv: list[str], expected_runs: int = 20) -> None:
    sdir, pm_path = argv[0], argv[1]
    out_p = argv[2] if len(argv) > 2 else f"{sdir}/qualification_report.json"
    pm = parse_powermetrics(pm_path) if os.path.exists(pm_path) else []
    rows = [run_row(r, pm) for r in read_tsv(f"{sdir}/series.tsv") if r.get("run_dir")]
    v = verdict(rows, expected_runs)
    half = len(rows) // 2
    rep = {
        "format": "graybench-qualification-report v1",
        "rule": {"a": f"every run '{PASS_TEXT}'", "b": f"max/min c_w <= {RATIO_MAX}"},
        "verdict": v,
        "runs": rows,
        "log_p99": log_p99_stats(rows),
        "first_half": half_summary(rows[:half]),
        "second_half": half_summary(rows[half:]),
        "powermetrics_samples": len(pm),
    }
    json.dump(rep, open(out_p, "w", encoding="utf-8"), indent=1)
    print(
        "| seed | result | p99 read / list / search / export (ms) | non-2xx | c_w (ms) | "
        "c_run (ms) | "
        "thermal (samples by level) | E / S residency % | E / S MHz | VM busy med / max | "
        "svc ctr thr. periods, s | pg ctr thr. periods, s | load1 before / med |"
    )
    print("|" + "---|" * 13)
    for r in rows:
        p = r["p99_ms"]
        th = r["thermal"]
        lv = ", ".join(f"{k} {n}" for k, n in sorted(th["pressure"].items())) or "—"
        res = " / ".join(fmt(th["residency"].get(c), 1) for c in ("E", "S"))
        fq = " / ".join(fmt(th["freq_mhz"].get(c), 0) for c in ("E", "S"))
        sv, pg = r["svc_ctr"], r["pg_ctr"]
        print(
            f"| {r['seed']} | {'PASS' if r['pass'] else 'FAIL'} | "
            + " / ".join(fmt(p.get(c), 1) for c in CLASSES)
            + f" | {r['non2xx']} | {fmt(r['c_w_ms'])} | {fmt(r['c_run_ms'])} | "
            + f"{lv} | {res} | {fq} | "
            f"{fmt(r['vm_busy_median'])} / {fmt(r['vm_busy_max'])} | "
            f"{fmt(sv['throttled'], 0)}/{fmt(sv['periods'], 0)}, {fmt(sv['throttled_s'], 1)} | "
            f"{fmt(pg['throttled'], 0)}/{fmt(pg['periods'], 0)}, {fmt(pg['throttled_s'], 1)} | "
            f"{fmt(r.get('host_load1_before'))} / {fmt(r['host_load1_median'])} |"
        )
    print("\n| class | median ln p99 (ms) | min | max | sd |\n|---|---|---|---|---|")
    for c, s in rep["log_p99"].items():
        print(
            f"| {c} | {s['median']:.3f} ({math.exp(s['median']):.1f}) | {s['min']:.3f} | "
            f"{s['max']:.3f} | {fmt(s['sd'], 3)} |"
        )
    print(
        "\n| half | runs | PASS | c_w mean (min–max) | median p99 r/l/s/e | thermal | residency |"
    )
    print("|---|---|---|---|---|---|---|")
    for name in ("first_half", "second_half"):
        h = rep[name]
        med = " / ".join(fmt(h["median_p99_ms"].get(c), 1) for c in CLASSES)
        lv = ", ".join(f"{k} {n}" for k, n in sorted(h["pressure"].items())) or "—"
        rs = ", ".join(f"{c} {x:.1f} %" for c, x in h["residency_mean"].items()) or "—"
        print(
            f"| {name} | {h['runs']} | {h['pass']} | {fmt(h['c_w_mean'])} "
            f"({fmt(h['c_w_min'])}–{fmt(h['c_w_max'])}) | {med} | {lv} | {rs} |"
        )
    print(
        f"\nverdict: (a) {v['pass_runs']}/{v['expected_runs']} PASS → "
        f"{'met' if v['a'] else 'NOT met'}; "
        f"(b) {v['b_quantity']} max/min = {fmt(v['b_max_ms'], 3)} / {fmt(v['b_min_ms'], 3)} = "
        f"{fmt(v['b_ratio'], 3)} (≤ {RATIO_MAX}) → {'met' if v['b'] else 'NOT met'}; "
        f"D-053 verdict {v['verdict']}"
    )
    print(f"report: {out_p}")


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "use":
        cmd_use(sys.argv[2:])
    elif len(sys.argv) >= 4 and sys.argv[1] == "series":
        cmd_series(sys.argv[2:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
