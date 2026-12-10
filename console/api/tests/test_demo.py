"""The console testbed run (D-067 (4)): preflight, start, duplicate prevention, failure, cleanup.

Never contacts a cluster: a fake probe answers the host and kubectl questions, and the "script" is
a fake ``tools/it/test_svc_healthy.sh`` written into a SYNTHETIC tmp tree; it prints the real
script's line formats and writes a small report. The real launcher (``subprocess.Popen`` without a
shell, its own session) runs it, so the command line, the environment and the signals are real.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console.api import demo
from console.api.app import create_app
from console.api.core import Settings
from console.api.models import DemoRunView
from console.api.repo import Repo
from console.api.testbed import KubectlError
from console.api.tests.conftest import BASE_URL
from console.api.tests.test_contract_security import _scan

SVC_IMAGE = "graybench/svc:test000000000"
LOADGEN_IMAGE = "graybench/loadgen:test000000000"
GOOD_HEADERS = {
    "Content-Type": "application/json",
    "X-GrayBench-Action": "start-testbed-run",
    "Origin": "http://127.0.0.1:4173",
}
BODY = {"profile": "healthy-functional-check", "confirm": True}

# The fake script: behaviour chosen by the file fake-mode in the tree (the environment is fixed by
# the console, so it cannot carry a test switch).
FAKE_SCRIPT = r"""#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MODE="$(cat "$ROOT/fake-mode")"
env | cut -d= -f1 | sort > "$ROOT/env-keys.txt"
echo "env seed=$SVC_IT_SEED rate=$SVC_IT_RATE duration=$SVC_IT_DURATION_S" \
  "warmup=$SVC_IT_WARMUP_S mode=$SVC_IT_MODE sampler=$SVC_IT_SAMPLER"
trap 'echo trap-ran >> "$ROOT/trap.txt"' EXIT
if [[ "$MODE" == battery ]]; then
  echo "IT svc_healthy: FAIL not on charger (Now drawing from 'Battery Power')"; exit 1
fi
echo "check svc_pods: PASS 5 svc pods Ready 2/2 (svc + toxiproxy)"
RUN_ID=it-svc-healthy-20261210t120000z
OUT="$ROOT/.graybench-data/$SVC_IT_OUT_SUBDIR/$RUN_ID"
mkdir -p "$OUT"
echo "run $RUN_ID (it): loadgen x, svc y, seed $SVC_IT_SEED, $SVC_IT_RATE req/s" \
  "for $SVC_IT_DURATION_S s (warm-up 0 s), out $OUT"
if [[ "$MODE" == hang ]]; then sleep 30; fi
if [[ "$MODE" == slow ]]; then sleep 1.5; fi
cat > "$OUT/svc_report.json" <<JSON
{"run_dir": "$OUT", "rate_per_s": 50.0, "measured_window_s": [0.0, 60.0], "requests": 3010,
 "statuses": {"200": 3010},
 "classes": [
  {"class": "read", "n": 1100, "non2xx": 0, "mean_ms": 3.1, "p50_ms": 0.4, "p99_ms": 60.2,
   "max_ms": 90.0, "slo_ms": 100},
  {"class": "list", "n": 1120, "non2xx": 0, "mean_ms": 36.0, "p50_ms": 30.0, "p99_ms": 300.5,
   "max_ms": 400.0, "slo_ms": 250}]}
JSON
cat > "$OUT/loadgen_summary.json" <<JSON
{"scheduled": 3010, "sent": 3010,
 "measured_window": {"start_s": 0, "end_s": 60, "achieved_rate_per_s": 50.17}}
JSON
echo "check job: PASS Complete on graybench-worker"
echo "check rate: PASS achieved 50.17 req/s"
if [[ "$MODE" == fail ]]; then
  echo "check slo: FAIL list p99 300.5 ms > 250 ms"
  echo "check non2xx: PASS 0 non-2xx"
  echo "check pod_echo: PASS 100 %"
  echo "IT svc_healthy (it): FAIL 1/6 checks failed: slo"
  exit 1
fi
if [[ "$MODE" == orphan ]]; then
  # like caffeinate: a process of the same session outlives the first one (the exit trap's delete)
  touch "$ROOT/job-marker"
  ( sleep 1; rm -f "$ROOT/job-marker" ) &
fi
echo "check slo: PASS every class within its SLO"
echo "check non2xx: PASS 0 non-2xx"
echo "check pod_echo: PASS 100 %"
echo "IT svc_healthy (it): PASS 6/6 checks"
"""


def _pod(name: str, app: str, image: str | None = None, ready: bool = True) -> dict[str, object]:
    containers = [{"name": "svc", "image": image}] if image else [{"name": app, "image": "x"}]
    return {
        "metadata": {"name": name, "labels": {"app.kubernetes.io/name": app}},
        "spec": {"containers": containers},
        "status": {"conditions": [{"type": "Ready", "status": "True" if ready else "False"}]},
    }


def _envoy(name: str) -> dict[str, object]:
    return {
        "metadata": {"name": name, "labels": dict(demo.ENVOY_LABELS)},
        "spec": {"containers": []},
        "status": {"conditions": [{"type": "Ready", "status": "True"}]},
    }


class FakeProbe:
    """Answers the preflight's host and kubectl questions; it has no way to change anything."""

    def __init__(self) -> None:
        self.system_name = "Darwin"
        self.power: tuple[bool | None, str] = (True, "Now drawing from 'AC Power'")
        self.cluster_up = True
        self.svc_ready = 5
        self.policies: list[dict[str, object]] = []
        self.jobs: list[dict[str, object]] = []
        self.jobs_after_run: list[dict[str, object]] | None = None
        self.alive_pids: set[int] = set()
        self.kube_calls: list[tuple[tuple[str, ...], str]] = []
        self.job_marker: Path | None = None

    def system(self) -> str:
        return self.system_name

    def ac_power(self) -> tuple[bool | None, str]:
        return self.power

    def kube(self, kinds: tuple[str, ...], namespace: str) -> list[dict[str, object]]:
        self.kube_calls.append((kinds, namespace))
        if not self.cluster_up:
            raise KubectlError("kubectl get exited 1: connection refused")
        if kinds == ("pods",) and namespace == "graybench":
            svc = [_pod(f"svc-{i}", "svc", SVC_IMAGE, ready=i < self.svc_ready) for i in range(5)]
            return [*svc, _pod("depstub-0", "depstub"), _pod("postgres-0", "postgres")]
        if kinds == ("pods",):
            return [_envoy("envoy-a"), _envoy("envoy-b")]
        if kinds == ("jobs.batch",):
            if self.job_marker is not None and self.job_marker.exists():
                name = "loadgen-it-svc-healthy-20261210t120000z"
                return [
                    {"metadata": {"name": name, "labels": {"app.kubernetes.io/name": "loadgen"}}}
                ]
            return self.jobs
        return self.policies

    def alive(self, pid: int) -> bool:
        return pid in self.alive_pids


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A SYNTHETIC repository tree with exactly what the preflight reads."""
    (tmp_path / ".tools" / "bin").mkdir(parents=True)
    (tmp_path / ".tools" / "bin" / "kubectl").write_text("#!/bin/sh\nexit 1\n")
    script = tmp_path / "tools" / "it" / "test_svc_healthy.sh"
    script.parent.mkdir(parents=True)
    script.write_text(FAKE_SCRIPT)
    script.chmod(0o755)
    (tmp_path / "fake-mode").write_text("pass")
    (tmp_path / "bin" / "image").mkdir(parents=True)
    (tmp_path / "bin" / "image" / "svc.ref").write_text(f"{SVC_IMAGE} sha256:aa\n")
    (tmp_path / "bin" / "image" / "loadgen.ref").write_text(f"{LOADGEN_IMAGE} sha256:bb\n")
    deploy = tmp_path / ".graybench-data" / "deploy-records" / "latest.json"
    deploy.parent.mkdir(parents=True)
    deploy.write_text(json.dumps(_deploy_record()))
    (tmp_path / "progress-tracker.md").write_text("# tracker\n| D-067 | 2026-12-10 | x |\n")
    return tmp_path


def _deploy_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "format": "graybench-deploy-record v1",
        "time_utc": "2026-12-10T10:00:00Z",
        "profile": "m4",
        "host": "mac-m5",
        "experiment": "",
        "calibration_only": False,
        "env_overrides": {},
        "images": {"svc": {"ref": SVC_IMAGE}},
        "git": {"head": "0123456789abcdef", "dirty": False},
        "host_facts": {"cpu_model": "Apple M5", "docker_ncpu": 4},
    }
    record.update(changes)
    return record


def _manager(
    tree: Path,
    probe: FakeProbe,
    runner_state: str = "idle",
    hard_limit_s: float = demo.HARD_LIMIT_S,
    term_grace_s: float = demo.TERM_GRACE_S,
) -> demo.DemoManager:
    repo = Repo(Settings(root=tree))
    return demo.DemoManager(
        repo,
        lambda: runner_state,
        probe=probe,
        poll_s=0.02,
        hard_limit_s=hard_limit_s,
        term_grace_s=term_grace_s,
    )


def _wait(manager: demo.DemoManager, run_id: str, timeout_s: float = 20.0) -> DemoRunView:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        view = manager.run_view(run_id)
        if view.run.status != "running":
            manager.join(5)
            return manager.run_view(run_id)
        time.sleep(0.05)
    raise AssertionError(f"{run_id} still running after {timeout_s} s")


@pytest.fixture
def popen_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[list[tuple[object, dict[str, object]]]]:
    calls: list[tuple[object, dict[str, object]]] = []
    real = subprocess.Popen

    def spy(*args: object, **kwargs: object) -> subprocess.Popen[bytes]:
        calls.append((args[0], kwargs))
        return real(*args, **kwargs)  # type: ignore[call-overload, no-any-return]

    monkeypatch.setattr(subprocess, "Popen", spy)
    yield calls


# ------------------------------------------------------------------------------------ preflight


def test_preflight_ready_and_profile_fixed_by_the_server(tree: Path) -> None:
    pre = _manager(tree, FakeProbe()).preflight()
    assert pre.ready and pre.refusal is None
    assert [c.id for c in pre.checks] == [
        "host",
        "power",
        "tools",
        "deploy",
        "images",
        "cluster",
        "workloads",
        "routing",
        "idle",
    ]
    assert all(c.passed is True and c.recovery is None for c in pre.checks)
    p = pre.profile
    assert (p.seed, p.rate_per_s, p.duration_s, p.warmup_s, p.fault) == (
        69011,
        50.0,
        60.0,
        0.0,
        "none",
    )
    assert p.script == "tools/it/test_svc_healthy.sh" and p.target_context == "kind-graybench"
    assert p.label == "Testbed run — development machine, functional check, not a measurement"
    assert p.evidence.level == "K8S-dev" and p.decision.line == 2
    assert p.machine == "this Mac (Apple M5; kind on Docker with 4 CPUs, profile M4)"


RefusalSetup = Callable[[Path, FakeProbe], None]


def _linux(_: Path, p: FakeProbe) -> None:
    p.system_name = "Linux"


def _battery(_: Path, p: FakeProbe) -> None:
    p.power = (False, "Now drawing from 'Battery Power'")


def _record(**changes: object) -> RefusalSetup:
    def setup(t: Path, _: FakeProbe) -> None:
        path = t / ".graybench-data" / "deploy-records" / "latest.json"
        path.write_text(json.dumps(_deploy_record(**changes)))

    return setup


def _rebuilt(t: Path, _: FakeProbe) -> None:
    (t / "bin" / "image" / "svc.ref").write_text("graybench/svc:newer000000 sha256:cc\n")


def _cluster_down(_: Path, p: FakeProbe) -> None:
    p.cluster_up = False


def _pods_down(_: Path, p: FakeProbe) -> None:
    p.svc_ready = 4


def _arm(_: Path, p: FakeProbe) -> None:
    p.policies = [{"kind": "EnvoyExtensionPolicy", "metadata": {"name": "arm-c3cg"}}]


def _job(_: Path, p: FakeProbe) -> None:
    p.jobs = [{"metadata": {"name": "loadgen-x", "labels": {"app.kubernetes.io/name": "loadgen"}}}]


def _no_script(t: Path, _: FakeProbe) -> None:
    (t / "tools" / "it" / "test_svc_healthy.sh").chmod(0o644)


@pytest.mark.parametrize(
    ("setup", "check", "detail", "command"),
    [
        (_linux, "host", "Mac development machine only", None),
        (_battery, "power", "Battery Power", None),
        (_no_script, "tools", "missing", "make tools"),
        (_record(profile=""), "deploy", "needs 'm4'", demo.DEPLOY_COMMAND),
        (_record(host="cs-epyc7763"), "deploy", "needs 'mac-m5'", demo.DEPLOY_COMMAND),
        (_record(experiment="b0"), "deploy", "experiment overlay 'b0'", demo.DEPLOY_COMMAND),
        (
            _record(env_overrides={"TESTBED_CALIBRATION": "1"}),
            "deploy",
            "overrides",
            demo.DEPLOY_COMMAND,
        ),
        (_rebuilt, "images", "rebuilt after the last deploy", demo.DEPLOY_COMMAND),
        (_cluster_down, "cluster", "connection refused", "make kind-up"),
        (_pods_down, "workloads", "4 of 5 svc pods Ready", demo.DEPLOY_COMMAND),
        (_arm, "routing", "EnvoyExtensionPolicy arm-c3cg", ".venv/bin/graybench arms rollback"),
        (_job, "idle", "loadgen Job present: loadgen-x", None),
    ],
)
def test_preflight_refusals_name_the_reason_and_the_fix(
    tree: Path, setup: RefusalSetup, check: str, detail: str, command: str | None
) -> None:
    probe = FakeProbe()
    setup(tree, probe)
    pre = _manager(tree, probe).preflight()
    assert not pre.ready
    found = next(c for c in pre.checks if c.id == check)
    assert found.passed is False and detail in found.detail
    assert found.recovery is not None and found.recovery.command == command
    assert pre.refusal is not None


def test_cluster_down_leaves_dependent_checks_not_checked(tree: Path) -> None:
    probe = FakeProbe()
    probe.cluster_up = False
    checks = {c.id: c for c in _manager(tree, probe).preflight().checks}
    assert checks["cluster"].passed is False
    assert checks["workloads"].passed is None and "not checked" in checks["workloads"].detail
    assert checks["idle"].passed is None


def test_runner_run_in_progress_refuses(tree: Path) -> None:
    pre = _manager(tree, FakeProbe(), runner_state="running").preflight()
    idle = next(c for c in pre.checks if c.id == "idle")
    assert idle.passed is False and "runner experiment run is in progress" in idle.detail


# ----------------------------------------------------------------------------------- start / run


def test_refused_start_starts_nothing_and_is_logged(
    tree: Path, popen_calls: list[tuple[object, dict[str, object]]]
) -> None:
    probe = FakeProbe()
    probe.power = (False, "Now drawing from 'Battery Power'")
    manager = _manager(tree, probe)
    with pytest.raises(demo.DemoError) as raised:
        manager.start()
    assert raised.value.kind == "refused" and raised.value.preflight is not None
    assert popen_calls == [] and manager.run_ids() == []
    log = (tree / ".graybench-data" / "console-demo" / "requests.jsonl").read_text().splitlines()
    assert json.loads(log[-1])["outcome"] == "refused"


def test_passed_run_fixed_command_environment_results_and_cleanup(
    tree: Path, popen_calls: list[tuple[object, dict[str, object]]]
) -> None:
    manager = _manager(tree, FakeProbe())
    started = manager.start()
    run_id = started.run.run_id
    assert re.fullmatch(r"console-\d{8}t\d{6}z-[0-9a-f]{6}", run_id)
    assert started.run.status == "running"
    view = _wait(manager, run_id)
    run = view.run
    # the one command: the fixed script, no shell, its own session, the fixed environment
    assert len(popen_calls) == 1
    argv, kwargs = popen_calls[0]
    assert argv == [str(tree / "tools" / "it" / "test_svc_healthy.sh")]
    assert "shell" not in kwargs and kwargs["start_new_session"] is True
    env = kwargs["env"]
    assert isinstance(env, dict)
    assert {k: env[k] for k in demo.FIXED_ENV} == dict(demo.FIXED_ENV)
    assert env["SVC_IT_OUT_SUBDIR"] == f"console-demo/{run_id}/it"
    allowed = set(demo.INHERITED_ENV) | set(demo.FIXED_ENV) | {"SVC_IT_OUT_SUBDIR"}
    assert set(env) <= allowed
    seen_keys = set((tree / "env-keys.txt").read_text().split()) - {"PWD", "SHLVL", "_", "OLDPWD"}
    assert seen_keys <= allowed | {"__CF_USER_TEXT_ENCODING"}
    # outcome
    assert run.status == "passed" and run.exit_code == 0 and run.failure is None
    assert run.summary == "PASS 6/6 checks"
    assert [c.name for c in run.checks] == ["svc_pods", "job", "rate", "slo", "non2xx", "pod_echo"]
    assert all(c.passed for c in run.checks)
    assert [(s.id, s.state) for s in run.steps] == [
        ("preflight", "done"),
        ("pods", "done"),
        ("load", "done"),
        ("checks", "done"),
        ("cleanup", "done"),
    ]
    assert run.script_run_id == "it-svc-healthy-20261210t120000z"
    assert run.results is not None
    assert run.results.window_s == [0.0, 60.0] and run.results.achieved_rate_per_s == 50.17
    assert [(c.name, c.p99_ms, c.p99_within_target) for c in run.results.classes] == [
        ("read", 60.2, True),
        ("list", 300.5, False),
    ]
    assert run.cleanup.state == "confirmed" and run.cleanup.commands == []
    assert run.label.endswith("functional check, not a measurement")
    assert (tree / "trap.txt").read_text().strip() == "trap-ran"
    assert "env seed=69011 rate=50 duration=60 warmup=0 mode=it sampler=on" in run.log_tail
    # the log tail never shows the machine's absolute paths
    assert not any(str(tree) in line for line in run.log_tail)
    _scan(view.model_dump_json(), "run view")
    assert {s.path.rsplit("/", 1)[-1] for s in view.sources} >= {
        "record.json",
        "output.log",
        "svc_report.json",
    }
    log = (tree / ".graybench-data" / "console-demo" / "requests.jsonl").read_text()
    assert '"outcome": "started"' in log
    assert not (tree / ".graybench-data" / "console-demo" / "active.json").exists()


def test_failed_run_is_reported_as_failed_never_success(tree: Path) -> None:
    (tree / "fake-mode").write_text("fail")
    manager = _manager(tree, FakeProbe())
    run = _wait(manager, manager.start().run.run_id).run
    assert run.status == "failed" and run.exit_code == 1
    assert run.failure == "the check reported FAIL 1/6 checks failed: slo"
    states = {s.id: s.state for s in run.steps}
    assert states == {
        "preflight": "done",
        "pods": "done",
        "load": "done",
        "checks": "failed",
        "cleanup": "done",
    }
    assert [c.name for c in run.checks if not c.passed] == ["slo"]


def test_early_failure_before_the_load(tree: Path) -> None:
    (tree / "fake-mode").write_text("battery")
    manager = _manager(tree, FakeProbe())
    run = _wait(manager, manager.start().run.run_id).run
    assert run.status == "failed" and run.results is None and run.script_run_id is None
    states = {s.id: s.state for s in run.steps}
    assert states["pods"] == "failed" and states["load"] == "skipped"
    assert states["checks"] == "skipped"


def test_duplicate_start_is_a_conflict(tree: Path) -> None:
    (tree / "fake-mode").write_text("slow")
    manager = _manager(tree, FakeProbe())
    first = manager.start().run.run_id
    with pytest.raises(demo.DemoError) as raised:
        manager.start()
    assert raised.value.kind == "conflict" and first in str(raised.value)
    idle = next(c for c in manager.preflight().checks if c.id == "idle")
    assert idle.passed is False and first in idle.detail
    assert _wait(manager, first).run.status == "passed"
    assert manager.run_ids() == [first]
    log = (tree / ".graybench-data" / "console-demo" / "requests.jsonl").read_text()
    assert '"outcome": "conflict"' in log


def test_leftover_job_is_reported_with_commands_not_deleted(tree: Path) -> None:
    probe = FakeProbe()
    manager = _manager(tree, probe)
    run_id = manager.start().run.run_id
    probe.jobs = [
        {
            "metadata": {
                "name": "loadgen-it-svc-healthy-20261210t120000z",
                "labels": {"app.kubernetes.io/name": "loadgen"},
            }
        }
    ]
    run = _wait(manager, run_id).run
    assert run.status == "passed"  # the script's verdict stands; the cleanup is reported apart
    assert run.cleanup.state == "leftovers"
    assert run.cleanup.leftovers == ["loadgen-it-svc-healthy-20261210t120000z"]
    assert any(
        "delete job loadgen-it-svc-healthy-20261210t120000z" in c for c in run.cleanup.commands
    )
    assert any("delete configmap loadgen-it-svc-healthy" in c for c in run.cleanup.commands)
    assert next(s for s in run.steps if s.id == "cleanup").state == "failed"
    # the console only read the cluster: every kubectl call was a get through the probe
    assert all(
        kinds in {("pods",), ("jobs.batch",)} or "policies" in kinds[0]
        for kinds, _ in probe.kube_calls
    )


def test_cleanup_check_waits_for_the_whole_session(tree: Path) -> None:
    (tree / "fake-mode").write_text("orphan")
    probe = FakeProbe()
    probe.job_marker = tree / "job-marker"
    manager = _manager(tree, probe)
    run = _wait(manager, manager.start().run.run_id).run
    assert run.status == "passed"
    assert run.cleanup.state == "confirmed", run.cleanup.detail
    assert not (tree / "job-marker").exists()


def test_cleanup_not_checked_when_the_cluster_stops_answering(tree: Path) -> None:
    probe = FakeProbe()
    manager = _manager(tree, probe)
    run_id = manager.start().run.run_id
    probe.cluster_up = False
    run = _wait(manager, run_id).run
    assert run.cleanup.state == "not_checked" and run.cleanup.commands


def test_hard_limit_sends_sigterm_and_the_trap_cleans_up(tree: Path) -> None:
    (tree / "fake-mode").write_text("hang")
    manager = _manager(tree, FakeProbe(), hard_limit_s=0.5, term_grace_s=5.0)
    run = _wait(manager, manager.start().run.run_id).run
    assert run.status == "stopped" and run.exit_code == -signal.SIGTERM
    assert run.failure is not None and "SIGTERM let the script's exit trap run" in run.failure
    assert (tree / "trap.txt").read_text().strip() == "trap-ran"


def _seed_running(tree: Path, run_id: str, pid: int, log: str) -> None:
    data = tree / ".graybench-data" / "console-demo"
    (data / run_id).mkdir(parents=True)
    record = {
        "run_id": run_id,
        "status": "running",
        "started_at": "2026-12-10T10:00:00.000000Z",
        "pid": pid,
        "seed": 69011,
        "rate_per_s": 50.0,
        "duration_s": 60.0,
        "markers": {},
    }
    (data / run_id / "record.json").write_text(json.dumps(record))
    (data / run_id / "output.log").write_text(log)
    (data / "active.json").write_text(json.dumps({"run_id": run_id, "pid": pid}))


def test_api_restart_finalizes_a_finished_run_from_its_log(tree: Path) -> None:
    run_id = "console-20261210t100000z-abc123"
    _seed_running(
        tree, run_id, 999_999, "check svc_pods: PASS ok\nIT svc_healthy (it): PASS 6/6 checks\n"
    )
    manager = _manager(tree, FakeProbe())  # pid 999999 is not alive for the fake probe
    manager.join(5)
    run = manager.run_view(run_id).run
    assert run.status == "passed" and run.exit_code is None
    assert not (tree / ".graybench-data" / "console-demo" / "active.json").exists()


def test_api_restart_without_a_final_line_is_interrupted(tree: Path) -> None:
    run_id = "console-20261210t100000z-def456"
    _seed_running(tree, run_id, 999_998, "check svc_pods: PASS ok\n")
    manager = _manager(tree, FakeProbe())
    manager.join(5)
    run = manager.run_view(run_id).run
    assert run.status == "interrupted" and run.failure is not None


def test_attached_run_is_never_signalled(tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_id = "console-20261210t100000z-0a0b0c"
    probe = FakeProbe()
    probe.alive_pids = {4242}
    _seed_running(tree, run_id, 4242, "check svc_pods: PASS ok\n")
    sent: list[int] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append(pid))
    manager = _manager(tree, probe, hard_limit_s=0.0, term_grace_s=0.0)
    manager.join(5)
    assert sent == []
    assert manager.run_view(run_id).run.status == "interrupted"


# ------------------------------------------------------------------------------------------ HTTP


@pytest.fixture
def http(tree: Path) -> Iterator[tuple[TestClient, FakeProbe, demo.DemoManager]]:
    probe = FakeProbe()
    made: list[demo.DemoManager] = []

    def factory(repo: Repo, state: Callable[[], str]) -> demo.DemoManager:
        manager = demo.DemoManager(repo, lambda: "idle", probe=probe, poll_s=0.02)
        made.append(manager)
        return manager

    client = TestClient(create_app(Settings(root=tree), demo_factory=factory), base_url=BASE_URL)
    yield client, probe, made[0]
    made[0].join(10)


def test_http_start_rules(
    http: tuple[TestClient, FakeProbe, demo.DemoManager],
    popen_calls: list[tuple[object, dict[str, object]]],
) -> None:
    client, _, _ = http
    url = "/v1/demo/runs"
    assert (
        client.post(
            url, content=json.dumps(BODY), headers={**GOOD_HEADERS, "Content-Type": "text/plain"}
        ).status_code
        == 415
    )
    no_action = {k: v for k, v in GOOD_HEADERS.items() if k != "X-GrayBench-Action"}
    assert client.post(url, json=BODY, headers=no_action).status_code == 403
    assert (
        client.post(
            url, json=BODY, headers={**GOOD_HEADERS, "Origin": "https://example.com"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            url, json=BODY, headers={**GOOD_HEADERS, "Sec-Fetch-Site": "cross-site"}
        ).status_code
        == 403
    )
    for body in (
        {**BODY, "command": "rm -rf /"},
        {**BODY, "rate_per_s": 300},
        {**BODY, "seed": 1},
        {"profile": "b0", "confirm": True},
        {"profile": "healthy-functional-check", "confirm": False},
        {"profile": "healthy-functional-check"},
    ):
        assert client.post(url, json=body, headers=GOOD_HEADERS).status_code == 422, body
    preflight = client.options(
        url, headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"}
    )
    assert "POST" not in preflight.headers.get("access-control-allow-methods", "")
    assert popen_calls == []  # nothing above started anything


def test_http_start_conflict_list_and_detail(
    http: tuple[TestClient, FakeProbe, demo.DemoManager], tree: Path
) -> None:
    client, _, manager = http
    (tree / "fake-mode").write_text("slow")
    started = client.post("/v1/demo/runs", json=BODY, headers=GOOD_HEADERS)
    assert started.status_code == 202
    run_id = started.json()["run"]["run_id"]
    again = client.post("/v1/demo/runs", json=BODY, headers=GOOD_HEADERS)
    assert again.status_code == 409 and run_id in again.json()["detail"]
    _wait(manager, run_id)
    listing = client.get("/v1/demo/runs").json()
    assert [r["run_id"] for r in listing["runs"]] == [run_id] and listing["active_run"] is None
    detail = client.get(f"/v1/demo/runs/{run_id}")
    assert detail.status_code == 200
    body = DemoRunView.model_validate(detail.json())
    assert body.run.status == "passed"
    _scan(detail.text, "run detail")
    for bad in ("console-x", "..%2F..%2Fetc", "it-svc-healthy-20261210t120000z"):
        assert client.get(f"/v1/demo/runs/{bad}").status_code == 404


def test_http_refused_start_returns_the_checks(
    http: tuple[TestClient, FakeProbe, demo.DemoManager],
) -> None:
    client, probe, _ = http
    probe.svc_ready = 3
    refused = client.post("/v1/demo/runs", json=BODY, headers=GOOD_HEADERS)
    assert refused.status_code == 412
    checks = {c["id"]: c for c in refused.json()["preflight"]["checks"]}
    assert checks["workloads"]["passed"] is False
    assert checks["workloads"]["recovery"]["command"] == demo.DEPLOY_COMMAND
    assert client.get("/v1/demo/runs").json()["runs"] == []


def test_preflight_and_page_load_start_nothing(
    http: tuple[TestClient, FakeProbe, demo.DemoManager],
    popen_calls: list[tuple[object, dict[str, object]]],
) -> None:
    client, _, _ = http
    for _ in range(3):
        assert client.get("/v1/demo/preflight").json()["ready"] is True
        client.get("/v1/demo/runs")
    assert popen_calls == []


# -------------------------------------------------------------------------------------- fixtures


def test_demo_data_fixtures_keep_their_labels(client: TestClient) -> None:
    recorded = client.get("/v1/demo-data/recorded-run").json()
    assert recorded["label"] == "Recorded run" and recorded["matches_manifest"] is True
    assert recorded["fixture"]["run"]["run_id"] == "it-svc-healthy-20261208t072308z"
    simulation = client.get("/v1/demo-data/simulation").json()
    assert simulation["label"] == "Simulation" and simulation["matches_manifest"] is True
    proof = client.get("/v1/demo-data/routing-proof").json()
    assert proof["label"] == "Recorded run" and "not a measurement" in proof["fixture"]["note"]
    assert client.get("/v1/demo-data/anything").status_code == 422


def test_run_ids_are_strict() -> None:
    assert demo.RUN_ID.fullmatch("console-20261210t101010z-a1b2c3")
    for bad in ("console-20261210t101010z-A1B2C3", "../console", "console-1-2", ""):
        assert not demo.RUN_ID.fullmatch(bad)
    assert os.sep not in "console-20261210t101010z-a1b2c3"
