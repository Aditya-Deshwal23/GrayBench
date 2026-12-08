"""Unit tests for tools/it/qualification_report.py (P-M1.7c, D-053; deploy/TESTBED.md §12.0) and its
Linux host additions (P-OPS1a, D-054; §13.3): host sampler windows, the one-sitting check, R_q.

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


# CPU limits (requests = limits): svc pod 900m + 100m (0.5 cores used → 0.5 of its limit);
# postgres 300m (0.25 cores → 0.8333, the busiest pod).
LIMITS = {"svc": "900m", "toxiproxy": "100m", "postgres": "300m"}


def pods_json() -> dict[str, Any]:
    def pod(uid: str, name: str, app: str, ctrs: list[tuple[str, str]]) -> dict[str, Any]:
        res = {n: {"requests": {"cpu": LIMITS[n]}, "limits": {"cpu": LIMITS[n]}} for n, _ in ctrs}
        return {
            "metadata": {
                "uid": uid,
                "namespace": "graybench",
                "name": name,
                "labels": {"app.kubernetes.io/name": app},
            },
            "spec": {
                "nodeName": "n1",
                "containers": [{"name": n, "resources": res[n]} for n, _ in ctrs],
            },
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
    linux: bool = False,
) -> pathlib.Path:
    d = root / name
    (d / "sampler").mkdir(parents=True)
    # t_ready = T0_VM + 0.5 → measured window [2, 6) s = VM [T0+2.5, T0+6.5]: interpolated ends.
    (d / "loadgen.log").write_text(
        '2026-12-08T00:00:00Z {"time":"1970-01-12T13:46:40.5Z","msg":"schedule ready"}\n',
        encoding="utf-8",
    )
    summary = {
        "measured_window": {"start_s": 2, "end_s": 6, "sent": sent, "achieved_rate_per_s": 50.0}
    }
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
    qm: dict[str, Any] = {"macos_loadavg_before": "{ 2.50 2.40 2.30 }"}
    if linux:
        qm = {"linux_loadavg_before": "0.75 0.60 0.50", "linux_steal_pct_before": 0.125}
    (d / "quiet_machine.json").write_text(json.dumps(qm), encoding="utf-8")
    rq = {"rate_for_50pct_svc_cpu": 93.08}
    rep = json.loads((d / "svc_report.json").read_text(encoding="utf-8")) | rq
    (d / "svc_report.json").write_text(json.dumps(rep), encoding="utf-8")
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


# --- P-OPS1a (D-054): R_q, Linux host sampler, one sitting ------------------------------------


def test_guaranteed_limit_m() -> None:
    def item(
        ctrs: list[dict[str, Any]], init: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        return {"spec": {"containers": ctrs, "initContainers": init or []}}

    def c(req: str | None, lim: str | None) -> dict[str, Any]:
        r: dict[str, Any] = {}
        if req is not None:
            r["requests"] = {"cpu": req}
        if lim is not None:
            r["limits"] = {"cpu": lim}
        return {"resources": r}

    assert qr.guaranteed_limit_m(item([c("250m", "250m"), c("0.1", "100m")])) == 350
    assert qr.guaranteed_limit_m(item([c(None, "1")])) == 1000  # request defaults to the limit
    assert qr.guaranteed_limit_m(item([c("100m", "200m")])) is None  # Burstable
    assert qr.guaranteed_limit_m(item([c("100m", None)])) is None  # no limit (EG controller)
    sidecar = {**c("50m", "50m"), "restartPolicy": "Always"}
    plain_init = c("1", None)  # a run-to-completion init container does not count
    assert qr.guaranteed_limit_m(item([c("210m", "210m")], [sidecar, plain_init])) == 260
    assert (
        qr.guaranteed_limit_m(
            item([c("210m", "210m")], [{**c("10m", "50m"), "restartPolicy": "Always"}])
        )
        is None
    )


def test_rq_rule() -> None:
    assert qr.rq_rule(50.0, 0.5) == (pytest.approx(50.0), 50)
    r50, r_q = qr.rq_rule(50.32, 0.468 / 0.95)
    assert r50 == pytest.approx(51.07, abs=0.01) and r_q == 50
    assert qr.rq_rule(49.9, 0.5)[1] == 45  # rounded down to a multiple of 5


def test_rq_table_busiest_pod(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    d = make_run(tmp_path, "cal")
    out = qr.rq_table(str(d))
    names = [r["name"] for r in out["pods"]]
    assert names == ["postgres-0", "svc-0"]  # sorted by use ÷ limit
    assert out["pods"][1]["fraction"] == pytest.approx(0.5)
    b = out["busiest"]
    assert b["name"] == "postgres-0" and b["fraction"] == pytest.approx(0.25 / 0.3)
    assert out["r50"] == pytest.approx(50.0 * 0.5 / (0.25 / 0.3)) and out["r_q"] == 30
    assert out["recheck_needed"] and out["svc_only_r50_d053"] == pytest.approx(93.08)
    qr.cmd_rq([str(d)])
    assert json.loads((d / "rq.json").read_text(encoding="utf-8"))["r_q"] == 30
    assert "R_q = 30" in capsys.readouterr().out


def host_jsonl(n: int = 10, boots: tuple[str, str] = ("b1", "b1"), stop: bool = True) -> str:
    """Samples 1 s apart from T0_VM: user 100 ticks/s (1 core), idle 250/s, steal 10/s,
    CPU PSI some 0.1 s per s; load1 1.5."""

    def facts(when: str, boot: str, t: float) -> dict[str, Any]:
        return {
            "kind": "facts",
            "when": when,
            "t": t,
            "boot_id": boot,
            "cpu_model": "AMD EPYC 7763",
        }

    lines = [json.dumps(facts("start", boots[0], T0_VM - 1))]
    for i in range(n):
        cpu = [100 * i, 0, 0, 250 * i, 0, 0, 0, 10 * i, 0, 0]
        psi = {"some": {"avg10": 10.0, "total": 100_000 * i}, "full": {"avg10": 0.0, "total": 0}}
        rec = {"kind": "sample", "t": T0_VM + i, "cpu": cpu, "psi_cpu": psi, "loadavg": [1.5, 1, 1]}
        lines.append(json.dumps(rec))
    if stop:
        lines.append(json.dumps(facts("stop", boots[1], T0_VM + n)))
    return "\n".join(lines) + "\n" + '{"kind": "sample", "t": 12'  # cut-off last line


def test_parse_host_samples_and_window(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "host.jsonl"
    p.write_text(host_jsonl(), encoding="utf-8")
    samples, facts = qr.parse_host_samples(str(p))
    assert len(samples) == 10 and len(facts) == 2
    w = qr.host_window(samples, T0_VM + 2.5, T0_VM + 6.5)
    assert w["samples"] == 4
    assert w["steal_pct"] == pytest.approx(100 * 10 / 360)
    assert w["steal_cores"] == pytest.approx(0.1)
    assert w["busy_cores"] == pytest.approx(1.1)
    assert w["psi_some"] == pytest.approx(0.1) and w["psi_full"] == pytest.approx(0.0)
    assert w["load1_median"] == 1.5 and w["load1_max"] == 1.5
    out = qr.host_window(samples, T0_VM + 5, T0_VM + 20)  # beyond the samples
    assert math.isnan(out["steal_pct"]) and math.isnan(out["psi_some"])


def test_one_sitting(tmp_path: pathlib.Path) -> None:
    def check(text: str, windows: list[list[float]]) -> str:
        p = tmp_path / "h.jsonl"
        p.write_text(text, encoding="utf-8")
        samples, facts = qr.parse_host_samples(str(p))
        return str(qr.one_sitting(facts, samples, windows)["status"])

    inside = [[T0_VM + 2.5, T0_VM + 6.5]]
    assert check(host_jsonl(), inside) == "held"
    assert check(host_jsonl(boots=("b1", "b2")), inside) == "not held"  # restarted
    assert check(host_jsonl(), [[T0_VM + 2.5, T0_VM + 30]]) == "not held"  # run after the samples
    assert check(host_jsonl(stop=False), inside) == "unknown"


def test_series_linux_end_to_end(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    s = tmp_path / "series"
    s.mkdir()
    r1 = make_run(s, "run1", sent=100, linux=True)
    r2 = make_run(s, "run2", sent=105, linux=True)
    tsv = "seed\trc\tresult\trun_dir\tarm\n"
    tsv += f"91820\t0\tIT svc_healthy (it): PASS 6/6 checks\t{r1}\ton\n"
    tsv += f"91821\t0\tIT svc_healthy (it): PASS 6/6 checks\t{r2}\ton\n"
    (s / "series.tsv").write_text(tsv, encoding="utf-8")
    h = tmp_path / "host.jsonl"
    h.write_text(host_jsonl(), encoding="utf-8")
    qr.cmd_series([str(s), str(h)], expected_runs=2)
    rep = json.loads((s / "qualification_report.json").read_text(encoding="utf-8"))
    v = rep["verdict"]
    assert v["a"] and v["b"] and v["b_ratio"] == pytest.approx(1.05) and v["verdict"] == "PASS"
    assert v["one_sitting"] == "held" and rep["host_sampler_samples"] == 10
    r = rep["runs"][0]
    assert r["host"]["steal_pct"] == pytest.approx(100 * 10 / 360)
    assert r["host_load1_before"] == 0.75 and r["steal_pct_before"] == 0.125
    assert rep["first_half"]["steal_pct_mean"] == pytest.approx(100 * 10 / 360)
    out = capsys.readouterr().out
    assert "one sitting: held" in out and "D-054 verdict PASS" in out
    h.write_text(host_jsonl(boots=("b1", "b2")), encoding="utf-8")
    qr.cmd_series([str(s), str(h)], expected_runs=2)
    rep = json.loads((s / "qualification_report.json").read_text(encoding="utf-8"))
    assert rep["verdict"]["verdict"] == "VOID" and rep["one_sitting"]["status"] == "not held"


def test_host_window_io_and_memory_psi(tmp_path: pathlib.Path) -> None:
    """P-OPS1b (D-058 (g)): IO and memory PSI as the stalled fraction of the window; files of
    the P-OPS1a sampler (CPU PSI only) give NaN for them."""
    lines = []
    for i in range(10):
        lines.append(
            json.dumps(
                {
                    "kind": "sample",
                    "t": T0_VM + i,
                    "cpu": [100 * i, 0, 0, 250 * i, 0, 0, 0, 0, 0, 0],
                    "psi_cpu": {"some": {"total": 100_000 * i}, "full": {"total": 0}},
                    "psi_io": {"some": {"total": 50_000 * i}, "full": {"total": 20_000 * i}},
                    "psi_memory": {"some": {"total": 10_000 * i}, "full": {"total": 0}},
                    "loadavg": [1.0, 1, 1],
                }
            )
        )
    p = tmp_path / "host.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    samples, _ = qr.parse_host_samples(str(p))
    w = qr.host_window(samples, T0_VM + 2.5, T0_VM + 6.5)
    assert w["psi_io_some"] == pytest.approx(0.05) and w["psi_io_full"] == pytest.approx(0.02)
    assert w["psi_mem_some"] == pytest.approx(0.01) and w["psi_mem_full"] == pytest.approx(0.0)
    p.write_text(host_jsonl(), encoding="utf-8")
    old = qr.host_window(qr.parse_host_samples(str(p))[0], T0_VM + 2.5, T0_VM + 6.5)
    assert math.isnan(old["psi_io_some"]) and math.isnan(old["psi_mem_full"])
    assert old["psi_some"] == pytest.approx(0.1)
    half = qr.half_summary(
        [
            {
                "c_w_ms": None,
                "thermal": {"pressure": {}, "residency": {}},
                "p99_ms": {},
                "pass": True,
                "host": w,
            }
        ]
    )
    assert half["psi_io_some_mean"] == pytest.approx(0.05)
    assert half["psi_mem_some_mean"] == pytest.approx(0.01)


# --- editor rule (P-M2.3b, D-062) and the pilot's R_B0 rule (D-063) ------------------------------


def editor_recs(rates: list[float], agent: float = 0.3, t0: float = 1000.0) -> list[dict[str, Any]]:
    """Editor records every 5 s; rates[i] = editor cores over interval i."""
    out, e, a = [], 0.0, 0.0
    for i in range(len(rates) + 1):
        out.append(
            {
                "kind": "editor",
                "t": t0 + 5 * i,
                "editor_cpu_s": e,
                "agent_cpu_s": a,
                "agent_child_cpu_s": 0.0,
                "editor_procs": 7,
                "ext_hosts": 1,
                "agent_procs": 1,
            }
        )
        if i < len(rates):
            e += rates[i] * 5
            a += agent * 5
    return out


def test_editor_window_verdicts() -> None:
    w = qr.editor_window(editor_recs([0.02] * 40), 1010.0, 1190.0)
    assert w["verdict"] == "within cap"
    assert w["editor_mean_cores"] == pytest.approx(0.02) and w[
        "editor_max_5s_cores"
    ] == pytest.approx(0.02)
    assert w["agent_mean_cores"] == pytest.approx(0.3) and w["agent_present"]
    assert w["editor_procs_max"] == 7 and w["ext_hosts_max"] == 1
    spike = [0.02] * 40
    spike[10] = 0.30  # one 5 s interval above 0.25; mean (0.0270) still under 0.05
    w = qr.editor_window(editor_recs(spike), 1010.0, 1190.0)
    assert w["verdict"] == "noise-void" and w["editor_mean_cores"] < qr.EDITOR_MEAN_CAP
    w = qr.editor_window(editor_recs([0.06] * 40), 1010.0, 1190.0)  # mean over 0.05
    assert w["verdict"] == "noise-void" and w["editor_max_5s_cores"] < qr.EDITOR_5S_CAP
    edge = qr.editor_window(editor_recs([0.05] * 40), 1010.0, 1190.0)  # inclusive bounds
    assert edge["verdict"] == "within cap"
    assert qr.editor_window(editor_recs([0.0] * 4), 1010.0, 1190.0)["verdict"] == "no data"
    assert qr.editor_window([], 1010.0, 1190.0)["verdict"] == "no data"


def test_parse_editor_records_skips_other_kinds(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "host.jsonl"
    lines = [json.dumps(r, separators=(",", ":")) for r in editor_recs([0.01, 0.01])]
    lines.insert(1, '{"kind":"editor_set","t":1001,"members":[]}')
    lines.insert(2, '{"kind":"sample","t":1001.5,"cpu":[0,0,0,0,0,0,0,0,0,0]}')
    lines.append('{"kind":"editor","t":10')  # cut-off line
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    recs = qr.parse_editor_records(str(p))
    assert [r["t"] for r in recs] == [1000.0, 1005.0, 1010.0]


def prow(
    seed: int, rate: float, u: float, ok: bool = True, editor: str = "within cap"
) -> dict[str, Any]:
    return {
        "seed": seed,
        "rate": rate,
        "busiest_fraction": u,
        "pass": ok,
        "editor": editor,
        "busiest_pod": "graybench/postgres-0",
    }


def test_r_b0_rule() -> None:
    rows = [
        prow(1, 55, 0.47),
        prow(2, 60, 0.51),
        prow(3, 65, 0.56),
        prow(4, 55, 0.46),
        prow(5, 60, 0.52),
        prow(6, 65, 0.57),
        prow(7, 55, 0.48),
        prow(8, 60, 0.50),
        prow(9, 65, 0.55),
    ]
    r = qr.r_b0_rule(rows)
    assert r["r_b0"] == 60
    assert [x["qualifies"] for x in r["rates"]] == [True, True, True]
    # a FAIL at 60 removes it; 55 (|0.47 − 0.5| = 0.03) beats 65 (0.06)
    rows[4] = prow(5, 60, 0.52, ok=False)
    assert qr.r_b0_rule(rows)["r_b0"] == 55
    # a noise-void run is excluded and its valid repeat counts
    base = [
        prow(1, 55, 0.47),
        prow(2, 60, 0.51),
        prow(3, 65, 0.56),
        prow(4, 55, 0.46),
        prow(5, 60, 0.95, editor="noise-void"),
        prow(5, 60, 0.52),
        prow(6, 65, 0.57),
        prow(7, 55, 0.48),
        prow(8, 60, 0.50),
        prow(9, 65, 0.55),
    ]
    r = qr.r_b0_rule(base)
    assert r["r_b0"] == 60 and r["rates"][1]["valid_runs"] == 3
    assert r["rates"][1]["mean_busiest_fraction"] == pytest.approx(0.51)
    # tie ⇒ the lower rate
    tie = [prow(i, 55, 0.45) for i in range(3)] + [prow(i, 60, 0.55) for i in range(3, 6)]
    assert qr.r_b0_rule(tie)["r_b0"] == 55
    # only 2 valid runs at a rate ⇒ it does not qualify; none ⇒ None
    short = [prow(1, 55, 0.5), prow(2, 55, 0.5), prow(3, 55, 0.5, editor="noise-void")]
    assert qr.r_b0_rule(short) == {"rates": qr.r_b0_rule(short)["rates"], "r_b0": None}
    assert qr.r_b0_rule([prow(1, 55, math.nan)] * 3)["r_b0"] is None
