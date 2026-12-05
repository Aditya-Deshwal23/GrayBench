import json
from pathlib import Path

from graybench_runner import cli

REGISTRY = """\
| Range | Use | Source | Registered |
|---|---|---|---|
| 91200–91299 | smoke | test | today |
"""

EXPERIMENT = """\
id: smoke
kind: smoke
classes: deploy/classes.yaml
topology:
  gateways: 2
  envoy_replicas: 2
  svc_replicas: 2
  shares: {envoy-0: 0.5, envoy-1: 0.5}
arms:
  baseline:
    manifests: null
    params: {}
scenarios:
  healthy:
    load:
      phases:
        - {start_s: 0, rate_per_s: 80}
    faults: []
seeds:
  registry_block: 91200–91299
  list: [91200]
run: {warmup_s: 10, measure_s: 60, cooldown_s: 10}
order: declared
analysis: {script: analysis.py, config: config.json}
"""


def _workspace(tmp_path: Path) -> Path:
    (tmp_path / "experiments").mkdir()
    (tmp_path / "experiments" / "SEED_REGISTRY.md").write_text(REGISTRY, encoding="utf-8")
    experiment = tmp_path / "experiments" / "smoke"
    experiment.mkdir(parents=True)
    (experiment / "experiment.yaml").write_text(EXPERIMENT, encoding="utf-8")
    return experiment


def test_run_dry_run_prints_plan_without_creating_raw_data(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    experiment = _workspace(tmp_path)
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    assert cli.main(["run", "experiments/smoke", "--dry-run"]) == 0

    assert capsys.readouterr().out == "healthy/baseline/91200\n"
    assert not (experiment / "raw").exists()


def test_seed_check_and_allocation_confirmation(tmp_path: Path, monkeypatch, capsys) -> None:
    _workspace(tmp_path)
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    assert cli.main(["seeds", "check"]) == 0
    assert "91200–91299" in capsys.readouterr().out
    before = (tmp_path / "experiments" / "SEED_REGISTRY.md").read_text(encoding="utf-8")
    assert cli.main(["seeds", "allocate", "smoke", "test"]) == 1
    assert "pass --confirm" in capsys.readouterr().err
    assert (tmp_path / "experiments" / "SEED_REGISTRY.md").read_text(encoding="utf-8") == before


def test_report_command_writes_under_results(tmp_path: Path, monkeypatch, capsys) -> None:
    experiment = _workspace(tmp_path)
    raw_run = experiment / "raw" / "run-1"
    raw_run.mkdir(parents=True)
    (experiment / "raw" / "state.jsonl").write_text(
        json.dumps(
            {
                "run_id": "run-1",
                "status": "ok",
                "scenario": "healthy",
                "arm": "baseline",
                "seed": 91200,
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
                "host": {"label": "development host (D-042)", "hostname": "host", "os": "Darwin"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    assert cli.main(["report", "experiments/smoke"]) == 0

    output = experiment / "results" / "report.md"
    assert output.exists()
    assert str(output.relative_to(tmp_path)) in capsys.readouterr().out
