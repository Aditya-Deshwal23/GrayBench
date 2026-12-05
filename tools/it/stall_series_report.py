"""Series report for the P-M1.7 stability series (tools/it/stability_series.sh). Report-only.

  stall_series_report.py <series_dir>

Reads <series_dir>/series.tsv and each run's svc_report.json + timeline.json; writes
<series_dir>/series_report.json and prints markdown: per-run results, stall episodes, the
attribution counts (P-M1.7 prompt §2c), per-pod CPU p50/p99 (cores, per-second samples over the
load window of all runs) and per-class log p99 statistics.

PRIMARY attribution (user decision, 2026-12-05: VM-wide node PSI is not a discriminator on this
kernel because CFS throttling raises it; indicators in tools/it/stall_timeline.py):
  QUOTA     a throttling burst in svc and/or postgres AND no never-throttled pod shows a pressure
            (scheduling-latency) rise AND no docker-exec latency spike AND macOS load1 stays
            within its run baseline ±50 %
  HOST/VM   a never-throttled pod rise OR a docker-exec latency spike OR macOS load1 above its run
            baseline +50 %
  POSTGRES  checkpoint activity OR a non-idle-backend spike
  Series verdict: QUOTA if ≥ 70 % of the episodes satisfy QUOTA; else HOST/VM if more than half
  satisfy HOST/VM; else POSTGRES if more than half satisfy POSTGRES; else MIXED/UNKNOWN (largest
  share named).

Rule as originally written (P-M1.7 prompt §2c; reported for transparency, not used for Phase 3):
  QUOTA     a throttling burst in a svc pod or the postgres pod, VM CPU PSI avg10 some < 10 %
            throughout the window, and no host-load spike
  HOST/VM   (VM CPU PSI jump AND idle-pod PSI) OR a host-load spike
  POSTGRES  checkpoint activity OR a non-idle-backend spike
  Verdict: the single rule satisfied by more than half of the episodes; otherwise MIXED/UNKNOWN.
An episode can satisfy more than one rule; each is counted. Base rates (the same indicators around
non-stall seconds) are printed next to the counts so a coincidence can be compared with chance.
Standard library only.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from typing import Any

RULES = ("QUOTA", "HOST/VM", "POSTGRES")
RULES_P = ("QUOTA", "HOST/VM", "POSTGRES")
QUOTA_SHARE = 0.70


def rules(e: dict[str, Any]) -> list[str]:
    out = []
    if (
        (e["throttle_svc"] or e["throttle_pg"])
        and e["vm_psi_avg10_max"] < 10
        and not e["host_load_spike"]
    ):
        out.append("QUOTA")
    if (e["vm_psi_jump"] and e["idle_pods_psi"]) or e["host_load_spike"]:
        out.append("HOST/VM")
    if e["pg_checkpoint"] or e["pg_active_spike"]:
        out.append("POSTGRES")
    return out


def rules_primary(e: dict[str, Any]) -> list[str]:
    out = []
    if (
        (e["throttle_svc"] or e["throttle_pg"])
        and not e["unthrottled_rise"]
        and not e["exec_spike"]
        and e["host_load_within"]
    ):
        out.append("QUOTA")
    if e["unthrottled_rise"] or e["exec_spike"] or e["host_load_high"]:
        out.append("HOST/VM")
    if e["pg_checkpoint"] or e["pg_active_spike"]:
        out.append("POSTGRES")
    return out


def verdict_primary(counts: dict[str, int], n_ep: int) -> str:
    if not n_ep:
        return "NO EPISODES"
    if counts["QUOTA"] >= QUOTA_SHARE * n_ep:
        return "QUOTA"
    for k in ("HOST/VM", "POSTGRES"):
        if counts[k] * 2 > n_ep:
            return k
    largest = max(RULES_P, key=lambda k: counts[k])
    return f"MIXED/UNKNOWN (largest share {largest} {counts[largest]}/{n_ep})"


def verdict_of(counts: dict[str, int], names: tuple[str, ...], n_ep: int) -> str:
    if not n_ep:
        return "NO EPISODES"
    majority = [k for k in names if counts[k] * 2 > n_ep]
    largest = max(names, key=lambda k: counts[k])
    return (
        majority[0]
        if len(majority) == 1
        else f"MIXED/UNKNOWN (largest share {largest} {counts[largest]}/{n_ep})"
    )


def pct(v: list[float], p: float) -> float:
    if not v:
        return math.nan
    s = sorted(v)
    return s[max(1, math.ceil(p / 100 * len(s))) - 1]


def main() -> None:
    d = sys.argv[1]
    rows = [ln.rstrip("\n").split("\t") for ln in open(f"{d}/series.tsv", encoding="utf-8")][1:]
    runs = []
    for row in rows:
        seed, rc, result, run_dir = row[:4]  # P-M1.7b series add a 5th column, arm
        r: dict[str, Any] = {"seed": int(seed), "rc": int(rc), "result": result, "run_dir": run_dir}
        try:
            r["svc"] = json.load(open(f"{run_dir}/svc_report.json", encoding="utf-8"))
            r["tl"] = json.load(open(f"{run_dir}/timeline.json", encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            r["error"] = str(e)
        runs.append(r)
    ok = [r for r in runs if "tl" in r]
    eps = [(r["seed"], e) for r in ok for e in r["tl"]["episodes"]]
    ind_keys = (
        "throttle_svc",
        "throttle_pg",
        "vm_psi_jump",
        "idle_pods_psi",
        "bystander_psi",
        "host_load_spike",
        "pg_checkpoint",
        "pg_active_spike",
        "exec_spike",
        "unthrottled_rise",
        "host_load_within",
        "host_load_high",
    )
    ind = {k: sum(bool(e[k]) for _, e in eps) for k in ind_keys}
    quiet = sum(r["tl"]["quiet_windows"] for r in ok)
    base = {k: sum(r["tl"]["base_counts"][k] for r in ok) for k in ind_keys}
    rule_n = {k: 0 for k in RULES}
    rule2_n = {k: 0 for k in RULES_P}
    none_n = 0
    for _, e in eps:
        rs = rules(e)
        e["rules"] = rs
        e["rules2"] = rules_primary(e)
        for k in rs:
            rule_n[k] += 1
        for k in e["rules2"]:
            rule2_n[k] += 1
        none_n += not rs
    n_ep = len(eps)
    verdict = verdict_of(rule_n, RULES, n_ep)
    verdict2 = verdict_primary(rule2_n, n_ep)
    ep_thr = [e["thr_ms_max"] for _, e in eps]
    quiet_thr = [v for r in ok for v in r["tl"]["quiet_thr_ms_max"]]

    # CPU per pod role across runs (per-second samples over the load window)
    cpu: dict[str, list[float]] = {}
    cpu_pod: dict[str, list[float]] = {}
    thr: dict[str, list[float]] = {}
    for r in ok:
        for b in r["tl"]["bins"]:
            if not 0 <= b["k"] < r["tl"]["duration_s"]:
                continue
            for name, p in b["pods"].items():
                cpu.setdefault(p["role"], []).append(p["cores"])
                key = name if p["role"] in ("svc", "envoy", "postgres", "depstub") else p["role"]
                cpu_pod.setdefault(key, []).append(p["cores"])
                t = thr.setdefault(p["role"], [0, 0, 0.0])
                t[0] += p["d_throttled"]
                t[1] += p["d_periods"]
                t[2] += p["throttled_ms"] / 1000
    # per-class log p99
    cls: dict[str, list[float]] = {}
    for r in ok:
        for c in r["svc"]["classes"]:
            cls.setdefault(c["class"], []).append(math.log(c["p99_ms"]))
    out = {
        "series_dir": d,
        "runs": [{k: v for k, v in r.items() if k not in ("svc", "tl")} for r in runs],
        "passed": sum(r["rc"] == 0 for r in runs),
        "n_runs": len(runs),
        "non2xx_total": sum(sum(c["non2xx"] for c in r["svc"]["classes"]) for r in ok),
        "episodes": [{"seed": s, **e} for s, e in eps],
        "n_episodes": n_ep,
        "stall_seconds": sum(e["duration_s"] for _, e in eps),
        "indicator_counts": ind,
        "base_counts": base,
        "quiet_windows": quiet,
        "rule_counts": rule_n,
        "no_rule": none_n,
        "verdict": verdict,
        "primary_rule_counts": rule2_n,
        "primary_verdict": verdict2,
        "thr_ms_max_episodes": {"median": pct(ep_thr, 50), "p90": pct(ep_thr, 90)},
        "thr_ms_max_quiet": {"median": pct(quiet_thr, 50), "p90": pct(quiet_thr, 90)},
        "cpu_role": {
            k: {"p50": pct(v, 50), "p99": pct(v, 99), "n": len(v)} for k, v in sorted(cpu.items())
        },
        "cpu_pod": {
            k: {"p50": pct(v, 50), "p99": pct(v, 99), "n": len(v)}
            for k, v in sorted(cpu_pod.items())
        },
        "throttled_role": thr,
        "log_p99": {
            c: {
                "median": statistics.median(v),
                "min": min(v),
                "max": max(v),
                "sd": statistics.stdev(v) if len(v) > 1 else math.nan,
                "n": len(v),
            }
            for c, v in sorted(cls.items())
        },
    }
    json.dump(out, open(f"{d}/series_report.json", "w", encoding="utf-8"), indent=1)

    print(f"## Series {d} — testbed stability (not B0, not A/A)\n")
    print(
        f"Runs {len(runs)}, PASS {out['passed']}, non-2xx total {out['non2xx_total']}, "
        f"stall episodes {n_ep}, stall seconds {out['stall_seconds']}\n"
    )
    print(
        "| seed | result | p99 read/list/search/export (ms) | non-2xx | episodes (s) "
        "| host load before |"
    )
    print("|---|---|---|---|---|---|")
    for r in runs:
        if "tl" not in r:
            print(f"| {r['seed']} | {r['result']} | — | — | — | — |")
            continue
        p = {c["class"]: c["p99_ms"] for c in r["svc"]["classes"]}
        nb = sum(c["non2xx"] for c in r["svc"]["classes"])
        try:
            q = json.load(open(f"{r['run_dir']}/quiet_machine.json", encoding="utf-8"))[
                "macos_loadavg_before"
            ]
        except (OSError, KeyError, json.JSONDecodeError):
            q = "?"
        es = r["tl"]["episodes"]
        print(
            f"| {r['seed']} | {'PASS' if r['rc'] == 0 else 'FAIL'} | "
            + " / ".join(f"{p.get(c, math.nan):.1f}" for c in ("read", "list", "search", "export"))
            + f" | {nb} | {len(es)} ({sum(e['duration_s'] for e in es)}) | {q} |"
        )
    print(
        "\n| episode (seed: bins) | s | non-2xx | classes | primary rules | literal rules "
        "| VM PSI some max | avg10 max | never-throttled PSI max | thr ms max | throttled pods "
        "| host load max | pg ckpt | pg active max | envoy/loadgen cores max |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s, e in eps:
        print(
            f"| {s}: [{e['start']}, {e['end']}] | {e['duration_s']} | {e['non2xx']} | "
            f"{','.join(e['classes'])} | {','.join(e['rules2']) or '—'} | "
            f"{','.join(e['rules']) or '—'} | {e['vm_psi_some_max']:.1%} | "
            f"{e['vm_psi_avg10_max']:.1f} | {e['unthrottled_psi_max']:.1%} | "
            f"{e['thr_ms_max']:.0f} | "
            f"{e['throttled_pods']} | {e['host_load_max']:.2f} | {e['pg_checkpoint']} | "
            f"{e['pg_active_max']} | "
            f"{e['envoy_cores_max']:.2f}/{e['loadgen_cores_max']:.2f} |"
        )
    print(f"\nIndicator counts over {n_ep} episodes (base rate over {quiet} quiet ±2 s windows):")
    for k in ind_keys:
        br = base[k] / quiet if quiet else math.nan
        print(
            f"- {k}: {ind[k]}/{n_ep} ({ind[k] / n_ep if n_ep else math.nan:.0%}); "
            f"base {base[k]}/{quiet} ({br:.0%})"
        )
    print(
        f"- svc/postgres throttled ms (max of one pod in one sample) per window: episodes median "
        f"{out['thr_ms_max_episodes']['median']:.0f} p90 {out['thr_ms_max_episodes']['p90']:.0f}; "
        f"quiet median {out['thr_ms_max_quiet']['median']:.0f} "
        f"p90 {out['thr_ms_max_quiet']['p90']:.0f}"
    )
    print(
        "\nPrimary rule counts (user decision 2026-12-05): "
        + ", ".join(f"{k} {rule2_n[k]}/{n_ep}" for k in RULES_P)
    )
    print(f"Verdict (primary rule; QUOTA needs ≥ 70 %): **{verdict2}**")
    print(
        "Literal rule counts (as originally written): "
        + ", ".join(f"{k} {rule_n[k]}/{n_ep}" for k in RULES)
        + f", none {none_n}/{n_ep}"
    )
    print(f"Verdict (literal rule): **{verdict}**\n")
    print("| pod | CPU p50 (cores) | p99 | samples |")
    print("|---|---|---|---|")
    for k, v in out["cpu_pod"].items():
        print(f"| {k} | {v['p50']:.3f} | {v['p99']:.3f} | {v['n']} |")
    print("\n| role | throttled periods / periods | throttled time (s, all runs) |")
    print("|---|---|---|")
    for k, (a, b, ts) in sorted(thr.items()):
        if b:
            print(f"| {k} | {a}/{b} ({a / b:.1%}) | {ts:.1f} |")
    print("\n| class | median log p99 | min | max | sd | (median p99 ms) |")
    print("|---|---|---|---|---|---|")
    for c, v in out["log_p99"].items():
        print(
            f"| {c} | {v['median']:.3f} | {v['min']:.3f} | {v['max']:.3f} | {v['sd']:.3f} | "
            f"{math.exp(v['median']):.1f} |"
        )


if __name__ == "__main__":
    main()
