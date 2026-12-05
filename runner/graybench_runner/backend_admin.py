"""Faultd admin, run-switch, and rollback operations."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping

from graybench_runner import faults, orchestrate, spec
from graybench_runner.backend_base import (
    NAMESPACE,
    ActiveFaultError,
    AdminClient,
    BackendBase,
    BackendError,
)


class BackendAdmin(BackendBase):
    def _assert_no_active_faults(self) -> dict[str, object]:
        result: dict[str, object] = {}
        query_errors: list[str] = []
        active_faults: list[str] = []
        missing_clients = self._missing_admin_clients()
        if missing_clients:
            query_errors.append(
                "admin clients unavailable for svc pods: " + ", ".join(missing_clients)
            )
        for pod_name, client in self._clients.items():
            try:
                status = client.status()
                if not isinstance(status, dict):
                    raise BackendError("fault status is not an object")
                missing = spec.FAULT_TYPES - status.keys()
                if missing:
                    raise BackendError(f"fault status missing: {', '.join(sorted(missing))}")
                active: list[str] = []
                for fault_id in sorted(spec.FAULT_TYPES):
                    item = status[fault_id]
                    if not isinstance(item, dict) or not isinstance(item.get("running"), bool):
                        raise BackendError(f"{fault_id} status has no boolean running field")
                    if item["running"]:
                        active.append(fault_id)
                result[pod_name] = {"active_faults": active}
                if active:
                    active_faults.append(f"{pod_name} active faults: {', '.join(active)}")
            except Exception as error:
                result[pod_name] = {"error": str(error)}
                query_errors.append(f"{pod_name} fault status: {error}")
        if query_errors:
            raise BackendError("; ".join(query_errors))
        if active_faults:
            raise ActiveFaultError("; ".join(active_faults))
        return result

    def _close_admin_clients(self) -> None:
        errors: list[str] = []
        for forward in reversed(self._forwards):
            try:
                forward.close()
            except OSError as error:
                errors.append(str(error))
        self._forwards.clear()
        self._clients.clear()
        self._fault_targets.clear()
        if errors:
            raise BackendError("port-forward cleanup failed: " + "; ".join(errors))

    def _connect_admin_clients(self, pods: list[dict[str, object]]) -> None:
        token: str | None = None
        for pod in pods:
            pod_name = self._metadata(pod).get("name")
            if not isinstance(pod_name, str) or not pod_name:
                raise BackendError("svc pod has no name")
            if pod_name in self._clients:
                continue
            if token is None:
                token = self._token_reader(self.kubectl, NAMESPACE)
                if not token:
                    raise BackendError("faultd token is empty")
            if self._admin_client_factory is not None:
                client = self._admin_client_factory(pod_name, token)
            else:
                forward = self.kubectl.start_port_forward(
                    NAMESPACE, f"pod/{pod_name}", 9091, timeout_s=10
                )
                self._forwards.append(forward)
                client = faults.FaultAdminClient(
                    forward.base_url, token, faults.HTTPTransport(timeout_s=2)
                )
            self._clients[pod_name] = client

    def _fault_log_evidence(self, run_id: str, pod_name: str, fault_id: str) -> dict[str, object]:
        pod_uid = next(
            (
                self._metadata(pod).get("uid")
                for pod in self._svc_pods
                if self._metadata(pod).get("name") == pod_name
            ),
            None,
        )
        if not isinstance(pod_uid, str) or not pod_uid:
            raise BackendError(f"svc pod {pod_name} has no UID for fault-log lookup")
        path = self.root / ".graybench-data" / run_id / f"faults-{pod_uid}.jsonl"
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise BackendError(f"could not read fault log {path}: {error}") from None
        for line in reversed(lines):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (
                isinstance(row, dict)
                and row.get("fault") == fault_id
                and row.get("phase") == "start"
                and type(row.get("t_pod_us")) is int
                and isinstance(row.get("wall"), str)
            ):
                return {"t_pod_us": row["t_pod_us"], "wall": row["wall"]}
        raise BackendError(f"fault log {path} has no valid {fault_id} start event")

    def _fault_target(
        self, run_id: str, fault: Mapping[str, object]
    ) -> tuple[str, str, AdminClient]:
        fault_id = fault.get("fault")
        if not isinstance(fault_id, str) or fault_id not in spec.FAULT_TYPES:
            raise orchestrate.RunStepError("failed_start_fault", "fault type is invalid")
        previous = self._fault_targets.get((run_id, fault_id))
        if previous is not None:
            return previous
        if not self._svc_pods:
            raise orchestrate.RunStepError("failed_start_fault", "svc pod list is unavailable")
        index = fault.get("pod_index")
        if index is None:
            seed = fault.get("pod_index_seed")
            if isinstance(seed, bool) or not isinstance(seed, int):
                raise orchestrate.RunStepError(
                    "failed_start_fault", "pod_index_seed must be an integer"
                )
            index = seed % len(self._svc_pods)
        if (
            isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index < len(self._svc_pods)
        ):
            raise orchestrate.RunStepError(
                "failed_start_fault", f"fault pod index {index!r} is outside the svc pod list"
            )
        pod_name = self._metadata(self._svc_pods[index]).get("name")
        if not isinstance(pod_name, str) or pod_name not in self._clients:
            raise orchestrate.RunStepError(
                "failed_start_fault", f"admin client for fault pod index {index} is unavailable"
            )
        return fault_id, pod_name, self._clients[pod_name]

    def _missing_admin_clients(self) -> list[str]:
        expected = {
            pod_name
            for pod in self._svc_pods
            if isinstance((pod_name := self._metadata(pod).get("name")), str)
        }
        return sorted(expected - self._clients.keys())

    def _switch_and_verify(self, run_id: str, feedback_mode: str | None) -> dict[str, object]:
        verified: dict[str, object] = {}
        failures: list[str] = []
        missing_clients = self._missing_admin_clients()
        if missing_clients:
            failures.append("admin clients unavailable for svc pods: " + ", ".join(missing_clients))
        for pod_name, client in self._clients.items():
            try:
                response = client.run_switch(run_id)
                if self._run_id(response) != run_id:
                    raise BackendError("POST /v1/run response mismatch")
                if feedback_mode is None:
                    raise BackendError("feedback mode has not been detected")
                verified[pod_name] = self._verify_switch(client, run_id, feedback_mode)
            except Exception as error:
                failures.append(f"{pod_name}: {error}")
        if failures:
            raise orchestrate.RunStepError(
                "failed_run_switch",
                "run switch verification failed: " + "; ".join(failures),
                {"verified_pods": verified},
            )
        return verified

    def _verify_switch(
        self, client: AdminClient, run_id: str, feedback_mode: str
    ) -> dict[str, object]:
        actual = client.run_status()
        if self._run_id(actual) != run_id:
            raise BackendError(
                f"GET /v1/run returned {self._run_id(actual)!r}, expected {run_id!r}"
            )
        receipt = client.receipt_status()
        if not isinstance(receipt, dict):
            raise BackendError("GET /v1/receipt-log returned a non-object")
        expected_enabled = feedback_mode in {"log", "both"}
        if receipt.get("enabled") is not expected_enabled:
            raise BackendError(
                f"receipt logging enabled={receipt.get('enabled')!r}, expected {expected_enabled}"
            )
        if receipt.get("error"):
            raise BackendError(f"receipt logger reported an error: {receipt['error']}")
        return {"run_id": run_id, "receipt_status": receipt}

    def configure_run(self, run_id: str, feedback_mode: str) -> Mapping[str, object]:
        if self._feedback_mode != feedback_mode:
            raise orchestrate.RunStepError(
                "failed_run_switch",
                f"feedback mode changed from {self._feedback_mode!r} to {feedback_mode!r}",
            )
        return self._switch_and_verify(run_id, feedback_mode)

    def rollback(self, idle_run_id: str, baseline: Mapping[str, object]) -> Mapping[str, object]:
        failures: list[str] = []
        switched: dict[str, object] = {}
        try:
            try:
                self._svc_pods = self._sorted_svc_pods(self._all_graybench_pods())
                if not self._svc_pods:
                    raise BackendError("no Ready svc pods found during rollback")
                current_mode = self._pod_feedback_mode(self._svc_pods)
                expected_mode = baseline.get("feedback_mode")
                if isinstance(expected_mode, str) and current_mode != expected_mode:
                    failures.append(
                        f"feedback mode changed from {expected_mode!r} to {current_mode!r}"
                    )
                self._feedback_mode = current_mode
                self._connect_admin_clients(self._svc_pods)
            except Exception as error:
                failures.append(f"svc pod discovery: {error}")
            missing_clients = self._missing_admin_clients()
            if missing_clients:
                failures.append(
                    "admin clients unavailable for svc pods: " + ", ".join(missing_clients)
                )
            for pod_name, client in self._clients.items():
                try:
                    client.run_switch(idle_run_id)
                    if self._feedback_mode is None:
                        raise BackendError("feedback mode is unavailable during rollback")
                    switched[pod_name] = self._verify_switch(
                        client, idle_run_id, self._feedback_mode
                    )
                except Exception as error:
                    failures.append(f"{pod_name} idle run switch: {error}")
            try:
                zero_faults = self._assert_no_active_faults()
                resources = self._check_nonprobe_baseline()
            except Exception as error:
                failures.append(str(error))
                zero_faults, resources = {}, {}
            if failures:
                raise orchestrate.RunStepError(
                    "failed_rollback",
                    "; ".join(failures),
                    {"idle_run_switches": switched, "faults": zero_faults, "baseline": resources},
                )
            return {
                "idle_run_id": idle_run_id,
                "idle_run_switches": switched,
                "faults": zero_faults,
                "baseline": resources,
            }
        finally:
            self._close_admin_clients()

    def start_fault(self, run_id: str, fault: Mapping[str, object]) -> orchestrate.FaultAck:
        fault_id, pod_name, client = self._fault_target(run_id, fault)
        params_ref = fault.get("params_ref")
        params = self._active_arm_params.get(params_ref) if isinstance(params_ref, str) else None
        if not isinstance(params, dict):
            raise orchestrate.RunStepError(
                "failed_start_fault",
                f"fault params_ref {params_ref!r} is not an arm parameter mapping",
            )
        ramp_ms = self._integer(fault.get("ramp_ms"), "ramp_ms")
        duration_s = self._number(fault.get("duration_s"), "duration_s")
        lag_s = self._number(fault.get("lag_s", 0.0), "lag_s")
        max_duration_ms = max(120_000, math.ceil((duration_s + lag_s + 5.0) * 1000))
        try:
            response = client.start(fault_id, params, ramp_ms, max_duration_ms)
        except Exception as error:
            raise orchestrate.RunStepError(
                "failed_start_fault", f"{fault_id} start request failed: {error}"
            ) from error
        ack_mono, ack_wall = self._monotonic(), self._now()
        if not self._status_running(response):
            raise orchestrate.RunStepError(
                "failed_start_fault", f"{fault_id} start response did not confirm running"
            )
        self._fault_targets[(run_id, fault_id)] = (fault_id, pod_name, client)
        try:
            log_evidence = self._fault_log_evidence(run_id, pod_name, fault_id)
        except BackendError as error:
            raise orchestrate.RunStepError(
                "failed_start_fault", f"{fault_id} start evidence unavailable: {error}"
            ) from error
        return orchestrate.FaultAck(
            ack_mono,
            ack_wall,
            {"admin_status": response, "fault_log": log_evidence},
        )

    def stop_fault(self, run_id: str, fault: Mapping[str, object]) -> orchestrate.FaultAck:
        fault_id, _, client = self._fault_target(run_id, fault)
        try:
            response = client.stop(fault_id)
            ack_mono, ack_wall = self._monotonic(), self._now()
            if self._status_running(response):
                raise BackendError(f"{fault_id} stop response still reports running")
            if self._status_running(self._fault_status(client.status(), fault_id)):
                raise BackendError(f"{fault_id} remained active after stop")
        except Exception as error:
            raise orchestrate.RunStepError(
                "failed_stop_fault", f"{fault_id} stop verification failed: {error}"
            ) from error
        self._fault_targets.pop((run_id, fault_id), None)
        return orchestrate.FaultAck(ack_mono, ack_wall, response)
