"""Tests for tools/console/demo_data.py (task C3 stage 1; contract console/demo-data/CONTRACT.md).

The extraction functions run on small SYNTHETIC inputs built here (test inputs, never fixtures).
The simulation fixture is built from the frozen sim/gb5 results (read-only, present in CI). The
committed fixtures are checked in test_demo_fixtures.py.
"""

from __future__ import annotations

import gzip
import io
import json
import math
import sys
import tarfile
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "console"))

import demo_data as dd  # noqa: E402

FIXTURES = ROOT / "console" / "demo-data" / "v1"
ARCHIVE = ROOT / ".graybench-data" / "archive" / "p-ops1a.tar.gz"
IT_DIR = ROOT / ".graybench-data" / "it"
CLASSES = ["read", "list", "search", "export"]


# --- unit


def test_nearest_rank_matches_collect_rule() -> None:
    values = list(range(1, 101))
    assert dd.nearest_rank(values, 0.50) == 50
    assert dd.nearest_rank(values, 0.99) == 99
    assert dd.nearest_rank([7], 0.99) == 7
    assert dd.nearest_rank([3, 1, 2], 0.5) == 2
    with pytest.raises(dd.DemoDataError):
        dd.nearest_rank([], 0.5)


def test_select_run_lower_median_and_ties() -> None:
    runs = [{"seed": 100 + i, "c_w_ms": float(c)} for i, c in enumerate([5, 1, 4, 2, 3, 3])]
    run, rank, n = dd.select_run({"runs": runs})
    # sorted: 1(101) 2(103) 3(104) 3(105) 4(102) 5(100) -> lower median = 3rd = seed 104
    assert (run["seed"], rank, n) == (104, 3, 6)
    twenty = [{"seed": s, "c_w_ms": 7.0 - 0.01 * i} for i, s in enumerate(range(200, 220))]
    run, rank, n = dd.select_run({"runs": twenty})
    assert (rank, n) == (10, 20)
    assert run["seed"] == 210  # c_w descends with the seed: the 10th smallest is seed 219 - 9
    with pytest.raises(dd.DemoDataError):
        dd.select_run({"runs": []})


def _pod(
    ns: str, name: str, uid: str, app: str, limits: list[str], sidecar: str | None = None
) -> Any:
    containers = [
        {"name": f"c{i}", "resources": {"limits": {"cpu": c}}} for i, c in enumerate(limits)
    ]
    init = (
        [{"name": "side", "restartPolicy": "Always", "resources": {"limits": {"cpu": sidecar}}}]
        if sidecar
        else []
    )
    return {
        "metadata": {
            "namespace": ns,
            "name": name,
            "uid": uid,
            "labels": {"app.kubernetes.io/name": app},
        },
        "spec": {
            "nodeName": "node-a",
            "containers": containers,
            "initContainers": init,
        },
        "status": {"conditions": [{"type": "Ready", "status": "True"}], "podIP": "10.0.0.1"},
    }


def _pods() -> Any:
    items = [
        _pod("envoy-gateway-system", "envoy-gw-zzz", "e2", "envoy", ["250m", "100m"]),
        _pod("envoy-gateway-system", "envoy-gw-aaa", "e1", "envoy", ["250m", "100m"]),
        _pod("envoy-gateway-system", "envoy-gateway-ctl", "eg", "envoy-gateway", ["1"]),
        _pod("graybench", "postgres-x", "pg", "postgres", ["950m"]),
    ]
    items += [
        _pod("graybench", f"svc-{i}", f"u{i}", "svc", ["210m"], sidecar="50m") for i in range(5)
    ]
    for p in items:
        for c in p["spec"]["containers"] + p["spec"]["initContainers"]:
            c["image"] = "img:1"
    return {"items": items}


def test_topology_gateway_order_and_limits() -> None:
    gateways, pods, others = dd.topology(_pods())
    assert [g["id"] for g in gateways] == ["envoy-0", "envoy-1"]
    assert [g["pod"] for g in gateways] == ["envoy-gw-aaa", "envoy-gw-zzz"]  # sorted by name
    assert gateways[0]["cpu_limit_m"] == 350.0
    assert [p["name"] for p in pods] == [f"svc-{i}" for i in range(5)]
    assert all(p["cpu_limit_m"] == 260.0 for p in pods)  # svc 210m + native sidecar 50m
    assert others == [
        {"role": "postgres", "name": "postgres-x", "node": "node-a", "cpu_limit_m": 950.0}
    ]
    broken = _pods()
    broken["items"] = [p for p in broken["items"] if p["metadata"]["name"] != "svc-4"]
    with pytest.raises(dd.DemoDataError):
        dd.topology(broken)


def _requests_gz(rows: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    with gzip.open(buf, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return buf.getvalue()


def _req(lid: int, t: int, lat: int, cls: str, gw: str = "envoy-0", pod: str = "u0") -> Any:
    return {
        "lid": f"9-{lid}",
        "class": cls,
        "gateway": gw,
        "t_send_us": t,
        "t_done_us": t + lat,
        "status": 200,
        "pod": pod,
        "err": "",
    }


def test_parse_requests_and_per_second() -> None:
    t0 = 1_000
    rows = [
        _req(1, t0 + 1_500_000, 3_000, "list", "envoy-1", "u3"),
        _req(0, t0 + 200_000, 1_000, "read"),
        _req(2, t0 + 400_000, 5_000, "read"),
        _req(3, t0 + 900_000, 2_000, "read", pod="unknown"),
    ]
    cols = dd.parse_requests(_requests_gz(rows), t0, CLASSES, ["envoy-0", "envoy-1"], ["u0", "u3"])
    assert cols["lid"] == ["9-0", "9-2", "9-3", "9-1"]  # ordered by send time
    assert cols["t_send_us"] == [200_000, 400_000, 900_000, 1_500_000]
    assert cols["latency_us"] == [1_000, 5_000, 2_000, 3_000]
    assert cols["class"] == [0, 0, 0, 1]
    assert cols["gateway"] == [0, 0, 0, 1]
    assert cols["pod"] == [0, 0, -1, 1]
    ps = dd.per_second_classes(cols, CLASSES, 3)
    assert ps["n"]["read"] == [3, 0, 0]
    assert ps["p50_ms"]["read"] == [2.0, None, None]
    assert ps["p99_ms"]["read"] == [5.0, None, None]
    assert ps["p99_ms"]["list"] == [None, 3.0, None]
    bad = [dict(rows[0], **{"class": "upload"})]
    with pytest.raises(dd.DemoDataError):
        dd.parse_requests(_requests_gz(bad), t0, CLASSES, ["envoy-0", "envoy-1"], ["u0"])


def _timeline(ps: Any, duration: int, pods: dict[str, float]) -> Any:
    bins = []
    for k in range(duration):
        classes = {}
        for c in CLASSES:
            n = ps["n"][c][k]
            classes[c] = {
                "n": n,
                "p50": ps["p50_ms"][c][k] if n else math.nan,
                "p99": ps["p99_ms"][c][k] if n else math.nan,
            }
        bins.append(
            {"k": k, "classes": classes, "pods": {n: {"cores": v} for n, v in pods.items()}}
        )
    return {"bins": bins}


def test_timeline_cross_check_and_cpu() -> None:
    rows = [_req(i, 100_000 * i, 1_000 + i, CLASSES[i % 4]) for i in range(25)]
    cols = dd.parse_requests(_requests_gz(rows), 0, CLASSES, ["envoy-0", "envoy-1"], ["u0"])
    ps = dd.per_second_classes(cols, CLASSES, 3)
    timeline = _timeline(ps, 3, {"svc-0": 0.123456})
    assert (
        dd.check_against_timeline(ps, timeline, CLASSES, 3) == 12
    )  # 4 classes x 3 non-empty seconds
    timeline["bins"][1]["classes"]["read"]["p99"] += 0.5
    with pytest.raises(dd.DemoDataError):
        dd.check_against_timeline(ps, timeline, CLASSES, 3)
    cpu = dd.per_second_cpu(_timeline(ps, 2, {"svc-0": 0.123456}), ["svc-0", "gone"], 3)
    assert cpu == {"svc-0": [0.1235, 0.1235, None], "gone": [None, None, None]}


def test_parse_report_and_worst_case() -> None:
    checks, other = dd.parse_report(
        "requests sent 10; evaluated first 8 by loadgen sequence; matches 8\n"
        "check a_b: PASS 8/8\ncheck c: FAIL\n"
    )
    assert checks == [
        {"name": "a_b", "result": "PASS", "detail": "8/8"},
        {"name": "c", "result": "FAIL", "detail": ""},
    ]
    assert other == ["requests sent 10; evaluated first 8 by loadgen sequence; matches 8"]
    md = (
        "### T-A. x\n| 1 | lor | 9.000 | [8.000, 10.000] | cell2 |\n"
        "### T-B. Worst-case\n| rank | arm |\n|---|---|\n"
        "| 1 | c3cg2_pg | 1.096 | [1.065, 1.202] | shift4 |\n### T-C. y\n"
        "| 2 | rr | 3.000 | [2.000, 4.000] | h2 |\n"
    )
    assert dd.parse_worst_case(md) == {
        "c3cg2_pg": {"value": 1.096, "lo": 1.065, "hi": 1.202, "scenario": "shift4"}
    }


def _synthetic_archive(tmp: Path) -> Path:
    """A minimal archive with the layout of p-ops1a.tar.gz: 3 runs, one host log."""
    files: dict[str, bytes] = {}
    runs = []
    pods = _pods()
    for i, (seed, cw) in enumerate([(1, 6.9), (2, 6.8), (3, 7.0)]):
        run_id = f"it-svc-healthy-20261208t00000{i}z"
        base = f"{dd.SERIES_DIR}/{run_id}"
        runs.append(
            {
                "seed": seed,
                "c_w_ms": cw,
                "run_dir": f"/x/{base}",
                "result": "IT svc_healthy (it): PASS 6/6 checks",
            }
        )
        rows = [
            _req(j, 300_000 * j, 2_000 + 10 * j, CLASSES[j % 4], f"envoy-{j % 2}", f"u{j % 5}")
            for j in range(12)
        ]
        cols = dd.parse_requests(_requests_gz(rows), 0, CLASSES, ["envoy-0", "envoy-1"], ["u0"])
        ps = dd.per_second_classes(cols, CLASSES, 4)
        files[f"{base}/requests.jsonl.gz"] = _requests_gz(rows)
        files[f"{base}/timeline.json"] = json.dumps(
            _timeline(ps, 4, {f"svc-{k}": 0.1 * k for k in range(5)})
        ).encode()
        files[f"{base}/pods_before.json"] = json.dumps(pods).encode()
        files[f"{base}/loadgen_summary.json"] = json.dumps(
            {
                "run_id": run_id,
                "seed": seed,
                "t0_us": 0,
                "sent": 12,
                "version": "abc123",
                "counts_by_status": {"200": 12},
                "phases": [{"end_s": 4, "target_rate_per_s": 3}],
                "measured_window": {"start_s": 1, "end_s": 4, "target_rate_per_s": 3},
            }
        ).encode()
        files[f"{base}/svc_report.json"] = json.dumps(
            {
                "classes": [
                    {
                        "class": c,
                        "n": 3,
                        "non2xx": 0,
                        "mean_ms": 2.0,
                        "p50_ms": 2.0,
                        "p99_ms": 2.1,
                        "max_ms": 2.1,
                        "slo_ms": 100,
                        "target_ms": 10.0,
                    }
                    for c in CLASSES
                ]
            }
        ).encode()
    files[f"{dd.SERIES_DIR}/qualification_report.json"] = json.dumps({"runs": runs}).encode()
    fact = {
        "kind": "facts",
        "boot_id": "b",
        "cpu_model": "CPU X",
        "kernel": "k",
        "nproc": 4,
        "mem_total_kb": 16 * 1024 * 1024,
        "docker_server": "d",
    }
    files[dd.HOST_LOG] = (json.dumps(fact) + "\n" + json.dumps({"kind": "s"}) + "\n").encode()
    path = tmp / "synthetic.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def test_build_recorded_run_on_synthetic_archive(tmp_path: Path) -> None:
    archive = dd.Archive(_synthetic_archive(tmp_path))
    fixture, entry = dd.build_recorded_run(archive)
    # c_w 6.8, 6.9, 7.0 -> lower median = 6.9 = seed 1
    assert fixture["run"]["seed"] == 1 and fixture["run"]["selection"]["rank"] == 2
    assert fixture["run"]["date"] == "2026-12-08"
    assert fixture["run"]["machine"] == "GitHub Codespace, 4 vCPU (CPU X), 16 GB"
    assert fixture["run"]["checks_passed"] == {"passed": 6, "of": 6}
    assert fixture["label"] == "Recorded run"
    assert len(fixture["requests"]["columns"]["lid"]) == 12
    assert fixture["per_second"]["pod_cpu_cores"]["svc-1"] == [0.1, 0.1, 0.1, 0.1]
    assert entry["checks"]["per_second_vs_timeline_cells"] > 0
    assert {s["path"] for s in entry["sources"]} >= {
        f"{dd.SERIES_DIR}/qualification_report.json",
        dd.HOST_LOG,
    }
    assert entry["archive"]["sha256"] == archive.sha256
    texts = " ".join(dd._texts({k: v for k, v in fixture.items() if k != "requests"}))
    assert not dd._CODES.search(texts)


def test_simulation_from_frozen_results() -> None:
    provenance = json.loads((ROOT / "sim" / "PROVENANCE.json").read_text(encoding="utf-8"))
    fixture, entry = dd.build_simulation(ROOT / "sim" / "gb5" / "results", provenance)
    assert fixture["label"] == "Simulation"
    assert len(fixture["scenarios"]) == 18
    assert fixture["worst_case_regret"]["c3cg2_pg"] == {
        "value": 1.096,
        "lo": 1.065,
        "hi": 1.202,
        "scenario": "shift4",
    }
    cell2 = next(s for s in fixture["scenarios"] if s["id"] == "cell2")
    assert cell2["np99_aff"]["c3cg2_pg"] == 0.5801 and cell2["np99_aff"]["lor"] == 1.8743
    worst = max(s["regret"]["c3cg2_pg"] for s in fixture["scenarios"])
    assert worst == pytest.approx(1.0963)
    assert all(s["sha256"] for s in entry["sources"])
    with pytest.raises(dd.DemoDataError):
        dd.build_simulation(ROOT / "sim" / "gb5" / "results", [])
