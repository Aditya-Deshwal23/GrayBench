#!/usr/bin/env python3
import gzip
import json
import sys
from pathlib import Path


def nearest_p99(values: list[int]) -> int:
    if not values:
        return 0
    values.sort()
    return values[(99 * len(values) + 99) // 100 - 1]


def loadgen_p99(path: Path, pod_uid: str | None = None) -> dict[str, int]:
    out: dict[str, list[int]] = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if pod_uid is not None and r.get("pod") != pod_uid:
                continue
            cls = str(r["class"])
            out.setdefault(cls, []).append(int(r["t_done_us"]) - int(r["t_send_us"]))
    return {cls: nearest_p99(vals) for cls, vals in out.items()}


def receipt_p99(path: Path, cls: str, pod_uid: str) -> int:
    vals: list[int] = []
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("cls") == cls and r.get("pod") == pod_uid:
                vals.append(int(r["svc_us"]))
    return nearest_p99(vals)


def main() -> int:
    if len(sys.argv) < 5:
        print("usage: faults_smoke_report.py <base-data-dir> <run-prefix> <pod-name> <pod-uid>")
        return 2
    base = Path(sys.argv[1])
    run_prefix = sys.argv[2]
    pod_name = sys.argv[3]
    pod_uid = sys.argv[4]
    print("fault smoke (not B0): client p99 by class for all traffic and targeted pod")
    for name in ["no-fault", "F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE", "F-MEM"]:
        slug = name.lower()
        run_id = f"{run_prefix}-{slug}"
        matches = list((base / "it" / "faults_smoke" / run_id).glob("requests.jsonl.gz"))
        if not matches:
            host_matches = list(base.glob(f"{run_id}/requests.jsonl.gz"))
            matches = host_matches
        if not matches:
            print(f"{name}: UNKNOWN")
            continue
        all_p99 = loadgen_p99(matches[0])
        pod_p99 = loadgen_p99(matches[0], pod_name)
        if not pod_p99:
            pod_p99 = loadgen_p99(matches[0], pod_uid)
        print(f"{name}: all={all_p99} targeted_pod={pod_p99}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
