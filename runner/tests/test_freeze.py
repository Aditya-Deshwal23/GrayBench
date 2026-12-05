import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from graybench_runner import freeze

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = (
    "| Range | Use | Source | Registered |\n"
    "|---|---|---|---|\n"
    "| 91200–91299 | smoke | test | today |\n"
)


class FakeKubectl:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[str, ...], bool]] = []

    def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
        self.calls.append((args, read_only))
        return json.dumps(
            {
                "items": [
                    {
                        "metadata": {"namespace": "graybench", "name": "svc-0"},
                        "status": {
                            "containerStatuses": [
                                {"name": "svc", "imageID": "docker://sha256:abc"}
                            ],
                            "initContainerStatuses": [
                                {"name": "proxy", "imageID": "docker://sha256:def"}
                            ],
                        },
                    }
                ]
            }
        )


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _repository(tmp_path: Path, kind: str = "realism") -> Path:
    repo = tmp_path
    experiment = repo / "experiments" / "demo"
    manifests = experiment / "manifests"
    manifests.mkdir(parents=True)
    (repo / "experiments" / "SEED_REGISTRY.md").write_text(REGISTRY, encoding="utf-8")
    (repo / "deploy").mkdir()
    (repo / "deploy" / "classes.yaml").write_bytes((ROOT / "deploy" / "classes.yaml").read_bytes())
    (experiment / "analysis.py").write_text("print('analysis')\n", encoding="utf-8")
    (experiment / "config.json").write_text('{"threshold": 1}\n', encoding="utf-8")
    (experiment / "prereg.md").write_text("approved\n", encoding="utf-8")
    (manifests / "baseline.yaml").write_text("kind: Service\n", encoding="utf-8")
    prereg = "prereg: experiments/demo/prereg.md\n" if kind != "smoke" else ""
    (experiment / "experiment.yaml").write_text(
        f"""\
id: demo
kind: {kind}
{prereg}classes: deploy/classes.yaml
topology:
  gateways: 1
  envoy_replicas: 1
  svc_replicas: 1
  shares: {{gw0: 1}}
arms:
  baseline:
    manifests: experiments/demo/manifests
    params: {{}}
scenarios:
  healthy:
    load:
      phases:
        - {{start_s: 0, rate_per_s: 1}}
    faults: []
seeds:
  registry_block: 91200–91299
  list: [91200]
run: {{warmup_s: 0, measure_s: 1, cooldown_s: 0}}
order: declared
analysis:
  script: experiments/demo/analysis.py
  config: experiments/demo/config.json
""",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "GrayBench tests")
    _git(repo, "config", "user.email", "tests@example.invalid")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fixture")
    return repo


def test_freeze_records_hashes_tools_images_and_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repository(tmp_path)
    client = FakeKubectl()
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])
    frozen_at = datetime(2026, 12, 5, tzinfo=UTC)

    path = freeze.freeze("experiments/demo", repo_root=repo, kubectl=client, now=frozen_at)
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    assert (
        snapshot["git_commit"]
        == subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    )
    assert snapshot["dirty"] is False
    assert snapshot["files"]["classes_table_sha256"]
    assert (
        snapshot["files"]["arm_manifests"]["baseline"]["experiments/demo/manifests/baseline.yaml"][
            "sha256"
        ]
        == hashlib.sha256(b"kind: Service\n").hexdigest()
    )
    assert snapshot["image_digests"] == {
        "graybench/svc-0/proxy": "docker://sha256:def",
        "graybench/svc-0/svc": "docker://sha256:abc",
    }
    assert snapshot["tool_versions"] == ["python 3.13"]
    assert snapshot["frozen_at"] == "2026-12-05T00:00:00Z"
    assert client.calls == [(("get", "pods", "--all-namespaces", "-o", "json"), True)]
    freeze.verify("experiments/demo", repo_root=repo, kubectl=client)
    _git(repo, "add", "experiments/demo/FREEZE.json")
    _git(repo, "commit", "-m", "record freeze")
    generated = repo / "experiments" / "demo"
    (generated / "raw").mkdir()
    (generated / "raw" / "state.jsonl").write_text("{}\n", encoding="utf-8")
    (generated / "results").mkdir()
    (generated / "results" / "report.md").write_text("report\n", encoding="utf-8")
    freeze.verify("experiments/demo", repo_root=repo, kubectl=client)


def test_freeze_ignores_only_current_experiment_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repository(tmp_path)
    experiment = repo / "experiments" / "demo"
    (experiment / "FREEZE.json").write_text("{}\n", encoding="utf-8")
    (experiment / "raw").mkdir()
    (experiment / "raw" / "state.jsonl").write_text("{}\n", encoding="utf-8")
    (experiment / "results").mkdir()
    (experiment / "results" / "report.md").write_text("report\n", encoding="utf-8")
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])

    snapshot_path = freeze.freeze("experiments/demo", repo_root=repo, kubectl=FakeKubectl())
    assert json.loads(snapshot_path.read_text(encoding="utf-8"))["dirty"] is False

    other_output = repo / "experiments" / "other" / "raw"
    other_output.mkdir(parents=True)
    (other_output / "state.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(freeze.FreezeError, match="requires a clean git tree"):
        freeze.freeze("experiments/demo", repo_root=repo, kubectl=FakeKubectl())


def test_measurement_kind_refuses_dirty_tree_before_cluster_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repository(tmp_path)
    (repo / "untracked.txt").write_text("dirty\n", encoding="utf-8")
    client = FakeKubectl()
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])
    with pytest.raises(freeze.FreezeError, match="requires a clean git tree"):
        freeze.freeze("experiments/demo", repo_root=repo, kubectl=client)
    assert client.calls == []


def test_smoke_freeze_records_dirty_tree_without_requiring_cleanliness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repository(tmp_path, kind="smoke")
    (repo / "untracked.txt").write_text("development only\n", encoding="utf-8")
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])
    path = freeze.freeze("experiments/demo", repo_root=repo, kubectl=FakeKubectl())
    assert json.loads(path.read_text(encoding="utf-8"))["dirty"] is True


def test_freeze_surfaces_invalid_cluster_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _repository(tmp_path, kind="smoke")
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])

    class InvalidKubectl:
        def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
            return '{"items":[]}'

    with pytest.raises(freeze.FreezeError, match="no container image IDs"):
        freeze.freeze("experiments/demo", repo_root=repo, kubectl=InvalidKubectl())


def test_verify_rejects_changed_input_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _repository(tmp_path)
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])
    freeze.freeze("experiments/demo", repo_root=repo, kubectl=FakeKubectl())
    (repo / "experiments" / "demo" / "config.json").write_text(
        '{"threshold": 2}\n', encoding="utf-8"
    )
    with pytest.raises(freeze.FreezeError, match="frozen inputs differ from FREEZE.json"):
        freeze.verify("experiments/demo", repo_root=repo, kubectl=FakeKubectl())


def test_verify_skips_freeze_for_smoke_kind(tmp_path: Path) -> None:
    repo = _repository(tmp_path, kind="smoke")
    assert freeze.verify("experiments/demo", repo_root=repo) is None


def test_freeze_rejects_experiment_path_outside_repository(tmp_path: Path) -> None:
    with pytest.raises(freeze.FreezeError, match="inside the repository"):
        freeze.freeze("../outside", repo_root=tmp_path)
