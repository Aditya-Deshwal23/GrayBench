"""Observer-effect / acceptance report for P-M1.7b.

Report-only; testbed stability, not B0, not A/A.

  observer_effect_report.py observer <series_dir> [<compare series_report.json>]
  observer_effect_report.py acceptance <series_dir>

Reads <series_dir>/series.tsv (seed, rc, result, run_dir, arm; tools/it/stability_series.sh)
and each run's svc_report.json and timeline.json. Prints markdown and writes
<series_dir>/observer_report.json.

Per run: PASS/FAIL (+ failed checks), non-2xx, client p99 per class, client-side stall episodes
(count, total s); for runs with the v2 sampler also: container-level throttling (svc, Toxiproxy,
Postgres containers: throttled periods and seconds), the max cpu.pressure "some" of never-throttled
pods (per 1 s sample), VM-wide CPU PSI "some" (p50 / max per 1 s sample), macOS load1 (median /
max), and the reader loops' own CPU. Per arm: passes, total non-2xx, episodes, median and sd of
log p99 per class.

Decision rules (P-M1.7b task prompt §3c, applied exactly; arm "off" = OFF, "on" = LIGHT):
  observer:   OFF ≥ 9/10 PASS AND LIGHT ≥ 9/10 PASS → RULE A (heavy sampler a major cause; run
              acceptance); OFF ≤ 8/10 PASS → RULE B (instability without instrumentation: STOP);
              otherwise → RULE C (the LIGHT sampler still has overhead: STOP).
  acceptance: ≥ 19/20 PASS, total non-2xx ≤ 5 and no run with > 2 s of stall episodes.
Standard library only.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from typing import Any

CLASSES = ("read", "list", "search", "export")


def pct(v: list[float], p: float) -> float:
    if not v:
        return math.nan
    s = sorted(v)
    return s[max(1, math.ceil(p / 100 * len(s))) - 1]


def load(d: str) -> list[dict[str, Any]]:
    rows = [ln.rstrip("\n").split("\t") for ln in open(f"{d}/series.tsv", encoding="utf-8")][1:]
    runs = []
    for row in rows:
        seed, rc, result, run_dir = row[:4]
        arm = row[4] if len(row) > 4 else "on"
        r: dict[str, Any] = {
            "seed": int(seed),
            "arm": "LIGHT" if arm == "on" else "OFF",
            "pass": rc == "0",
            "result": result,
            "run_dir": run_dir,
        }
        try:
            svc = json.load(open(f"{run_dir}/svc_report.json", encoding="utf-8"))
            tl = json.load(open(f"{run_dir}/timeline.json", encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            r["error"] = str(e)
            runs.append(r)
            continue
        r["p99"] = {c["class"]: c["p99_ms"] for c in svc["classes"]}
        r["non2xx"] = sum(c["non2xx"] for c in svc["classes"])
        r["episodes"] = len(tl["episodes"])
        r["stall_s"] = sum(e["duration_s"] for e in tl["episodes"])
        r["max_episode_s"] = max((e["duration_s"] for e in tl["episodes"]), default=0)
        if tl.get("sampler_info"):
            nb = int(tl["duration_s"])
            ctr = tl["containers"]

            def thr(pred: Any, ctr: dict[str, Any] = ctr) -> tuple[int, int, float]:
                sel = [c for n, c in ctr.items() if pred(n, c)]
                return (
                    sum(c["d_throttled"] for c in sel),
                    sum(c["d_periods"] for c in sel),
                    sum(c["throttled_s"] for c in sel),
                )

            never = set(tl["never_throttled_pods"])
            un_psi = [
                p["psi_some"]
                for b in tl["bins"]
                if 0 <= b["k"] < nb
                for n, p in b["pods"].items()
                if n in never
            ]
            host = [b["host_load1"] for b in tl["bins"] if "host_load1" in b]
            si = tl["sampler_info"]
            r["light"] = {
                "svc_ctr": thr(lambda n, c: c["role"] == "svc" and n.endswith("/svc")),
                "toxiproxy_ctr": thr(lambda n, c: c["role"] == "svc" and n.endswith("/toxiproxy")),
                "pg_ctr": thr(lambda n, c: c["role"] == "postgres"),
                "envoy_ctr": thr(lambda n, c: c["role"] == "envoy"),
                "never_thr_psi_max": max(un_psi, default=math.nan),
                "never_thr_pods": len(never),
                "vm_psi": tl.get("vm_psi_cpu_some", {}),
                "host_load_median": statistics.median(host) if host else math.nan,
                "host_load_max": max(host, default=math.nan),
                "loop_cores": sum(si["loop_cores_mean"].values()),
                "loop_lag_ms": si["loop_lag_ms"],
                "spawned_during_run": si["spawned_during_run"],
                "host_cpu_s": (si["host_cpu_s_self"] or 0) + (si["host_cpu_s_children"] or 0),
                "run_s": si["run_s"],
                "errors": si["errors"],
            }
        runs.append(r)
    return runs


def arm_summary(rs: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rs if "p99" in r]
    out: dict[str, Any] = {
        "runs": len(rs),
        "passed": sum(r["pass"] for r in rs),
        "non2xx": sum(r["non2xx"] for r in ok),
        "episodes": sum(r["episodes"] for r in ok),
        "stall_s": sum(r["stall_s"] for r in ok),
        "log_p99": {},
    }
    for c in CLASSES:
        v = [math.log(r["p99"][c]) for r in ok if c in r["p99"]]
        out["log_p99"][c] = {
            "median": statistics.median(v) if v else math.nan,
            "sd": statistics.stdev(v) if len(v) > 1 else math.nan,
        }
    return out


def failed_checks(result: str) -> str:
    return result.split("failed:", 1)[1].strip() if "failed:" in result else ""


def print_runs(runs: list[dict[str, Any]]) -> None:
    print(
        "| Seed | Arm | Result | non-2xx | p99 read / list / search / export (ms) | Episodes (s) |"
    )
    print("|---|---|---|---|---|---|")
    for r in runs:
        if "p99" not in r:
            print(f"| {r['seed']} | {r['arm']} | {r['result']} | — | — | — |")
            continue
        res = "PASS" if r["pass"] else f"**FAIL** ({failed_checks(r['result'])})"
        p = " / ".join(f"{r['p99'].get(c, math.nan):.1f}" for c in CLASSES)
        print(
            f"| {r['seed']} | {r['arm']} | {res} | {r['non2xx']} | {p} | "
            f"{r['episodes']} ({r['stall_s']}) |"
        )
    light = [r for r in runs if "light" in r]
    if not light:
        return
    print(
        "\nLIGHT runs (sampler v2): container throttling = throttled periods / periods, "
        "throttled s (sums over the containers of the role, load window); never-throttled pods' "
        "max cpu.pressure some (1 s sample); VM CPU PSI some p50 / max (1 s); macOS load1 "
        "median / max; reader loops' CPU (cores, sum of nodes); host processes spawned during "
        "the run.\n"
    )
    print(
        "| Seed | svc ctr | toxiproxy ctr | postgres ctr | envoy ctr | never-thr. pods PSI max "
        "| VM PSI p50 / max | load1 med / max | loop CPU | spawned |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")

    def f(t: tuple[int, int, float]) -> str:
        return f"{t[0]}/{t[1]}, {t[2]:.1f} s"

    for r in light:
        x = r["light"]
        vm = x["vm_psi"]
        print(
            f"| {r['seed']} | {f(x['svc_ctr'])} | {f(x['toxiproxy_ctr'])} | {f(x['pg_ctr'])} | "
            f"{f(x['envoy_ctr'])} | {x['never_thr_psi_max']:.1%} ({x['never_thr_pods']} pods) | "
            f"{vm.get('p50', math.nan):.1%} / {vm.get('max', math.nan):.1%} | "
            f"{x['host_load_median']:.2f} / {x['host_load_max']:.2f} | {x['loop_cores']:.4f} | "
            f"{x['spawned_during_run']} |"
        )


def print_arms(arms: dict[str, dict[str, Any]]) -> None:
    print(
        "\n| Series / arm | PASS | non-2xx | Episodes (s) | "
        + " | ".join(f"{c} median log p99 (ms), sd" for c in CLASSES)
        + " |"
    )
    print("|---|---|---|---|" + "---|" * len(CLASSES))
    for name, a in arms.items():
        cells = []
        for c in CLASSES:
            v = a["log_p99"].get(c, {})
            m = v.get("median", math.nan)
            cells.append(f"{m:.3f} ({math.exp(m):.1f}), {v.get('sd', math.nan):.3f}")
        eps = f"{a['episodes']} ({a['stall_s']})" if a.get("episodes") is not None else "—"
        print(
            f"| {name} | {a['passed']}/{a['runs']} | {a['non2xx']} | {eps} | "
            + " | ".join(cells)
            + " |"
        )


def main() -> None:
    mode, d = sys.argv[1], sys.argv[2]
    runs = load(d)
    out: dict[str, Any] = {"mode": mode, "series_dir": d, "runs": runs}
    print(f"## {mode} series {d} — testbed stability (not B0, not A/A)\n")
    print_runs(runs)
    if mode == "observer":
        arms = {a: arm_summary([r for r in runs if r["arm"] == a]) for a in ("OFF", "LIGHT")}
        table = dict(arms)
        if len(sys.argv) > 3:
            ph = json.load(open(sys.argv[3], encoding="utf-8"))
            table["Phase 4 (heavy sampler v1)"] = {
                "runs": ph["n_runs"],
                "passed": ph["passed"],
                "non2xx": ph["non2xx_total"],
                "episodes": ph["n_episodes"],
                "stall_s": ph["stall_seconds"],
                "log_p99": ph["log_p99"],
            }
        print_arms(table)
        off, light = arms["OFF"]["passed"], arms["LIGHT"]["passed"]
        if off >= 9 and light >= 9:
            rule = "A: OFF ≥ 9/10 and LIGHT ≥ 9/10 PASS → heavy sampler a major cause; acceptance"
        elif off <= 8:
            rule = "B: OFF ≤ 8/10 PASS → instability exists without instrumentation; STOP"
        else:
            rule = "C: other pattern (OFF ≥ 9/10, LIGHT ≤ 8/10) → LIGHT still has overhead; STOP"
        print(f"\nOFF {off}/10, LIGHT {light}/10 → rule {rule}")
        out.update({"arms": table, "rule": rule})
    else:
        a = arm_summary(runs)
        max_stall = max((r.get("stall_s", 0) for r in runs), default=0)
        ok = a["passed"] >= 19 and a["non2xx"] <= 5 and max_stall <= 2
        print_arms({"Acceptance (LIGHT)": a})
        print(
            f"\nAcceptance: PASS {a['passed']}/{a['runs']} (need ≥ 19), non-2xx {a['non2xx']} "
            f"(need ≤ 5), max stall s in one run {max_stall} (need ≤ 2) → "
            f"{'ACCEPTED' if ok else 'NOT ACCEPTED'}"
        )
        out.update({"summary": a, "max_run_stall_s": max_stall, "accepted": ok})
    json.dump(out, open(f"{d}/observer_report.json", "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
