import subprocess
import sys
from pathlib import Path

import pytest
from graybench_runner import kube


def test_read_retries_at_most_three_times_and_uses_explicit_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[list[str], int | float | None]] = []
    responses = iter(
        [
            subprocess.CompletedProcess([], 1, "", "temporary"),
            subprocess.CompletedProcess([], 1, "", "temporary"),
            subprocess.CompletedProcess([], 0, "ready", ""),
        ]
    )

    def fake_run(
        command: list[str], *, timeout: int, **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append((command, timeout))
        return next(responses)

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = kube.Kubectl("kubectl")
    assert client.run("get", "pods", read_only=True) == "ready"
    assert len(calls) == 3
    assert all(timeout == 60 for _, timeout in calls)


def test_write_is_never_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        nonlocal calls
        calls += 1
        return subprocess.CompletedProcess(command, 1, "", "denied")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(kube.KubectlError, match="exit 1: denied"):
        kube.Kubectl("kubectl").run("apply", "-f", "manifest.yaml")
    assert calls == 1


def test_timeout_and_missing_binary_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout_run(
        command: list[str], *, timeout: int | float, **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(subprocess, "run", timeout_run)
    with pytest.raises(kube.KubectlError, match="timed out after 2s"):
        kube.Kubectl("kubectl", timeout_s=2).run("get", "pods")

    def missing_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("kubectl")

    monkeypatch.setattr(subprocess, "run", missing_run)
    with pytest.raises(kube.KubectlError, match="kubectl get pods: kubectl"):
        kube.Kubectl("kubectl").run("get", "pods", read_only=True)


def test_invalid_timeout_is_rejected() -> None:
    with pytest.raises(ValueError, match="timeout_s must be positive"):
        kube.Kubectl("kubectl", timeout_s=0)


def test_explicit_binary_path_is_preserved() -> None:
    path = Path("/tmp/kubectl")
    assert kube.Kubectl(path).binary == str(path)


def test_context_is_applied_to_every_command(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert kube.Kubectl("kubectl", context="kind-graybench").run("get", "pods") == "ok"
    assert seen == [["kubectl", "--context", "kind-graybench", "get", "pods"]]


def test_stream_until_records_runner_observation_and_does_not_retry_after_output() -> None:
    stream = kube.Kubectl(sys.executable)
    observation = stream.stream_until(
        "-u",
        "-c",
        'import time; print("schedule ready", flush=True); time.sleep(10)',
        event="schedule ready",
        timeout_s=2,
    )
    assert observation.event_line == "schedule ready"
    assert observation.runner_mono > 0

    with pytest.raises(kube.KubectlStreamError) as error:
        stream.stream_until(
            "-u",
            "-c",
            'import time; print("partial output", flush=True); time.sleep(10)',
            event="not present",
            timeout_s=0.2,
        )
    assert error.value.produced_output
