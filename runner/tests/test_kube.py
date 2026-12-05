import subprocess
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
