import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from graybench_runner import orchestrate


def experiment() -> dict[str, object]:
    return {
        "id": "smoke",
        "kind": "smoke",
        "arms": {"baseline": {"manifests": None, "params": {}}},
        "scenarios": {
            "healthy": {"load": {"phases": [{"start_s": 0, "rate_per_s": 1}]}, "faults": []},
            "cpu": {
                "load": {"phases": [{"start_s": 0, "rate_per_s": 1}]},
                "faults": [
                    {
                        "fault": "F-CPU",
                        "pod_index": 0,
                        "start_s": 0,
                        "ramp_ms": 1,
                        "duration_s": 1,
                        "params_ref": "cpu",
                    }
                ],
            },
        },
        "seeds": {"list": [91200, 91201]},
        "run": {"warmup_s": 0, "measure_s": 1, "cooldown_s": 0},
    }


class FakeBackend:
    def __init__(self, fail_at: str | None = None) -> None:
        self.events: list[str] = []
        self.fail_at = fail_at

    def run_metadata(self) -> dict[str, object]:
        return {
            "git_commit": "abc123",
            "classes_hash": "def456",
            "image_digests": {"svc": "sha256:abc"},
        }

    def _event(self, name: str) -> None:
        self.events.append(name)
        if self.fail_at == name:
            raise RuntimeError(f"failure at {name}")

    def baseline_check(self) -> None:
        self._event("baseline")

    def apply_arm(self, name: str, config: dict[str, object]) -> None:
        self._event(f"apply:{name}")

    def configure_run(self, run_id: str, feedback_mode: str) -> None:
        self._event(f"configure:{feedback_mode}")

    def start_load(
        self,
        run_id: str,
        key: orchestrate.RunKey,
        scenario: dict[str, object],
        run: dict[str, object],
    ) -> object:
        self._event("start_load")
        return run_id

    def start_fault(self, run_id: str, fault: dict[str, object]) -> None:
        self._event("start_fault")

    def stop_fault(self, run_id: str, fault: dict[str, object]) -> None:
        self._event("stop_fault")

    def wait_load(self, job: object) -> None:
        self._event("wait_load")

    def collect(self, run_id: str, destination: Path) -> list[Path]:
        self._event("collect")
        destination.mkdir(parents=True, exist_ok=True)
        output = destination / "data.jsonl"
        output.write_text('{"ok":true}\n', encoding="utf-8")
        return [output]

    def rollback(self, baseline: dict[str, object]) -> None:
        self._event("rollback")

    def cancel_load(self, job: object) -> None:
        self._event("cancel_load")


def test_plan_and_only_preserve_declared_order() -> None:
    keys = orchestrate.plan(experiment())
    assert keys == (
        orchestrate.RunKey("healthy", "baseline", 91200),
        orchestrate.RunKey("healthy", "baseline", 91201),
        orchestrate.RunKey("cpu", "baseline", 91200),
        orchestrate.RunKey("cpu", "baseline", 91201),
    )
    assert orchestrate.parse_only("cpu/baseline/91200") == keys[2]
    with pytest.raises(orchestrate.OrchestrationError, match="scenario/arm/seed"):
        orchestrate.parse_only("cpu/baseline")
    with pytest.raises(orchestrate.OrchestrationError, match="non-negative integer"):
        orchestrate.parse_only("cpu/baseline/٩١٢٠٠")


def test_dry_run_does_not_touch_backend_or_files(tmp_path: Path) -> None:
    backend = FakeBackend()
    result = orchestrate.run(experiment(), tmp_path, backend, dry_run=True)
    assert result == orchestrate.plan(experiment())
    assert backend.events == []
    assert not (tmp_path / "raw").exists()


def test_non_smoke_run_checks_freeze_before_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = experiment()
    config["kind"] = "realism"
    checked: list[Path] = []
    monkeypatch.setattr(orchestrate.freeze, "verify", lambda path: checked.append(path))
    result = orchestrate.run(
        config,
        tmp_path,
        FakeBackend(),
        only=orchestrate.RunKey("healthy", "baseline", 91200),
        sleep=lambda _delay: None,
    )
    assert len(result) == 1
    assert checked == [tmp_path.resolve()]


def test_resume_skips_complete_and_preserves_failed_attempt(tmp_path: Path) -> None:
    directory = tmp_path / "experiments" / "smoke"
    state = directory / "raw" / "state.jsonl"
    state.parent.mkdir(parents=True)
    key_done = {"scenario": "healthy", "arm": "baseline", "seed": 91200}
    key_failed = {"scenario": "cpu", "arm": "baseline", "seed": 91200}
    state.write_text(
        json.dumps({**key_done, "status": "ok"})
        + "\n"
        + json.dumps({**key_failed, "status": "failed_execution", "failure_reason": "interrupted"})
        + "\n",
        encoding="utf-8",
    )
    backend = FakeBackend()
    results = orchestrate.run(
        experiment(),
        directory,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        retry_failed=True,
        now=lambda: datetime(2026, 12, 5, tzinfo=UTC),
        monotonic=lambda: 0.0,
        sleep=lambda _delay: None,
    )
    assert len(results) == 1
    assert results[0].status == "ok"
    assert results[0].run_id.endswith("-a2")
    rows = [json.loads(line) for line in state.read_text(encoding="utf-8").splitlines()]
    assert [row["status"] for row in rows] == ["ok", "failed_execution", "ok"]
    assert any(event == "start_load" for event in backend.events)
    assert "baseline" in backend.events


def test_failed_attempt_requires_retry_flag_and_is_never_overwritten(tmp_path: Path) -> None:
    directory = tmp_path / "experiments" / "smoke"
    state = directory / "raw" / "state.jsonl"
    state.parent.mkdir(parents=True)
    old = {"scenario": "healthy", "arm": "baseline", "seed": 91200, "status": "failed_execution"}
    state.write_text(json.dumps(old) + "\n", encoding="utf-8")
    with pytest.raises(orchestrate.OrchestrationError, match="pass --retry-failed"):
        orchestrate.run(
            experiment(),
            directory,
            FakeBackend(),
            only=orchestrate.RunKey("healthy", "baseline", 91200),
        )
    assert state.read_text(encoding="utf-8") == json.dumps(old) + "\n"

    results = orchestrate.run(
        experiment(),
        directory,
        FakeBackend(),
        only=orchestrate.RunKey("healthy", "baseline", 91200),
        retry_failed=True,
        sleep=lambda _delay: None,
    )
    assert results[0].status == "ok"
    rows = [json.loads(line) for line in state.read_text(encoding="utf-8").splitlines()]
    assert [row["status"] for row in rows] == ["failed_execution", "ok"]


def test_fault_is_stopped_and_run_rolled_back_when_fault_start_fails(tmp_path: Path) -> None:
    backend = FakeBackend(fail_at="start_fault")
    results = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        monotonic=lambda: 0.0,
        sleep=lambda _delay: None,
    )
    result = results[0]
    assert result.status == "failed_execution"
    assert result.failure_reason == "failure at start_fault"
    assert backend.events.count("stop_fault") == 1
    assert backend.events[-1] == "rollback"
    rows = [
        json.loads(line)
        for line in (tmp_path / "raw" / "state.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert rows[-1]["failure_reason"] == "failure at start_fault"
    run_json = next((tmp_path / "raw").glob("*/run.json"))
    run_record = json.loads(run_json.read_text(encoding="utf-8"))
    assert run_record["git_commit"] == "abc123"
    assert run_record["classes_hash"] == "def456"
    assert run_record["image_digests"] == {"svc": "sha256:abc"}
    manifest = json.loads((tmp_path / "raw" / "manifest.json").read_text(encoding="utf-8"))
    assert any(path.endswith("/run.json") for path in manifest)


def test_keyboard_interrupt_stops_fault_cancels_load_and_records_state(tmp_path: Path) -> None:
    backend = FakeBackend()
    sleep_calls = 0

    def interrupt_after_fault(_delay: float) -> None:
        nonlocal sleep_calls
        sleep_calls += 1
        if sleep_calls == 2:
            raise KeyboardInterrupt

    results = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        monotonic=lambda: 0.0,
        sleep=interrupt_after_fault,
    )
    assert results[0].status == "interrupted"
    assert backend.events.count("start_fault") == 1
    assert backend.events.count("stop_fault") == 1
    assert "cancel_load" in backend.events
    assert backend.events[-1] == "rollback"
    row = json.loads((tmp_path / "raw" / "state.jsonl").read_text(encoding="utf-8"))
    assert row["status"] == "interrupted"


def test_invalid_state_is_rejected_without_overwriting_it(tmp_path: Path) -> None:
    state = tmp_path / "raw" / "state.jsonl"
    state.parent.mkdir()
    state.write_text("not-json\n", encoding="utf-8")
    with pytest.raises(orchestrate.OrchestrationError, match="invalid state entry"):
        orchestrate.run(experiment(), tmp_path, FakeBackend())
    assert state.read_text(encoding="utf-8") == "not-json\n"
