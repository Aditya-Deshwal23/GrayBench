"""Join one run's svc receipts to its loadgen records by ``lid`` (P-M2.3a; brief §E9, D-038).

Inputs in a collected run directory: ``run.json``, ``loadgen_summary.json``, ``requests.jsonl.gz``
and ``receipts-<POD_UID>.jsonl`` (plain, as svc writes it) or ``.jsonl.gz``. Every request and every
receipt is accounted for: unmatched requests, unmatched receipts and receipts that are not evidence
are counted by reason, never dropped silently. Duplicate ``lid`` values are an error.

Clock rule (architecture A3, D-038): events are ordered only by the loadgen clock (``t_done_us``)
and placed on it relative to ``loadgen_summary.t0_us`` (same clock). Receipt fields are used only as
durations (``svc_us``) or identifiers; ``t_pod_us`` is never read.
"""

from __future__ import annotations

import gzip
import json
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

REQUEST_KEYS = ("lid", "class", "size", "t_done_us", "status", "err")
RECEIPT_KEYS = ("v", "pod", "ep", "cls", "svc_us", "out", "lid")


class RunDataError(ValueError):
    """A run directory is missing a file or holds malformed records."""


@dataclass(frozen=True, slots=True)
class Evidence:
    """One joined request usable as evidence: loadgen time plus the receipt's duration fields."""

    t_done_us: int
    lid: str
    cls: str
    pod: str
    size: float
    svc_us: int


@dataclass(frozen=True)
class RunData:
    run_id: str
    arm: str
    seed: int
    t0_us: int
    window_start_s: float
    window_end_s: float
    evidence: tuple[Evidence, ...]
    requests: int
    receipts: int
    counts: Mapping[str, int] = field(default_factory=dict)


def _json_lines(path: Path) -> Iterator[tuple[int, dict[str, object]]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as error:
                raise RunDataError(f"{path.name}:{number}: {error}") from None
            if not isinstance(value, dict):
                raise RunDataError(f"{path.name}:{number}: expected a JSON object")
            yield number, value


def _require(record: Mapping[str, object], keys: tuple[str, ...], where: str) -> None:
    missing = [key for key in keys if key not in record]
    if missing:
        raise RunDataError(f"{where}: missing {', '.join(missing)}")


def _int(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RunDataError(f"{where}: expected an integer, got {value!r}")
    return value


def _read_json(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RunDataError(f"{path}: {error}") from None
    if not isinstance(value, dict):
        raise RunDataError(f"{path}: expected a JSON object")
    return value


def receipt_paths(run_dir: Path) -> list[Path]:
    return sorted(
        [*run_dir.glob("receipts-*.jsonl"), *run_dir.glob("receipts-*.jsonl.gz")],
        key=lambda p: p.name,
    )


def load_run(run_dir: Path) -> RunData:
    """Read one collected run directory and join it (:func:`join`)."""
    path = run_dir / "requests.jsonl.gz"
    if not path.is_file():
        raise RunDataError(f"{run_dir}: requests.jsonl.gz not found")
    paths = receipt_paths(run_dir)
    if not paths:
        raise RunDataError(f"{run_dir}: no receipts-*.jsonl files")
    requests = ((f"requests.jsonl.gz:{n}", r) for n, r in _json_lines(path))
    receipts = ((f"{p.name}:{n}", r) for p in paths for n, r in _json_lines(p))
    return join(
        _read_json(run_dir / "run.json"),
        _read_json(run_dir / "loadgen_summary.json"),
        requests,
        receipts,
        default_run_id=run_dir.name,
    )


Located = tuple[str, Mapping[str, object]]


def join(
    meta: Mapping[str, object],
    summary: Mapping[str, object],
    requests: Iterable[Located],
    receipts: Iterable[Located],
    *,
    default_run_id: str = "",
) -> RunData:
    """Join receipts to loadgen records by lid; evidence sorted by (t_done_us, lid)."""
    window = summary.get("measured_window")
    if not isinstance(window, dict):
        raise RunDataError("loadgen_summary.json has no measured_window")
    t0_us = _int(summary.get("t0_us"), "loadgen_summary.t0_us")
    start_s, end_s = float(window["start_s"]), float(window["end_s"])
    if not 0 <= start_s < end_s:
        raise RunDataError(f"measured window [{start_s}, {end_s}] is empty")

    by_lid: dict[str, Mapping[str, object]] = {}
    for where, record in requests:
        _require(record, REQUEST_KEYS, where)
        lid = str(record["lid"])
        if lid in by_lid:
            raise RunDataError(f"{where}: duplicate lid {lid!r}")
        _int(record["t_done_us"], f"{where}.t_done_us")
        by_lid[lid] = record

    counts: Counter[str] = Counter()
    seen: set[str] = set()
    evidence: list[Evidence] = []
    n_receipts = 0
    for where, receipt in receipts:
        _require(receipt, RECEIPT_KEYS, where)
        n_receipts += 1
        lid = str(receipt["lid"])
        if lid in seen:
            raise RunDataError(f"{where}: duplicate receipt lid {lid!r}")
        seen.add(lid)
        request = by_lid.get(lid)
        if request is None:
            counts["unmatched_receipt"] += 1
            continue
        reason = _not_evidence(receipt, request, where)
        if reason:
            counts[reason] += 1
            continue
        evidence.append(
            Evidence(
                t_done_us=_int(request["t_done_us"], f"{where} request t_done_us"),
                lid=lid,
                cls=str(receipt["cls"]),
                pod=str(receipt["pod"]),
                size=float(str(request["size"])),
                svc_us=_int(receipt["svc_us"], f"{where}.svc_us"),
            )
        )
    counts["unmatched_request"] = len(by_lid.keys() - seen)
    counts["evidence"] = len(evidence)
    evidence.sort(key=lambda e: (e.t_done_us, e.lid))
    return RunData(
        run_id=str(meta.get("run_id", default_run_id)),
        arm=str(meta.get("arm", "")),
        seed=_int(meta.get("seed"), "run.json seed"),
        t0_us=t0_us,
        window_start_s=start_s,
        window_end_s=end_s,
        evidence=tuple(evidence),
        requests=len(by_lid),
        receipts=n_receipts,
        counts=dict(sorted(counts.items())),
    )


def _not_evidence(
    receipt: Mapping[str, object], request: Mapping[str, object], where: str
) -> str | None:
    """The reason a joined receipt is not healthy-path evidence, or None."""
    if receipt["v"] != 2:
        return "receipt_version"
    if receipt["out"] != "ok":
        return f"receipt_out_{receipt['out']}"
    if receipt["cls"] != request["class"]:
        return "class_mismatch"
    if _int(receipt["svc_us"], f"{where}.svc_us") < 0:
        raise RunDataError(f"{where}: negative svc_us")
    size = request["size"]
    if isinstance(size, bool) or not isinstance(size, int | float) or not size > 0:
        return "size_not_positive"
    return None
