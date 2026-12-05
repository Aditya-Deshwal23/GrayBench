"""Loadgen Job lifecycle and data-mount collection operations."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path

from graybench_runner import kube, orchestrate
from graybench_runner.backend_base import (
    LOADGEN_CPU,
    LOADGEN_EVENT_TIMEOUT_S,
    NAMESPACE,
    BackendBase,
    BackendError,
    JobState,
)


class BackendJobs(BackendBase):
    def _delete_job(self, job_name: str) -> None:
        self.kubectl.run(
            "-n",
            NAMESPACE,
            "delete",
            "job",
            job_name,
            "--ignore-not-found",
            "--cascade=foreground",
            "--wait=true",
            "--timeout=120s",
            timeout_s=130,
        )
        self.kubectl.run(
            "-n",
            NAMESPACE,
            "delete",
            "configmap",
            job_name,
            "--ignore-not-found",
            timeout_s=30,
        )

    def _image_ref(self, name: str) -> tuple[str, str]:
        path = self.root / "bin" / "image" / f"{name}.ref"
        fields = path.read_text(encoding="utf-8").split()
        if len(fields) < 2:
            raise BackendError(f"{path}: expected image name and digest")
        return fields[0], fields[1]

    @staticmethod
    def _job_name(run_id: str) -> str:
        digest = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:8]
        slug = re.sub(r"[^a-z0-9-]+", "-", run_id.lower())[:44].strip("-") or "run"
        return f"loadgen-{slug}-{digest}"

    @staticmethod
    def _non_2xx(summary: Mapping[str, object]) -> int:
        counts = summary.get("counts_by_status")
        if not isinstance(counts, dict):
            raise BackendError("loadgen summary has no counts_by_status mapping")
        total = 0
        for raw_status, count in counts.items():
            try:
                status_code = int(raw_status)
            except (TypeError, ValueError):
                raise BackendError(f"invalid loadgen status code {raw_status!r}") from None
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise BackendError(f"invalid count for HTTP status {status_code}")
            if not 200 <= status_code < 300:
                total += count
        return total

    def _phases(self, scenario: Mapping[str, object]) -> list[dict[str, object]]:
        load = scenario.get("load")
        phases = self._get(load, "phases")
        if not isinstance(phases, list):
            raise BackendError("scenario load phases are invalid")
        output: list[dict[str, object]] = []
        for phase in phases:
            output.append(
                {
                    "start_s": self._number(self._get(phase, "start_s"), "phase.start_s"),
                    "rate_per_s": self._number(self._get(phase, "rate_per_s"), "phase.rate_per_s"),
                }
            )
        return output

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
        job_name = self._job_name(run_id)
        out_dir = f"/graybench-data/{run_id}"
        spec = {
            "run_id": run_id,
            "scenario": key.scenario,
            "seed": key.seed,
            "classes_path": "/etc/graybench/run/classes.yaml",
            "phases": phases,
            "duration_s": duration_s,
            "warmup_s": warmup_s,
            "targets": targets,
            "host_header": "graybench.test",
            "max_inflight": 4096,
            "out_dir": out_dir,
        }
        template_path = self.root / "deploy" / "testbed" / "templates" / "loadgen-job.yaml"
        template = template_path.read_text(encoding="utf-8")
        image, _ = self._image_ref("loadgen")
        replacements = {
            "__JOB_NAME__": job_name,
            "__RUN_ID__": run_id,
            "__LOADGEN_CPU__": LOADGEN_CPU,
            "__IMAGE__": image,
            "__DEADLINE_S__": str(math.ceil(duration_s + 125)),
        }
        rendered = template
        for placeholder, value in replacements.items():
            rendered = rendered.replace(placeholder, value)
        if any(
            re.search(r"__[A-Z][A-Z0-9_]*__", line.partition("#")[0])
            for line in rendered.splitlines()
        ):
            raise BackendError("loadgen Job template contains an unfilled placeholder")

        with tempfile.TemporaryDirectory(prefix="graybench-runner-") as temp_dir:
            spec_path = Path(temp_dir) / "spec.json"
            manifest_path = Path(temp_dir) / "job.yaml"
            spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
            manifest_path.write_text(rendered, encoding="utf-8")
            try:
                self.kubectl.run(
                    "-n",
                    NAMESPACE,
                    "create",
                    "configmap",
                    job_name,
                    f"--from-file=spec.json={spec_path}",
                    f"--from-file=classes.yaml={self.root / 'deploy' / 'classes.yaml'}",
                    timeout_s=30,
                )
                self.kubectl.run(
                    "-n",
                    NAMESPACE,
                    "label",
                    "configmap",
                    job_name,
                    "app.kubernetes.io/name=loadgen",
                    "app.kubernetes.io/part-of=graybench",
                    f"graybench.io/run-id={run_id}",
                    timeout_s=30,
                )
                self.kubectl.run("-n", NAMESPACE, "apply", "-f", str(manifest_path), timeout_s=30)
            except (kube.KubectlError, OSError) as error:
                self._delete_job(job_name)
                raise BackendError(f"could not create loadgen Job {job_name}: {error}") from error

        pod_name = self._wait_for_job_pod(job_name)
        try:
            observation = self.kubectl.stream_until(
                "-n",
                NAMESPACE,
                "logs",
                "-f",
                pod_name,
                "-c",
                "loadgen",
                event="schedule ready",
                timeout_s=LOADGEN_EVENT_TIMEOUT_S,
            )
        except kube.KubectlStreamError as error:
            self._delete_job(job_name)
            raise BackendError(f"loadgen start event unavailable: {error}") from error
        state = JobState(run_id, job_name, pod_name, cooldown_s, observation.runner_mono)
        self._jobs[job_name] = state
        return state

    def _wait_for_job_pod(self, job_name: str) -> str:
        deadline = self._monotonic() + LOADGEN_EVENT_TIMEOUT_S
        while self._monotonic() < deadline:
            payload = self._json(
                self.kubectl.run(
                    "-n",
                    NAMESPACE,
                    "get",
                    "pods",
                    "-l",
                    f"job-name={job_name}",
                    "-o",
                    "json",
                    read_only=True,
                    timeout_s=10,
                ),
                f"loadgen pods for {job_name}",
            )
            for pod in self._items(payload, "items"):
                metadata = self._metadata(pod)
                name = metadata.get("name")
                statuses = self._items(
                    self._get(self._get(pod, "status", {}), "containerStatuses", [])
                )
                running = any(
                    isinstance(self._get(self._get(status, "state", {}), "running"), dict)
                    for status in statuses
                )
                if isinstance(name, str) and running:
                    return name
            self._sleep(0.2)
        raise BackendError(f"loadgen pod for Job {job_name} did not start within 120s")

    def cancel_load(self, job: orchestrate.LoadJob) -> None:
        state = self._jobs.pop(job.name, None)
        if state is not None:
            self._delete_job(state.job_name)

    def collect(self, run_id: str, destination: Path) -> list[Path]:
        source = self.root / ".graybench-data" / run_id
        if not source.is_dir():
            raise orchestrate.RunStepError(
                "failed_collect", f"run data mount has no directory for run_id {run_id}"
            )
        source_real = source.resolve()
        expected_root = (self.root / ".graybench-data").resolve()
        try:
            source_real.relative_to(expected_root)
        except ValueError:
            raise orchestrate.RunStepError(
                "failed_collect", f"run data source escapes the data mount: {source}"
            ) from None
        destination.mkdir(parents=True, exist_ok=True)
        for path in source_real.rglob("*"):
            if path.is_symlink():
                raise orchestrate.RunStepError(
                    "failed_collect", f"refusing symlink in run data: {path}"
                )
        try:
            shutil.copytree(source_real, destination, dirs_exist_ok=True)
        except OSError as error:
            raise orchestrate.RunStepError("failed_collect", str(error)) from error
        job = next((state for state in self._jobs.values() if state.run_id == run_id), None)
        if job is not None:
            self._delete_job(job.job_name)
            self._jobs.pop(job.job_name, None)
        return sorted(path for path in destination.rglob("*") if path.is_file())

    def start_load(
        self,
        run_id: str,
        key: orchestrate.RunKey,
        scenario: Mapping[str, object],
        run: Mapping[str, object],
    ) -> orchestrate.LoadJob:
        try:
            phases = self._phases(scenario)
            warmup_s = self._number(run.get("warmup_s"), "warmup_s")
            measure_s = self._number(run.get("measure_s"), "measure_s")
            cooldown_s = self._number(run.get("cooldown_s"), "cooldown_s")
            state = self._start_load_job(
                run_id,
                key,
                phases,
                warmup_s,
                warmup_s + measure_s,
                cooldown_s,
                self._envoy_targets(),
            )
            return orchestrate.LoadJob(
                state.job_name, state.pod_name, state.t0_observed_runner_mono
            )
        except orchestrate.RunStepError:
            raise
        except (
            BackendError,
            kube.KubectlError,
            OSError,
            ValueError,
            json.JSONDecodeError,
        ) as error:
            raise orchestrate.RunStepError("failed_start_load", str(error)) from error

    def wait_load(self, job: orchestrate.LoadJob) -> None:
        state = self._jobs.get(job.name)
        if state is None:
            raise orchestrate.RunStepError("failed_wait_load", f"unknown loadgen Job {job.name}")
        deadline = self._monotonic() + 86_400
        while self._monotonic() < deadline:
            try:
                value = self._json(
                    self.kubectl.run(
                        "-n",
                        NAMESPACE,
                        "get",
                        "job",
                        state.job_name,
                        "-o",
                        "json",
                        read_only=True,
                        timeout_s=10,
                    ),
                    f"Job {state.job_name}",
                )
            except (kube.KubectlError, BackendError, json.JSONDecodeError) as error:
                raise orchestrate.RunStepError("failed_wait_load", str(error)) from error
            conditions = self._items(self._get(value, "status", {}), "conditions")
            if self._has_condition(conditions, "Complete"):
                self._sleep(state.cooldown_s)
                return
            if self._has_condition(conditions, "Failed"):
                raise orchestrate.RunStepError(
                    "failed_wait_load",
                    f"loadgen Job {state.job_name} failed",
                    {"conditions": conditions},
                )
            self._sleep(1)
        raise orchestrate.RunStepError(
            "failed_wait_load", f"loadgen Job {state.job_name} exceeded its deadline"
        )
