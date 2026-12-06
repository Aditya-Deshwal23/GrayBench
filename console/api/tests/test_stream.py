"""SSE mechanics on SYNTHETIC run folders generated in the test (never real data)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from console.api.core import Settings
from console.api.repo import Repo
from console.api.stream import EventHub, RunWatcher, format_sse, parse_last_event_id
from console.api.tests.conftest import client_for

SYNTHETIC_RUN = "synthetic-run-a1"


def write_run(root: Path, status: str, run_id: str = SYNTHETIC_RUN) -> Path:
    folder = root / "experiments" / "synthetic" / "raw" / run_id
    folder.mkdir(parents=True, exist_ok=True)
    run = {
        "experiment_id": "synthetic",
        "run_id": run_id,
        "scenario": "SYNTHETIC",
        "arm": "baseline",
        "seed": 99000,
        "status": status,
        "start": {"value": "2026-12-06T00:00:00.000000Z", "clock": "runner_wall"},
        "end": None,
    }
    path = folder / "run.json"
    path.write_text(json.dumps(run), encoding="utf-8")
    return path


def parse_events(text: str) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    for block in text.split("\n\n"):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            key, _, value = line.partition(": ")
            fields[key] = fields[key] + "\n" + value if key in fields else value
        if "event" in fields:
            events.append(fields)
    return events


def test_hub_ids_are_monotonic_and_buffer_is_bounded() -> None:
    hub = EventHub(size=2)
    ids = [hub.publish("run_state", "{}").id for _ in range(3)]
    assert ids == [1, 2, 3] and hub.bounds() == (2, 3)
    events, complete = hub.after(1)
    assert [e.id for e in events] == [2, 3] and complete
    events, complete = hub.after(0)
    assert [e.id for e in events] == [2, 3] and not complete  # event 1 was dropped
    assert hub.after(3) == ([], True)


def test_format_and_last_event_id() -> None:
    assert format_sse("heartbeat", '{"a": 1}') == 'event: heartbeat\ndata: {"a": 1}\n\n'
    assert format_sse("fault", "x", 7).startswith("id: 7\nevent: fault\n")
    assert parse_last_event_id(" 12 ") == 12
    assert parse_last_event_id("abc") is None and parse_last_event_id(None) is None


def test_watcher_baseline_then_changes(tmp_path: Path) -> None:
    run_json = write_run(tmp_path, "running")
    watcher = RunWatcher(Repo(Settings(root=tmp_path)))
    assert watcher.poll() == []  # silent baseline
    faults = tmp_path / ".graybench-data" / SYNTHETIC_RUN
    faults.mkdir(parents=True)
    line = {
        "fault": "F-CPU",
        "phase": "start",
        "params": {},
        "effective": {"k": 2},
        "t_pod_us": 123,
        "wall": "SYNTHETIC",
    }
    (faults / "faults-pod-a.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
    events = watcher.poll()
    assert [name for name, _ in events] == ["fault"]
    fault = events[0][1].model_dump()
    assert (fault["pod_uid"], fault["t_pod_us_opaque"], fault["wall_opaque"]) == (
        "pod-a",
        123,
        "SYNTHETIC",
    )
    run_json.write_text(run_json.read_text(encoding="utf-8").replace("running", "ok"), "utf-8")
    events = watcher.poll()
    assert [(n, e.model_dump()["status"]) for n, e in events] == [("run_state", "ok")]
    state = tmp_path / "experiments" / "synthetic" / "raw" / "state.jsonl"
    row = {
        "scenario": "SYNTHETIC",
        "arm": "baseline",
        "seed": 99000,
        "run_id": SYNTHETIC_RUN,
        "status": "ok",
    }
    state.write_text(json.dumps(row) + "\n", encoding="utf-8")
    events = watcher.poll()
    assert [n for n, _ in events] == ["run_state"] and events[0][1].model_dump()["source"][
        "line"
    ] == 1
    assert watcher.poll() == []


def stream_text(client: TestClient, headers: dict[str, str] | None = None) -> tuple[str, str]:
    with client.stream("GET", "/v1/stream/run", headers=headers or {}) as response:
        assert response.status_code == 200
        return response.headers["content-type"], response.read().decode("utf-8")


def test_stream_heartbeat_snapshot_and_headers(tmp_path: Path) -> None:
    write_run(tmp_path, "ok")
    settings = Settings(root=tmp_path, sse_max_events=2, sse_heartbeat_s=0.05, sse_poll_s=0.01)
    content_type, text = stream_text(client_for(settings))
    assert content_type.startswith("text/event-stream")
    assert text.startswith("retry: 50\n\n")
    events = parse_events(text)
    assert [e["event"] for e in events] == ["run_state", "heartbeat"]
    assert "id" not in events[0] and "id" not in events[1]
    snapshot = json.loads(events[0]["data"])
    assert snapshot["run_id"] == SYNTHETIC_RUN and snapshot["note"].startswith("snapshot")
    beat = json.loads(events[1]["data"])
    assert beat["planned_events"] == ["bin", "share", "picker_transition"]


def test_stream_resume_from_last_event_id(tmp_path: Path) -> None:
    write_run(tmp_path, "ok")
    settings = Settings(
        root=tmp_path, sse_max_events=3, sse_heartbeat_s=0.05, sse_poll_s=0.01, sse_buffer_size=2
    )
    client = client_for(settings)
    hub = client.app.state.hub  # type: ignore[attr-defined]
    for n in range(3):
        hub.publish("run_state", json.dumps({"n": n}))
    _, text = stream_text(client, {"Last-Event-ID": "2"})
    events = parse_events(text)
    assert [(e.get("id"), e["event"]) for e in events][:1] == [("3", "run_state")]
    assert json.loads(events[0]["data"]) == {"n": 2}
    _, text = stream_text(client, {"Last-Event-ID": "0"})
    events = parse_events(text)
    gap = json.loads(events[0]["data"])
    assert events[0]["event"] == "run_state" and "id" not in events[0]
    assert gap["resumed"] is False and "older than the buffer" in gap["note"]
    assert [e.get("id") for e in events[1:3]] == ["2", "3"]


def test_stream_resume_from_query_parameter(tmp_path: Path) -> None:
    """A client-initiated reconnect resumes via ?last_event_id= (EventSource sets no headers)."""
    write_run(tmp_path, "ok")
    settings = Settings(
        root=tmp_path, sse_max_events=2, sse_heartbeat_s=0.05, sse_poll_s=0.01, sse_buffer_size=4
    )
    client = client_for(settings)
    hub = client.app.state.hub  # type: ignore[attr-defined]
    for n in range(3):
        hub.publish("run_state", json.dumps({"n": n}))
    with client.stream("GET", "/v1/stream/run?last_event_id=2") as response:
        events = parse_events(response.read().decode("utf-8"))
    assert [(e.get("id"), json.loads(e["data"])) for e in events][:1] == [("3", {"n": 2})]
    # The header wins over the query parameter.
    with client.stream(
        "GET", "/v1/stream/run?last_event_id=0", headers={"Last-Event-ID": "2"}
    ) as response:
        events = parse_events(response.read().decode("utf-8"))
    assert events[0].get("id") == "3"
