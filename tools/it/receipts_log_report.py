"""Join receipt JSONL with loadgen request records for tools/it/test_receipts_log.sh.

The loadgen record key list (brief §E9 with Amendment 2026-12-04-W5) is read from
tools/it/loadgen_record_keys.json, the one list shared with tools/it/test_loadgen_rate.sh
and pinned to loadgen.RecordFields by a Go test (P-M1.7b).
"""

from __future__ import annotations

import gzip
import json
import math
import pathlib
import sys
from collections import defaultdict
from typing import Any

RECORD_KEYS_PATH = pathlib.Path(__file__).with_name("loadgen_record_keys.json")


def percentile(values: list[float], p: float) -> float:
    if not values:
        return math.nan
    values.sort()
    return values[max(0, math.ceil(p * len(values)) - 1)]


def report(run_dir: pathlib.Path, status_dir: pathlib.Path) -> bool:
    requests_path = run_dir / "requests.jsonl.gz"
    receipt_paths = sorted(run_dir.glob("receipts-*.jsonl"))
    if not requests_path.is_file():
        raise ValueError(f"loadgen records not found: {requests_path}")
    if not receipt_paths:
        raise ValueError(f"no receipt files found under {run_dir}")

    with gzip.open(requests_path, "rt", encoding="utf-8") as source:
        requests = [json.loads(line) for line in source if line.strip()]
    record_keys = json.loads(RECORD_KEYS_PATH.read_text(encoding="utf-8"))
    bad_keys = sum(1 for r in requests if list(r) != record_keys)
    receipt_by_lid: dict[str, dict[str, Any]] = {}
    duplicate_lids: list[str] = []
    for path in receipt_paths:
        with path.open(encoding="utf-8") as source:
            for line_number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                record = json.loads(line)
                lid = record.get("lid", "")
                if lid in receipt_by_lid:
                    duplicate_lids.append(f"{lid} ({path.name}:{line_number})")
                receipt_by_lid[lid] = record

    clients_2xx = [r for r in requests if 200 <= r["status"] < 300 and not r["err"]]
    joined = [
        (client, receipt_by_lid[client["lid"]])
        for client in clients_2xx
        if client["lid"] in receipt_by_lid
    ]
    exceptions: list[tuple[dict[str, Any], dict[str, Any], int, int]] = []
    for client, receipt in joined:
        latency_us = client["t_done_us"] - client["t_send_us"]
        service_total_us = receipt["wait_us"] + receipt["svc_us"]
        if service_total_us > latency_us:
            exceptions.append((client, receipt, latency_us, service_total_us))
    join_rate = len(joined) / len(clients_2xx) if clients_2xx else 0
    plausible_rate = (len(joined) - len(exceptions)) / len(joined) if joined else 0
    client_headers = [
        r for r in requests if r.get("status", 0) > 0 and r.get("feedback_header", False)
    ]

    print(
        "plausibility check (offline analysis, D-038): compare same-host durations only; "
        "no timestamps are subtracted"
    )
    print(
        f"check join_rate: {'PASS' if join_rate >= 0.99 else 'FAIL'} "
        f"{len(joined)}/{len(clients_2xx)} 2xx requests joined ({join_rate:.3%})"
    )
    print(
        f"check duration_plausibility: {'PASS' if plausible_rate >= 0.999 else 'FAIL'} "
        f"{len(joined) - len(exceptions)}/{len(joined)} joined requests satisfy "
        "wait_us + svc_us <= client latency "
        f"({plausible_rate:.3%})"
    )
    print(
        f"check client_feedback_header: {'PASS' if not client_headers else 'FAIL'} "
        f"{len(client_headers)} client responses carried x-graybench-feedback"
    )
    print(
        f"check record_keys: {'PASS' if not bad_keys else 'FAIL'} "
        f"{bad_keys}/{len(requests)} loadgen records with keys other than {RECORD_KEYS_PATH.name}"
    )
    print(
        f"check unique_lid: {'PASS' if not duplicate_lids else 'FAIL'} "
        f"{len(duplicate_lids)} duplicate receipt LIDs"
    )
    print("\nDuration exceptions (each is a plausibility discrepancy, not a runtime decision):")
    if exceptions:
        for client, receipt, latency, total in exceptions:
            print(
                f"  lid={client['lid']} class={client['class']} wait_us={receipt['wait_us']} "
                f"svc_us={receipt['svc_us']} sum_us={total} client_latency_us={latency} "
                f"excess_us={total - latency}; pod durations exceed client interval across "
                "distinct same-host monotonic clocks, so this is a plausibility anomaly; "
                "no clock offset or network cause is inferred"
            )
    else:
        print("  none")

    by_class: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: {
            "svc": [],
            "wait": [],
            "client": [],
            "gap": [],
        }
    )
    for client, receipt in joined:
        latency = client["t_done_us"] - client["t_send_us"]
        combined = receipt["wait_us"] + receipt["svc_us"]
        values = by_class[client["class"]]
        values["svc"].append(receipt["svc_us"])
        values["wait"].append(receipt["wait_us"])
        values["client"].append(latency)
        values["gap"].append(latency - combined)
    class_names = sorted({r["class"] for r in requests} | set(by_class))
    print(
        "\nPer-class durations (µs; p50/p99 nearest rank; "
        "client − (wait + svc) gap is Envoy + network overhead):"
    )
    print(
        "| class | joined 2xx | svc_us p50/p99 | wait_us p50/p99 | "
        "client latency p50/p99 | gap p50/p99 |"
    )
    print("|---|---:|---:|---:|---:|---:|")
    for name in class_names:
        values = by_class[name]
        svc_p50, svc_p99 = percentile(values["svc"], 0.50), percentile(values["svc"], 0.99)
        wait_p50, wait_p99 = percentile(values["wait"], 0.50), percentile(values["wait"], 0.99)
        client_p50, client_p99 = (
            percentile(values["client"], 0.50),
            percentile(values["client"], 0.99),
        )
        gap_p50, gap_p99 = percentile(values["gap"], 0.50), percentile(values["gap"], 0.99)
        print(
            f"| {name} | {len(values['svc'])} | {svc_p50:.0f}/{svc_p99:.0f} "
            f"| {wait_p50:.0f}/{wait_p99:.0f} | {client_p50:.0f}/{client_p99:.0f} "
            f"| {gap_p50:.0f}/{gap_p99:.0f} |"
        )

    statuses = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(status_dir.glob("status-*.json"))
    ]
    missing_status = len(statuses) != 5
    dropped = sum(int(s["dropped"]) for s in statuses)
    status_errors = [s.get("error", "") for s in statuses if s.get("error")]
    dropped_ok = dropped == 0 and not status_errors and not missing_status
    print(
        f"check dropped_records: {'PASS' if dropped_ok else 'FAIL'} "
        f"dropped={dropped}, status_endpoints={len(statuses)}/5, errors={status_errors}"
    )

    return all(
        [
            join_rate >= 0.99,
            plausible_rate >= 0.999,
            not client_headers,
            not duplicate_lids,
            not bad_keys,
            dropped_ok,
        ]
    )


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: receipts_log_report.py <loadgen-run-dir> <receipt-status-dir>", file=sys.stderr
        )
        return 2
    try:
        return 0 if report(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])) else 1
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"receipt report: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
