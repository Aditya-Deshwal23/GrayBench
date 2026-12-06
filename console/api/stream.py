"""SSE /v1/stream/run: run_state and fault events, a heartbeat every 2 s, Last-Event-ID resume.

run_state comes from changes of ``experiments/*/raw/*/run.json`` and new ``raw/state.jsonl`` rows;
fault comes from new lines of ``.graybench-data/<run_id>/faults-*.jsonl`` while that run's run.json
says "running" (``t_pod_us`` and ``wall`` are passed through as opaque values). Events carry
monotonic ids and are kept in a bounded buffer for resume. The first poll is a silent baseline;
a fresh connection gets one id-less run_state snapshot. bin, share and picker_transition are
planned (D-045 (5)).
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections import deque
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import cast

from pydantic import JsonValue

from console.api.core import evidence_info
from console.api.experiments import RUN_ID, as_dict, as_int, as_str, parse_state, runner_wall
from console.api.models import FaultEvent, HeartbeatEvent, LineRef, Model, RunStateEvent
from console.api.repo import Repo

PLANNED_EVENTS = ["bin", "share", "picker_transition"]
FAULT_CLOCK_NOTE = (
    "t_pod_us and wall are the pod's clocks: opaque, never compared with other clocks"
)


@dataclass(frozen=True)
class StoredEvent:
    id: int
    event: str
    data: str


class EventHub:
    """Monotonic event ids and a bounded replay buffer (thread-safe)."""

    def __init__(self, size: int) -> None:
        self._events: deque[StoredEvent] = deque(maxlen=size)
        self._next = 1
        self._lock = threading.Lock()

    def publish(self, event: str, data: str) -> StoredEvent:
        with self._lock:
            stored = StoredEvent(self._next, event, data)
            self._next += 1
            self._events.append(stored)
            return stored

    def after(self, last_id: int) -> tuple[list[StoredEvent], bool]:
        """Events with id > last_id, and whether the buffer still holds every one of them."""
        with self._lock:
            events = [e for e in self._events if e.id > last_id]
            oldest = self._events[0].id if self._events else self._next
            return events, last_id >= oldest - 1

    def bounds(self) -> tuple[int | None, int | None]:
        with self._lock:
            if not self._events:
                return None, None
            return self._events[0].id, self._events[-1].id

    def newest_id(self) -> int:
        with self._lock:
            return self._next - 1


def format_sse(event: str, data: str, event_id: int | None = None) -> str:
    lines = [f"id: {event_id}"] if event_id is not None else []
    lines.append(f"event: {event}")
    lines += [f"data: {part}" for part in (data.splitlines() or [""])]
    return "\n".join(lines) + "\n\n"


def _run_state_from_run(rel: str, run: dict[str, object]) -> RunStateEvent:
    parts = rel.split("/")
    return RunStateEvent(
        experiment_id=parts[1],
        run_id=as_str(run.get("run_id")) or parts[3],
        status=as_str(run.get("status")) or "unknown",
        scenario=as_str(run.get("scenario")),
        arm=as_str(run.get("arm")),
        seed=as_int(run.get("seed")),
        start=runner_wall(run.get("start")),
        end=runner_wall(run.get("end")),
        evidence=evidence_info("K8S-dev"),
        source=LineRef(path=rel),
    )


@dataclass
class RunWatcher:
    """Detects run changes by polling files (no inotify; nothing is written)."""

    repo: Repo
    _seen: dict[str, tuple[int, int]] = field(default_factory=dict)
    _state_lines: dict[str, int] = field(default_factory=dict)
    _fault_lines: dict[str, int] = field(default_factory=dict)
    _primed: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def latest(self) -> RunStateEvent | None:
        """The newest run (running first), for the snapshot sent on connect."""
        found: list[tuple[bool, str, RunStateEvent]] = []
        for rel in self.repo.files.glob("experiments/*/raw/*/run.json"):
            loaded = self.repo.json(rel)
            if loaded is None:
                continue
            event = _run_state_from_run(rel, as_dict(loaded[0]))
            found.append(
                (event.status == "running", event.start.value if event.start else "", event)
            )
        if not found:
            return None
        found.sort(key=lambda f: (f[0], f[1]), reverse=True)
        return found[0][2]

    def poll(self) -> list[tuple[str, Model]]:
        with self._lock:
            out: list[tuple[str, Model]] = []
            running: list[str] = []
            for rel in self.repo.files.glob("experiments/*/raw/*/run.json"):
                path = self.repo.files.path(rel)
                try:
                    stat = path.stat()
                except OSError:
                    continue
                key = (stat.st_mtime_ns, stat.st_size)
                loaded = self.repo.json(rel)
                run = as_dict(loaded[0]) if loaded else {}
                if run.get("status") == "running":
                    running.append(rel.split("/")[3])
                if self._seen.get(rel) != key:
                    self._seen[rel] = key
                    if self._primed and run:
                        out.append(("run_state", _run_state_from_run(rel, run)))
            for rel in self.repo.files.glob("experiments/*/raw/state.jsonl"):
                loaded_text = self.repo.text(rel)
                if loaded_text is None:
                    continue
                rows, _ = parse_state(loaded_text[0])
                seen = self._state_lines.get(rel, len(rows) if not self._primed else 0)
                for row in rows[seen:]:
                    out.append(
                        (
                            "run_state",
                            RunStateEvent(
                                experiment_id=rel.split("/")[1],
                                run_id=row.run_id,
                                status=row.status,
                                scenario=row.scenario,
                                arm=row.arm,
                                seed=row.seed,
                                start=None,
                                end=None,
                                evidence=evidence_info("K8S-dev"),
                                source=LineRef(path=rel, line=row.line),
                                note="state.jsonl row appended (attempt finished)",
                            ),
                        )
                    )
                self._state_lines[rel] = len(rows)
            for run_id in running:
                if not RUN_ID.match(run_id):
                    continue
                for rel in self.repo.files.glob(f".graybench-data/{run_id}/faults-*.jsonl"):
                    try:
                        lines = self.repo.files.path(rel).read_text(encoding="utf-8").splitlines()
                    except OSError:
                        continue
                    seen = self._fault_lines.get(rel, len(lines) if not self._primed else 0)
                    pod_uid = rel.rsplit("/", 1)[1][len("faults-") : -len(".jsonl")]
                    for number, line in enumerate(lines[seen:], start=seen + 1):
                        try:
                            item = as_dict(json.loads(line))
                        except json.JSONDecodeError:
                            continue
                        out.append(
                            (
                                "fault",
                                FaultEvent(
                                    run_id=run_id,
                                    pod_uid=pod_uid,
                                    fault=as_str(item.get("fault")),
                                    phase=as_str(item.get("phase")),
                                    params=cast(JsonValue, item.get("params")),
                                    effective=cast(JsonValue, item.get("effective")),
                                    t_pod_us_opaque=as_int(item.get("t_pod_us")),
                                    wall_opaque=as_str(item.get("wall")),
                                    clock_note=FAULT_CLOCK_NOTE,
                                    source=LineRef(path=rel, line=number),
                                ),
                            )
                        )
                    self._fault_lines[rel] = len(lines)
            self._primed = True
            return out


def parse_last_event_id(value: str | None) -> int | None:
    if value is None or not value.strip().isdigit():
        return None
    return int(value.strip())


async def event_stream(
    hub: EventHub,
    watcher: RunWatcher,
    repo: Repo,
    last_event_id: int | None,
    is_disconnected: Callable[[], object],
    monotonic: Callable[[], float] = time.monotonic,
) -> AsyncIterator[str]:
    settings = repo.settings
    count = 0
    limit = settings.sse_max_events
    yield f"retry: {int(settings.sse_heartbeat_s * 1000)}\n\n"
    if last_event_id is None:
        sent = hub.newest_id()
        snapshot = await asyncio.to_thread(watcher.latest)
        if snapshot is not None:
            snapshot.note = "snapshot on connect (no id)"
            yield format_sse("run_state", snapshot.model_dump_json())
            count += 1
    else:
        replay, complete = hub.after(last_event_id)
        if not complete:
            snapshot = await asyncio.to_thread(watcher.latest)
            if snapshot is not None:
                snapshot.resumed = False
                snapshot.note = "Last-Event-ID is older than the buffer; events were missed"
                yield format_sse("run_state", snapshot.model_dump_json())
                count += 1
        sent = last_event_id
        for stored in replay:
            yield format_sse(stored.event, stored.data, stored.id)
            sent = stored.id
            count += 1
    next_heartbeat = monotonic()
    while limit is None or count < limit:
        if monotonic() >= next_heartbeat:
            oldest, newest = hub.bounds()
            beat = HeartbeatEvent(
                generated_at=repo.now(),
                buffer_oldest_id=oldest,
                buffer_newest_id=newest,
                planned_events=PLANNED_EVENTS,
            )
            yield format_sse("heartbeat", beat.model_dump_json())
            count += 1
            next_heartbeat = monotonic() + settings.sse_heartbeat_s
            continue
        await asyncio.sleep(settings.sse_poll_s)
        disconnected = is_disconnected()
        if asyncio.iscoroutine(disconnected):
            disconnected = await disconnected
        if disconnected:
            return
        for event, payload in await asyncio.to_thread(watcher.poll):
            hub.publish(event, payload.model_dump_json())
        for stored in hub.after(sent)[0]:
            if limit is not None and count >= limit:
                return
            yield format_sse(stored.event, stored.data, stored.id)
            sent = stored.id
            count += 1
