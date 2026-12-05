"""Receipt ↔ loadgen join (P-M2.3a, `UNIT`): lid join, unmatched accounting, loadgen-clock order."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from graybench_runner import runjoin


def request(lid: str, t_done_us: int, cls: str = "read", size: float = 1.0) -> dict[str, object]:
    return {
        "rid": f"r-{lid}",
        "lid": lid,
        "class": cls,
        "size": size,
        "gateway": "gw0",
        "t_send_us": t_done_us - 1000,
        "t_done_us": t_done_us,
        "status": 200,
        "pod": "",
        "err": "",
        "feedback_header": False,
    }


def receipt(
    lid: str, pod: str, t_pod_us: int, cls: str = "read", out: str = "ok"
) -> dict[str, object]:
    return {
        "v": 2,
        "rid": f"r-{lid}",
        "pod": pod,
        "ep": 1,
        "cls": cls,
        "svc_us": 1500,
        "wait_us": 10,
        "qlen": 0,
        "inf": 1,
        "acnt": 1,
        "out": out,
        "lid": lid,
        "t_pod_us": t_pod_us,
    }


def write_run(
    directory: Path,
    requests: list[dict[str, object]],
    receipts: dict[str, list[dict[str, object]]],
    *,
    arm: str = "aa_a",
    seed: int = 90100,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    meta = {"run_id": directory.name, "arm": arm, "seed": seed, "status": "ok"}
    (directory / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    summary = {"t0_us": 5_000, "measured_window": {"start_s": 1.0, "end_s": 10.0}}
    (directory / "loadgen_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    with gzip.open(directory / "requests.jsonl.gz", "wt", encoding="utf-8") as sink:
        for record in requests:
            sink.write(json.dumps(record) + "\n")
    for name, rows in receipts.items():
        text = "".join(json.dumps(row) + "\n" for row in rows)
        if name.endswith(".gz"):
            with gzip.open(directory / name, "wt", encoding="utf-8") as sink:
                sink.write(text)
        else:
            (directory / name).write_text(text, encoding="utf-8")
    return directory


def test_join_counts_every_record_and_orders_by_loadgen_clock(tmp_path: Path) -> None:
    requests = [request("s-0", 9_000), request("s-1", 7_000), request("s-2", 8_000)]
    requests += [request("s-3", 6_000), request("s-4", 6_500, cls="list")]
    requests += [request("s-5", 7_500)]  # no receipt
    receipts = {
        # Pod clocks deliberately disagree with the loadgen order; they must not be used.
        "receipts-podA.jsonl": [
            receipt("s-0", "podA", 1),
            receipt("s-1", "podA", 3),
            receipt("s-9", "podA", 4),  # no loadgen record
        ],
        "receipts-podB.jsonl.gz": [
            receipt("s-2", "podB", 900),
            receipt("s-3", "podB", 100, out="err"),
            receipt("s-4", "podB", 50, cls="read"),  # class differs from the loadgen record
        ],
    }
    run = runjoin.load_run(write_run(tmp_path / "run-1", requests, receipts))
    assert [e.lid for e in run.evidence] == ["s-1", "s-2", "s-0"]
    assert [e.t_done_us for e in run.evidence] == [7_000, 8_000, 9_000]
    assert run.counts == {
        "class_mismatch": 1,
        "evidence": 3,
        "receipt_out_err": 1,
        "unmatched_receipt": 1,
        "unmatched_request": 1,
    }
    assert (run.requests, run.receipts, run.t0_us) == (6, 6, 5_000)
    assert (run.window_start_s, run.window_end_s, run.arm, run.seed) == (1.0, 10.0, "aa_a", 90100)
    assert (
        run.requests
        == run.counts["unmatched_request"] + run.receipts - run.counts["unmatched_receipt"]
    )


def test_ties_on_the_loadgen_clock_break_by_lid(tmp_path: Path) -> None:
    requests = [request("b", 7_000), request("a", 7_000)]
    receipts = {"receipts-p.jsonl": [receipt("b", "p", 1), receipt("a", "p", 2)]}
    run = runjoin.load_run(write_run(tmp_path / "r", requests, receipts))
    assert [e.lid for e in run.evidence] == ["a", "b"]


def test_duplicate_lids_are_errors(tmp_path: Path) -> None:
    dup_req = write_run(
        tmp_path / "a", [request("x", 1), request("x", 2)], {"receipts-p.jsonl": []}
    )
    with pytest.raises(runjoin.RunDataError, match="duplicate lid"):
        runjoin.load_run(dup_req)
    dup_rec = write_run(
        tmp_path / "b",
        [request("x", 1)],
        {"receipts-p.jsonl": [receipt("x", "p", 1)], "receipts-q.jsonl": [receipt("x", "q", 1)]},
    )
    with pytest.raises(runjoin.RunDataError, match="duplicate receipt lid"):
        runjoin.load_run(dup_rec)


def test_missing_inputs_are_errors(tmp_path: Path) -> None:
    run_dir = write_run(tmp_path / "r", [request("x", 1)], {})
    with pytest.raises(runjoin.RunDataError, match="no receipts"):
        runjoin.load_run(run_dir)
    bad = dict(receipt("x", "p", 1))
    del bad["svc_us"]
    run_dir = write_run(tmp_path / "s", [request("x", 1)], {"receipts-p.jsonl": [bad]})
    with pytest.raises(runjoin.RunDataError, match="missing svc_us"):
        runjoin.load_run(run_dir)
