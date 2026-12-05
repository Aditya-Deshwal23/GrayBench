import gzip
import json
from pathlib import Path

import pytest
from graybench_runner import report


def _report_inputs(directory: Path) -> None:
    directory.mkdir(parents=True)
    spec_path = Path(__file__).resolve().parents[2] / "experiments" / "smoke" / "experiment.yaml"
    (directory / "experiment.yaml").write_text(
        spec_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    raw_run = directory / "raw" / "run-1"
    raw_run.mkdir(parents=True)
    (directory / "raw" / "state.jsonl").write_text(
        json.dumps(
            {
                "run_id": "run-1",
                "scenario": "healthy",
                "arm": "baseline",
                "seed": 91200,
                "status": "ok",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (raw_run / "run.json").write_text(
        json.dumps(
            {
                "run_id": "run-1",
                "scenario": "healthy",
                "arm": "baseline",
                "seed": 91200,
                "host": {
                    "label": "development host (D-042)",
                    "hostname": "test-mac",
                    "os": "Darwin",
                },
            }
        ),
        encoding="utf-8",
    )
    (raw_run / "requests.jsonl.gz").write_bytes(gzip.compress(b"", mtime=0))
    (raw_run / "summary.json").write_text(
        json.dumps(
            {
                "run_id": "run-1",
                "complete": True,
                "records": 20,
                "non_2xx": 0,
                "dropped_client_overload": 0,
                "counts_by_class": {
                    "read": {
                        "records": 20,
                        "non_2xx": 0,
                        "dropped": 0,
                        "p50_latency_us_2xx": 1250,
                        "p99_latency_us_2xx": 2450,
                    }
                },
            }
        ),
        encoding="utf-8",
    )


def test_report_uses_recorded_values_and_marks_mac_as_not_measured(tmp_path: Path) -> None:
    experiment = tmp_path / "experiments" / "smoke"
    _report_inputs(experiment)

    output = report.generate(experiment)
    text = output.read_text(encoding="utf-8")

    assert output == experiment / "results" / "report.md"
    assert "development host (D-042) — not a measured result" in text
    assert "| read | 20 | 0 | 0 | 1250 | 2450 |" in text
    assert "Numbers below are copied from per-run files" in text
    analysis = experiment / "results" / "analysis" / "run-1.json"
    assert analysis.is_file()
    assert json.loads(analysis.read_text(encoding="utf-8"))["non_2xx"] == 0


def test_report_redacts_absolute_paths_from_failure_reason(tmp_path: Path) -> None:
    experiment = tmp_path / "experiments" / "smoke"
    _report_inputs(experiment)
    run_path = experiment / "raw" / "run-1" / "run.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    run["failure_reason"] = (
        f"command {report.ROOT}/deploy/classes.yaml "
        "/var/folders/private/T/graybench-runner/spec.json failed"
    )
    run_path.write_text(json.dumps(run), encoding="utf-8")

    text = report.generate(experiment).read_text(encoding="utf-8")

    assert "./deploy/classes.yaml" in text
    assert "<local-path>" in text
    assert "/Users/" not in text
    assert "/var/folders/" not in text


def test_report_rejects_malformed_state_jsonl(tmp_path: Path) -> None:
    experiment = tmp_path / "smoke"
    experiment.mkdir(parents=True)
    spec_path = Path(__file__).resolve().parents[2] / "experiments" / "smoke" / "experiment.yaml"
    (experiment / "experiment.yaml").write_text(
        spec_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (experiment / "raw").mkdir()
    (experiment / "raw" / "state.jsonl").write_text("not-json\n", encoding="utf-8")

    with pytest.raises(report.ReportError, match="state.jsonl:1"):
        report.generate(experiment)
