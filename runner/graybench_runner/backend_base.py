"""Shared state and strict Kubernetes backend helpers."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from graybench_runner import faults, kube, orchestrate

ROOT = Path(__file__).resolve().parents[2]
NAMESPACE = "graybench"
ENVOY_NAMESPACE = "envoy-gateway-system"
ENVOY_SELECTOR = (
    "gateway.envoyproxy.io/owning-gateway-name=graybench,"
    "gateway.envoyproxy.io/owning-gateway-namespace=graybench"
)
BASELINE_ITEMS = 200_000
BASELINE_ATTEMPTS = 2
BASELINE_RETRY_DELAY_S = 30
LOADGEN_CPU = "250m"
LOADGEN_EVENT_TIMEOUT_S = 120


class BackendError(RuntimeError):
    """A testbed operation failed with its step name preserved."""


class AdminClient(Protocol):
    def start(
        self, fault_id: str, params: dict[str, object], ramp_ms: int, max_duration_ms: int
    ) -> object: ...

    def stop(self, fault_id: str) -> object: ...

    def status(self) -> object: ...

    def run_switch(self, run_id: str) -> object: ...

    def run_status(self) -> object: ...

    def receipt_status(self) -> object: ...


class AdminClientFactory(Protocol):
    def __call__(self, pod_name: str, token: str) -> AdminClient: ...


@dataclass(frozen=True)
class JobState:
    run_id: str
    job_name: str
    pod_name: str
    cooldown_s: float
    t0_observed_runner_mono: float


class BackendBase:
    def __init__(
        self,
        experiment_dir: str | Path,
        *,
        repo_root: str | Path = ROOT,
        kubectl: kube.Kubectl | None = None,
        admin_client_factory: AdminClientFactory | None = None,
        token_reader: Callable[[kube.Kubectl, str], str] = faults.read_faultd_token,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.root = Path(repo_root).resolve()
        self.experiment_dir = Path(experiment_dir).resolve()
        self.kubectl = kubectl or kube.Kubectl(context="kind-graybench")
        self._admin_client_factory = admin_client_factory
        self._token_reader = token_reader
        self._now = now
        self._monotonic = monotonic
        self._sleep = sleep
        self._clients: dict[str, AdminClient] = {}
        self._forwards: list[kube.PortForward] = []
        self._svc_pods: list[dict[str, object]] = []
        self._fault_targets: dict[tuple[str, str], tuple[str, str, AdminClient]] = {}
        self._jobs: dict[str, JobState] = {}
        self._active_arm_params: dict[str, object] = {}
        self._feedback_mode: str | None = None

    def _baseline_resources(self, pods: list[dict[str, object]]) -> dict[str, object]:
        raise NotImplementedError

    def _pod_feedback_mode(self, pods: list[dict[str, object]]) -> str:
        raise NotImplementedError

    def _all_graybench_pods(self) -> list[dict[str, object]]:
        raise NotImplementedError

    def _check_nonprobe_baseline(self) -> dict[str, object]:
        raise NotImplementedError

    def _sorted_svc_pods(self, pods: list[dict[str, object]]) -> list[dict[str, object]]:
        raise NotImplementedError

    def _postgres_items(self) -> int:
        raise NotImplementedError

    def _connect_admin_clients(self, pods: list[dict[str, object]]) -> None:
        raise NotImplementedError

    def _close_admin_clients(self) -> None:
        raise NotImplementedError

    def _switch_and_verify(self, run_id: str, feedback_mode: str | None) -> dict[str, object]:
        raise NotImplementedError

    def _verify_switch(
        self, client: AdminClient, run_id: str, feedback_mode: str
    ) -> dict[str, object]:
        raise NotImplementedError

    def _assert_no_active_faults(self) -> dict[str, object]:
        raise NotImplementedError

    def _missing_admin_clients(self) -> list[str]:
        raise NotImplementedError

    def _fault_target(
        self, run_id: str, fault: Mapping[str, object]
    ) -> tuple[str, str, AdminClient]:
        raise NotImplementedError

    def _fault_log_evidence(self, run_id: str, pod_name: str, fault_id: str) -> dict[str, object]:
        raise NotImplementedError

    def _envoy_targets(self) -> list[dict[str, object]]:
        raise NotImplementedError

    def _run_probe(
        self, probe_id: str, key: orchestrate.RunKey, targets: list[dict[str, object]]
    ) -> dict[str, object]:
        raise NotImplementedError

    def _start_load_job(
        self,
        run_id: str,
        key: orchestrate.RunKey,
        phases: list[dict[str, object]],
        warmup_s: float,
        duration_s: float,
        cooldown_s: float,
        targets: list[dict[str, object]],
    ) -> JobState:
        raise NotImplementedError

    def _wait_for_job_pod(self, job_name: str) -> str:
        raise NotImplementedError

    def _delete_job(self, job_name: str) -> None:
        raise NotImplementedError

    def _phases(self, scenario: Mapping[str, object]) -> list[dict[str, object]]:
        raise NotImplementedError

    def _image_ref(self, name: str) -> tuple[str, str]:
        raise NotImplementedError

    def _job_name(self, run_id: str) -> str:
        raise NotImplementedError

    def _non_2xx(self, summary: Mapping[str, object]) -> int:
        raise NotImplementedError

    def wait_load(self, job: orchestrate.LoadJob) -> None:
        raise NotImplementedError

    def cancel_load(self, job: orchestrate.LoadJob) -> None:
        raise NotImplementedError

    def _command(self, *args: str) -> str:
        try:
            result = subprocess.run(
                list(args), check=False, capture_output=True, text=True, timeout=30, cwd=self.root
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise BackendError(f"{' '.join(args)}: {error}") from None
        if result.returncode:
            raise BackendError(
                f"{' '.join(args)} exited {result.returncode}: {result.stderr.strip()}"
            )
        return result.stdout

    @classmethod
    def _fault_status(cls, status: object, fault_id: str) -> object:
        if not isinstance(status, dict) or fault_id not in status:
            raise BackendError(f"fault status missing {fault_id}")
        value = status[fault_id]
        if not isinstance(value, dict) or not isinstance(value.get("running"), bool):
            raise BackendError(f"fault status for {fault_id} is malformed")
        return value

    @staticmethod
    def _get(value: object, key: str, default: object = None) -> object:
        return value.get(key, default) if isinstance(value, dict) else default

    @staticmethod
    def _has_condition(conditions: list[dict[str, object]], condition_type: str) -> bool:
        return any(
            item.get("type") == condition_type and item.get("status") == "True"
            for item in conditions
        )

    @staticmethod
    def _integer(value: object, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise BackendError(f"{name} must be an integer")
        return value

    @staticmethod
    def _items(value: object, key: str | None = None) -> list[dict[str, object]]:
        selected = value.get(key) if key is not None and isinstance(value, dict) else value
        if not isinstance(selected, list):
            return []
        return [item for item in selected if isinstance(item, dict)]

    @staticmethod
    def _json(output: str, label: str) -> dict[str, object]:
        try:
            value = json.loads(output)
        except json.JSONDecodeError as error:
            raise BackendError(f"{label}: invalid JSON: {error}") from None
        if not isinstance(value, dict):
            raise BackendError(f"{label}: expected a JSON object")
        return value

    @classmethod
    def _label(cls, value: object, name: str) -> object:
        labels = cls._get(cls._metadata(value), "labels", {})
        return cls._get(labels, name)

    @classmethod
    def _metadata(cls, value: object) -> dict[str, object]:
        metadata = cls._get(value, "metadata", {})
        return metadata if isinstance(metadata, dict) else {}

    @staticmethod
    def _number(value: object, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BackendError(f"{name} must be a number")
        return float(value)

    @staticmethod
    def _read_json_file(path: Path, label: str) -> dict[str, object]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise BackendError(f"{label}: {error}") from None
        if not isinstance(value, dict):
            raise BackendError(f"{label}: expected a JSON object")
        return value

    @classmethod
    def _ready(cls, pod: object) -> bool:
        status = cls._get(pod, "status", {})
        conditions = cls._items(cls._get(status, "conditions", []))
        return any(
            condition.get("type") == "Ready" and condition.get("status") == "True"
            for condition in conditions
        )

    @classmethod
    def _require_conditions(cls, resource: object, required: tuple[str, ...], label: str) -> None:
        status = cls._get(resource, "status", {})
        conditions = cls._items(cls._get(status, "conditions", []))
        states = {condition.get("type"): condition.get("status") for condition in conditions}
        missing = [condition for condition in required if states.get(condition) != "True"]
        if missing:
            name = cls._metadata(resource).get("name", label)
            raise BackendError(f"{label} {name} conditions not True: {', '.join(missing)}")

    @staticmethod
    def _run_id(value: object) -> str | None:
        run_id = value.get("run_id") if isinstance(value, dict) else None
        if isinstance(run_id, str):
            return run_id
        return None

    @staticmethod
    def _status_running(status: object) -> bool:
        return isinstance(status, dict) and status.get("running") is True
