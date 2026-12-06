"""Read-only git queries with timeouts (no network, no optional locks, allow-listed subcommands)."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

# The only git subcommands the console may run; none of them writes or talks to a remote.
READ_ONLY = frozenset({"rev-parse", "log", "status", "rev-list", "show"})


class GitUnavailable(RuntimeError):
    """git failed, timed out or is not installed."""


def run_git(root: Path, args: list[str], timeout_s: float) -> bytes:
    if not args or args[0] not in READ_ONLY:
        raise ValueError(f"git subcommand not allowed: {args[:1]}")
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    try:
        completed = subprocess.run(
            ["git", "--no-optional-locks", *args],
            cwd=root,
            capture_output=True,
            timeout=timeout_s,
            check=False,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitUnavailable(f"git {args[0]}: {type(error).__name__}") from None
    if completed.returncode != 0:
        raise GitUnavailable(f"git {args[0]} exited {completed.returncode}")
    return completed.stdout


@dataclass(frozen=True)
class HeadInfo:
    sha: str
    subject: str
    committed_at: str


@dataclass(frozen=True)
class RepoInfo:
    branch: str | None
    head: HeadInfo | None
    dirty_paths: int | None
    origin_sha: str | None
    fetched_at: datetime | None
    ahead: int | None
    behind: int | None
    problems: tuple[str, ...]


def repo_info(root: Path, timeout_s: float) -> RepoInfo:
    problems: list[str] = []

    def text(args: list[str]) -> str | None:
        try:
            return run_git(root, args, timeout_s).decode("utf-8", "replace").strip()
        except GitUnavailable as error:
            problems.append(str(error))
            return None

    branch = text(["rev-parse", "--abbrev-ref", "HEAD"])
    head: HeadInfo | None = None
    raw = text(["log", "-1", "--format=%H%x1f%s%x1f%cI"])
    if raw:
        parts = raw.split("\x1f")
        if len(parts) == 3:
            head = HeadInfo(parts[0], parts[1], parts[2])
    status = text(["status", "--porcelain"])
    dirty = None if status is None else len([ln for ln in status.splitlines() if ln.strip()])
    origin = text(["rev-parse", "--verify", "--quiet", "refs/remotes/origin/main"])
    ahead = behind = None
    if origin:
        counts = text(["rev-list", "--left-right", "--count", "refs/remotes/origin/main...HEAD"])
        if counts and len(counts.split()) == 2:
            behind, ahead = (int(x) for x in counts.split())
    fetched_at = None
    fetch_head = root / ".git" / "FETCH_HEAD"
    try:
        fetched_at = datetime.fromtimestamp(fetch_head.stat().st_mtime, UTC)
    except OSError:
        problems.append(".git/FETCH_HEAD not readable (no fetch recorded)")
    return RepoInfo(branch, head, dirty, origin or None, fetched_at, ahead, behind, tuple(problems))


def show_file(root: Path, commit: str, rel: str, timeout_s: float) -> bytes | None:
    """The bytes of ``rel`` at ``commit`` (read-only), or None when unavailable."""
    if not commit or any(c not in "0123456789abcdef" for c in commit):
        return None
    try:
        return run_git(root, ["show", f"{commit}:{rel}"], timeout_s)
    except GitUnavailable:
        return None
