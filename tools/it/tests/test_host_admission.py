"""Unit tests for tools/it/host_admission.py (P-OPS1b, D-058 (d); deploy/TESTBED.md §13.8).

One fixture per refusal reason; the admitted fixtures are the D-055 host as TESTBED §13.1
records it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import host_admission as ha  # noqa: E402

BOOT = "8bc5d044-9fa4-4bb1-b067-3cde86cf5254"
BOOT_TIME = 1_765_170_000.0
NOW = BOOT_TIME + 3600


def cs_facts(**over: Any) -> dict[str, Any]:
    f: dict[str, Any] = {
        "os": "Linux",
        "kernel": "6.8.0-1070-azure",
        "nproc": 4,
        "codespace": "redesigned-giggle-wr5g67qgpgqp2vvqg",
        "docker_server": "29.9.2-2",
        "docker_ncpu": 4,
        "cpu_model": "AMD EPYC 7763 64-Core Processor",
        "sockets": 1,
        "cores_per_socket": 2,
        "threads_per_core": 2,
        "boot_id": BOOT,
        "boot_time": BOOT_TIME,
        "mem_total_kb": 16_377_412,
        "cgroup": "v2",
        "psi": {"cpu": True, "io": True, "memory": True},
    }
    f.update(over)
    return f


def mac_facts() -> dict[str, Any]:
    """The development Mac as gather_host_facts() reads it on Darwin (sysctl)."""
    return {
        "os": "Darwin",
        "kernel": "27.0.0",
        "nproc": 10,
        "codespace": "",
        "docker_server": "",
        "docker_ncpu": None,
        "cpu_model": "Apple M5",
        "sockets": 1,
        "cores_per_socket": 10,
        "threads_per_core": 1,
        "boot_id": "mac-boot",
        "boot_time": BOOT_TIME,
        "mem_total_kb": 33_554_432,
        "cgroup": "none",
        "psi": {"cpu": False, "io": False, "memory": False},
    }


def codes(reasons: list[str]) -> list[str]:
    return [r.split(":", 1)[0] for r in reasons]


# --- host_facts ---------------------------------------------------------------------------------


def test_host_facts_admitted() -> None:
    assert ha.evaluate_host_facts(cs_facts(), 240, "free") == []
    # kernel and Docker versions are recorded, not gated (D-058 (a))
    other = cs_facts(kernel="6.9.0-1000-azure", docker_server="30.0.0")
    assert ha.evaluate_host_facts(other, 240, "free") == []


@pytest.mark.parametrize(
    ("over", "code"),
    [
        ({"cpu_model": "AMD EPYC 9V74 80-Core Processor"}, "cpu_model"),
        ({"cores_per_socket": 4, "threads_per_core": 1}, "topology"),
        ({"sockets": 2}, "topology"),
        ({"nproc": 8}, "nproc"),
        ({"cgroup": "v1"}, "cgroup"),
        ({"codespace": ""}, "codespace"),
        ({"docker_ncpu": 2}, "docker_ncpu"),
        ({"psi": {"cpu": True, "io": False, "memory": True}}, "psi"),
        ({"psi": {}}, "psi"),
    ],
)
def test_host_facts_refusals(over: dict[str, Any], code: str) -> None:
    assert codes(ha.evaluate_host_facts(cs_facts(**over), 240, "free")) == [code]


def test_host_facts_declarations() -> None:
    assert codes(ha.evaluate_host_facts(cs_facts(), 30, "free")) == ["idle_timeout"]
    assert codes(ha.evaluate_host_facts(cs_facts(), 240, "paid")) == ["billing"]


def test_mac_is_refused_with_cpu_model_first() -> None:
    r = ha.evaluate_host_facts(mac_facts(), 240, "free")
    assert codes(r)[0] == "cpu_model" and "'Apple M5'" in r[0]
    assert set(codes(r)) == {
        "cpu_model",
        "topology",
        "nproc",
        "cgroup",
        "codespace",
        "docker_ncpu",
        "psi",
    }


def test_parse_lscpu_and_boottime() -> None:
    text = (
        "Architecture:             x86_64\n"
        "Model name:               AMD EPYC 7763 64-Core Processor\n"
        "    Thread(s) per core:   2\n"
        "    Core(s) per socket:   2\n"
        "    Socket(s):            1\n"
    )
    assert ha.parse_lscpu(text) == {
        "cpu_model": "AMD EPYC 7763 64-Core Processor",
        "sockets": 1,
        "cores_per_socket": 2,
        "threads_per_core": 2,
    }
    assert ha.parse_lscpu("")["sockets"] is None
    assert ha.parse_boottime_darwin("{ sec = 1765170000, usec = 12 } Mon Dec  8") == BOOT_TIME
    assert ha.parse_boottime_darwin("") is None


# --- deploy_record and images -------------------------------------------------------------------


def record(**over: Any) -> dict[str, Any]:
    r: dict[str, Any] = {
        "format": "graybench-deploy-record v1",
        "profile": "m4",
        "host": "cs-epyc7763",
        "calibration_only": False,
        "env_overrides": {},
        "git": {"head": "a" * 40, "dirty": False},
        "helm": {"release": "graybench", "revision": 7},
        "host_facts": {"boot_id": BOOT},
        "images": {
            n: {
                "ref": f"graybench/{n}:1653dbb39bc6",
                "id": f"sha256:{n}",
                "ref_file_mtime": BOOT_TIME + 60,
            }
            for n in ("svc", "picker", "loadgen")
        },
    }
    r.update(over)
    return r


LIVE = {
    n: {"ref": f"graybench/{n}:1653dbb39bc6", "id": f"sha256:{n}"}
    for n in ("svc", "picker", "loadgen")
}


def test_deploy_record_admitted() -> None:
    assert ha.evaluate_deploy_record(record(), 7, cs_facts()) == []


@pytest.mark.parametrize(
    ("rec", "live", "code"),
    [
        (None, 7, "record_missing"),
        (record(format="something else"), 7, "record_format"),
        (record(profile=""), 7, "profile"),
        (record(host="mac-m5"), 7, "host"),
        (
            record(calibration_only=True, env_overrides={"TESTBED_CALIBRATION": "7000 240000 257"}),
            7,
            "override",
        ),
        (record(env_overrides={"TESTBED_CALIBRATION": "1 2 3"}), 7, "override"),
        (record(git={"head": "a" * 40, "dirty": True}), 7, "git_dirty"),
        (record(), 8, "helm_revision"),
        (record(), None, "helm_revision"),
        (record(host_facts={"boot_id": "other-boot"}), 7, "session"),
    ],
)
def test_deploy_record_refusals(rec: dict[str, Any] | None, live: int | None, code: str) -> None:
    assert codes(ha.evaluate_deploy_record(rec, live, cs_facts())) == [code]


def test_images_admitted() -> None:
    assert ha.evaluate_images(record(), LIVE, BOOT_TIME) == []


def test_images_refusals() -> None:
    assert codes(ha.evaluate_images(record(images={}), LIVE, BOOT_TIME)) == ["image_missing"]
    dirty = record()
    dirty["images"]["svc"]["ref"] = "graybench/svc:1653dbb39bc6-dirty"
    live = {**LIVE, "svc": {"ref": "graybench/svc:1653dbb39bc6-dirty", "id": "sha256:svc"}}
    assert codes(ha.evaluate_images(dirty, live, BOOT_TIME)) == ["image_dirty"]
    rebuilt = {**LIVE, "picker": {"ref": "graybench/picker:aaaaaaaaaaaa", "id": "sha256:new"}}
    assert codes(ha.evaluate_images(record(), rebuilt, BOOT_TIME)) == ["image_mismatch"]
    old = record()
    old["images"]["loadgen"]["ref_file_mtime"] = BOOT_TIME - 1
    assert codes(ha.evaluate_images(old, LIVE, BOOT_TIME)) == ["image_session"]
    assert codes(ha.evaluate_images(record(), LIVE, None)) == ["image_session"] * 3


# --- kind_up, host sampler, calibration check ---------------------------------------------------

KIND_UP_PASS = (
    "check gateway: PASS Programmed=True\n"
    "check svc_pods: PASS 5/5 svc pods Ready (want 5/5): svc-a Running Ready\n"
    "IT kind_up: PASS 8/8 checks\n"
)


def test_kind_up() -> None:
    assert ha.evaluate_kind_up(KIND_UP_PASS) == []
    four = KIND_UP_PASS.replace("PASS 5/5", "FAIL 4/5").replace(
        "IT kind_up: PASS 8/8 checks", "IT kind_up: FAIL 1/8 checks failed: svc_pods"
    )
    assert codes(ha.evaluate_kind_up(four)) == ["kind_up", "svc_pods"]
    other = KIND_UP_PASS.replace(
        "IT kind_up: PASS 8/8 checks", "IT kind_up: FAIL 1/8 checks failed: gateway"
    )
    assert codes(ha.evaluate_kind_up(other)) == ["kind_up"]
    assert codes(ha.evaluate_kind_up("")) == ["kind_up", "svc_pods"]


def sampler_lines(boot: str = BOOT, last_t: float = NOW - 1, stopped: bool = False) -> list[str]:
    lines = [
        json.dumps({"kind": "facts", "when": "start", "t": NOW - 7200, "boot_id": "old"}),
        json.dumps({"kind": "facts", "when": "stop", "t": NOW - 7100, "boot_id": "old"}),
        json.dumps({"kind": "facts", "when": "start", "t": NOW - 100, "boot_id": boot}),
        json.dumps({"kind": "sample", "t": last_t - 1}),
        json.dumps({"kind": "sample", "t": last_t}),
    ]
    if stopped:
        lines.append(
            json.dumps({"kind": "facts", "when": "stop", "t": last_t + 1, "boot_id": boot})
        )
    return [*lines, '{"kind": "sam']  # a cut-off line is skipped


def test_host_sampler() -> None:
    assert ha.evaluate_host_sampler(sampler_lines(), BOOT, NOW) == []
    assert codes(ha.evaluate_host_sampler(None, BOOT, NOW)) == ["sampler_missing"]
    only_old = sampler_lines()[:2]  # an earlier session's file: started, stopped, no samples
    assert codes(ha.evaluate_host_sampler(only_old, BOOT, NOW)) == [
        "sampler_session",
        "sampler_stopped",
        "sampler_stale",
    ]
    no_start = [x for x in sampler_lines() if '"start"' not in x]
    assert codes(ha.evaluate_host_sampler(no_start, BOOT, NOW)) == ["sampler_session"]
    assert codes(ha.evaluate_host_sampler(sampler_lines(boot="other"), BOOT, NOW)) == [
        "sampler_session"
    ]
    assert codes(ha.evaluate_host_sampler(sampler_lines(stopped=True), BOOT, NOW)) == [
        "sampler_stopped"
    ]
    stale = sampler_lines(last_t=NOW - 30)
    assert codes(ha.evaluate_host_sampler(stale, BOOT, NOW)) == ["sampler_stale"]


CAL_PASS = "check slo: PASS …\nIT svc_healthy (it): PASS 6/6 checks\n"  # D-066: mode it


def cal_report(
    list_ms: float = 32.838, search_ms: float = 73.571, export_ms: float = 270.070
) -> dict[str, Any]:
    return {
        "classes": [
            {"class": "read", "mean_ms": 3.48},
            {"class": "list", "mean_ms": list_ms},
            {"class": "search", "mean_ms": search_ms},
            {"class": "export", "mean_ms": export_ms},
        ]
    }


def test_calibration_check() -> None:
    assert ha.REFERENCE_MS == {"list": 32.838, "search": 73.571, "export": 270.070}  # D-066
    assert ha.evaluate_calibration(CAL_PASS, cal_report()) == []  # the series reference itself
    edges = cal_report(32.838 * 0.851, 73.571 * 1.149, 270.070 * 0.851)  # −14.9 % / +14.9 %
    assert ha.evaluate_calibration(CAL_PASS, edges) == []
    # today's diagnostic list 29.00 ms (−17.1 % vs the design target 35): −11.7 % vs the reference
    assert ha.evaluate_calibration(CAL_PASS, cal_report(list_ms=29.00)) == []
    fail = "IT svc_healthy (it): FAIL 3/6 checks failed: slo non2xx pod_echo\n"
    assert codes(ha.evaluate_calibration(fail, cal_report())) == ["calibration_verdict"]
    assert codes(ha.evaluate_calibration("", cal_report())) == ["calibration_verdict"]
    old_mode = "IT svc_healthy (calibration): PASS 6/6 checks\n"  # D-058's 90 s run: not the check
    assert codes(ha.evaluate_calibration(old_mode, cal_report())) == ["calibration_verdict"]
    assert codes(ha.evaluate_calibration(CAL_PASS, None)) == ["calibration_report"]
    r = ha.evaluate_calibration(CAL_PASS, cal_report(list_ms=32.838 * 0.849))  # −15.1 %
    assert codes(r) == ["calibration_mean"] and "list" in r[0] and "-15.1%" in r[0]
    r = ha.evaluate_calibration(CAL_PASS, cal_report(list_ms=42.44))  # run 91804's list: +29.2 %
    assert codes(r) == ["calibration_mean"] and "+29.2%" in r[0] and "32.838" in r[0]
    r = ha.evaluate_calibration(CAL_PASS, cal_report(search_ms=49.09))  # run 91803: search −33.3 %
    assert codes(r) == ["calibration_mean"] and "search" in r[0]
    r = ha.evaluate_calibration(CAL_PASS, cal_report(export_ms=316.89))  # run 91801: export +17.3 %
    assert codes(r) == ["calibration_mean"] and "export" in r[0]
    nan = cal_report()
    nan["classes"][1]["mean_ms"] = float("nan")
    assert codes(ha.evaluate_calibration(CAL_PASS, nan)) == ["calibration_mean"]


# --- driver: the first failing stage stops admission ---------------------------------------------


def test_admit_stops_at_first_failure(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ha, "gather_host_facts", mac_facts)
    called: list[str] = []
    monkeypatch.setattr(ha, "_script", lambda *a, **k: called.append(a[1]) or "")
    args = argparse.Namespace(
        campaign_dir=str(tmp_path / "campaign"),
        rate=55,
        seed=1,
        idle_timeout_min=240,
        billing="free",
        host_sampler_out=str(tmp_path / "host.jsonl"),
    )
    res = ha.admit(args, str(tmp_path))
    assert res["admitted"] is False and res["stop"]["stage"] == "host_facts"
    assert res["stop"]["reason"].startswith("cpu_model:")
    assert [c["status"] for c in res["checks"]] == ["FAIL"] + ["NOT RUN"] * 5
    assert called == []  # no IT ran


def test_admit_runs_stages_in_order(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ha, "gather_host_facts", cs_facts)
    data = tmp_path / ".graybench-data"
    (data / "deploy-records").mkdir(parents=True)
    (data / "deploy-records" / "latest.json").write_text(json.dumps(record()), encoding="utf-8")
    (tmp_path / "bin" / "image").mkdir(parents=True)
    for n, im in LIVE.items():
        (tmp_path / "bin" / "image" / f"{n}.ref").write_text(
            f"{im['ref']} {im['id']}\n", encoding="utf-8"
        )
    monkeypatch.setattr(ha, "_helm_revision", lambda root: 7)
    monkeypatch.setattr(ha, "_script", lambda root, name, env, timeout: KIND_UP_PASS)
    host = tmp_path / "host.jsonl"
    host.write_text("\n".join(sampler_lines()) + "\n", encoding="utf-8")
    monkeypatch.setattr(ha.time, "time", lambda: NOW)
    args = argparse.Namespace(
        campaign_dir=str(data / "campaign"),
        rate=55,
        seed=1,
        idle_timeout_min=240,
        billing="free",
        host_sampler_out=str(host),
    )
    # a campaign rate other than 55: recorded, but the check still runs at 55 (D-066)
    args.rate = 60
    res = ha.admit(args, str(tmp_path))
    assert res["campaign_rate"] == 60 and res["check_rate"] == 55
    # the stub returns kind_up output to the calibration run too: no PASS 6/6 there
    assert [c["status"] for c in res["checks"]] == ["PASS"] * 5 + ["FAIL"]
    assert res["stop"]["stage"] == "calibration_check"
    cal = res["checks"][-1]
    assert cal["env"]["SVC_IT_MODE"] == "it" and cal["env"]["SVC_IT_RATE"] == "55"
    assert cal["env"]["SVC_IT_DURATION_S"] == "240" and cal["env"]["SVC_IT_WARMUP_S"] == "60"
    assert cal["host_descriptors"] is None  # no run directory in the stub
    assert cal["env"]["SVC_IT_OUT_SUBDIR"] == "campaign/admission"


# --- P-M2.3b additions: experiment overlay (D-064) and the editor cap (D-062) ---------------------


def test_deploy_record_experiment() -> None:
    assert ha.evaluate_deploy_record(record(experiment="b0"), 7, cs_facts(), "b0") == []
    assert codes(ha.evaluate_deploy_record(record(), 7, cs_facts(), "b0")) == ["experiment"]
    assert codes(ha.evaluate_deploy_record(record(experiment="b0"), 7, cs_facts())) == [
        "experiment"
    ]


def test_calibration_editor() -> None:
    assert ha.evaluate_calibration_editor({"verdict": "within cap"}) == []
    for ew in ({"verdict": "noise-void", "editor_mean_cores": 0.09}, {"verdict": "no data"}, None):
        assert codes(ha.evaluate_calibration_editor(ew)) == ["calibration_editor"]


# --- D-066 (3): host descriptors (report-only) ----------------------------------------------------


def test_host_descriptors() -> None:
    ctr = {
        "postgres-x/postgres": {"role": "postgres", "container": "postgres", "cores": 0.4336},
        "postgres-x/exporter": {"role": "postgres", "container": "exporter", "cores": 0.5},
        "svc-a/svc": {"role": "svc", "container": "svc", "cores": 0.27},
    }
    d = ha.host_descriptors(6.820, ctr, 60.0, 3271)  # run 91810: 54.52 req/s × 60 s
    assert d["c_w_ms"] == 6.820
    assert d["postgres_cpu_per_request_ms"] == pytest.approx(0.4336 * 60 * 1e3 / 3271)
    assert d["reference"] == {"c_w_ms": 6.878, "postgres_cpu_per_request_ms": 7.77}
    assert ha.host_descriptors(None, {}, 60.0, 3271)["postgres_cpu_per_request_ms"] is None
    assert ha.host_descriptors(6.8, ctr, 60.0, 0)["postgres_cpu_per_request_ms"] is None
