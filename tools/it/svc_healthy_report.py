"""Helper of tools/it/test_svc_healthy.sh (P-M1.3): CPU snapshots and the run report.

  cpu-snapshot <pods.json> <out.json>
      Reads cpu.stat (usage_usec, nr_periods, nr_throttled, throttled_usec) of the root cgroup
      of every kind node and of every Guaranteed pod (kubelet-kubepods-pod<uid>.slice) with
      `docker exec`; maps pod UIDs to namespace/name/node/limits from <pods.json>
      (kubectl get pods -A -o json).
  report <run_dir> <before.json> <after.json> <classes.yaml> <rate_per_s> <svc_pods.json>
         <targets.json> <out.json>
      Per-class latency table (n, non-2xx, mean, p50, p99 vs SLO and vs the calibration
      target), x-graybench-pod coverage, per-pod request counts and CPU use (cores, % of limit,
      throttling), and the predicted svc CPU use at 300 req/s. Prints
      "<check>\t<PASS|FAIL>\t<detail>" and "#\t<text>" lines; writes <out.json>.

Standard library only (run with python3 -I). Latency = t_done_us - t_send_us of the loadgen
record (client side, through Envoy). Percentiles: nearest rank.
"""

from __future__ import annotations

import gzip
import json
import math
import re
import subprocess
import sys
import time
from typing import Any

SLICE = "/sys/fs/cgroup/kubelet.slice/kubelet-kubepods.slice"
# Calibration targets (D-027 "mean-service calibration targets", not thresholds); read is not
# calibrated (user
# decision 2026-12-04: no artificial work in read; recorded in the "Testbed calibration v1" D-row).
TARGET_MS = {"read": 12.0, "list": 35.0, "search": 70.0, "export": 260.0}
CALIBRATED = ("list", "search", "export")
TOLERANCE = 0.15
REFERENCE_RATE = 300.0


def cpu_millis(q: str) -> float:
    return float(q[:-1]) if q.endswith("m") else float(q) * 1000


def read_stat(node: str, path: str) -> dict[str, int] | None:
    r = subprocess.run(
        ["docker", "exec", node, "cat", f"{path}/cpu.stat"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        return None
    out = {}
    for line in r.stdout.splitlines():
        k, v = line.split()
        out[k] = int(v)
    return out


def cpu_snapshot(pods_path: str, out_path: str) -> None:
    pods = json.load(open(pods_path, encoding="utf-8"))["items"]
    nodes = sorted({p["spec"].get("nodeName", "") for p in pods} - {""})
    snap: dict[str, Any] = {"nodes": {}, "pods": {}, "t_wall_s": time.time()}
    for node in nodes:
        snap["nodes"][node] = read_stat(node, "/sys/fs/cgroup")
    for p in pods:
        if (
            p.get("status", {}).get("qosClass") != "Guaranteed"
            or p["status"].get("phase") != "Running"
        ):
            continue
        uid = p["metadata"]["uid"]
        node = p["spec"]["nodeName"]
        stat = read_stat(node, f"{SLICE}/kubelet-kubepods-pod{uid.replace('-', '_')}.slice")
        limit_m = sum(
            cpu_millis(c["resources"]["limits"]["cpu"])
            for c in p["spec"]["containers"]
            + [c for c in p["spec"].get("initContainers", []) if c.get("restartPolicy") == "Always"]
        )
        snap["pods"][uid] = {
            "ns": p["metadata"]["namespace"],
            "name": p["metadata"]["name"],
            "app": p["metadata"].get("labels", {}).get("app.kubernetes.io/name", ""),
            "node": node,
            "limit_m": limit_m,
            "stat": stat,
        }
    json.dump(snap, open(out_path, "w", encoding="utf-8"), indent=1)


def pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return math.nan
    k = max(1, math.ceil(p / 100 * len(sorted_vals)))
    return sorted_vals[k - 1]


def load_classes(path: str) -> list[dict[str, Any]]:
    # Minimal reader for the fields used here (name, slo_ms); the loaders validate the table.
    out: list[dict[str, Any]] = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*- name: (\w+)", line)
        if m:
            out.append({"name": m.group(1)})
        m = re.match(r"\s*slo_ms: (\d+)", line)
        if m and out:
            out[-1]["slo_ms"] = int(m.group(1))
    return out


def report(argv: list[str]) -> None:
    run_dir, before_p, after_p, classes_p, rate_s, svc_pods_p, _targets_p, out_p = argv
    rate = float(rate_s)
    summary = json.load(open(f"{run_dir}/loadgen_summary.json", encoding="utf-8"))
    spec_warm_us = int(round(float(summary["measured_window"]["start_s"]) * 1e6))
    spec_end_us = int(round(float(summary["measured_window"]["end_s"]) * 1e6))
    t0 = int(summary["t0_us"])
    svc_pods = json.load(open(svc_pods_p, encoding="utf-8"))
    svc_uids = {p["uid"] for p in svc_pods}
    classes = load_classes(classes_p)
    lat: dict[str, list[float]] = {c["name"]: [] for c in classes}
    non2xx: dict[str, int] = {c["name"]: 0 for c in classes}
    statuses: dict[str, int] = {}
    total = with_pod = known_pod = 0
    per_pod: dict[str, int] = {}
    with gzip.open(f"{run_dir}/requests.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            total += 1
            key = str(r["status"]) + ("/" + r["err"] if r["err"] else "")
            statuses[key] = statuses.get(key, 0) + 1
            if r["pod"]:
                with_pod += 1
                per_pod[r["pod"]] = per_pod.get(r["pod"], 0) + 1
                if r["pod"] in svc_uids:
                    known_pod += 1
            ok = 200 <= r["status"] < 300 and not r["err"]
            if not ok:
                non2xx[r["class"]] += 1
            rel = r["t_send_us"] - t0
            if spec_warm_us <= rel < spec_end_us and ok:
                lat[r["class"]].append((r["t_done_us"] - r["t_send_us"]) / 1000.0)
    rows = []
    for c in classes:
        v = sorted(lat[c["name"]])
        mean = sum(v) / len(v) if v else math.nan
        tgt = TARGET_MS.get(c["name"], math.nan)
        rows.append(
            {
                "class": c["name"],
                "n": len(v),
                "non2xx": non2xx[c["name"]],
                "mean_ms": mean,
                "p50_ms": pct(v, 50),
                "p99_ms": pct(v, 99),
                "max_ms": v[-1] if v else math.nan,
                "slo_ms": c["slo_ms"],
                "target_ms": tgt,
                "mean_vs_target": mean / tgt - 1 if v else math.nan,
            }
        )

    # CPU
    before = json.load(open(before_p, encoding="utf-8"))
    after = json.load(open(after_p, encoding="utf-8"))
    dur_s = None
    cpu_rows = []
    for uid, a in after["pods"].items():
        b = before["pods"].get(uid)
        if not b or not a["stat"] or not b["stat"]:
            continue
        d = {
            k: a["stat"][k] - b["stat"][k]
            for k in ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec")
        }
        cpu_rows.append(
            {"uid": uid, **{k: a[k] for k in ("ns", "name", "app", "node", "limit_m")}, **d}
        )
    node_rows = []
    for node, a in after["nodes"].items():
        b = before["nodes"].get(node)
        if a and b:
            node_rows.append({"node": node, "usage_usec": a["usage_usec"] - b["usage_usec"]})
    wall_s = float(after.get("t_wall_s", 0)) - float(before.get("t_wall_s", 0))
    dur_s = wall_s if wall_s > 0 else None
    svc_rows = [c for c in cpu_rows if c["app"] == "svc"]
    svc_usage_s = sum(c["usage_usec"] for c in svc_rows) / 1e6
    svc_limit_cores = sum(c["limit_m"] for c in svc_rows) / 1000
    n_req = summary["sent"]
    cpu_per_req_ms = svc_usage_s * 1000 / n_req if n_req else math.nan
    predicted_300 = (
        cpu_per_req_ms / 1000 * REFERENCE_RATE / svc_limit_cores if svc_limit_cores else math.nan
    )
    used_now = svc_usage_s / dur_s / svc_limit_cores if dur_s and svc_limit_cores else math.nan
    rate_50 = 0.5 * svc_limit_cores / (cpu_per_req_ms / 1000) if cpu_per_req_ms > 0 else math.nan

    out = {
        "run_dir": run_dir,
        "rate_per_s": rate,
        "measured_window_s": [spec_warm_us / 1e6, spec_end_us / 1e6],
        "classes": rows,
        "statuses": statuses,
        "requests": total,
        "with_pod": with_pod,
        "known_pod": known_pod,
        "per_pod": per_pod,
        "cpu_wall_s": dur_s,
        "cpu_pods": cpu_rows,
        "cpu_nodes": node_rows,
        "svc_cpu_per_request_ms": cpu_per_req_ms,
        "svc_limit_cores": svc_limit_cores,
        "svc_cpu_use_this_run": used_now,
        "svc_cpu_use_predicted_at_300": predicted_300,
        "rate_for_50pct_svc_cpu": rate_50,
        "loadgen": {
            k: summary[k]
            for k in (
                "version",
                "schedule_hash",
                "classes_hash",
                "sent",
                "scheduled",
                "dropped_client_overload",
            )
        },
        "achieved_rate_per_s": summary["measured_window"]["achieved_rate_per_s"],
    }
    json.dump(out, open(out_p, "w", encoding="utf-8"), indent=1)

    # Printed report
    print(
        "#\tper-class latency, client side through Envoy, measured window "
        f"[{spec_warm_us / 1e6:g}, {spec_end_us / 1e6:g}) s, 2xx only (ms):"
    )
    print(
        "#\t| class | n | non-2xx | mean | p50 | p99 | max | SLO (p99) | p99 ≤ SLO | target mean "
        "| mean vs target |"
    )
    print("#\t|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        cal = "" if r["class"] in CALIBRATED else " (not calibrated)"
        print(
            f"#\t| {r['class']} | {r['n']} | {r['non2xx']} | {r['mean_ms']:.2f} | "
            f"{r['p50_ms']:.2f} | "
            f"{r['p99_ms']:.2f} | {r['max_ms']:.2f} | {r['slo_ms']} | "
            f"{'yes' if r['p99_ms'] <= r['slo_ms'] else 'NO'} | {r['target_ms']:g}{cal} | "
            f"{r['mean_vs_target']:+.1%} |"
        )
    print(f"#\tstatuses {statuses}")
    print(f"#\tCPU over {dur_s if dur_s else float('nan'):.1f} s wall (snapshots around the Job):")
    print(
        "#\t| pod | node | limit (m) | used (cores) | % of limit | throttled periods "
        "| throttled (ms) |"
    )
    print("#\t|---|---|---|---|---|---|---|")
    for c in sorted(cpu_rows, key=lambda c: (c["ns"], c["name"])):
        used = c["usage_usec"] / 1e6 / dur_s if dur_s else math.nan
        print(
            f"#\t| {c['ns']}/{c['name']} | {c['node']} | {c['limit_m']:g} | {used:.3f} | "
            f"{used * 1000 / c['limit_m']:.1%} | {c['nr_throttled']}/{c['nr_periods']} | "
            f"{c['throttled_usec'] / 1000:.0f} |"
        )
    for nr in node_rows:
        used = nr["usage_usec"] / 1e6 / dur_s if dur_s else math.nan
        print(f"#\tnode {nr['node']}: {used:.3f} cores (whole node cgroup)")
    print(
        f"#\tsvc pods: {svc_usage_s:.2f} CPU-s for {n_req} requests = "
        f"{cpu_per_req_ms:.3f} ms CPU/request; use this run {used_now:.1%} of "
        f"{svc_limit_cores:g} cores; predicted at {REFERENCE_RATE:g} req/s "
        f"{predicted_300:.1%}; rate for 50 % ≈ {rate_50:.0f} req/s"
    )

    # Checks
    bad = [r["class"] for r in rows if not (r["p99_ms"] <= r["slo_ms"])]
    print(
        f"slo\t{'PASS' if not bad else 'FAIL'}\t"
        + "; ".join(f"{r['class']} p99 {r['p99_ms']:.2f} ≤ {r['slo_ms']}" for r in rows)
        + (f" — over SLO: {bad}" if bad else "")
    )
    n_bad = sum(non2xx.values())
    print(
        f"non2xx\t{'PASS' if n_bad == 0 else 'FAIL'}\t{n_bad} non-2xx or failed of {total} "
        "requests "
        f"(statuses {statuses})"
    )
    served = {u for u in per_pod if u in svc_uids}
    ok = with_pod == total and known_pod == total and served == svc_uids
    print(
        f"pod_echo\t{'PASS' if ok else 'FAIL'}\t{with_pod}/{total} responses carry "
        f"x-graybench-pod ({100 * with_pod / total if total else 0:.2f} %), {known_pod} name a "
        "current svc pod UID; "
        f"{len(served)}/{len(svc_uids)} pods served: "
        + ", ".join(f"{u[:8]}={per_pod.get(u, 0)}" for u in sorted(svc_uids))
    )


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "cpu-snapshot" and len(sys.argv) == 4:
        cpu_snapshot(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 10 and sys.argv[1] == "report":
        report(sys.argv[2:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
