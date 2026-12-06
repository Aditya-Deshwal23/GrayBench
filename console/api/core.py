"""Settings, clocks, redaction and cached read-only file access for the console API.

Nothing here writes a file, runs an experiment or touches the cluster. Files are read through
``FileStore``, whose cache is keyed on (mtime_ns, size); live sources use ``TTLCache``. Every path
handed to a response is repository-relative (D-045 (4)).
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from console.api.models import Evidence, EvidenceInfo, LineRef, Source, TimeStamp

T = TypeVar("T")

ROOT = Path(__file__).resolve().parents[2]

# Brief section F5 vocabulary plus the D-042 development-host level used by the Status log (M2.1).
EVIDENCE_LEVELS: tuple[Evidence, ...] = (
    "SRC",
    "UNIT",
    "SIM",
    "SEP",
    "PROXY",
    "K8S",
    "K8S-dev",
    "RFAULT",
    "CUST",
    "PROD",
)
DEV_HOST_TOOLTIP = "Real testbed — development host (D-042), not a measured result"
_LABELS: dict[str, tuple[str, str]] = {
    "SRC": ("Record", "Source or documentation inspected (SRC)"),
    "UNIT": ("Record", "Unit- or property-tested (UNIT)"),
    "SIM": ("Simulator", "Simulator-tested (SIM); never a real-system result"),
    "K8S": ("Real testbed", "Kubernetes-tested (K8S)"),
    "K8S-dev": ("Real testbed · dev host", DEV_HOST_TOOLTIP),
}


def evidence_info(level: Evidence) -> EvidenceInfo:
    """Pill text and tooltip for an evidence level (ui-context Amendment 2026-12-06-UI-A1)."""
    label, tooltip = _LABELS.get(level, (level, level))
    return EvidenceInfo(level=level, label=label, tooltip=tooltip)


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Defaults are the only production values; tests pass a tmp root."""

    root: Path = ROOT
    kube_context: str = "kind-graybench"
    # GrayBench and Envoy Gateway namespaces (deploy/testbed/00-namespace.yaml; the EG Helm chart).
    namespaces: tuple[str, ...] = ("graybench", "envoy-gateway-system")
    kubectl_request_timeout_s: int = 3
    kubectl_process_timeout_s: float = 5.0
    git_timeout_s: float = 3.0
    testbed_ttl_s: float = 5.0
    current_run_ttl_s: float = 1.0
    sse_heartbeat_s: float = 2.0
    sse_poll_s: float = 1.0
    sse_buffer_size: int = 512
    # Tests only: end a stream after this many events (None = never; production value).
    sse_max_events: int | None = None
    cors_origins: tuple[str, ...] = ("http://127.0.0.1:5173", "http://localhost:5173")
    # The web console (console/web): Vite dev server and vite preview, both bound to 127.0.0.1;
    # both proxy /v1 to this API, so the browser stays same-origin.
    web_dev_url: str = "http://127.0.0.1:5173/"
    web_preview_url: str = "http://127.0.0.1:4173/"

    @property
    def kubectl(self) -> Path:
        return self.root / ".tools" / "bin" / "kubectl"

    @property
    def run_data_dir(self) -> Path:
        return self.root / ".graybench-data"


def wall_now() -> datetime:
    return datetime.now(UTC)


def iso_utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def api_time(value: datetime) -> TimeStamp:
    """A timestamp on the API host's wall clock (display and freshness only)."""
    return TimeStamp(value=iso_utc(value), clock="api_host_wall")


# Local absolute paths and faultd admin details never reach a response (ui-context section 11;
# D-045 (8)). Records are served verbatim except for these substitutions.
_LOCAL_PATH = re.compile(
    r"(?<![\w:/.])/(?:Users|Volumes|home|tmp|var|private|opt|root)/[^\s,;:'\"`)\]]+"
)
_FAULTD_ADMIN = re.compile(
    r"(?:127\.0\.0\.1|localhost|\[::1\]):9091\S*"
    r"|/v1/(?:faults|receipt-log)(?![\w-])\S*"
    r"|/v1/run(?![s\w-])\S*"
    r"|faultd-token"
    r"|/var/run/graybench\S*"
)
LOCAL_PATH_MARK = "<local-path>"
FAULTD_MARK = "<faultd-admin-redacted>"


def redact(text: str, root: Path) -> str:
    """Repository root → '.', faultd admin endpoints and other absolute local paths → markers."""
    out = text.replace(str(root), ".")
    out = _FAULTD_ADMIN.sub(FAULTD_MARK, out)
    return _LOCAL_PATH.sub(LOCAL_PATH_MARK, out)


@dataclass(frozen=True)
class FileSnapshot:
    rel: str
    data: bytes
    sha256: str
    mtime_ns: int
    size: int
    observed_at: TimeStamp

    def text(self) -> str:
        return self.data.decode("utf-8")


class OutsideRootError(ValueError):
    """A path does not resolve inside the repository root."""


@dataclass
class _Cached:
    mtime_ns: int
    size: int
    value: object


@dataclass
class FileStore:
    """Read-only, thread-safe access to repository files with an (mtime_ns, size) cache."""

    root: Path
    clock: Callable[[], datetime] = wall_now
    _snapshots: dict[str, _Cached] = field(default_factory=dict)
    _parsed: dict[tuple[str, str], _Cached] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def path(self, rel: str) -> Path:
        candidate = (self.root / rel).resolve()
        try:
            candidate.relative_to(self.root.resolve())
        except ValueError:
            raise OutsideRootError(rel) from None
        return candidate

    def rel(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            raise OutsideRootError(str(path)) from None

    def exists(self, rel: str) -> bool:
        return self.path(rel).is_file()

    def snapshot(self, rel: str) -> FileSnapshot | None:
        """The file's bytes and SHA-256, or None when it does not exist."""
        target = self.path(rel)
        try:
            stat = target.stat()
        except OSError:
            return None
        if not target.is_file():
            return None
        with self._lock:
            cached = self._snapshots.get(rel)
            if cached and cached.mtime_ns == stat.st_mtime_ns and cached.size == stat.st_size:
                assert isinstance(cached.value, FileSnapshot)
                return cached.value
        try:
            data = target.read_bytes()
        except OSError:
            return None
        snap = FileSnapshot(
            rel=rel,
            data=data,
            sha256=hashlib.sha256(data).hexdigest(),
            mtime_ns=stat.st_mtime_ns,
            size=stat.st_size,
            observed_at=api_time(self.clock()),
        )
        with self._lock:
            self._snapshots[rel] = _Cached(stat.st_mtime_ns, stat.st_size, snap)
        return snap

    def parsed(self, rel: str, key: str, parse: Callable[[FileSnapshot], T]) -> T | None:
        """A value derived from the file, cached on the same (mtime_ns, size) key."""
        snap = self.snapshot(rel)
        if snap is None:
            return None
        with self._lock:
            cached = self._parsed.get((rel, key))
            if cached and cached.mtime_ns == snap.mtime_ns and cached.size == snap.size:
                return cached.value  # type: ignore[return-value]
        value = parse(snap)
        with self._lock:
            self._parsed[(rel, key)] = _Cached(snap.mtime_ns, snap.size, value)
        return value

    def glob(self, pattern: str) -> list[str]:
        """Repository-relative paths matching a glob under the root, sorted."""
        return sorted(self.rel(p) for p in self.root.glob(pattern) if p.is_file())


def file_source(snap: FileSnapshot, evidence: Evidence | None, note: str | None = None) -> Source:
    return Source(
        kind="file",
        path=snap.rel,
        sha256=snap.sha256,
        evidence=evidence,
        observed_at=snap.observed_at,
        note=note,
    )


def line_ref(path: str, line: int | None, line_end: int | None = None) -> LineRef:
    return LineRef(path=path, line=line, line_end=line_end)


@dataclass
class TTLCache:
    """A tiny time-to-live cache for live sources (kubectl, current run)."""

    ttl_s: float
    monotonic: Callable[[], float] = time.monotonic
    _value: object = None
    _expires: float = -1.0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def get(self, compute: Callable[[], T]) -> T:
        with self._lock:
            if self._value is not None and self.monotonic() < self._expires:
                return self._value  # type: ignore[return-value]
        value = compute()
        with self._lock:
            self._value = value
            self._expires = self.monotonic() + self.ttl_s
        return value
