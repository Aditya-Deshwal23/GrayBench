"""Deterministic, resumable experiment orchestration."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from graybench_runner import collect, freeze, groups


class OrchestrationError(RuntimeError):
    """The experiment plan or its persistent run state is invalid."""


class RunStepError(RuntimeError):
    """A run failed at a named orchestration step."""

    def __init__(
        self, status: str, message: str, details: Mapping[str, object] | None = None
    ) -> None:
        super().__init__(message)
        if not (
            status.startswith("failed_")
            or status
            in {
                "rejected_baseline",
                "failed_run_switch",
                "fault_misaligned",
            }
        ):
            raise ValueError(f"invalid run failure status {status!r}")
        self.status = status
        self.details = details or {}


@dataclass(frozen=True)
class RunKey:
    scenario: str
    arm: str
    seed: int


@dataclass(frozen=True)
class RunResult:
    key: RunKey
    run_id: str
    idle_run_id: str
    status: str
    failure_reason: str | None


@dataclass(frozen=True)
class LoadJob:
    name: str
    pod_name: str
    t0_observed_runner_mono: float


@dataclass(frozen=True)
class FaultAck:
    runner_mono: float
    runner_wall: datetime
    response: object


@dataclass(frozen=True)
class StateEntry:
    status: str
    attempts: int


class Backend(Protocol):
    def run_metadata(self) -> Mapping[str, object]: ...

    def baseline_check(self, idle_run_id: str, key: RunKey) -> Mapping[str, object]: ...

    def apply_arm(self, name: str, config: Mapping[str, object]) -> None: ...

    def configure_run(self, run_id: str, feedback_mode: str) -> Mapping[str, object]: ...

    def start_load(
        self, run_id: str, key: RunKey, scenario: Mapping[str, object], run: Mapping[str, object]
    ) -> LoadJob: ...

    def start_fault(self, run_id: str, fault: Mapping[str, object]) -> FaultAck: ...

    def stop_fault(self, run_id: str, fault: Mapping[str, object]) -> FaultAck: ...

    def wait_load(self, job: LoadJob) -> None: ...

    def collect(self, run_id: str, destination: Path) -> list[Path]: ...

    def rollback(
        self, idle_run_id: str, baseline: Mapping[str, object]
    ) -> Mapping[str, object]: ...

    def cancel_load(self, job: LoadJob) -> None: ...


def _wall_timestamp(value: datetime) -> dict[str, str]:
    return {
        "value": value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "clock": "runner_wall",
    }


def fault_schedule_offsets(fault: Mapping[str, object]) -> tuple[float, float]:
    """Return start/stop offsets in runner monotonic seconds from the observed loadgen event."""
    start_s, duration_s = fault.get("start_s"), fault.get("duration_s")
    lead_s, lag_s = fault.get("lead_s", 0.0), fault.get("lag_s", 0.0)

    def seconds(value: object) -> float:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise OrchestrationError("fault timing must use finite numeric seconds")
        return float(value)

    start, duration, lead, lag = map(seconds, (start_s, duration_s, lead_s, lag_s))
    return start - lead, start + duration + lag


def plan(experiment: Mapping[str, object]) -> tuple[RunKey, ...]:
    """Expand scenarios × arms × seeds in their declared mapping/list order; with seed groups
    (P-M2.3b, D-064) the groups' ordered plan (graybench_runner.groups.plan_entries)."""
    if "groups" in experiment:
        arms_ = experiment.get("arms")
        if not isinstance(arms_, dict) or not isinstance(arms_.get("baseline"), dict):
            raise OrchestrationError("experiment must include the baseline arm")
        return tuple(RunKey(e.scenario, e.arm, e.seed) for e in groups.plan_entries(experiment))
    scenarios, arms, seed_spec = (
        experiment.get("scenarios"),
        experiment.get("arms"),
        experiment.get("seeds"),
    )
    if (
        not isinstance(scenarios, dict)
        or not isinstance(arms, dict)
        or not isinstance(seed_spec, dict)
    ):
        raise OrchestrationError("validated experiment is missing scenarios, arms or seeds")
    if not isinstance(arms.get("baseline"), dict):
        raise OrchestrationError("experiment must include the baseline arm")
    values = seed_spec.get("list")
    if not isinstance(values, list) or not all(type(seed) is int for seed in values):
        raise OrchestrationError("validated experiment has an invalid seed list")
    return tuple(
        RunKey(scenario, arm, seed) for scenario in scenarios for arm in arms for seed in values
    )


def parse_only(value: str) -> RunKey:
    parts = value.split("/")
    if len(parts) != 3 or not all(parts[:2]):
        raise OrchestrationError("--only must be scenario/arm/seed")
    if not re.fullmatch(r"[0-9]+", parts[2]):
        raise OrchestrationError("--only seed must be a non-negative integer") from None
    seed = int(parts[2], 10)
    if seed < 0:
        raise OrchestrationError("--only seed must be a non-negative integer")
    return RunKey(parts[0], parts[1], seed)


def _run_id(experiment_id: str, key: RunKey, attempt: int) -> str:
    source = f"{experiment_id}/{key.scenario}/{key.arm}/{key.seed}"
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", source).strip("-._").lower()
    suffix = hashlib.sha256(source.encode("utf-8")).hexdigest()[:8]
    return f"{slug[:35].rstrip('-._')}-{suffix}-a{attempt}"


def _read_state(path: Path) -> dict[RunKey, StateEntry]:
    latest: dict[RunKey, StateEntry] = {}
    if not path.exists():
        return latest
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise OrchestrationError(f"{path}: {error}") from None
    for line_number, line in enumerate(lines, start=1):
        try:
            row = json.loads(line)
            key = RunKey(str(row["scenario"]), str(row["arm"]), int(row["seed"]))
            status = row["status"]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            raise OrchestrationError(f"{path}:{line_number}: invalid state entry") from None
        if not isinstance(status, str) or not (
            status
            in {
                "ok",
                "rejected_baseline",
                "failed_run_switch",
                "fault_misaligned",
                "interrupted",
            }
            or status.startswith("failed_")
        ):
            raise OrchestrationError(f"{path}:{line_number}: invalid status {status!r}")
        prior = latest.get(key)
        latest[key] = StateEntry(status, 1 if prior is None else prior.attempts + 1)
    return latest


def _append_jsonl(path: Path, row: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    except OSError as error:
        raise OrchestrationError(f"{path}: could not append state: {error}") from None


def _write_run(path: Path, record: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as error:
        raise OrchestrationError(f"{path}: could not write run metadata: {error}") from None


def _update_manifest(experiment_dir: Path, run_dir: Path, files: list[Path]) -> None:
    manifest_path = experiment_dir / "raw" / "manifest.json"
    try:
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        )
    except (OSError, json.JSONDecodeError) as error:
        raise OrchestrationError(f"{manifest_path}: invalid manifest: {error}") from None
    if not isinstance(manifest, dict):
        raise OrchestrationError(f"{manifest_path}: expected a JSON object")
    updates: dict[str, dict[str, int | str]] = {}
    for path in files:
        try:
            relative = path.resolve().relative_to(experiment_dir.resolve()).as_posix()
            path.resolve().relative_to(run_dir.resolve())
            content = path.read_bytes()
        except (OSError, ValueError) as error:
            raise OrchestrationError(
                f"{path}: collected file is outside the run directory: {error}"
            ) from None
        updates[relative] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    for name, value in updates.items():
        if name in manifest and manifest[name] != value:
            raise OrchestrationError(f"{manifest_path}: refusing to replace existing entry {name}")
        manifest[name] = value
    try:
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    except OSError as error:
        raise OrchestrationError(f"{manifest_path}: could not write manifest: {error}") from None


def _execute(
    experiment: Mapping[str, object],
    key: RunKey,
    experiment_dir: Path,
    backend: Backend,
    *,
    attempt: int,
    now: Callable[[], datetime],
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> RunResult:
    experiment_id = experiment.get("id")
    scenarios, arms, run_config = (
        experiment.get("scenarios"),
        experiment.get("arms"),
        experiment.get("run"),
    )
    if (
        not isinstance(experiment_id, str)
        or not isinstance(scenarios, dict)
        or not isinstance(arms, dict)
        or not isinstance(run_config, dict)
    ):
        raise OrchestrationError("validated experiment has invalid run configuration")
    scenario, arm_config = scenarios.get(key.scenario), arms.get(key.arm)
    if not isinstance(scenario, dict) or not isinstance(arm_config, dict):
        raise OrchestrationError(f"plan references unknown scenario or arm: {key}")
    load = scenario.get("load")
    faults = scenario.get("faults")
    if not isinstance(load, dict) or not isinstance(faults, list):
        raise OrchestrationError(f"scenario {key.scenario!r} is invalid")

    run_id = _run_id(experiment_id, key, attempt)
    idle_id = f"idle-{run_id}"
    run_dir = experiment_dir / "raw" / run_id
    run_json = run_dir / "run.json"
    started_at = _wall_timestamp(now())
    fault_alignment: list[dict[str, object]] = []
    record: dict[str, object] = {
        "experiment_id": experiment_id,
        "run_id": run_id,
        "idle_run_id": idle_id,
        "phase": experiment.get("kind"),
        "scenario": key.scenario,
        "arm": key.arm,
        "seed": key.seed,
        "git_commit": None,
        "dirty": None,
        "host": None,
        "image_digests": {},
        "classes_hash": None,
        "clock_domains": {
            "runner_wall": "UTC wall clock; metadata only",
            "runner_mono": "runner process monotonic clock",
            "loadgen_mono_us": "loadgen process monotonic microseconds",
            "pod_mono_us": "svc pod monotonic microseconds",
        },
        "start": started_at,
        "end": None,
        "status": "running",
        "failure_reason": None,
        "feedback_mode": None,
        "baseline_checks": [],
        "fault_alignment": fault_alignment,
        "run_switch_checks": {},
        "rollback": {},
        "files": [],
    }
    _write_run(run_json, record)
    failure: str | None = None
    status = "ok"
    job: LoadJob | None = None
    load_waited = False
    collection_attempted = False
    interrupted = False
    active_faults: list[Mapping[str, object]] = []
    collected: list[Path] = []
    baseline_results: Mapping[str, object] = {}
    try:
        try:
            metadata = backend.run_metadata()
        except Exception as error:
            raise RunStepError(
                "failed_metadata", f"could not collect run metadata: {error}"
            ) from error
        git_commit, classes_hash, image_digests = (
            metadata.get("git_commit"),
            metadata.get("classes_hash"),
            metadata.get("image_digests"),
        )
        if (
            not isinstance(git_commit, str)
            or not git_commit
            or not isinstance(classes_hash, str)
            or not classes_hash
            or not isinstance(image_digests, dict)
            or not isinstance(metadata.get("host"), dict)
            or not isinstance(metadata.get("dirty"), bool)
        ):
            raise RunStepError("failed_metadata", "backend returned invalid run metadata")
        record.update(
            {
                "git_commit": git_commit,
                "dirty": metadata["dirty"],
                "host": metadata["host"],
                "image_digests": image_digests,
                "classes_hash": classes_hash,
            }
        )
        _write_run(run_json, record)
        baseline_results = backend.baseline_check(idle_id, key)
        record["baseline_checks"] = baseline_results
        feedback_mode = baseline_results.get("feedback_mode")
        if not isinstance(feedback_mode, str) or not feedback_mode:
            raise RunStepError("failed_baseline_metadata", "baseline did not report feedback mode")
        record["feedback_mode"] = feedback_mode
        backend.apply_arm(key.arm, arm_config)
        record["run_switch_checks"] = backend.configure_run(run_id, feedback_mode)
        job = backend.start_load(run_id, key, scenario, run_config)
        t0_obs = job.t0_observed_runner_mono
        record["t0_source"] = "schedule_ready_log_observed"
        record["t0_obs"] = {"value": t0_obs, "clock": "runner_mono"}
        record["t0_note"] = (
            "Fault onset on the loadgen clock is later than scheduled by an unmeasured delay d; "
            "the true loadgen T0 precedes t0_obs by d >= 0."
        )
        for fault in faults:
            if not isinstance(fault, dict):
                raise OrchestrationError(f"scenario {key.scenario!r} contains invalid fault")
            start_offset_s, stop_offset_s = fault_schedule_offsets(fault)
            scheduled_start = t0_obs + start_offset_s
            scheduled_stop = t0_obs + stop_offset_s
            sleep(max(0.0, scheduled_start - monotonic()))
            active_faults.append(fault)
            start_ack = backend.start_fault(run_id, fault)
            sleep(max(0.0, scheduled_stop - monotonic()))
            stop_ack = backend.stop_fault(run_id, fault)
            active_faults.pop()
            start_error_ms = (start_ack.runner_mono - scheduled_start) * 1000
            stop_error_ms = (stop_ack.runner_mono - scheduled_stop) * 1000
            alignment = {
                "fault": fault.get("fault"),
                "scheduled_start": {"value": scheduled_start, "clock": "runner_mono"},
                "ack_start": {"value": start_ack.runner_mono, "clock": "runner_mono"},
                "actual_start_wall": _wall_timestamp(start_ack.runner_wall),
                "start_alignment_error_ms": start_error_ms,
                "faultd_start_evidence": {
                    "clock": "faultd_opaque",
                    "response": start_ack.response,
                },
                "scheduled_stop": {"value": scheduled_stop, "clock": "runner_mono"},
                "ack_stop": {"value": stop_ack.runner_mono, "clock": "runner_mono"},
                "actual_stop_wall": _wall_timestamp(stop_ack.runner_wall),
                "stop_alignment_error_ms": stop_error_ms,
                "faultd_stop_evidence": {
                    "clock": "faultd_opaque",
                    "response": stop_ack.response,
                },
                "lead_s": fault.get("lead_s", 0.0),
                "lag_s": fault.get("lag_s", 0.0),
            }
            fault_alignment.append(alignment)
            if max(abs(start_error_ms), abs(stop_error_ms)) > 250:
                raise RunStepError(
                    "fault_misaligned",
                    f"{fault.get('fault')} acknowledgment exceeded 250 ms alignment tolerance",
                )
        load_waited = True
        backend.wait_load(job)
        collection_attempted = True
        collected = backend.collect(run_id, run_dir)
        try:
            collected.extend(collect.process_run(run_dir, record, experiment))
        except collect.CollectionError as error:
            raise RunStepError("failed_collect", str(error)) from error
    except KeyboardInterrupt:
        status = "interrupted"
        failure = "KeyboardInterrupt"
        interrupted = True
    except RunStepError as error:
        status = error.status
        failure = str(error) or type(error).__name__
        record["step_failure_details"] = error.details
        if error.status in {"rejected_baseline", "failed_baseline_check"}:
            attempts = error.details.get("attempts")
            if isinstance(attempts, list):
                record["baseline_checks"] = {"status": "failed", "attempts": attempts}
    except Exception as error:
        status = "failed_execution"
        failure = str(error) or type(error).__name__
    finally:
        cleanup_errors: list[str] = []
        for fault in reversed(active_faults):
            try:
                backend.stop_fault(run_id, fault)
            except Exception as error:
                cleanup_errors.append(f"stop fault: {error}")
        if job is not None and interrupted:
            try:
                backend.cancel_load(job)
            except Exception as error:
                cleanup_errors.append(f"cancel load: {error}")
        if job is not None and not load_waited and not interrupted:
            load_waited = True
            try:
                backend.wait_load(job)
            except Exception as error:
                cleanup_errors.append(f"wait load: {error}")
        if job is not None and not collection_attempted:
            collection_attempted = True
            try:
                collected = backend.collect(run_id, run_dir)
            except Exception as error:
                cleanup_errors.append(f"collect: {error}")
        try:
            record["rollback"] = backend.rollback(idle_id, baseline_results)
        except Exception as error:
            cleanup_errors.append(f"rollback: {error}")
            if isinstance(error, RunStepError):
                record["rollback"] = {"status": error.status, "details": error.details}
        if cleanup_errors:
            cleanup = "; ".join(cleanup_errors)
            failure = f"{failure}; {cleanup}" if failure else cleanup
            if status == "ok":
                status = "failed_cleanup"

    record["end"] = _wall_timestamp(now())
    record["status"] = status
    record["failure_reason"] = failure
    try:
        record["files"] = [
            path.resolve().relative_to(run_dir.resolve()).as_posix() for path in collected
        ]
    except ValueError as error:
        failure = f"{failure}; invalid collected file: {error}" if failure else str(error)
        status = "failed_manifest"
        record["status"] = status
        record["failure_reason"] = failure
    try:
        _write_run(run_json, record)
        _update_manifest(experiment_dir, run_dir, [run_json, *collected])
    except Exception as error:
        failure = f"{failure}; finalization: {error}" if failure else f"finalization: {error}"
        status = "failed_manifest"
        record["status"] = status
        record["failure_reason"] = failure
        _write_run(run_json, record)
    return RunResult(key, run_id, idle_id, status, failure)


def run(
    experiment: Mapping[str, object],
    experiment_dir: str | Path,
    backend: Backend,
    *,
    dry_run: bool = False,
    only: RunKey | None = None,
    retry_failed: bool = False,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[RunKey, ...] | tuple[RunResult, ...]:
    """Execute the deterministic plan, skipping completed keys and retaining failed attempts."""
    planned = plan(experiment)
    if only is not None:
        planned = tuple(key for key in planned if key == only)
        if not planned:
            raise OrchestrationError(f"--only does not match the plan: {only}")
    if dry_run:
        return planned
    if "groups" in experiment:
        raise OrchestrationError(
            "experiments with seed groups run only as --dry-run until P-M2.3c implements "
            "segments, idle_s and noise-void repeats (D-064)"
        )
    directory = Path(experiment_dir).resolve()
    if experiment.get("kind") != "smoke":
        freeze.verify(directory)
    state_path = directory / "raw" / "state.jsonl"
    state = _read_state(state_path)
    results: list[RunResult] = []
    arms = experiment.get("arms")
    if not isinstance(arms, dict):
        raise OrchestrationError("validated experiment has invalid arms")
    for key in planned:
        prior = state.get(key)
        if prior is not None and prior.status == "ok":
            continue
        if prior is not None and not retry_failed:
            raise OrchestrationError(
                f"previous attempt for {key} ended with {prior.status}; pass --retry-failed"
            )
        attempt = 1 if prior is None else prior.attempts + 1
        while (directory / "raw" / _run_id(str(experiment["id"]), key, attempt)).exists():
            attempt += 1
        result = _execute(
            experiment,
            key,
            directory,
            backend,
            attempt=attempt,
            now=now,
            monotonic=monotonic,
            sleep=sleep,
        )
        _append_jsonl(
            state_path,
            {
                "scenario": key.scenario,
                "arm": key.arm,
                "seed": key.seed,
                "run_id": result.run_id,
                "idle_run_id": result.idle_run_id,
                "status": result.status,
                "failure_reason": result.failure_reason,
            },
        )
        state[key] = StateEntry(result.status, attempt)
        results.append(result)
        if result.status == "interrupted":
            break
    return tuple(results)
