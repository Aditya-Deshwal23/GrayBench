"""Baseline and cluster-resource operations for the Kubernetes backend."""

from __future__ import annotations

import json
import os
import platform
from collections.abc import Mapping

from graybench_runner import classes, freeze, kube, orchestrate
from graybench_runner.backend_base import (
    BASELINE_ATTEMPTS,
    BASELINE_ITEMS,
    BASELINE_RETRY_DELAY_S,
    ENVOY_NAMESPACE,
    ENVOY_SELECTOR,
    NAMESPACE,
    ActiveFaultError,
    BackendBase,
    BackendError,
)

ENVOY_GATEWAY_CONTROLLER = "gateway.envoyproxy.io/gatewayclass-controller"
BASELINE_HTTP_ROUTES = ("route-read", "route-list", "route-search", "route-export")


class BaselineConditionError(BackendError):
    def __init__(self, message: str, condition_checks: list[dict[str, object]]) -> None:
        super().__init__(message)
        self.condition_checks = condition_checks


class BackendResources(BackendBase):
    def _all_graybench_pods(self) -> list[dict[str, object]]:
        payload = self._json(
            self.kubectl.run("get", "pods", "-A", "-o", "json", read_only=True, timeout_s=15),
            "pods",
        )
        items = self._items(payload, "items")
        relevant: list[dict[str, object]] = []
        for pod in items:
            metadata = self._metadata(pod)
            namespace = metadata.get("namespace")
            part = self._label(pod, "app.kubernetes.io/part-of")
            gateway = self._label(pod, "gateway.envoyproxy.io/owning-gateway-name")
            belongs = part == "graybench" or namespace == NAMESPACE or gateway == "graybench"
            if not belongs or metadata.get("deletionTimestamp"):
                continue
            if self._get(self._get(pod, "status", {}), "phase") == "Succeeded":
                continue
            if not self._ready(pod):
                raise BackendError(f"pod {namespace}/{metadata.get('name')} is not Ready")
            relevant.append(pod)
        return relevant

    def _baseline_once(
        self, idle_run_id: str, key: orchestrate.RunKey, attempt: int
    ) -> dict[str, object]:
        pods = self._all_graybench_pods()
        svc_pods = self._sorted_svc_pods(pods)
        if not svc_pods:
            raise BackendError("no svc pods found")
        self._svc_pods = svc_pods
        self._feedback_mode = self._pod_feedback_mode(svc_pods)
        self._connect_admin_clients(svc_pods)
        idle_switches = self._switch_and_verify(idle_run_id, self._feedback_mode)
        faults_before = self._assert_no_active_faults()
        resources = self._baseline_resources(pods)
        items = self._postgres_items()
        if items != BASELINE_ITEMS:
            raise BackendError(f"Postgres items={items}, expected {BASELINE_ITEMS}")
        targets = self._envoy_targets()
        probe_id = f"{idle_run_id}-probe-{attempt}"
        probe_summary = self._run_probe(probe_id, key, targets)
        faults_after = self._assert_no_active_faults()
        return {
            "pods": resources["pods"],
            "gateway": resources["gateway"],
            "httproutes": resources["httproutes"],
            "condition_checks": resources["condition_checks"],
            "postgres_items": items,
            "faults_before": faults_before,
            "faults_after": faults_after,
            "idle_run_switches": idle_switches,
            "probe": probe_summary,
            "feedback_mode": self._feedback_mode,
        }

    def _baseline_resources(self, pods: list[dict[str, object]]) -> dict[str, object]:
        gateway = self._json(
            self.kubectl.run(
                "-n",
                NAMESPACE,
                "get",
                "gateway.gateway.networking.k8s.io",
                "graybench",
                "-o",
                "json",
                read_only=True,
                timeout_s=10,
            ),
            "Gateway",
        )
        gateway_name = self._metadata(gateway).get("name")
        gateway_namespace = self._metadata(gateway).get("namespace", NAMESPACE)
        gateway_generation = self._metadata(gateway).get("generation")
        gateway_conditions = self._items(
            self._get(self._get(gateway, "status", {}), "conditions", [])
        )
        gateway_check, gateway_errors = self._condition_check(
            "Gateway",
            gateway_name,
            gateway_generation,
            gateway_conditions,
            ("Accepted", "Programmed"),
        )
        condition_checks = [gateway_check]
        self._last_baseline_condition_checks = condition_checks
        if gateway_errors:
            raise BaselineConditionError("; ".join(gateway_errors), condition_checks)

        routes_result = self._json(
            self.kubectl.run(
                "-n",
                NAMESPACE,
                "get",
                "httproutes.gateway.networking.k8s.io",
                "-o",
                "json",
                read_only=True,
                timeout_s=10,
            ),
            "HTTPRoutes",
        )
        routes = self._items(routes_result, "items")
        routes_by_name = {
            str(self._metadata(route).get("name")): route
            for route in routes
            if self._metadata(route).get("name") is not None
        }
        expected_parent_ref = {
            "group": "gateway.networking.k8s.io",
            "kind": "Gateway",
            "namespace": gateway_namespace,
            "name": gateway_name,
        }
        route_errors: list[str] = []
        route_names = [
            *BASELINE_HTTP_ROUTES,
            *sorted(set(routes_by_name).difference(BASELINE_HTTP_ROUTES)),
        ]
        for route_name in route_names:
            route = routes_by_name.get(route_name)
            if route is None:
                check, errors = self._condition_check(
                    "HTTPRoute",
                    route_name,
                    None,
                    [],
                    ("Accepted", "ResolvedRefs"),
                    missing_reason="HTTPRouteMissing",
                    controller_name=ENVOY_GATEWAY_CONTROLLER,
                )
                check["parentRef"] = expected_parent_ref
                route_errors.extend(errors)
                condition_checks.append(check)
                self._last_baseline_condition_checks = condition_checks
                continue
            route_namespace = self._metadata(route).get("namespace", NAMESPACE)
            generation = self._metadata(route).get("generation")
            parents = self._items(self._get(self._get(route, "status", {}), "parents", []))
            matching_parent = next(
                (
                    parent
                    for parent in parents
                    if self._route_parent_matches(
                        parent,
                        gateway_name,
                        gateway_namespace,
                        route_namespace,
                        ENVOY_GATEWAY_CONTROLLER,
                    )
                ),
                None,
            )
            parent_conditions = (
                self._items(self._get(matching_parent, "conditions", []))
                if matching_parent is not None
                else []
            )
            check, errors = self._condition_check(
                "HTTPRoute",
                route_name,
                generation,
                parent_conditions,
                ("Accepted", "ResolvedRefs"),
                missing_reason=(None if matching_parent is not None else "MatchingParentMissing"),
                controller_name=ENVOY_GATEWAY_CONTROLLER,
            )
            check["parentRef"] = expected_parent_ref
            route_errors.extend(errors)
            condition_checks.append(check)
            self._last_baseline_condition_checks = condition_checks
        if route_errors:
            raise BaselineConditionError("; ".join(route_errors), condition_checks)

        return {
            "pods": [self._metadata(pod).get("name") for pod in pods],
            "gateway": gateway_name,
            "httproutes": route_names,
            "condition_checks": condition_checks,
        }

    def _condition_check(
        self,
        resource_type: str,
        name: object,
        generation: object,
        conditions: list[dict[str, object]],
        required: tuple[str, ...],
        *,
        missing_reason: str | None = None,
        controller_name: str | None = None,
    ) -> tuple[dict[str, object], list[str]]:
        evidence: list[dict[str, object]] = []
        errors: list[str] = []
        valid_generation = isinstance(generation, int) and not isinstance(generation, bool)
        for condition_type in required:
            matches = [
                condition for condition in conditions if condition.get("type") == condition_type
            ]
            if not matches:
                evidence.append(
                    {
                        "type": condition_type,
                        "status": "Missing",
                        "reason": missing_reason or "ConditionMissing",
                        "observedGeneration": None,
                    }
                )
                errors.append(f"{resource_type} {name} is missing {condition_type}")
                continue
            if len(matches) > 1:
                errors.append(f"{resource_type} {name} has duplicate {condition_type} conditions")
            for condition in matches:
                status = condition.get("status")
                observed_generation = condition.get("observedGeneration")
                evidence.append(
                    {
                        "type": condition_type,
                        "status": status,
                        "reason": condition.get("reason"),
                        "observedGeneration": observed_generation,
                    }
                )
                if status != "True":
                    errors.append(
                        f"{resource_type} {name} {condition_type}={status!r}, expected 'True'"
                    )
                valid_observed_generation = isinstance(observed_generation, int) and not isinstance(
                    observed_generation, bool
                )
                if (
                    not valid_generation
                    or not valid_observed_generation
                    or observed_generation != generation
                ):
                    errors.append(
                        f"{resource_type} {name} {condition_type} observedGeneration="
                        f"{observed_generation!r}, expected metadata.generation={generation!r}"
                    )
        check: dict[str, object] = {
            "resource": resource_type,
            "name": name,
            "generation": generation,
            "conditions": evidence,
        }
        if controller_name is not None:
            check["controllerName"] = controller_name
        return check, errors

    @classmethod
    def _route_parent_matches(
        cls,
        parent: dict[str, object],
        gateway_name: object,
        gateway_namespace: object,
        route_namespace: object,
        controller_name: str,
    ) -> bool:
        parent_ref = cls._get(parent, "parentRef", {})
        return (
            cls._get(parent, "controllerName") == controller_name
            and cls._get(parent_ref, "group", "gateway.networking.k8s.io")
            == "gateway.networking.k8s.io"
            and cls._get(parent_ref, "kind", "Gateway") == "Gateway"
            and cls._get(parent_ref, "name") == gateway_name
            and cls._get(parent_ref, "namespace", route_namespace) == gateway_namespace
        )

    def _check_nonprobe_baseline(self) -> dict[str, object]:
        pods = self._all_graybench_pods()
        svc_pods = self._sorted_svc_pods(pods)
        if not svc_pods:
            raise BackendError("no Ready svc pods found")
        resources = self._baseline_resources(pods)
        items = self._postgres_items()
        if items != BASELINE_ITEMS:
            raise BackendError(f"Postgres items={items}, expected {BASELINE_ITEMS}")
        return {**resources, "postgres_items": items}

    def _envoy_targets(self) -> list[dict[str, object]]:
        selector = ENVOY_SELECTOR
        pods = self._json(
            self.kubectl.run(
                "-n",
                ENVOY_NAMESPACE,
                "get",
                "pods",
                "-l",
                selector,
                "-o",
                "json",
                read_only=True,
                timeout_s=10,
            ),
            "Envoy pods",
        )
        ready = sorted(
            (pod for pod in self._items(pods, "items") if self._ready(pod)),
            key=lambda pod: str(self._metadata(pod).get("name", "")),
        )
        services = self._json(
            self.kubectl.run(
                "-n",
                ENVOY_NAMESPACE,
                "get",
                "services",
                "-l",
                selector,
                "-o",
                "json",
                read_only=True,
                timeout_s=10,
            ),
            "Envoy Services",
        )
        ports = [
            port
            for service in self._items(services, "items")
            for port in self._items(self._get(service, "spec", {}), "ports")
            if self._get(port, "port") == 80
        ]
        if not ready or len(ports) != 1 or not isinstance(self._get(ports[0], "targetPort"), int):
            raise BackendError(
                f"expected Ready Envoy pods and one numeric port-80 target, found {len(ready)} pods"
            )
        target_port = self._get(ports[0], "targetPort")
        if not isinstance(target_port, int):
            raise BackendError("Envoy Service targetPort is not numeric")
        targets: list[dict[str, object]] = []
        share = 1.0 / len(ready)
        for index, pod in enumerate(ready):
            pod_ip = self._get(self._get(pod, "status", {}), "podIP")
            if not isinstance(pod_ip, str) or not pod_ip:
                raise BackendError("Ready Envoy pod has no pod IP")
            targets.append(
                {"gateway_id": f"envoy-{index}", "addr": f"{pod_ip}:{target_port}", "share": share}
            )
        return targets

    def _pod_feedback_mode(self, pods: list[dict[str, object]]) -> str:
        modes: set[str] = set()
        for pod in pods:
            spec_value = self._get(pod, "spec", {})
            containers = self._items(self._get(spec_value, "containers", []))
            svc = next(
                (container for container in containers if container.get("name") == "svc"), None
            )
            args = self._get(svc, "args", [])
            if not isinstance(args, list):
                raise BackendError("svc pod has no argument list")
            values = [
                arg.removeprefix("--feedback=")
                for arg in args
                if isinstance(arg, str) and arg.startswith("--feedback=")
            ]
            if len(values) != 1 or values[0] not in {"off", "header", "log", "both"}:
                raise BackendError("svc pod feedback mode is missing or invalid")
            modes.add(values[0])
        if len(modes) != 1:
            raise BackendError(f"svc pods have inconsistent feedback modes: {sorted(modes)}")
        return modes.pop()

    def _postgres_items(self) -> int:
        output = self.kubectl.run(
            "-n",
            NAMESPACE,
            "exec",
            "deploy/postgres",
            "-c",
            "postgres",
            "--",
            "psql",
            "-U",
            "graybench",
            "-d",
            "graybench",
            "-Atc",
            "select count(*) from items",
            timeout_s=15,
        ).strip()
        try:
            return int(output)
        except ValueError:
            raise BackendError(f"Postgres item-count query returned {output!r}") from None

    def _run_probe(
        self, probe_id: str, key: orchestrate.RunKey, targets: list[dict[str, object]]
    ) -> dict[str, object]:
        job: orchestrate.LoadJob | None = None
        try:
            state = self._start_load_job(
                probe_id,
                key,
                [{"start_s": 0.0, "rate_per_s": 20.0}],
                0.0,
                10.0,
                0.0,
                targets,
            )
            job = orchestrate.LoadJob(state.job_name, state.pod_name, state.t0_observed_runner_mono)
            self.wait_load(job)
            summary_path = self.root / ".graybench-data" / probe_id / "loadgen_summary.json"
            summary = self._read_json_file(summary_path, "baseline probe summary")
            non_2xx = self._non_2xx(summary)
            errors = self._get(summary, "counts_by_err")
            dropped = self._get(summary, "dropped_client_overload")
            sent = self._get(summary, "sent")
            if summary.get("complete") is not True:
                raise BackendError("baseline probe did not complete")
            if not isinstance(errors, dict) or any(
                isinstance(count, bool) or not isinstance(count, int) or count < 0
                for count in errors.values()
            ):
                raise BackendError("baseline probe has invalid counts_by_err")
            error_total = sum(
                count
                for count in errors.values()
                if isinstance(count, int) and not isinstance(count, bool)
            )
            if error_total != 0:
                raise BackendError(f"baseline probe observed errors: {errors}")
            if dropped != 0:
                raise BackendError(f"baseline probe dropped {dropped} requests")
            if isinstance(sent, bool) or not isinstance(sent, int) or sent <= 0:
                raise BackendError("baseline probe sent no requests")
            if non_2xx:
                raise BackendError(f"baseline probe observed {non_2xx} non-2xx responses")
            return {
                "run_id": probe_id,
                "duration_s": 10,
                "rate_per_s": 20,
                "sent": sent,
                "non_2xx": non_2xx,
                "counts_by_err": errors,
                "dropped_client_overload": dropped,
                "summary": summary,
            }
        finally:
            if job is not None:
                self.cancel_load(job)

    def _sorted_svc_pods(self, pods: list[dict[str, object]]) -> list[dict[str, object]]:
        return sorted(
            (pod for pod in pods if self._label(pod, "app.kubernetes.io/name") == "svc"),
            key=lambda pod: str(self._metadata(pod).get("name", "")),
        )

    def apply_arm(self, name: str, config: Mapping[str, object]) -> None:
        params = config.get("params")
        self._active_arm_params = dict(params) if isinstance(params, dict) else {}
        manifests = config.get("manifests")
        if manifests is not None:
            if not isinstance(manifests, str):
                raise orchestrate.RunStepError(
                    "failed_apply_arm", f"arm {name!r} has invalid manifests"
                )
            manifest_path = (self.experiment_dir / manifests).resolve()
            try:
                manifest_path.relative_to(self.experiment_dir)
            except ValueError:
                raise orchestrate.RunStepError(
                    "failed_apply_arm",
                    f"arm {name!r} manifest path escapes the experiment directory",
                ) from None
            try:
                self.kubectl.run("-n", NAMESPACE, "apply", "-f", str(manifest_path), timeout_s=60)
            except kube.KubectlError as error:
                raise orchestrate.RunStepError("failed_apply_arm", str(error)) from error

        deadline = self._monotonic() + 120
        last_error: Exception | None = None
        while self._monotonic() < deadline:
            try:
                self._check_nonprobe_baseline()
                return
            except (BackendError, kube.KubectlError, json.JSONDecodeError) as error:
                last_error = error
                self._sleep(1)
        raise orchestrate.RunStepError(
            "failed_apply_arm",
            f"arm {name!r} did not become Ready and Programmed within 120s: {last_error}",
        ) from last_error

    def baseline_check(self, idle_run_id: str, key: orchestrate.RunKey) -> Mapping[str, object]:
        attempts: list[dict[str, object]] = []
        for attempt in range(1, BASELINE_ATTEMPTS + 1):
            self._last_baseline_condition_checks = []
            try:
                details = self._baseline_once(idle_run_id, key, attempt)
            except Exception as error:
                failed_attempt: dict[str, object] = {
                    "attempt": attempt,
                    "status": "failed",
                    "reason": str(error),
                    "exception_type": type(error).__name__,
                }
                if isinstance(error, BaselineConditionError):
                    failed_attempt["condition_checks"] = error.condition_checks
                elif self._last_baseline_condition_checks:
                    failed_attempt["condition_checks"] = self._last_baseline_condition_checks
                attempts.append(failed_attempt)
                if attempt == BASELINE_ATTEMPTS:
                    failure_status = (
                        "rejected_baseline"
                        if isinstance(error, (BaselineConditionError, ActiveFaultError))
                        else "failed_baseline_check"
                    )
                    raise orchestrate.RunStepError(
                        failure_status,
                        f"baseline failed after {BASELINE_ATTEMPTS} attempts: {error}",
                        {"attempts": attempts},
                    ) from error
                self._sleep(BASELINE_RETRY_DELAY_S)
            else:
                attempts.append({"attempt": attempt, "status": "ok", "checks": details})
                return {
                    "status": "ok",
                    "feedback_mode": self._feedback_mode,
                    "attempts": attempts,
                }
        raise AssertionError("unreachable")

    def run_metadata(self) -> Mapping[str, object]:
        git_commit = self._command("git", "rev-parse", "HEAD").strip()
        dirty = freeze.experiment_dirty_tree(self.root, self.experiment_dir)
        docker = self._command("docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}").split()
        if len(docker) != 2:
            raise BackendError("docker info did not return CPU and memory values")
        docker_cpus, docker_memory = int(docker[0]), int(docker[1])
        cpu_count = os.cpu_count()
        if cpu_count is None:
            raise BackendError("host CPU count is unavailable")
        os_name = platform.system()
        host_label = "development host (D-042)" if os_name == "Darwin" else f"{os_name} host"
        image_digests = {name: self._image_ref(name)[1] for name in ("svc", "loadgen")}
        table = classes.load(self.root / "deploy" / "classes.yaml")
        return {
            "git_commit": git_commit,
            "dirty": dirty,
            "classes_hash": table.hash,
            "image_digests": image_digests,
            "host": {
                "label": host_label,
                "hostname": platform.node(),
                "os": os_name,
                "cpu_count": cpu_count,
                "docker_cpus": docker_cpus,
                "docker_memory_bytes": docker_memory,
            },
        }
