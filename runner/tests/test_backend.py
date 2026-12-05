import gzip
import json
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

import pytest
from graybench_runner import backend, backend_resources, kube, orchestrate


def test_run_metadata_uses_experiment_scoped_dirty_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    experiment_dir = tmp_path / "experiments" / "demo"
    runner = backend.KubernetesBackend(experiment_dir, repo_root=tmp_path)
    calls: list[tuple[Path, Path]] = []
    monkeypatch.setattr(
        backend_resources.freeze,
        "experiment_dirty_tree",
        lambda root, experiment: calls.append((root, experiment)) or False,
    )
    monkeypatch.setattr(
        runner,
        "_command",
        lambda *args: "commit\n" if args == ("git", "rev-parse", "HEAD") else "2 1024",
    )
    monkeypatch.setattr(runner, "_image_ref", lambda name: (name, f"sha256:{name}"))
    monkeypatch.setattr(
        backend_resources.classes,
        "load",
        lambda _path: SimpleNamespace(hash="classes-hash"),
    )

    metadata = runner.run_metadata()

    assert metadata["dirty"] is False
    assert calls == [(tmp_path.resolve(), experiment_dir.resolve())]


class Admin:
    def __init__(self, *, switch_response: str = "run-1") -> None:
        self.switch_response = switch_response

    def start(
        self, fault_id: str, params: dict[str, object], ramp_ms: int, max_duration_ms: int
    ) -> object:
        return {"running": True}

    def stop(self, fault_id: str) -> object:
        return {"running": False}

    def status(self) -> object:
        return {
            fault_id: {"running": False}
            for fault_id in ("F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE", "F-MEM")
        }

    def run_switch(self, run_id: str) -> object:
        return {"run_id": self.switch_response}

    def run_status(self) -> object:
        return {"run_id": "run-1"}

    def receipt_status(self) -> object:
        return {"enabled": False}


def test_baseline_retries_once_after_30_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    delays: list[float] = []
    runner = backend.KubernetesBackend(tmp_path, sleep=delays.append)
    calls = 0

    def baseline_once(idle_run_id: str, key: orchestrate.RunKey, attempt: int) -> dict[str, object]:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise backend.BackendError("probe failed")
        return {"feedback_mode": "off"}

    monkeypatch.setattr(runner, "_baseline_once", baseline_once)
    outcome = runner.baseline_check("idle-run-1", orchestrate.RunKey("healthy", "baseline", 91200))

    assert outcome["status"] == "ok"
    attempts = outcome["attempts"]
    assert isinstance(attempts, list)
    assert [attempt["status"] for attempt in attempts if isinstance(attempt, dict)] == [
        "failed",
        "ok",
    ]
    assert delays == [30]
    assert calls == 2


def test_baseline_unexpected_error_is_failed_check_with_exception_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    delays: list[float] = []
    runner = backend.KubernetesBackend(tmp_path, sleep=delays.append)

    def fail_baseline(*_args: object) -> dict[str, object]:
        raise backend.BackendError("probe tooling failed")

    monkeypatch.setattr(runner, "_baseline_once", fail_baseline)
    with pytest.raises(orchestrate.RunStepError) as failure:
        runner.baseline_check("idle-run-1", orchestrate.RunKey("healthy", "baseline", 91200))

    assert failure.value.status == "failed_baseline_check"
    assert delays == [30]
    attempts = failure.value.details["attempts"]
    assert isinstance(attempts, list)
    assert [attempt["exception_type"] for attempt in attempts] == [
        "BackendError",
        "BackendError",
    ]


def test_baseline_condition_failure_is_rejected_with_exception_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = backend.KubernetesBackend(tmp_path, sleep=lambda _delay: None)

    def fail_condition(*_args: object) -> dict[str, object]:
        raise backend_resources.BaselineConditionError("Gateway is not Programmed", [])

    monkeypatch.setattr(runner, "_baseline_once", fail_condition)
    with pytest.raises(orchestrate.RunStepError) as failure:
        runner.baseline_check("idle-run-1", orchestrate.RunKey("healthy", "baseline", 91200))

    assert failure.value.status == "rejected_baseline"
    attempts = failure.value.details["attempts"]
    assert isinstance(attempts, list)
    assert [attempt["exception_type"] for attempt in attempts] == [
        "BaselineConditionError",
        "BaselineConditionError",
    ]


def test_active_fault_state_rejects_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = backend.KubernetesBackend(tmp_path, sleep=lambda _delay: None)

    def fail_active_fault(*_args: object) -> dict[str, object]:
        raise backend_resources.ActiveFaultError("F-CPU is active")

    monkeypatch.setattr(runner, "_baseline_once", fail_active_fault)
    with pytest.raises(orchestrate.RunStepError) as failure:
        runner.baseline_check("idle-run-1", orchestrate.RunKey("healthy", "baseline", 91200))

    assert failure.value.status == "rejected_baseline"


def test_active_fault_state_is_distinct_from_fault_status_query_error(
    tmp_path: Path,
) -> None:
    runner = backend.KubernetesBackend(tmp_path)

    class ActiveAdmin(Admin):
        def status(self) -> object:
            return {
                fault_id: {"running": fault_id == "F-CPU"}
                for fault_id in ("F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE", "F-MEM")
            }

    class FailedQueryAdmin(Admin):
        def status(self) -> object:
            raise RuntimeError("faultd unavailable")

    runner._clients["svc-0"] = ActiveAdmin()
    with pytest.raises(backend_resources.ActiveFaultError, match="F-CPU"):
        runner._assert_no_active_faults()

    runner._clients["svc-0"] = FailedQueryAdmin()
    with pytest.raises(backend.BackendError, match="faultd unavailable") as failure:
        runner._assert_no_active_faults()
    assert not isinstance(failure.value, backend_resources.ActiveFaultError)


def test_succeeded_migration_pod_is_not_treated_as_an_unready_workload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pods = [
        {
            "metadata": {
                "namespace": "graybench",
                "name": "postgres-migrate-abc",
                "labels": {"app.kubernetes.io/part-of": "graybench"},
            },
            "status": {"phase": "Succeeded"},
        },
        {
            "metadata": {
                "namespace": "graybench",
                "name": "svc-0",
                "labels": {
                    "app.kubernetes.io/part-of": "graybench",
                    "app.kubernetes.io/name": "svc",
                },
            },
            "status": {
                "phase": "Running",
                "conditions": [{"type": "Ready", "status": "True"}],
            },
        },
    ]
    runner = backend.KubernetesBackend(tmp_path)
    monkeypatch.setattr(runner.kubectl, "run", lambda *args, **kwargs: "{}")
    monkeypatch.setattr(runner, "_json", lambda _output, _label: {"items": pods})

    found = runner._all_graybench_pods()

    assert [runner._metadata(pod)["name"] for pod in found] == ["svc-0"]


def test_loadgen_job_rendering_ignores_placeholder_names_in_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = backend.KubernetesBackend(tmp_path)
    applied: list[str] = []
    monkeypatch.setattr(
        runner, "_image_ref", lambda _name: ("graybench/loadgen:smoke", "sha256:test")
    )
    monkeypatch.setattr(runner, "_wait_for_job_pod", lambda _job_name: "loadgen-pod")

    def run(*args: str, **kwargs: object) -> str:
        if "apply" in args:
            manifest_path = Path(args[args.index("-f") + 1])
            applied.append(manifest_path.read_text(encoding="utf-8"))
        return ""

    monkeypatch.setattr(runner.kubectl, "run", run)
    monkeypatch.setattr(
        runner.kubectl,
        "stream_until",
        lambda *args, **kwargs: kube.StreamObservation("schedule ready", 12.5),
    )

    job = runner._start_load_job(
        "idle-probe",
        orchestrate.RunKey("healthy", "baseline", 91200),
        [{"start_s": 0.0, "rate_per_s": 20.0}],
        0.0,
        10.0,
        0.0,
        [{"gateway_id": "envoy-0", "addr": "127.0.0.1:8080", "share": 1.0}],
    )

    assert job.t0_observed_runner_mono == 12.5
    assert len(applied) == 1
    assert "__PLACEHOLDERS__" in applied[0]
    assert "name: __JOB_NAME__" not in applied[0]


def test_loadgen_job_name_is_dns_compatible_for_underscored_scenarios() -> None:
    job_name = backend.KubernetesBackend._job_name("smoke-f_cpu-baseline-91200-bd69f216-a5")

    assert "_" not in job_name
    assert len(job_name) <= 63
    assert job_name.startswith("loadgen-smoke-f-cpu")
    assert job_name[-9] == "-"


def test_http_route_without_programmed_condition_passes_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, _gateway, _routes = baseline_resource_fixture(tmp_path, monkeypatch)

    result = runner._baseline_resources([])

    assert result["httproutes"] == [
        "route-read",
        "route-list",
        "route-search",
        "route-export",
    ]
    checks = result["condition_checks"]
    assert isinstance(checks, list)
    assert [check["resource"] for check in checks] == [
        "Gateway",
        "HTTPRoute",
        "HTTPRoute",
        "HTTPRoute",
        "HTTPRoute",
    ]
    assert all(
        set(condition) == {"type", "status", "reason", "observedGeneration"}
        for check in checks
        for condition in check["conditions"]
    )
    assert "Programmed" not in {
        condition["type"] for check in checks[1:] for condition in check["conditions"]
    }


def test_http_route_stale_observed_generation_fails_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, _gateway, routes = baseline_resource_fixture(tmp_path, monkeypatch)
    routes["items"][0]["status"]["parents"][0]["conditions"][0]["observedGeneration"] = 2

    with pytest.raises(backend_resources.BaselineConditionError) as failure:
        runner._baseline_resources([])

    assert "observedGeneration=2" in str(failure.value)
    route_check = failure.value.condition_checks[1]
    assert route_check["name"] == "route-read"
    assert route_check["conditions"][0]["observedGeneration"] == 2


def test_http_route_unresolved_references_fail_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, _gateway, routes = baseline_resource_fixture(tmp_path, monkeypatch)
    routes["items"][0]["status"]["parents"][0]["conditions"][1]["status"] = "False"

    with pytest.raises(backend_resources.BaselineConditionError, match="ResolvedRefs='False'"):
        runner._baseline_resources([])


def test_http_route_parent_from_other_controller_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, _gateway, routes = baseline_resource_fixture(tmp_path, monkeypatch)
    route = routes["items"][0]
    matching = route["status"]["parents"][0]
    foreign = {
        **matching,
        "controllerName": "other.example/controller",
        "conditions": [dict(condition) for condition in matching["conditions"]],
    }
    matching["conditions"][1]["status"] = "False"
    route["status"]["parents"].insert(0, foreign)

    with pytest.raises(
        backend_resources.BaselineConditionError, match="ResolvedRefs='False'"
    ) as failure:
        runner._baseline_resources([])

    assert failure.value.condition_checks[1]["controllerName"] == (
        "gateway.envoyproxy.io/gatewayclass-controller"
    )
    assert failure.value.condition_checks[1]["conditions"][1]["status"] == "False"


def baseline_resource_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[backend.KubernetesBackend, dict[str, object], dict[str, object]]:
    generation = 7
    gateway: dict[str, object] = {
        "metadata": {"name": "graybench", "namespace": "graybench", "generation": generation},
        "status": {
            "conditions": [
                {
                    "type": condition_type,
                    "status": "True",
                    "reason": condition_type,
                    "observedGeneration": generation,
                }
                for condition_type in ("Accepted", "Programmed")
            ]
        },
    }
    routes: dict[str, object] = {
        "items": [
            {
                "metadata": {
                    "name": route_name,
                    "namespace": "graybench",
                    "generation": generation,
                },
                "status": {
                    "parents": [
                        {
                            "parentRef": {
                                "group": "gateway.networking.k8s.io",
                                "kind": "Gateway",
                                "name": "graybench",
                            },
                            "controllerName": "gateway.envoyproxy.io/gatewayclass-controller",
                            "conditions": [
                                {
                                    "type": condition_type,
                                    "status": "True",
                                    "reason": condition_type,
                                    "observedGeneration": generation,
                                }
                                for condition_type in ("Accepted", "ResolvedRefs")
                            ],
                        }
                    ]
                },
            }
            for route_name in ("route-read", "route-list", "route-search", "route-export")
        ]
    }
    runner = backend.KubernetesBackend(tmp_path)
    monkeypatch.setattr(runner.kubectl, "run", lambda *args, **kwargs: "{}")
    responses: dict[str, dict[str, object]] = {"Gateway": gateway, "HTTPRoutes": routes}
    monkeypatch.setattr(runner, "_json", lambda _output, label: responses[label])
    return runner, gateway, routes


def test_baseline_failure_is_recorded_and_later_run_continues(tmp_path: Path) -> None:
    config = {
        "id": "smoke",
        "kind": "smoke",
        "arms": {"baseline": {"manifests": None, "params": {}}},
        "scenarios": {
            "healthy": {"load": {"phases": [{"start_s": 0, "rate_per_s": 1}]}, "faults": []}
        },
        "seeds": {"list": [91200, 91201]},
        "run": {"warmup_s": 0, "measure_s": 1, "cooldown_s": 0},
    }

    class BaselineFailsOnce:
        def __init__(self) -> None:
            self.calls = 0
            self.started: list[int] = []

        def run_metadata(self) -> Mapping[str, object]:
            return {
                "git_commit": "abc123",
                "classes_hash": "def456",
                "image_digests": {"svc": "sha256:abc"},
                "host": {"label": "test", "hostname": "test", "os": "test"},
                "dirty": False,
            }

        def baseline_check(self, idle_run_id: str, key: orchestrate.RunKey) -> Mapping[str, object]:
            self.calls += 1
            if self.calls == 1:
                raise orchestrate.RunStepError("rejected_baseline", "probe returned 503")
            return {"feedback_mode": "off"}

        def apply_arm(self, name: str, config: Mapping[str, object]) -> None:
            pass

        def configure_run(self, run_id: str, feedback_mode: str) -> dict[str, object]:
            return {"run_id": run_id}

        def start_load(
            self,
            run_id: str,
            key: orchestrate.RunKey,
            scenario: Mapping[str, object],
            run: Mapping[str, object],
        ) -> orchestrate.LoadJob:
            self.started.append(key.seed)
            return orchestrate.LoadJob(f"job-{key.seed}", "loadgen", 0)

        def start_fault(self, run_id: str, fault: Mapping[str, object]) -> orchestrate.FaultAck:
            raise AssertionError("healthy run has no fault")

        def stop_fault(self, run_id: str, fault: Mapping[str, object]) -> orchestrate.FaultAck:
            raise AssertionError("healthy run has no fault")

        def wait_load(self, job: orchestrate.LoadJob) -> None:
            pass

        def collect(self, run_id: str, destination: Path) -> list[Path]:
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
                                "lid": "91201-0",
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

        def rollback(
            self, idle_run_id: str, baseline: Mapping[str, object]
        ) -> Mapping[str, object]:
            return {"idle_run_id": idle_run_id}

        def cancel_load(self, job: orchestrate.LoadJob) -> None:
            pass

    fake = BaselineFailsOnce()
    results = orchestrate.run(config, tmp_path, fake)

    assert all(isinstance(result, orchestrate.RunResult) for result in results)
    assert [result.status for result in results if isinstance(result, orchestrate.RunResult)] == [
        "rejected_baseline",
        "ok",
    ]
    assert fake.started == [91201]
    state = [
        json.loads(line)
        for line in (tmp_path / "raw" / "state.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [item["status"] for item in state] == ["rejected_baseline", "ok"]


def test_run_switch_mismatch_is_failed_run_switch(tmp_path: Path) -> None:
    runner = backend.KubernetesBackend(tmp_path)
    runner._feedback_mode = "off"
    runner._clients = {"svc-0": Admin(switch_response="wrong-run")}

    with pytest.raises(orchestrate.RunStepError, match="run switch verification failed") as error:
        runner.configure_run("run-1", "off")

    assert error.value.status == "failed_run_switch"


def test_fault_start_ack_precedes_fault_log_evidence_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = [12.5]
    admin = Admin()
    runner = backend.KubernetesBackend(
        tmp_path,
        monotonic=lambda: clock[0],
        admin_client_factory=lambda pod_name, token: admin,
    )
    runner._svc_pods = [{"metadata": {"name": "svc-0", "uid": "pod-uid"}}]
    runner._clients = {"svc-0": admin}
    runner._active_arm_params = {"cpu": {}}

    def evidence(run_id: str, pod_name: str, fault_id: str) -> dict[str, object]:
        clock[0] += 1
        return {"t_pod_us": 999_999, "wall": "2099-01-01T00:00:00Z"}

    monkeypatch.setattr(runner, "_fault_log_evidence", evidence)
    fault = {
        "fault": "F-CPU",
        "pod_index": 0,
        "params_ref": "cpu",
        "ramp_ms": 0,
        "duration_s": 1,
        "lag_s": 0,
    }

    ack = runner.start_fault("run-1", fault)

    assert ack.runner_mono == 12.5
    assert ack.response == {
        "admin_status": {"running": True},
        "fault_log": {"t_pod_us": 999_999, "wall": "2099-01-01T00:00:00Z"},
    }


def test_fault_log_evidence_keeps_pod_time_and_wall_opaque(tmp_path: Path) -> None:
    run_dir = tmp_path / ".graybench-data" / "run-1"
    run_dir.mkdir(parents=True)
    (run_dir / "faults-pod-uid.jsonl").write_text(
        '{"fault":"F-CPU","phase":"start","t_pod_us":12345,"wall":"2099-01-01T00:00:00Z"}\n',
        encoding="utf-8",
    )
    runner = backend.KubernetesBackend(tmp_path, repo_root=tmp_path)
    runner._svc_pods = [{"metadata": {"name": "svc-0", "uid": "pod-uid"}}]

    evidence = runner._fault_log_evidence("run-1", "svc-0", "F-CPU")

    assert evidence == {"t_pod_us": 12345, "wall": "2099-01-01T00:00:00Z"}


def test_collector_copies_only_its_run_id_not_idle_or_probe_data(tmp_path: Path) -> None:
    data = tmp_path / ".graybench-data"
    own = data / "run-1"
    own.mkdir(parents=True)
    (own / "summary.json").write_text('{"run_id":"run-1"}', encoding="utf-8")
    for other in ("idle-run-1", "idle-run-1-probe-1"):
        directory = data / other
        directory.mkdir()
        (directory / "summary.json").write_text(json.dumps({"run_id": other}), encoding="utf-8")

    copied = backend.KubernetesBackend(tmp_path, repo_root=tmp_path).collect(
        "run-1", tmp_path / "experiment" / "raw" / "run-1"
    )

    assert [path.name for path in copied] == ["summary.json"]
    assert json.loads(copied[0].read_text(encoding="utf-8")) == {"run_id": "run-1"}


def test_faultd_token_is_never_written_or_printed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sentinel = "never-print-this-faultd-token"
    passed_tokens: list[str] = []

    def create_client(pod_name: str, token: str) -> Admin:
        passed_tokens.append(token)
        return Admin()

    runner = backend.KubernetesBackend(
        tmp_path,
        token_reader=lambda _kubectl, _namespace: sentinel,
        admin_client_factory=create_client,
    )
    pod: dict[str, object] = {"metadata": {"name": "svc-0"}}

    runner._connect_admin_clients([pod])
    output = capsys.readouterr()

    assert sentinel not in output.out
    assert sentinel not in output.err
    assert passed_tokens == [sentinel]


def test_faultd_token_is_not_in_start_failure_message(tmp_path: Path) -> None:
    sentinel = "never-print-this-faultd-token"

    class FailedAdmin(Admin):
        def start(
            self, fault_id: str, params: dict[str, object], ramp_ms: int, max_duration_ms: int
        ) -> object:
            raise RuntimeError("request failed")

    runner = backend.KubernetesBackend(
        tmp_path,
        token_reader=lambda _kubectl, _namespace: sentinel,
        admin_client_factory=lambda pod_name, token: FailedAdmin(),
    )
    runner._svc_pods = [{"metadata": {"name": "svc-0"}}]
    runner._clients = {"svc-0": FailedAdmin()}
    runner._active_arm_params = {"cpu": {}}
    fault = {
        "fault": "F-CPU",
        "pod_index": 0,
        "params_ref": "cpu",
        "start_s": 0,
        "ramp_ms": 0,
        "duration_s": 1,
    }

    with pytest.raises(orchestrate.RunStepError) as error:
        runner.start_fault("run-1", fault)

    assert sentinel not in str(error.value)
