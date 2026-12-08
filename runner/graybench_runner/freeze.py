"""Reproducibility snapshot creation for experiment specifications."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from graybench_runner import classes, groups, kube, spec

ROOT = Path(__file__).resolve().parents[2]
FROZEN_KINDS = frozenset({"realism", "calibration", "aa", "validation", "confirmatory", "c0", "ha"})


class FreezeError(RuntimeError):
    """The experiment could not be frozen safely."""


class KubectlReader(Protocol):
    def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str: ...


def _git(*args: str, repo_root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise FreezeError(f"git {' '.join(args)}: {error}") from None
    if result.returncode:
        raise FreezeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.strip()


def _repo_path(value: str, where: str, repo_root: Path) -> Path:
    path = Path(value)
    resolved = path.resolve() if path.is_absolute() else (repo_root / path).resolve()
    try:
        resolved.relative_to(repo_root.resolve())
    except ValueError:
        raise FreezeError(f"{where}: path must stay inside the repository") from None
    if not resolved.is_file():
        raise FreezeError(f"{where}: file does not exist: {resolved}")
    return resolved


def _file_record(path: Path, repo_root: Path) -> dict[str, str]:
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(repo_root.resolve())
    except ValueError:
        raise FreezeError(f"{path}: file must stay inside the repository") from None
    return {
        "path": relative.as_posix(),
        "sha256": hashlib.sha256(resolved.read_bytes()).hexdigest(),
    }


def _manifest_records(value: object, arm: str, repo_root: Path) -> dict[str, dict[str, str]]:
    if value is None:
        return {}
    if not isinstance(value, str) or not value.strip():
        raise FreezeError(f"arms.{arm}.manifests: expected a directory path or null")
    directory = (repo_root / value).resolve()
    try:
        directory.relative_to(repo_root.resolve())
    except ValueError:
        raise FreezeError(f"arms.{arm}.manifests: path must stay inside the repository") from None
    if not directory.is_dir():
        raise FreezeError(f"arms.{arm}.manifests: directory does not exist: {directory}")
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    if not files:
        raise FreezeError(f"arms.{arm}.manifests: directory contains no files")
    return {
        path.relative_to(repo_root.resolve()).as_posix(): _file_record(path, repo_root)
        for path in files
    }


def _image_digests(client: KubectlReader) -> dict[str, str]:
    try:
        payload = json.loads(
            client.run("get", "pods", "--all-namespaces", "-o", "json", read_only=True)
        )
    except (json.JSONDecodeError, kube.KubectlError) as error:
        raise FreezeError(f"cannot read cluster image IDs: {error}") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise FreezeError("kubectl get pods returned an invalid object")
    digests: dict[str, str] = {}
    for pod in payload["items"]:
        if not isinstance(pod, dict):
            raise FreezeError("kubectl get pods returned an invalid pod")
        metadata = pod.get("metadata")
        status = pod.get("status")
        if not isinstance(metadata, dict) or not isinstance(status, dict):
            continue
        namespace, name = metadata.get("namespace"), metadata.get("name")
        if not isinstance(namespace, str) or not isinstance(name, str):
            continue
        for field in ("containerStatuses", "initContainerStatuses", "ephemeralContainerStatuses"):
            statuses = status.get(field, [])
            if statuses is None:
                continue
            if not isinstance(statuses, list):
                raise FreezeError(f"pod {namespace}/{name}: invalid {field}")
            for container in statuses:
                if not isinstance(container, dict):
                    raise FreezeError(f"pod {namespace}/{name}: invalid {field} entry")
                container_name, image_id = container.get("name"), container.get("imageID")
                if isinstance(container_name, str) and isinstance(image_id, str) and image_id:
                    digests[f"{namespace}/{name}/{container_name}"] = image_id
    if not digests:
        raise FreezeError("cluster returned no container image IDs")
    return dict(sorted(digests.items()))


def _tool_versions(repo_root: Path) -> list[str]:
    try:
        result = subprocess.run(
            ["make", "tool-versions"],
            cwd=repo_root,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise FreezeError(f"make tool-versions: {error}") from None
    if result.returncode:
        raise FreezeError(f"make tool-versions: {result.stderr.strip()}")
    versions = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not versions:
        raise FreezeError("make tool-versions returned no versions")
    return versions


def _experiment_path(experiment_dir: str | Path, root: Path) -> Path:
    directory = Path(experiment_dir)
    directory = directory.resolve() if directory.is_absolute() else (root / directory).resolve()
    try:
        directory.relative_to(root)
    except ValueError:
        raise FreezeError("experiment path must stay inside the repository") from None
    if not directory.is_dir():
        raise FreezeError(f"experiment directory does not exist: {directory}")
    return directory


def _load_spec(directory: Path, root: Path) -> dict[str, object]:
    experiment_file = directory / "experiment.yaml"
    try:
        return spec.load(experiment_file, root / "experiments" / "SEED_REGISTRY.md")
    except (OSError, spec.ExperimentSpecError) as error:
        raise FreezeError(str(error)) from None


def experiment_dirty_tree(repo_root: Path, experiment_dir: Path) -> bool:
    """Check repository changes outside this experiment's generated files."""
    root = repo_root.resolve()
    directory = experiment_dir.resolve()
    try:
        relative = directory.relative_to(root).as_posix()
    except ValueError:
        raise FreezeError("experiment path must stay inside the repository") from None
    ignored_file = f"{relative}/FREEZE.json"
    ignored_directories = (f"{relative}/raw", f"{relative}/results")
    status = _git("status", "--porcelain=v1", "-z", "--untracked-files=all", repo_root=repo_root)
    entries = [entry for entry in status.split("\0") if entry]
    paths: list[str] = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) >= 3 and entry[2] == " ":
            status_code, path = entry[:2], entry[3:]
        else:
            status_code, path = "", entry
        paths.append(path)
        if "R" in status_code or "C" in status_code:
            if index < len(entries):
                paths.append(entries[index])
                index += 1

    def is_generated(path: str) -> bool:
        return path == ignored_file or any(
            path == directory or path.startswith(f"{directory}/")
            for directory in ignored_directories
        )

    return any(not is_generated(path) for path in paths)


def _build_snapshot(
    directory: Path,
    root: Path,
    parsed: dict[str, object],
    client: KubectlReader,
    *,
    allow_freeze_file_dirty: bool = False,
    now: datetime | None = None,
) -> dict[str, object]:
    experiment_file = directory / "experiment.yaml"
    kind = parsed["kind"]
    if not isinstance(kind, str):
        raise FreezeError("kind: invalid validated value")
    commit = _git("rev-parse", "HEAD", repo_root=root)
    dirty = experiment_dirty_tree(root, directory)
    if kind in FROZEN_KINDS and dirty and not allow_freeze_file_dirty:
        raise FreezeError(f"kind {kind!r} requires a clean git tree")

    prereg = None
    if "prereg" in parsed:
        prereg_path = _repo_path(str(parsed["prereg"]), "prereg", root)
        prereg = _file_record(prereg_path, root)
    analysis = parsed["analysis"]
    if not isinstance(analysis, dict):
        raise FreezeError("analysis: invalid validated value")
    analysis_script = _repo_path(str(analysis["script"]), "analysis.script", root)
    analysis_config = _repo_path(str(analysis["config"]), "analysis.config", root)
    classes_path = _repo_path(str(parsed["classes"]), "classes", root)
    try:
        class_hash = classes.table_hash(classes.load(classes_path))
    except (OSError, classes.ClassTableError) as error:
        raise FreezeError(f"classes: {error}") from None

    arms = parsed["arms"]
    if not isinstance(arms, dict):
        raise FreezeError("arms: invalid validated value")
    manifests = {
        arm: _manifest_records(config["manifests"], arm, root)
        for arm, config in arms.items()
        if isinstance(config, dict)
    }
    if len(manifests) != len(arms):
        raise FreezeError("arms: invalid validated value")

    files: dict[str, object] = {}
    if "groups" in parsed:  # P-M2.3b, D-064: the plan file must equal a fresh plan, byte for byte
        plan_path = directory / groups.PLAN_FILE
        expected = groups.plan_tsv(groups.plan_entries(parsed))
        try:
            actual = plan_path.read_text(encoding="utf-8")
        except OSError:
            actual = None
        if actual != expected:
            raise FreezeError(
                f"{plan_path}: missing or differs from the plan; run graybench run "
                f"{directory.relative_to(root).as_posix()} --dry-run and commit it"
            )
        files["plan"] = _file_record(plan_path, root)

    return {
        "experiment_id": parsed["id"],
        "git_commit": commit,
        "dirty": dirty,
        "files": {
            "experiment_yaml": _file_record(experiment_file, root),
            "prereg": prereg,
            "analysis_script": _file_record(analysis_script, root),
            "analysis_config": _file_record(analysis_config, root),
            "classes_yaml": _file_record(classes_path, root),
            "classes_table_sha256": class_hash,
            "arm_manifests": manifests,
            **files,
        },
        "image_digests": _image_digests(client),
        "tool_versions": _tool_versions(root),
        "frozen_at": (now or datetime.now(UTC))
        .astimezone(UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
    }


def freeze(
    experiment_dir: str | Path,
    *,
    repo_root: str | Path = ROOT,
    kubectl: KubectlReader | None = None,
    now: datetime | None = None,
) -> Path:
    """Write FREEZE.json after validating sources, clean-tree policy, tools and cluster images."""
    root = Path(repo_root).resolve()
    directory = _experiment_path(experiment_dir, root)
    parsed = _load_spec(directory, root)
    snapshot = _build_snapshot(directory, root, parsed, kubectl or kube.Kubectl(), now=now)
    freeze_path = directory / "FREEZE.json"
    try:
        freeze_path.write_text(
            json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    except OSError as error:
        raise FreezeError(f"{freeze_path}: could not write freeze file: {error}") from None
    return freeze_path


def _freeze_only_commit(
    recorded_commit: str, current_commit: str, freeze_path: Path, root: Path
) -> bool:
    if recorded_commit == current_commit:
        return True
    try:
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", recorded_commit, current_commit],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if ancestor.returncode:
        return False
    changed = _git("diff", "--name-only", recorded_commit, current_commit, repo_root=root)
    return set(changed.splitlines()) <= {freeze_path.relative_to(root).as_posix()}


def verify(
    experiment_dir: str | Path,
    *,
    repo_root: str | Path = ROOT,
    kubectl: KubectlReader | None = None,
) -> None:
    """Refuse frozen experiments when inputs, tools, images or source commits have changed."""
    root = Path(repo_root).resolve()
    directory = _experiment_path(experiment_dir, root)
    parsed = _load_spec(directory, root)
    if parsed["kind"] == "smoke":
        return
    freeze_path = directory / "FREEZE.json"
    try:
        recorded = json.loads(freeze_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise FreezeError(f"{freeze_path}: missing or invalid freeze file: {error}") from None
    if not isinstance(recorded, dict) or not isinstance(recorded.get("git_commit"), str):
        raise FreezeError(f"{freeze_path}: invalid freeze record")

    current = _build_snapshot(
        directory,
        root,
        parsed,
        kubectl or kube.Kubectl(),
        allow_freeze_file_dirty=True,
    )
    current_commit = current["git_commit"]
    if not isinstance(current_commit, str) or not _freeze_only_commit(
        recorded["git_commit"], current_commit, freeze_path, root
    ):
        raise FreezeError("git commit differs from FREEZE.json")
    current["git_commit"] = recorded["git_commit"]
    current.pop("frozen_at")
    expected = dict(recorded)
    expected.pop("frozen_at", None)
    if current != expected:
        changed = sorted(
            key for key in current.keys() | expected.keys() if current.get(key) != expected.get(key)
        )
        raise FreezeError(f"frozen inputs differ from FREEZE.json: {', '.join(changed)}")
