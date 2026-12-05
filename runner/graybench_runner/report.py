"""Render a report using only recorded run and collection files."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from graybench_runner import spec

ROOT = Path(__file__).resolve().parents[2]
_LOCAL_PATH = re.compile(r"(?<![\w:/])/(?:Users|Volumes|home|tmp|var|private|opt|root)/[^\s,;:]+")


class ReportError(ValueError):
    """Experiment report inputs are missing or invalid."""


def _read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ReportError(f"{path}: {error}") from None
    if not isinstance(value, dict):
        raise ReportError(f"{path}: expected a JSON object")
    return value


def _state_rows(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise ReportError(f"{path}: {error}") from None
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(lines, start=1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ReportError(f"{path}:{line_number}: {error}") from None
        if not isinstance(row, dict):
            raise ReportError(f"{path}:{line_number}: expected a JSON object")
        rows.append(row)
    return rows


def _host_label(run: dict[str, Any]) -> str:
    host = run.get("host")
    if host is None:
        return "Unavailable (run metadata collection failed)"
    if not isinstance(host, dict):
        raise ReportError("run.json is missing host metadata")
    label, os_name = host.get("label"), host.get("os")
    if not isinstance(label, str) or not isinstance(os_name, str):
        raise ReportError("run.json host label or OS is invalid")
    if os_name == "Darwin":
        return "development host (D-042) — not a measured result"
    return label


def _failure_reason(value: object) -> str:
    reason = str(value).replace(str(ROOT), ".")
    return _LOCAL_PATH.sub("<local-path>", reason)


def _repo_file(value: object, field: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ReportError(f"experiment {field} path is invalid")
    candidate = Path(value)
    resolved = candidate.resolve() if candidate.is_absolute() else (ROOT / candidate).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError:
        raise ReportError(f"experiment {field} must stay inside the repository") from None
    if not resolved.is_file():
        raise ReportError(f"experiment {field} file does not exist: {resolved}")
    return resolved


def _run_analysis(
    experiment_dir: Path,
    state: dict[str, Any],
    parsed: dict[str, object],
    results_dir: Path,
) -> list[str]:
    run_id = state.get("run_id")
    if not isinstance(run_id, str) or not run_id or Path(run_id).name != run_id:
        raise ReportError("state entry has an unsafe run_id")
    run_dir = experiment_dir / "raw" / run_id
    kind = parsed.get("kind")
    requests_name = "requests.jsonl.gz" if kind == "smoke" else "b0-requests.csv"
    requests_path = run_dir / requests_name
    if not requests_path.is_file():
        return ["", "Analysis script: unavailable (request data was not collected)."]
    analysis = parsed.get("analysis")
    if not isinstance(analysis, dict):
        raise ReportError("experiment analysis configuration is invalid")
    script = _repo_file(analysis.get("script"), "analysis.script")
    config = _repo_file(analysis.get("config"), "analysis.config")
    output = results_dir / "analysis" / f"{run_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(script),
        "--config",
        str(config),
        "--requests",
        str(requests_path),
        "--out",
        str(output),
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReportError(f"analysis script could not run for {run_id}: {error}") from None
    if completed.returncode:
        raise ReportError(
            f"analysis script failed for {run_id} (exit {completed.returncode}): "
            f"{completed.stderr.strip()}"
        )
    result = _read_object(output)
    return [
        "",
        "### Analysis script output",
        "",
        f"- Script: `{script.relative_to(ROOT).as_posix()}`",
        f"- Output: `{output.relative_to(experiment_dir).as_posix()}`",
        "",
        "```json",
        json.dumps(result, indent=2, sort_keys=True),
        "```",
    ]


def _run_section(
    experiment_dir: Path,
    state: dict[str, Any],
    parsed: dict[str, object],
    results_dir: Path,
) -> list[str]:
    run_id = state.get("run_id")
    if not isinstance(run_id, str) or not run_id or Path(run_id).name != run_id:
        raise ReportError("state entry has an unsafe run_id")
    directory = experiment_dir / "raw" / run_id
    run = _read_object(directory / "run.json")
    if run.get("run_id") != run_id:
        raise ReportError(f"{run_id}: run.json run_id does not match state.jsonl")
    host = _host_label(run)
    status = state.get("status")
    if not isinstance(status, str):
        raise ReportError(f"{run_id}: state status is invalid")
    scenario, arm, seed = run.get("scenario"), run.get("arm"), run.get("seed")
    lines = [
        f"## {run_id}",
        "",
        f"- Status: `{status}`",
        f"- Scenario: `{scenario}`",
        f"- Arm: `{arm}`",
        f"- Seed: `{seed}`",
        f"- Host: {host}",
    ]
    reason = run.get("failure_reason")
    if reason:
        lines.extend(("", f"- Failure: {_failure_reason(reason)}"))
    summary_path = directory / "summary.json"
    if not summary_path.exists():
        return lines + ["", "Collection summary: unavailable."]
    summary = _read_object(summary_path)
    lines.extend(
        [
            "",
            "### Loadgen summary",
            "",
            f"- Complete: `{summary.get('complete')}`",
            f"- Records: {summary.get('records')}",
            f"- Non-2xx: {summary.get('non_2xx')}",
            f"- Client-overload drops: {summary.get('dropped_client_overload')}",
        ]
    )
    classes = summary.get("counts_by_class")
    if not isinstance(classes, dict):
        raise ReportError(f"{summary_path}: counts_by_class is invalid")
    lines.extend(
        (
            "",
            "| Class | Records | Non-2xx | Dropped | p50 latency (us) | p99 latency (us) |",
            "|---|---:|---:|---:|---:|---:|",
        )
    )
    for class_name, value in classes.items():
        if not isinstance(value, dict):
            raise ReportError(f"{summary_path}: invalid summary for class {class_name}")
        lines.append(
            f"| {class_name} | {value.get('records')} | {value.get('non_2xx')} | "
            f"{value.get('dropped')} | {value.get('p50_latency_us_2xx')} | "
            f"{value.get('p99_latency_us_2xx')} |"
        )
    lines.extend(_run_analysis(experiment_dir, state, parsed, results_dir))
    return lines


def generate(experiment_dir: str | Path) -> Path:
    """Write results/report.md from the experiment's append-only state and run files."""
    directory = Path(experiment_dir).resolve()
    experiment_file = directory / "experiment.yaml"
    if not experiment_file.is_file():
        raise ReportError(f"{experiment_file}: experiment spec does not exist")
    try:
        parsed = spec.load(experiment_file, ROOT / "experiments" / "SEED_REGISTRY.md")
    except (OSError, spec.ExperimentSpecError) as error:
        raise ReportError(f"{experiment_file}: {error}") from None
    state_path = directory / "raw" / "state.jsonl"
    state = _state_rows(state_path)
    title = directory.name
    output = directory / "results" / "report.md"
    lines = [
        f"# Experiment report: {title}",
        "",
        "Numbers below are copied from per-run files; no aggregate measurements are inferred.",
        "",
    ]
    for row in state:
        lines.extend(_run_section(directory, row, parsed, output.parent))
        lines.append("")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    except OSError as error:
        raise ReportError(f"{output}: could not write report: {error}") from None
    return output
