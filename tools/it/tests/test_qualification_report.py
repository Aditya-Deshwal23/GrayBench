"""Unit tests for tools/it/qualification_report.py (P-M1.7c, D-053; deploy/TESTBED.md §12.0).

Synthetic run directories in the formats of the svc_healthy IT and stall_sampler.py v2: one node,
one svc pod (svc + toxiproxy containers) and one postgres pod with known CPU rates, so the window
quantities have exact expected values.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys
from typing import Any

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import qualification_report as qr  # noqa: E402

T0_VM = 1_000_000.0
SVC_UID = "11111111-2222-3333-4444-555555555555"
PG_UID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
CID_SVC = "c" * 64
CID_TOX = "d" * 64
CID_PG = "e" * 64
SVC_CORES, TOX_CORES, PG_CORES = 0.4, 0.1, 0.25


def pods_json() -> dict[str, Any]:
    def pod(uid: str, name: str, app: str, ctrs: list[tuple[str, str]]) -> dict[str, Any]:
        return {
            "metadata": {
                "uid": uid,
                "namespace": "graybench",
                "name": name,
                "labels": {"app.kubernetes.io/name": app},
            },
            "spec": {"nodeName": "n1"},
            "status": {
                "containerStatuses": [
                    {"name": n, "containerID": f"containerd://{cid}"} for n, cid in ctrs
                ]
            },
        }

    return {
        "items": [
            pod(SVC_UID, "svc-0", "svc", [("svc", CID_SVC), ("toxiproxy", CID_TOX)]),
            pod(PG_UID, "postgres-0", "postgres", [("postgres", CID_PG)]),
        ]
    }


def node_log(n: int, thr_every: int = 2) -> str:
    """n blocks, 1 s apart from T0_VM; usage grows at the constant rates above."""
    svc_cg = f"CG kubelet-kubepods-pod{SVC_UID.replace('-', '_')}.slice"
    pg_cg = f"CG kubelet-kubepods-pod{PG_UID.replace('-', '_')}.slice"
    out = []
    for i in range(n):
        t = T0_VM + i
        svc_u, tox_u, pg_u = (int(i * c * 1e6) for c in (SVC_CORES, TOX_CORES, PG_CORES))
        thr = i // thr_every
        out += [
            f"T {t:.9f}",
            "SELF 0 0 0 0",
            "PSI cpu",
            "some avg10=0.00 avg60=0.00 avg300=0.00 total=0",
            "full avg10=0.00 avg60=0.00 avg300=0.00 total=0",
            "STAT cpu  0 0 0 0 0 0 0 0 0 0",
            "NODECG",
            f"usage_usec {svc_u + tox_u + pg_u}",
            svc_cg,
            f"usage_usec {svc_u + tox_u}",
            f"{svc_cg}/cri-containerd-{CID_SVC}.scope",
            f"usage_usec {svc_u}",
            f"nr_periods {i * 10}",
            f"nr_throttled {thr}",
            f"throttled_usec {thr * 5000}",
            f"{svc_cg}/cri-containerd-{CID_TOX}.scope",
            f"usage_usec {tox_u}",
            pg_cg,
            f"usage_usec {pg_u}",
            f"{pg_cg}/cri-containerd-{CID_PG}.scope",
            f"usage_usec {pg_u}",
            f"nr_periods {i * 10}",
            "nr_throttled 0",
            "throttled_usec 0",
            "E",
        ]
    return "\n".join(out) + "\n"


def make_run(
    root: pathlib.Path,
    name: str,
    *,
    sent: int = 100,
    p99: float = 50.0,
    c_run: float = 21.0,
    sampler: bool = True,
) -> pathlib.Path:
    d = root / name
    (d / "sampler").mkdir(parents=True)
    # t_ready = T0_VM + 0.5 → measured window [2, 6) s = VM [T0+2.5, T0+6.5]: interpolated ends.
    (d / "loadgen.log").write_text(
        '2026-12-08T00:00:00Z {"time":"1970-01-12T13:46:40.5Z","msg":"schedule ready"}\n',
        encoding="utf-8",
    )
    summary = {"measured_window": {"start_s": 2, "end_s": 6, "sent": sent}}
    (d / "loadgen_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    for f in ("pods_before.json", "pods_after.json"):
        (d / f).write_text(json.dumps(pods_json()), encoding="utf-8")
    if sampler:
        meta = {"nodes": ["n1"], "launch_t_s": {"n1": 0.0}}
        (d / "sampler" / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        (d / "sampler" / "node-n1.log").write_text(node_log(9), encoding="utf-8")
        (d / "sampler" / "pg.jsonl").write_text("", encoding="utf-8")
        (d / "sampler" / "host.jsonl").write_text("", encoding="utf-8")
    rows = [{"class": c, "p99_ms": p99, "non2xx": 0} for c in qr.CLASSES]
    rep = {"classes": rows, "svc_cpu_per_request_ms": c_run}
    (d / "svc_report.json").write_text(json.dumps(rep), encoding="utf-8")
    bins = [{"k": k, "vm_busy_cores": 1.0 + k, "host_load1": 3.0} for k in range(8)]
    (d / "timeline.json").write_text(json.dumps({"bins": bins}), encoding="utf-8")
    qm = {"macos_loadavg_before": "{ 2.50 2.40 2.30 }"}
    (d / "quiet_machine.json").write_text(json.dumps(qm), encoding="utf-8")
    return d


def test_interp() -> None:
    s = [(0.0, 0.0), (1.0, 10.0), (3.0, 30.0)]
    assert qr.interp(s, 0.5) == pytest.approx(5.0)
    assert qr.interp(s, 2.0) == pytest.approx(20.0)
    assert qr.interp(s, 3.0) == pytest.approx(30.0)
    assert qr.interp(s, -0.1) is None and qr.interp(s, 3.1) is None and qr.interp([], 1) is None


def test_window_quantities(tmp_path: pathlib.Path) -> None:
    run = qr.load_run(str(make_run(tmp_path, "r1", sent=100)))
    assert run["t_s"] == pytest.approx(T0_VM + 2.5) and run["t_e"] == pytest.approx(T0_VM + 6.5)
    # pod cgroup = svc + toxiproxy = 0.5 cores × 4 s = 2.0 CPU-s = 2000 ms over 100 requests.
    assert qr.svc_cpu_per_request_window(run) == pytest.approx(20.0)
    ctr = qr.container_window(run)
    assert ctr["svc-0/svc"]["cores"] == pytest.approx(SVC_CORES)
    assert ctr["svc-0/toxiproxy"]["cores"] == pytest.approx(TOX_CORES)
    assert ctr["postgres-0/postgres"]["cores"] == pytest.approx(PG_CORES)
    assert ctr["svc-0/svc"]["nr_periods"] == pytest.approx(40.0)
    pods = qr.pod_window(run)
    assert pods["svc-0"]["cores"] == pytest.approx(SVC_CORES + TOX_CORES)
    assert pods["svc-0"]["n_1s"] == 4 and pods["svc-0"]["p99_1s"] == pytest.approx(0.5)


def test_window_outside_samples_is_none(tmp_path: pathlib.Path) -> None:
    run = qr.load_run(str(make_run(tmp_path, "r1")))
    run["t_e"] = T0_VM + 20  # after the last sample
    assert qr.svc_cpu_per_request_window(run) is None


def test_split_budget() -> None:
    assert qr.split_budget(1.5216, 1.3795, 2.0) == (200, 1000)
    svc_m, pg_m = qr.split_budget(0.6, 0.6, 2.0)
    assert (svc_m, pg_m) == (200, 1000) and 5 * svc_m + pg_m == 2000
    svc_m, pg_m = qr.split_budget(0.9, 0.3, 2.0)
    assert (svc_m, pg_m) == (300, 500)


PM = """Machine model: Mac17,3

*** Sampled system activity (Mon Dec  7 23:54:03 2026 +0530) (5010.35ms elapsed) ***

E-Cluster HW active frequency: 1634 MHz
E-Cluster HW active residency:  58.91% (972 MHz:  28%)
S-Cluster HW active frequency: 2068 MHz
S-Cluster HW active residency:  15.07% (1308 MHz: 7.0%)
CPU Power: 433 mW

Current pressure level: Nominal

*** Sampled system activity (Mon Dec  7 23:54:08 2026 +0530) (5005.93ms elapsed) ***

E-Cluster HW active residency:  40.00% (972 MHz:  28%)
S-Cluster HW active residency:  25.00% (1308 MHz: 7.0%)
CPU Power: 500 mW

Current pressure level: Moderate
"""


def test_parse_powermetrics(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "pm.txt"
    p.write_text(PM, encoding="utf-8")
    s = qr.parse_powermetrics(str(p))
    assert len(s) == 2
    assert s[1]["t"] - s[0]["t"] == pytest.approx(5.0)
    # 23:54:03 +05:30 = 18:24:03 UTC on 2026-12-07
    assert s[0]["t"] == pytest.approx(1796667843.0)
    assert s[0]["res"] == {"E": 58.91, "S": 15.07} and s[0]["freq"]["S"] == 2068
    assert s[0]["pressure"] == "Nominal" and s[1]["pressure"] == "Moderate"
    w = qr.thermal_window(s, s[0]["t"], s[1]["t"])
    assert w["samples"] == 2 and w["non_nominal"] == 1
    assert w["pressure"] == {"Nominal": 1, "Moderate": 1}
    assert w["residency"]["E"] == pytest.approx((58.91 + 40.0) / 2)
    assert w["cpu_mw"] == pytest.approx(466.5)
    assert qr.thermal_window(s, s[1]["t"] + 1, s[1]["t"] + 2)["samples"] == 0


def rows_with(cws: list[float | None], passes: int | None = None) -> list[dict[str, Any]]:
    n = len(cws)
    k = n if passes is None else passes
    return [
        {"pass": i < k, "c_w_ms": c, "c_run_ms": 10.0 + i * 0.001, "p99_ms": {}}
        for i, c in enumerate(cws)
    ]


def test_verdict_rules() -> None:
    v = qr.verdict(rows_with([10.0 + i * (1.5 / 19) for i in range(20)]), 20)
    assert v["a"] and v["b"] and v["b_ratio"] == pytest.approx(1.15) and v["verdict"] == "PASS"
    v = qr.verdict(rows_with([10.0] * 19 + [11.6]), 20)
    assert v["a"] and not v["b"] and v["verdict"] == "FAIL"
    v = qr.verdict(rows_with([10.0] * 20, passes=19), 20)
    assert not v["a"] and v["b"] and v["verdict"] == "FAIL"
    v = qr.verdict(rows_with([10.0] * 19), 20)  # a missing run fails (a) and (b)
    assert not v["a"] and not v["b"]


def test_verdict_falls_back_to_whole_run_quantity() -> None:
    v = qr.verdict(rows_with([10.0] * 19 + [None]), 20)
    assert v["b_quantity"] == "c_run_ms" and v["b"]
    assert v["b_ratio"] == pytest.approx(10.019 / 10.0)


def test_series_end_to_end(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    s = tmp_path / "series"
    s.mkdir()
    r1 = make_run(s, "run1", sent=100, p99=50.0)
    r2 = make_run(s, "run2", sent=110, p99=math.e**4)
    tsv = "seed\trc\tresult\trun_dir\tarm\n"
    tsv += f"91720\t0\tIT svc_healthy (it): PASS 6/6 checks\t{r1}\ton\n"
    tsv += f"91721\t1\tIT svc_healthy (it): FAIL 1/6 checks failed: slo\t{r2}\ton\n"
    (s / "series.tsv").write_text(tsv, encoding="utf-8")
    pm = tmp_path / "pm.txt"
    pm.write_text(PM, encoding="utf-8")
    qr.cmd_series([str(s), str(pm)], expected_runs=2)
    rep = json.loads((s / "qualification_report.json").read_text(encoding="utf-8"))
    v = rep["verdict"]
    assert v["pass_runs"] == 1 and not v["a"] and v["verdict"] == "FAIL"
    assert v["b_quantity"] == "c_w_ms" and v["b_ratio"] == pytest.approx(110 / 100)
    r = rep["runs"][0]
    assert r["c_w_ms"] == pytest.approx(20.0) and r["c_run_ms"] == 21.0
    assert r["svc_ctr"]["cores"] == pytest.approx(SVC_CORES) and r["svc_ctr"]["containers"] == 1
    assert r["pg_ctr"]["throttled"] == 0
    assert r["vm_busy_median"] == pytest.approx(4.5) and r["vm_busy_max"] == pytest.approx(6.0)
    assert r["host_load1_before"] == 2.5 and r["thermal"]["samples"] == 0
    lp = rep["log_p99"]["read"]
    assert lp["n"] == 2 and lp["sd"] == pytest.approx(abs(math.log(50.0) - 4.0) / math.sqrt(2))
    assert rep["first_half"]["pass"] == 1 and rep["second_half"]["pass"] == 0
    assert "D-053 verdict FAIL" in capsys.readouterr().out
