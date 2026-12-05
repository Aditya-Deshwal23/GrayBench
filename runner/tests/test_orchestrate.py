import gzip
import json
from collections.abc import Callable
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
    def __init__(
        self,
        fail_at: str | None = None,
        *,
        monotonic: Callable[[], float] = lambda: 0.0,
        start_delay_s: float = 0.0,
    ) -> None:
        self.events: list[str] = []
        self.fail_at = fail_at
        self.monotonic = monotonic
        self.start_delay_s = start_delay_s
        self.fault_ack_times: list[float] = []

    def run_metadata(self) -> dict[str, object]:
        return {
            "git_commit": "abc123",
            "classes_hash": "def456",
            "image_digests": {"svc": "sha256:abc"},
            "host": {
                "label": "development host (D-042)",
                "hostname": "test-host",
                "os": "macOS",
                "cpu_count": 8,
                "docker_cpus": 8,
                "docker_memory_bytes": 17_179_869_184,
            },
            "dirty": False,
        }

    def _event(self, name: str) -> None:
        self.events.append(name)
        if self.fail_at == name:
            raise RuntimeError(f"failure at {name}")

    def baseline_check(self, idle_run_id: str, key: orchestrate.RunKey) -> dict[str, object]:
        self._event(f"baseline:{idle_run_id}")
        return {"probe": {"status": "ok"}, "feedback_mode": "log"}

    def apply_arm(self, name: str, config: dict[str, object]) -> None:
        self._event(f"apply:{name}")

    def configure_run(self, run_id: str, feedback_mode: str) -> dict[str, object]:
        self._event(f"switch:{run_id}:{feedback_mode}")
        return {"run_id": run_id, "feedback_mode": feedback_mode}

    def start_load(
        self,
        run_id: str,
        key: orchestrate.RunKey,
        scenario: dict[str, object],
        run: dict[str, object],
    ) -> orchestrate.LoadJob:
        self._event("start_load")
        return orchestrate.LoadJob(f"loadgen-{run_id}", "loadgen-pod", self.monotonic())

    def start_fault(self, run_id: str, fault: dict[str, object]) -> orchestrate.FaultAck:
        self._event("start_fault")
        observed = self.monotonic() + self.start_delay_s
        self.fault_ack_times.append(observed)
        return orchestrate.FaultAck(
            observed,
            datetime(2026, 12, 5, tzinfo=UTC),
            {"t_pod_us": 9_999_999_999, "wall": "2099-01-01T00:00:00Z"},
        )

    def stop_fault(self, run_id: str, fault: dict[str, object]) -> orchestrate.FaultAck:
        self._event("stop_fault")
        observed = self.monotonic()
        self.fault_ack_times.append(observed)
        return orchestrate.FaultAck(
            observed,
            datetime(2026, 12, 5, tzinfo=UTC),
            {"t_pod_us": 8_888_888_888, "wall": "2099-01-01T00:00:01Z"},
        )

    def wait_load(self, job: orchestrate.LoadJob) -> None:
        self._event("wait_load")

    def collect(self, run_id: str, destination: Path) -> list[Path]:
        self._event("collect")
        destination.mkdir(parents=True, exist_ok=True)
        summary = destination / "loadgen_summary.json"
        summary.write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "t0_us": 1000,
                    "complete": True,
                    "dropped_client_overload": 0,
                    "counts_by_status": {"200": 1},
                    "counts_by_err": {},
                }
            ),
            encoding="utf-8",
        )
        requests = destination / "requests.jsonl.gz"
        requests.write_bytes(
            gzip.compress(
                (
                    json.dumps(
                        {
                            "rid": "rid-1",
                            "lid": "91200-0",
                            "class": "read",
                            "size": 1,
                            "gateway": "envoy-0",
                            "t_send_us": 1010,
                            "t_done_us": 1110,
                            "status": 200,
                            "pod": "svc-0",
                            "err": "",
                            "feedback_header": False,
                        }
                    )
                    + "\n"
                ).encode()
            )
        )
        return [summary, requests]

    def rollback(self, idle_run_id: str, baseline: dict[str, object]) -> dict[str, object]:
        self._event(f"rollback:{idle_run_id}")
        return {"idle_run_id": idle_run_id, "verified": True}

    def cancel_load(self, job: orchestrate.LoadJob) -> None:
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
    clock = [0.0]
    backend = FakeBackend(monotonic=lambda: clock[0])

    def sleep(delay_s: float) -> None:
        clock[0] += delay_s

    results = orchestrate.run(
        experiment(),
        directory,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        retry_failed=True,
        now=lambda: datetime(2026, 12, 5, tzinfo=UTC),
        monotonic=lambda: clock[0],
        sleep=sleep,
    )
    assert len(results) == 1
    assert results[0].status == "ok"
    assert results[0].run_id.endswith("-a2")
    rows = [json.loads(line) for line in state.read_text(encoding="utf-8").splitlines()]
    assert [row["status"] for row in rows] == ["ok", "failed_execution", "ok"]
    assert any(event == "start_load" for event in backend.events)
    assert any(event.startswith("baseline:idle-") for event in backend.events)
    assert rows[-1]["idle_run_id"].startswith("idle-")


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


def test_baseline_idle_switch_and_load_order_and_idle_state_metadata(tmp_path: Path) -> None:
    backend = FakeBackend()
    result = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("healthy", "baseline", 91200),
    )[0]
    assert result.status == "ok"
    baseline = next(
        i for i, event in enumerate(backend.events) if event.startswith("baseline:idle-")
    )
    switch = next(i for i, event in enumerate(backend.events) if event.startswith("switch:"))
    load = backend.events.index("start_load")
    assert baseline < switch < load
    run_json = json.loads((tmp_path / "raw" / result.run_id / "run.json").read_text())
    assert run_json["idle_run_id"] == result.idle_run_id
    assert run_json["t0_source"] == "schedule_ready_log_observed"
    assert run_json["t0_obs"]["clock"] == "runner_mono"
    assert "unmeasured delay d" in run_json["t0_note"]
    assert run_json["clock_domains"]["loadgen_mono_us"]
    assert run_json["start"]["clock"] == "runner_wall"
    row = json.loads((tmp_path / "raw" / "state.jsonl").read_text())
    assert row["idle_run_id"] == result.idle_run_id


def test_metadata_failure_is_recorded_and_next_run_continues(tmp_path: Path) -> None:
    class FailingMetadataBackend(FakeBackend):
        def run_metadata(self) -> dict[str, object]:
            raise RuntimeError("Docker metadata unavailable")

    backend = FailingMetadataBackend()
    results = orchestrate.run(experiment(), tmp_path, backend)

    assert len(results) == len(orchestrate.plan(experiment()))
    assert all(result.status == "failed_metadata" for result in results)
    rows = [
        json.loads(line)
        for line in (tmp_path / "raw" / "state.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == len(results)
    for row in rows:
        run = json.loads((tmp_path / "raw" / row["run_id"] / "run.json").read_text())
        assert run["status"] == "failed_metadata"
        assert run["host"] is None
        assert "Docker metadata unavailable" in run["failure_reason"]


def test_baseline_failure_does_not_stop_a_fault_that_never_started(tmp_path: Path) -> None:
    class FailingBaselineBackend(FakeBackend):
        def baseline_check(self, idle_run_id: str, key: orchestrate.RunKey) -> dict[str, object]:
            self._event(f"baseline:{idle_run_id}")
            raise orchestrate.RunStepError(
                "rejected_baseline",
                "baseline probe failed",
                {
                    "attempts": [
                        {
                            "attempt": 1,
                            "condition_checks": [{"resource": "HTTPRoute", "name": "route-read"}],
                        }
                    ]
                },
            )

    backend = FailingBaselineBackend()
    result = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
    )[0]

    assert result.status == "rejected_baseline"
    assert "stop_fault" not in backend.events
    run_path = next(tmp_path.glob("raw/*/run.json"))
    record = json.loads(run_path.read_text(encoding="utf-8"))
    assert record["baseline_checks"] == {
        "status": "failed",
        "attempts": [
            {
                "attempt": 1,
                "condition_checks": [{"resource": "HTTPRoute", "name": "route-read"}],
            }
        ],
    }


def test_baseline_check_failure_attempts_are_recorded(tmp_path: Path) -> None:
    class FailedBaselineCheckBackend(FakeBackend):
        def baseline_check(self, idle_run_id: str, key: orchestrate.RunKey) -> dict[str, object]:
            raise orchestrate.RunStepError(
                "failed_baseline_check",
                "baseline tooling failed",
                {
                    "attempts": [
                        {
                            "attempt": 1,
                            "status": "failed",
                            "reason": "kubectl unavailable",
                            "exception_type": "BackendError",
                        }
                    ]
                },
            )

    result = orchestrate.run(
        experiment(),
        tmp_path,
        FailedBaselineCheckBackend(),
        only=orchestrate.RunKey("cpu", "baseline", 91200),
    )[0]

    assert result.status == "failed_baseline_check"
    run_path = next(tmp_path.glob("raw/*/run.json"))
    record = json.loads(run_path.read_text(encoding="utf-8"))
    assert record["baseline_checks"] == {
        "status": "failed",
        "attempts": [
            {
                "attempt": 1,
                "status": "failed",
                "reason": "kubectl unavailable",
                "exception_type": "BackendError",
            }
        ],
    }


def test_fault_scheduling_uses_runner_monotonic_offsets_only() -> None:
    fault = {
        "start_s": 20.0,
        "duration_s": 10.0,
        "lead_s": 0.2,
        "lag_s": 0.3,
        "t0_us": 999_999_999_999,
        "t_pod_us": 888_888_888_888,
        "wall": "2099-01-01T00:00:00Z",
    }
    assert orchestrate.fault_schedule_offsets(fault) == pytest.approx((19.8, 30.3))


def test_fault_alignment_uses_runner_ack_times_not_opaque_pod_timestamps(
    tmp_path: Path,
) -> None:
    clock = [100.0]
    backend = FakeBackend(monotonic=lambda: clock[0], start_delay_s=0.251)

    def sleep(delay_s: float) -> None:
        clock[0] += delay_s

    results = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        monotonic=lambda: clock[0],
        sleep=sleep,
    )
    assert results[0].status == "fault_misaligned"
    record = json.loads((tmp_path / "raw" / results[0].run_id / "run.json").read_text())
    alignment = record["fault_alignment"][0]
    assert alignment["start_alignment_error_ms"] == pytest.approx(251)
    assert alignment["stop_alignment_error_ms"] == pytest.approx(0)
    assert alignment["scheduled_start"]["clock"] == "runner_mono"
    assert alignment["ack_start"]["clock"] == "runner_mono"
    assert alignment["faultd_start_evidence"]["response"]["t_pod_us"] == 9_999_999_999


def test_fault_alignment_at_250_ms_is_within_tolerance(tmp_path: Path) -> None:
    clock = [100.0]
    backend = FakeBackend(monotonic=lambda: clock[0], start_delay_s=0.25)

    def sleep(delay_s: float) -> None:
        clock[0] += delay_s

    results = orchestrate.run(
        experiment(),
        tmp_path,
        backend,
        only=orchestrate.RunKey("cpu", "baseline", 91200),
        monotonic=lambda: clock[0],
        sleep=sleep,
    )

    assert results[0].status == "ok"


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
    assert backend.events[-1].startswith("rollback:idle-")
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
    clock = [0.0]
    backend = FakeBackend(monotonic=lambda: clock[0])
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
        monotonic=lambda: clock[0],
        sleep=interrupt_after_fault,
    )
    assert results[0].status == "interrupted"
    assert backend.events.count("start_fault") == 1
    assert backend.events.count("stop_fault") == 1
    assert "cancel_load" in backend.events
    assert backend.events[-1].startswith("rollback:idle-")
    row = json.loads((tmp_path / "raw" / "state.jsonl").read_text(encoding="utf-8"))
    assert row["status"] == "interrupted"


def test_invalid_state_is_rejected_without_overwriting_it(tmp_path: Path) -> None:
    state = tmp_path / "raw" / "state.jsonl"
    state.parent.mkdir()
    state.write_text("not-json\n", encoding="utf-8")
    with pytest.raises(orchestrate.OrchestrationError, match="invalid state entry"):
        orchestrate.run(experiment(), tmp_path, FakeBackend())
    assert state.read_text(encoding="utf-8") == "not-json\n"
