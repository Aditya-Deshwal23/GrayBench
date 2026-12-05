"""Summaries and B0 request-table conversion for collected loadgen data."""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path

B0_COLUMNS = (
    "run_id",
    "arm",
    "fault_type",
    "seed",
    "class",
    "t_rel_s",
    "latency_us",
    "status",
)
GZIP_COMPRESSLEVEL = 9


B0Row = tuple[str, str, str, int, str, str, int, int]


class CollectionError(ValueError):
    """Collected loadgen output is missing or malformed."""


def _read_summary(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CollectionError(f"{path}: {error}") from None
    if not isinstance(value, dict):
        raise CollectionError(f"{path}: expected a JSON object")
    return value


def _read_requests(path: Path) -> list[dict[str, object]]:
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
            records = [json.loads(line) for line in source if line.strip()]
    except (OSError, EOFError, json.JSONDecodeError) as error:
        raise CollectionError(f"{path}: {error}") from None
    if not all(isinstance(record, dict) for record in records):
        raise CollectionError(f"{path}: every JSONL record must be an object")
    return records


def _integer(value: object, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise CollectionError(f"{field}: expected an integer >= {minimum}")
    return value


def _nearest_rank(values: list[int], percentile: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(percentile * len(ordered)) - 1]


def deterministic_gzip(content: bytes) -> bytes:
    """Return a reproducible gzip stream without a filename or timestamp."""
    buffer = io.BytesIO()
    with gzip.GzipFile(
        fileobj=buffer,
        mode="wb",
        filename="",
        compresslevel=GZIP_COMPRESSLEVEL,
        mtime=0,
    ) as compressed:
        compressed.write(content)
    return buffer.getvalue()


def _fault_type(experiment: Mapping[str, object], record: Mapping[str, object]) -> str:
    scenarios = experiment.get("scenarios")
    scenario = scenarios.get(record.get("scenario")) if isinstance(scenarios, dict) else None
    faults = scenario.get("faults") if isinstance(scenario, dict) else None
    if not isinstance(faults, list):
        raise CollectionError("run scenario has no valid faults list")
    if not faults:
        return "none"
    if len(faults) != 1 or not isinstance(faults[0], dict):
        raise CollectionError("B0 request conversion requires exactly one fault per run")
    fault_id = faults[0].get("fault")
    if not isinstance(fault_id, str) or not fault_id:
        raise CollectionError("run fault has no valid fault ID")
    return fault_id


def _b0_rows(
    records: list[dict[str, object]],
    loadgen: Mapping[str, object],
    run: Mapping[str, object],
    experiment: Mapping[str, object],
) -> list[B0Row]:
    run_id, arm, seed = run.get("run_id"), run.get("arm"), run.get("seed")
    if not isinstance(run_id, str) or not isinstance(arm, str) or not arm:
        raise CollectionError("run metadata is missing run_id or arm")
    seed_value = _integer(seed, "run.seed")
    t0_us = _integer(loadgen.get("t0_us"), "loadgen_summary.t0_us")
    fault_type = _fault_type(experiment, run)
    rows: list[B0Row] = []
    for index, record in enumerate(records, start=1):
        class_name = record.get("class")
        if not isinstance(class_name, str) or not class_name:
            raise CollectionError(f"request record {index}: class is invalid")
        t_send_us = _integer(record.get("t_send_us"), f"request record {index}.t_send_us")
        t_done_us = _integer(record.get("t_done_us"), f"request record {index}.t_done_us")
        status = _integer(record.get("status"), f"request record {index}.status")
        if t_done_us < t_send_us:
            raise CollectionError(f"request record {index}: t_done_us precedes t_send_us")
        rows.append(
            (
                run_id,
                arm,
                fault_type,
                seed_value,
                class_name,
                format((t_send_us - t0_us) / 1_000_000, ".9f"),
                t_done_us - t_send_us,
                status,
            )
        )
    return rows


def process_run(
    run_dir: str | Path,
    run: Mapping[str, object],
    experiment: Mapping[str, object],
) -> list[Path]:
    """Write per-run summary and, for realism experiments, the preregistered B0 CSV."""
    directory = Path(run_dir)
    loadgen_path = directory / "loadgen_summary.json"
    requests_path = directory / "requests.jsonl.gz"
    loadgen = _read_summary(loadgen_path)
    records = _read_requests(requests_path)
    if loadgen.get("run_id") != run.get("run_id"):
        raise CollectionError("loadgen summary run_id does not match run.json")
    t0_us = _integer(loadgen.get("t0_us"), "loadgen_summary.t0_us")
    dropped = _integer(
        loadgen.get("dropped_client_overload"), "loadgen_summary.dropped_client_overload"
    )
    counts_by_status: Counter[str] = Counter()
    counts_by_err: Counter[str] = Counter()
    per_class: dict[str, list[int]] = defaultdict(list)
    class_counts: Counter[str] = Counter()
    non_2xx_by_class: Counter[str] = Counter()
    dropped_by_class: Counter[str] = Counter()
    all_dropped = 0
    for index, record in enumerate(records, start=1):
        class_name = record.get("class")
        if not isinstance(class_name, str) or not class_name:
            raise CollectionError(f"request record {index}: class is invalid")
        t_send_us = _integer(record.get("t_send_us"), f"request record {index}.t_send_us")
        t_done_us = _integer(record.get("t_done_us"), f"request record {index}.t_done_us")
        status = _integer(record.get("status"), f"request record {index}.status")
        error = record.get("err")
        if not isinstance(error, str):
            raise CollectionError(f"request record {index}: err is invalid")
        if t_done_us < t_send_us:
            raise CollectionError(f"request record {index}: t_done_us precedes t_send_us")
        class_counts[class_name] += 1
        counts_by_status[str(status)] += 1
        if error:
            counts_by_err[error] += 1
        if error == "client_overload":
            all_dropped += 1
            dropped_by_class[class_name] += 1
        if not 200 <= status < 300:
            non_2xx_by_class[class_name] += 1
        else:
            per_class[class_name].append(t_done_us - t_send_us)
    if all_dropped != dropped:
        raise CollectionError(
            f"loadgen summary dropped count {dropped} does not match request records {all_dropped}"
        )
    classes = sorted(class_counts)
    run_summary: dict[str, object] = {
        "run_id": run.get("run_id"),
        "complete": loadgen.get("complete"),
        "t0": {"value": t0_us, "clock": "loadgen_mono_us"},
        "records": len(records),
        "counts_by_class": {
            class_name: {
                "records": class_counts[class_name],
                "non_2xx": non_2xx_by_class[class_name],
                "dropped": dropped_by_class[class_name],
                "p50_latency_us_2xx": _nearest_rank(per_class[class_name], 0.50),
                "p99_latency_us_2xx": _nearest_rank(per_class[class_name], 0.99),
            }
            for class_name in classes
        },
        "counts_by_status": dict(sorted(counts_by_status.items())),
        "counts_by_err": dict(sorted(counts_by_err.items())),
        "non_2xx": sum(non_2xx_by_class.values()),
        "dropped_client_overload": dropped,
        "loadgen_summary": loadgen,
    }
    summary_path = directory / "summary.json"
    try:
        summary_path.write_text(
            json.dumps(run_summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    except OSError as error:
        raise CollectionError(f"{summary_path}: {error}") from None
    outputs = [summary_path]
    if experiment.get("kind") == "realism":
        rows = _b0_rows(records, loadgen, run, experiment)
        csv_buffer = io.StringIO(newline="")
        writer = csv.writer(csv_buffer, lineterminator="\n")
        writer.writerow(B0_COLUMNS)
        writer.writerows(rows)
        csv_content = csv_buffer.getvalue().encode("utf-8")
        csv_path = directory / "b0-requests.csv"
        gzip_path = directory / "b0-requests.csv.gz"
        try:
            csv_path.write_bytes(csv_content)
            gzip_path.write_bytes(deterministic_gzip(csv_content))
        except OSError as error:
            raise CollectionError(f"{directory}: could not write B0 request CSV: {error}") from None
        outputs.extend((csv_path, gzip_path))
    return outputs
