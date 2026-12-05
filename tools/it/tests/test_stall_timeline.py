"""Unit tests for the stall timeline parser (P-M1.7b): sampler v2 directory and v1 samples.jsonl.

Fixtures (tools/it/tests/fixtures/) are small hand-written files in the exact formats of
tools/it/stall_sampler.py v2 (node reader log, pg.jsonl, host.jsonl, meta.json) and v1
(samples.jsonl); the v2 node log ends with a block cut off at stop, which must be dropped.
"""

from __future__ import annotations

import gzip
import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import stall_timeline as st  # noqa: E402

FIX = HERE / "fixtures"
V2 = FIX / "stall_v2"
V1 = FIX / "stall_v1"
PODS = str(FIX / "pods.json")
SVC_UID = "11111111-2222-3333-4444-555555555555"
BE_UID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
T0_VM = 1_000_000.0


def test_parse_v2_node_blocks() -> None:
    recs = st.parse_v2_node((V2 / "node-node-a.log").read_text(encoding="utf-8"), "node-a")
    assert len(recs) == 5  # the 6th block has no "E": dropped
    r = recs[1]
    assert r["kind"] == "node" and r["node"] == "node-a" and r["iter"] == 1
    assert r["vm_time"] == pytest.approx(T0_VM + 2 * 1.005)
    assert r["self_ticks"] == 4
    assert r["psi"]["cpu"]["some"]["total"] == 200000
    assert r["psi"]["io"]["full"]["avg10"] == 0.0
    assert r["proc_stat_cpu"] == [200, 0, 100, 1400, 0, 0, 0, 0, 0, 0]
    assert r["node_cg"]["usage_usec"] == 4_000_000
    assert r["node_cg"]["psi_some"]["total"] == 2000
    assert set(r["pods"]) == {SVC_UID, BE_UID}
    assert r["pods"][SVC_UID] == {
        "usage_usec": 2_000_000,
        "nr_periods": 20,
        "nr_throttled": 6,
        "throttled_usec": 100000,
        "psi_some": {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total": 40000.0},
        "psi_full": {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total": 0.0},
    }
    assert set(r["containers"]) == {"c" * 64, "d" * 64}
    assert r["containers"]["c" * 64]["pod"] == SVC_UID
    assert r["containers"]["c" * 64]["nr_throttled"] == 6
    assert r["containers"]["d" * 64]["psi_some"]["total"] == 0.0


def test_load_samples_v2() -> None:
    recs, meta = st.load_samples(str(V2))
    assert meta["format"] == "graybench-stall-sampler v2"
    kinds = [r["kind"] for r in recs]
    assert kinds.count("node") == 5  # node-missing has no log: skipped
    assert kinds.count("pg") == 2  # the trailing blank line of \watch is skipped
    host = [r for r in recs if r["kind"] == "host"]
    # first VM time 1 000 001.005 + (0.6 − 0.5) s and + (3.6 − 0.5) s: durations only
    assert [h["vm_time"] for h in host] == pytest.approx([T0_VM + 1.105, T0_VM + 4.105])
    assert host[1]["loadavg"][0] == 3.0


def test_load_samples_v1_and_off() -> None:
    recs, meta = st.load_samples(str(V1 / "samples.jsonl"))
    assert meta == {}
    assert [r["kind"] for r in recs] == ["node", "node", "host"]
    assert st.load_samples("-") == ([], {})


def test_load_containers() -> None:
    c = st.load_containers([PODS])
    assert c["c" * 64] == {"pod_uid": SVC_UID, "container": "svc"}
    assert c["d" * 64]["container"] == "toxiproxy"


def make_run(d: pathlib.Path) -> None:
    """A 6 s run at 10 req/s, two classes, steady latency; t0 at VM time T0_VM."""
    rows: list[dict[str, Any]] = []
    for i in range(60):
        t = i * 100_000
        cls = ("read", "list")[i % 2]
        rows.append(
            {
                "rid": "",
                "lid": f"1-{i}",
                "class": cls,
                "size": 1.0,
                "gateway": "gw",
                "t_send_us": t,
                "t_done_us": t + 5000,
                "status": 200,
                "pod": SVC_UID,
                "err": "",
                "feedback_header": False,
            }
        )
    with gzip.open(d / "requests.jsonl.gz", "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    (d / "loadgen_summary.json").write_text(
        json.dumps({"t0_us": 0, "seed": 1, "measured_window": {"end_s": 6}}), encoding="utf-8"
    )
    ts = datetime.fromtimestamp(T0_VM, UTC).strftime("%Y-%m-%dT%H:%M:%S") + ".000000000Z"
    (d / "loadgen.log").write_text(
        f'{ts} {{"time":"{ts}","msg":"schedule ready"}}\n', encoding="utf-8"
    )


def test_build_v2(tmp_path: pathlib.Path) -> None:
    make_run(tmp_path)
    t = st.build(str(tmp_path), str(V2), str(tmp_path / "loadgen.log"), [PODS])
    assert t["format"] == "graybench-stall-timeline v2" and t["sampler"]
    b1 = next(b for b in t["bins"] if b["k"] == 1)
    c = b1["containers"]["svc-x/svc"]
    assert c["role"] == "svc" and c["d_throttled"] == 3 and c["d_periods"] == 10
    assert c["throttled_ms"] == pytest.approx(40.0)
    assert b1["pods"]["svc-x"]["d_throttled"] == 3
    assert b1["host_load1"] == 2.0
    assert b1["nodes"]["node-a"]["loop_lag_ms"] == pytest.approx(5.0)
    assert t["containers"]["svc-x/toxiproxy"]["d_throttled"] == 0
    si = t["sampler_info"]
    assert si["spawned_during_run"] == 0
    assert si["loop_cores_mean"]["node-a"] == pytest.approx(0.02 / 1.005)
    assert t["episodes"] == []


def test_build_v1_still_read(tmp_path: pathlib.Path) -> None:
    make_run(tmp_path)
    t = st.build(str(tmp_path), str(V1 / "samples.jsonl"), str(tmp_path / "loadgen.log"), [PODS])
    assert t["sampler_info"] == {} and t["containers"] == {}
    b1 = next(b for b in t["bins"] if b["k"] == 1)
    assert b1["pods"]["svc-x"]["d_throttled"] == 3
    assert b1["nodes"]["node-a"]["exec_ms"] == 42.0
    assert b1["host_load1"] == 2.5


def test_build_sampler_off(tmp_path: pathlib.Path) -> None:
    make_run(tmp_path)
    t = st.build(str(tmp_path), "-", str(tmp_path / "loadgen.log"), [PODS])
    assert not t["sampler"] and t["episodes"] == []
    assert sum(b.get("sent", 0) for b in t["bins"]) == 60
