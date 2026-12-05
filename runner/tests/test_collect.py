import csv
import gzip
import hashlib
import json
from pathlib import Path

from graybench_runner import collect


def _write_inputs(directory: Path, run_id: str = "run-1") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    summary = {
        "run_id": run_id,
        "t0_us": 1000,
        "complete": True,
        "dropped_client_overload": 1,
        "counts_by_status": {"0": 1, "200": 1, "201": 1, "503": 1},
        "counts_by_err": {"client_overload": 1},
    }
    (directory / "loadgen_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    values = [
        ("read", 1050, 1150, 200, ""),
        ("read", 2050, 2250, 503, ""),
        ("list", 3050, 3050, 0, "client_overload"),
        ("search", 4050, 4250, 201, ""),
    ]
    records = [
        {
            "rid": f"rid-{index}",
            "lid": f"91200-{index}",
            "class": class_name,
            "size": 1,
            "gateway": "envoy-0",
            "t_send_us": send,
            "t_done_us": done,
            "status": status,
            "pod": "svc-0",
            "err": error,
            "feedback_header": False,
        }
        for index, (class_name, send, done, status, error) in enumerate(values)
    ]
    raw = "".join(json.dumps(record) + "\n" for record in records).encode()
    (directory / "requests.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))


def test_process_run_writes_class_summary_and_exact_b0_columns(tmp_path: Path) -> None:
    directory = tmp_path / "raw" / "run-1"
    _write_inputs(directory)
    run = {"run_id": "run-1", "arm": "fault", "scenario": "cpu", "seed": 91200}
    experiment = {
        "kind": "realism",
        "scenarios": {
            "cpu": {"faults": [{"fault": "F-CPU"}]},
        },
    }

    outputs = collect.process_run(directory, run, experiment)

    assert [path.name for path in outputs] == [
        "summary.json",
        "b0-requests.csv",
        "b0-requests.csv.gz",
    ]
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    assert summary["counts_by_class"]["read"] == {
        "records": 2,
        "non_2xx": 1,
        "dropped": 0,
        "p50_latency_us_2xx": 100,
        "p99_latency_us_2xx": 100,
    }
    assert summary["non_2xx"] == 2
    assert summary["dropped_client_overload"] == 1
    assert summary["t0"] == {"value": 1000, "clock": "loadgen_mono_us"}

    with (directory / "b0-requests.csv").open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        assert reader.fieldnames == list(collect.B0_COLUMNS)
        rows = list(reader)
    assert rows[0] == {
        "run_id": "run-1",
        "arm": "fault",
        "fault_type": "F-CPU",
        "seed": "91200",
        "class": "read",
        "t_rel_s": "0.000050000",
        "latency_us": "100",
        "status": "200",
    }
    assert rows[2]["status"] == "0"
    assert rows[2]["latency_us"] == "0"


def test_b0_gzip_is_deterministic_for_identical_input(tmp_path: Path) -> None:
    directory = tmp_path / "raw" / "run-1"
    _write_inputs(directory)
    run = {"run_id": "run-1", "arm": "fault", "scenario": "cpu", "seed": 91200}
    experiment = {"kind": "realism", "scenarios": {"cpu": {"faults": [{"fault": "F-CPU"}]}}}

    collect.process_run(directory, run, experiment)
    first = (directory / "b0-requests.csv.gz").read_bytes()
    collect.process_run(directory, run, experiment)
    second = (directory / "b0-requests.csv.gz").read_bytes()

    assert hashlib.sha256(first).digest() == hashlib.sha256(second).digest()
    assert gzip.decompress(first) == (directory / "b0-requests.csv").read_bytes()


def test_smoke_collection_does_not_claim_b0_data(tmp_path: Path) -> None:
    directory = tmp_path / "raw" / "run-1"
    _write_inputs(directory)

    outputs = collect.process_run(
        directory,
        {"run_id": "run-1", "arm": "baseline", "scenario": "cpu", "seed": 91200},
        {"kind": "smoke", "scenarios": {"cpu": {"faults": [{"fault": "F-CPU"}]}}},
    )

    assert [path.name for path in outputs] == ["summary.json"]
    assert not (directory / "b0-requests.csv").exists()
