"""Deterministic, resumable experiment orchestration."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from graybench_runner import freeze


class OrchestrationError(RuntimeError):
    """The experiment plan or its persistent run state is invalid."""


class RunStepError(RuntimeError):
    """A run failed at a named orchestration step."""

    def __init__(self, status: str, message: str) -> None:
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


@dataclass(frozen=True)
class RunKey:
    scenario: str
    arm: str
    seed: int


@dataclass(frozen=True)
class RunResult:
    key: RunKey
    run_id: str
    status: str
    failure_reason: str | None


@dataclass(frozen=True)
class StateEntry:
    status: str
    attempts: int


class Backend(Protocol):
    def run_metadata(self) -> Mapping[str, object]: ...

    def baseline_check(self) -> None: ...

    def apply_arm(self, name: str, config: Mapping[str, object]) -> None: ...

    def configure_run(self, run_id: str, feedback_mode: str) -> None: ...

    def start_load(
        self, run_id: str, key: RunKey, scenario: Mapping[str, object], run: Mapping[str, object]
    ) -> object: ...

    def start_fault(self, run_id: str, fault: Mapping[str, object]) -> None: ...

    def stop_fault(self, run_id: str, fault: Mapping[str, object]) -> None: ...

    def wait_load(self, job: object) -> None: ...

    def collect(self, run_id: str, destination: Path) -> list[Path]: ...

    def rollback(self, baseline: Mapping[str, object]) -> None: ...

    def cancel_load(self, job: object) -> None: ...


def plan(experiment: Mapping[str, object]) -> tuple[RunKey, ...]:
    """Expand scenarios × arms × seeds in their declared mapping/list order."""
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
    run_dir = experiment_dir / "raw" / run_id
    run_json = run_dir / "run.json"
    started_at = now().astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    metadata = backend.run_metadata()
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
    ):
        raise OrchestrationError("backend returned invalid run metadata")
    record: dict[str, object] = {
        "experiment_id": experiment_id,
        "run_id": run_id,
        "phase": experiment.get("kind"),
        "scenario": key.scenario,
        "arm": key.arm,
        "seed": key.seed,
        "git_commit": git_commit,
        "image_digests": image_digests,
        "classes_hash": classes_hash,
        "start": started_at,
        "end": None,
        "status": "running",
        "failure_reason": None,
    }
    _write_run(run_json, record)
    failure: str | None = None
    status = "ok"
    job: object | None = None
    load_waited = False
    collection_attempted = False
    interrupted = False
    collected: list[Path] = []
    try:
        backend.baseline_check()
        backend.apply_arm(key.arm, arm_config)
        backend.configure_run(run_id, "log")
        job = backend.start_load(run_id, key, scenario, run_config)
        load_started = monotonic()
        for fault in faults:
            if not isinstance(fault, dict):
                raise OrchestrationError(f"scenario {key.scenario!r} contains invalid fault")
            start_s, duration_s = fault.get("start_s"), fault.get("duration_s")
            if not isinstance(start_s, (int, float)) or not isinstance(duration_s, (int, float)):
                raise OrchestrationError(f"scenario {key.scenario!r} contains invalid fault timing")
            sleep(max(0.0, float(start_s) - (monotonic() - load_started)))
            backend.start_fault(run_id, fault)
            sleep(float(duration_s))
            backend.stop_fault(run_id, fault)
        load_waited = True
        backend.wait_load(job)
        collection_attempted = True
        collected = backend.collect(run_id, run_dir)
    except KeyboardInterrupt:
        status = "interrupted"
        failure = "KeyboardInterrupt"
        interrupted = True
    except RunStepError as error:
        status = error.status
        failure = str(error) or type(error).__name__
    except Exception as error:
        status = "failed_execution"
        failure = str(error) or type(error).__name__
    finally:
        cleanup_errors: list[str] = []
        for fault in faults:
            if isinstance(fault, dict):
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
            backend.rollback(arms["baseline"] if isinstance(arms.get("baseline"), dict) else {})
        except Exception as error:
            cleanup_errors.append(f"rollback: {error}")
        if cleanup_errors:
            cleanup = "; ".join(cleanup_errors)
            failure = f"{failure}; {cleanup}" if failure else cleanup
            if status == "ok":
                status = "failed_cleanup"

    ended_at = now().astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    record["end"] = ended_at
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
    return RunResult(key, run_id, status, failure)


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
                "status": result.status,
                "failure_reason": result.failure_reason,
            },
        )
        state[key] = StateEntry(result.status, attempt)
        results.append(result)
        if result.status == "interrupted":
            break
    return tuple(results)
