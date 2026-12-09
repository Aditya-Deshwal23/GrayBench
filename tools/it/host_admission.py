"""Session admission before a measured campaign on the codespace host (P-OPS1b, D-058 (d)).

  host_admission.py --campaign-dir <.graybench-data/…> --seed <seed>
                    --idle-timeout-min <min> --billing free|paid [--rate <campaign req/s>]
                    [--host-sampler-out <host.jsonl>] [--out <admission.json>]
                    [--experiment <name>]

Operational text: deploy/TESTBED.md §13.8. Runs once per codespace session, before the session's
first measured run. Six stages in order; the first failing stage refuses the session (STOP;
D-058 (d): never recalibrate inside a campaign) and the later stages are NOT RUN:

  host_facts         the host is D-058 (a)'s: CPU model "AMD EPYC 7763 64-Core Processor",
                     1 socket × 2 cores × 2 threads, nproc 4, cgroup v2, a codespace
                     ($CODESPACE_NAME), docker NCPU 4, /proc/pressure/{cpu,io,memory} present; the
                     user declares the idle timeout (240 min) and the billing (free quota only).
                     Kernel and Docker versions are recorded, not gated. Otherwise not admitted
                     (re-qualification per D-054, or the user's decision).
  deploy_record      .graybench-data/deploy-records/latest.json (tools/it/deploy_record.py):
                     profile m4, host cs-epyc7763, no override (not calibration-only), git clean,
                     the live helm revision, deployed in this boot (same boot_id); its
                     experiment overlay (TESTBED_EXPERIMENT, a tracked values file, not an
                     override) is the one given by --experiment (default none; P-M2.3b, D-064).
  images             the recorded image refs are the live bin/image/*.ref, none "-dirty", and
                     each ref file was written after this boot (make images ran this session).
  kind_up            tools/it/test_kind_up.sh: "IT kind_up: PASS" and "check svc_pods: PASS 5/5".
  host_sampler       tools/it/host_sampler.py is running: the newest start record in its file has
                     this boot_id, no stop record follows it, the newest sample is ≤ 5 s old.
  calibration_check  (D-066, 2026-12-09; amends D-058 (d) stage 6) one tools/it/test_svc_healthy.sh
                     run in mode it, 240 s with a 60 s warm-up, sampler on, always at 55 req/s
                     (the reference's rate, whatever the campaign's rate; --rate is recorded
                     only) and the given seed, output under <campaign-dir>/admission/: "PASS 6/6
                     checks" and list / search / export means within ±15 % of the qualified
                     host's measured means at 55 req/s (REFERENCE_MS: P-OPS1a series
                     91820–91839, mean of the 20 run means; not the design targets 35 / 70 /
                     260 ms); and (P-M2.3b, D-062) the run's measured window within the editor
                     cap (host sampler "editor" records: editor mean ≤ 0.05 cores, no 5 s
                     interval above 0.25; "no data" refuses too). Host descriptors (D-066 (3),
                     report-only): c_w and Postgres CPU per request of the check run.

Writes the JSON result (default <campaign-dir>/admission-<UTC>.json) and prints one line per
stage. Exit 0 = admitted, 1 = refused. The evaluate_* functions are pure (unit tests:
tools/it/tests/test_host_admission.py); gather_host_facts() is shared with
tools/it/deploy_record.py. Standard library only (run with python3 -I).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from typing import Any

FORMAT = "graybench-host-admission v1"
ADMITTED = {
    "host_id": "cs-epyc7763",
    "cpu_model": "AMD EPYC 7763 64-Core Processor",
    "sockets": 1,
    "cores_per_socket": 2,
    "threads_per_core": 2,
    "nproc": 4,
    "cgroup": "v2",
    "docker_ncpu": 4,
    "idle_timeout_min": 240,
    "billing": "free",
}
PROFILE = "m4"
# D-066: the qualified host's measured class means at 55 req/s — P-OPS1a qualification series
# 91820–91839 (deploy/TESTBED.md §13.6; archive p-ops1a.tar.gz, SHA-256 3b8675f4…c50609), mean
# of the 20 runs' class means (mode it, 240 s, 60 s warm-up). Replaces D-058 (d)'s design
# targets 35 / 70 / 260 ms.
REFERENCE_MS = {"list": 32.838, "search": 73.571, "export": 270.070}
REFERENCE_DESCRIPTORS = {"c_w_ms": 6.878, "postgres_cpu_per_request_ms": 7.77}  # same series
TOLERANCE = 0.15
CHECK_RATE = 55  # D-066 (2): always the reference's rate
CHECK_MODE = "it"
CAL_DURATION_S = 240
CAL_WARMUP_S = 60
SAMPLER_MAX_AGE_S = 5.0
STAGES = ("host_facts", "deploy_record", "images", "kind_up", "host_sampler", "calibration_check")
RECORD_FORMAT = "graybench-deploy-record v1"


# --- facts ----------------------------------------------------------------------------------------


def _run(cmd: list[str], timeout: float = 30) -> str:
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def parse_lscpu(text: str) -> dict[str, Any]:
    """Model name and topology from `lscpu` (LC_ALL=C)."""
    kv = {}
    for line in text.splitlines():
        k, sep, v = line.partition(":")
        if sep:
            kv[k.strip()] = v.strip()

    def num(key: str) -> int | None:
        v = kv.get(key, "")
        return int(v) if v.isdigit() else None

    return {
        "cpu_model": kv.get("Model name", ""),
        "sockets": num("Socket(s)"),
        "cores_per_socket": num("Core(s) per socket"),
        "threads_per_core": num("Thread(s) per core"),
    }


def parse_boottime_darwin(text: str) -> float | None:
    m = re.search(r"sec = (\d+)", text)
    return float(m.group(1)) if m else None


def gather_host_facts() -> dict[str, Any]:
    """Facts of this machine (Linux codespace or the Darwin development host)."""
    system = platform.system()
    f: dict[str, Any] = {
        "os": system,
        "kernel": platform.release(),
        "nproc": os.cpu_count(),
        "codespace": os.environ.get("CODESPACE_NAME", ""),
        "docker_server": _run(["docker", "version", "--format", "{{.Server.Version}}"]),
        "docker_ncpu": None,
    }
    ncpu = _run(["docker", "info", "--format", "{{.NCPU}}"])
    f["docker_ncpu"] = int(ncpu) if ncpu.isdigit() else None
    if system == "Linux":
        f.update(parse_lscpu(_run(["lscpu"])))
        f["boot_id"] = _read("/proc/sys/kernel/random/boot_id").strip()
        btime = re.search(r"^btime (\d+)", _read("/proc/stat"), re.M)
        f["boot_time"] = float(btime.group(1)) if btime else None
        mem = re.search(r"^MemTotal:\s+(\d+)", _read("/proc/meminfo"), re.M)
        f["mem_total_kb"] = int(mem.group(1)) if mem else None
        if os.path.exists("/sys/fs/cgroup/cgroup.controllers"):
            f["cgroup"] = "v2"
        else:
            f["cgroup"] = "v1" if os.path.isdir("/sys/fs/cgroup") else "none"
        f["psi"] = {k: os.path.exists(f"/proc/pressure/{k}") for k in ("cpu", "io", "memory")}
    else:
        packages = _run(["sysctl", "-n", "hw.packages"])
        phys = _run(["sysctl", "-n", "hw.physicalcpu"])
        logical = _run(["sysctl", "-n", "hw.logicalcpu"])
        sockets = int(packages) if packages.isdigit() else None
        cores = int(phys) if phys.isdigit() else None
        threads = int(logical) if logical.isdigit() else None
        f["cpu_model"] = _run(["sysctl", "-n", "machdep.cpu.brand_string"])
        f["sockets"] = sockets
        f["cores_per_socket"] = cores // sockets if cores and sockets else None
        f["threads_per_core"] = threads // cores if threads and cores else None
        f["boot_id"] = _run(["sysctl", "-n", "kern.bootsessionuuid"])
        f["boot_time"] = parse_boottime_darwin(_run(["sysctl", "-n", "kern.boottime"]))
        mem = _run(["sysctl", "-n", "hw.memsize"])
        f["mem_total_kb"] = int(mem) // 1024 if mem.isdigit() else None
        f["cgroup"] = "none"
        f["psi"] = {"cpu": False, "io": False, "memory": False}
    return f


# --- evaluation (pure) ----------------------------------------------------------------------------


def evaluate_host_facts(f: dict[str, Any], idle_timeout_min: int, billing: str) -> list[str]:
    a = ADMITTED
    r = []
    if f.get("cpu_model") != a["cpu_model"]:
        r.append(f"cpu_model: '{f.get('cpu_model')}' is not '{a['cpu_model']}'")
    topo = (f.get("sockets"), f.get("cores_per_socket"), f.get("threads_per_core"))
    want = (a["sockets"], a["cores_per_socket"], a["threads_per_core"])
    if topo != want:
        r.append(
            "topology: sockets × cores × threads "
            f"{' × '.join(str(x) for x in topo)} is not {' × '.join(str(x) for x in want)}"
        )
    if f.get("nproc") != a["nproc"]:
        r.append(f"nproc: {f.get('nproc')} is not {a['nproc']}")
    if f.get("cgroup") != a["cgroup"]:
        r.append(f"cgroup: {f.get('cgroup')} is not {a['cgroup']}")
    if not f.get("codespace"):
        r.append("codespace: $CODESPACE_NAME is empty (not a GitHub Codespace)")
    if f.get("docker_ncpu") != a["docker_ncpu"]:
        r.append(f"docker_ncpu: {f.get('docker_ncpu')} is not {a['docker_ncpu']}")
    psi = f.get("psi") or {}
    missing = [k for k in ("cpu", "io", "memory") if not psi.get(k)]
    if missing:
        r.append(f"psi: /proc/pressure/{{{','.join(missing)}}} missing")
    if idle_timeout_min != a["idle_timeout_min"]:
        r.append(f"idle_timeout: declared {idle_timeout_min} min, not {a['idle_timeout_min']}")
    if billing != a["billing"]:
        r.append(f"billing: declared '{billing}', not free quota only")
    return r


def evaluate_deploy_record(
    rec: dict[str, Any] | None,
    live_revision: int | None,
    facts: dict[str, Any],
    experiment: str = "",
) -> list[str]:
    if rec is None:
        return [
            "record_missing: no .graybench-data/deploy-records/latest.json "
            "(deploy with tools/deploy-testbed.sh)"
        ]
    if rec.get("format") != RECORD_FORMAT:
        return [f"record_format: '{rec.get('format')}'"]
    r = []
    if rec.get("profile") != PROFILE:
        r.append(f"profile: '{rec.get('profile')}' is not '{PROFILE}'")
    if rec.get("host") != ADMITTED["host_id"]:
        r.append(f"host: '{rec.get('host')}' is not '{ADMITTED['host_id']}'")
    if rec.get("calibration_only") or rec.get("env_overrides"):
        r.append(f"override: calibration-only deploy, overrides {rec.get('env_overrides')}")
    if (rec.get("experiment") or "") != experiment:
        r.append(
            f"experiment: deployed with overlay '{rec.get('experiment') or ''}', "
            f"campaign needs '{experiment}'"
        )
    if (rec.get("git") or {}).get("dirty") is not False:
        r.append(
            "git_dirty: deployed from a tree with uncommitted changes "
            f"({(rec.get('git') or {}).get('head')})"
        )
    rev = (rec.get("helm") or {}).get("revision")
    if live_revision is None or rev != live_revision:
        r.append(f"helm_revision: record {rev}, live release {live_revision}")
    if (rec.get("host_facts") or {}).get("boot_id") != facts.get("boot_id"):
        r.append(
            "session: deployed in boot "
            f"{(rec.get('host_facts') or {}).get('boot_id')}, this boot is "
            f"{facts.get('boot_id')}"
        )
    return r


def evaluate_images(
    rec: dict[str, Any], live: dict[str, dict[str, Any]], boot_time: float | None
) -> list[str]:
    r = []
    imgs = rec.get("images") or {}
    if not imgs:
        r.append("image_missing: the deploy record lists no images")
    for name, im in sorted(imgs.items()):
        ref = str(im.get("ref", ""))
        if ref.endswith("-dirty"):
            r.append(f"image_dirty: {name} {ref} was built from a tree with uncommitted changes")
        cur = live.get(name)
        if cur is None or (cur.get("ref"), cur.get("id")) != (im.get("ref"), im.get("id")):
            r.append(
                f"image_mismatch: {name} record {ref} {str(im.get('id'))[:19]} "
                f"vs live bin/image/{name}.ref {cur}"
            )
        mt = im.get("ref_file_mtime")
        if boot_time is None or mt is None or float(mt) < boot_time:
            r.append(f"image_session: {name} ref written at {mt}, before this boot ({boot_time})")
    return r


def evaluate_kind_up(output: str) -> list[str]:
    r = []
    if not re.search(r"^IT kind_up: PASS ", output, re.M):
        last = [x for x in output.splitlines() if x.startswith("IT kind_up:")]
        r.append(f"kind_up: {last[-1] if last else 'no verdict line'}")
    if not re.search(r"^check svc_pods: PASS 5/5 ", output, re.M):
        line = [x for x in output.splitlines() if x.startswith("check svc_pods:")]
        r.append(f"svc_pods: {line[-1] if line else 'no svc_pods check'}")
    return r


def evaluate_host_sampler(lines: list[str] | None, boot_id: str, now: float) -> list[str]:
    if lines is None:
        return ["sampler_missing: no host sampler file"]
    recs = []
    for line in lines:
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    starts = [
        i for i, x in enumerate(recs) if x.get("kind") == "facts" and x.get("when") == "start"
    ]
    if not starts:
        return ["sampler_session: no start record"]
    i = starts[-1]
    r = []
    if recs[i].get("boot_id") != boot_id:
        r.append(
            f"sampler_session: started in boot {recs[i].get('boot_id')}, this boot is {boot_id}"
        )
    if any(x.get("kind") == "facts" and x.get("when") == "stop" for x in recs[i:]):
        r.append("sampler_stopped: a stop record follows the newest start")
    samples = [x for x in recs[i:] if x.get("kind") == "sample"]
    age = now - float(samples[-1]["t"]) if samples else None
    if age is None or age > SAMPLER_MAX_AGE_S:
        r.append(f"sampler_stale: newest sample {'none' if age is None else f'{age:.1f} s old'}")
    return r


def evaluate_calibration(output: str, report: dict[str, Any] | None) -> list[str]:
    r = []
    if not re.search(rf"^IT svc_healthy \({CHECK_MODE}\): PASS 6/6 checks", output, re.M):
        last = [x for x in output.splitlines() if x.startswith("IT svc_healthy")]
        r.append(f"calibration_verdict: {last[-1] if last else 'no verdict line'}")
    if report is None:
        r.append("calibration_report: no svc_report.json")
        return r
    by = {c.get("class"): c for c in report.get("classes", [])}
    for cls, ref in REFERENCE_MS.items():
        mean = (by.get(cls) or {}).get("mean_ms")
        if not isinstance(mean, (int, float)) or mean != mean:
            r.append(f"calibration_mean: {cls} has no mean")
            continue
        dev = mean / ref - 1
        if abs(dev) > TOLERANCE:
            r.append(
                f"calibration_mean: {cls} {mean:.2f} ms is {dev:+.1%} vs the qualified host's "
                f"{ref:g} ms (±15 %)"
            )
    return r


def host_descriptors(
    cw_ms: float | None, containers: dict[str, dict[str, Any]], window_s: float, n_w: int
) -> dict[str, Any]:
    """D-066 (3), report-only: c_w and Postgres CPU per request (Postgres container cores over the
    measured window × window ÷ window requests), each beside the series reference."""
    pg = [
        v["cores"]
        for v in containers.values()
        if v.get("role") == "postgres" and v.get("container") == "postgres"
    ]
    pg_ms = pg[0] * window_s * 1e3 / n_w if pg and n_w > 0 and window_s > 0 else None
    return {
        "c_w_ms": cw_ms,
        "postgres_cpu_per_request_ms": pg_ms,
        "reference": REFERENCE_DESCRIPTORS,
    }


def evaluate_calibration_editor(ew: dict[str, Any] | None) -> list[str]:
    """D-062: the calibration-check run's measured window must be within the editor cap."""
    if ew is None:
        return ["calibration_editor: no run window (no run directory)"]
    if ew.get("verdict") == "within cap":
        return []
    return [
        f"calibration_editor: {ew.get('verdict')} (editor mean "
        f"{ew.get('editor_mean_cores')} cores, max 5 s {ew.get('editor_max_5s_cores')})"
    ]


# --- driver ---------------------------------------------------------------------------------------


def _live_refs(root: str) -> dict[str, dict[str, Any]]:
    out = {}
    d = os.path.join(root, "bin", "image")
    for name in ("svc", "picker", "loadgen"):
        p = os.path.join(d, f"{name}.ref")
        if os.path.exists(p):
            parts = _read(p).split()
            out[name] = {"ref": parts[0] if parts else "", "id": parts[1] if len(parts) > 1 else ""}
    return out


def _helm_revision(root: str) -> int | None:
    out = _run(
        [
            os.path.join(root, ".tools", "bin", "helm"),
            "status",
            "graybench",
            "-n",
            "graybench",
            "--kube-context",
            "kind-graybench",
            "-o",
            "json",
        ]
    )
    try:
        return int(json.loads(out)["version"])
    except (ValueError, KeyError, TypeError):
        return None


def _script(root: str, name: str, env: dict[str, str], timeout: float) -> str:
    try:
        r = subprocess.run(
            ["bash", os.path.join(root, "tools", "it", name)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env={**os.environ, **env},
        )
    except subprocess.TimeoutExpired as e:
        return f"{e.stdout or ''}\n(timeout after {timeout:g} s)"
    return r.stdout + r.stderr


def admit(a: argparse.Namespace, root: str) -> dict[str, Any]:
    now = time.time()
    facts = gather_host_facts()
    res: dict[str, Any] = {
        "format": FORMAT,
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "admitted_host": ADMITTED,
        "campaign_dir": a.campaign_dir,
        "campaign_rate": getattr(a, "rate", None),
        "check_rate": CHECK_RATE,
        "seed": a.seed,
        "experiment": getattr(a, "experiment", ""),
        "declared": {"idle_timeout_min": a.idle_timeout_min, "billing": a.billing},
        "facts": facts,
        "checks": [],
    }
    rec: dict[str, Any] | None = None
    rec_path = os.path.join(root, ".graybench-data", "deploy-records", "latest.json")

    def stage(name: str) -> tuple[list[str], dict[str, Any]]:
        nonlocal rec
        if name == "host_facts":
            return evaluate_host_facts(facts, a.idle_timeout_min, a.billing), {}
        if name == "deploy_record":
            rec = json.loads(_read(rec_path)) if os.path.exists(rec_path) else None
            live = _helm_revision(root)
            return evaluate_deploy_record(rec, live, facts, getattr(a, "experiment", "")), {
                "record": rec_path,
                "live_revision": live,
            }
        if name == "images":
            return evaluate_images(rec or {}, _live_refs(root), facts.get("boot_time")), {}
        if name == "kind_up":
            out = _script(root, "test_kind_up.sh", {}, 900)
            lines = [x for x in out.splitlines() if x.startswith(("check ", "IT kind_up"))]
            return evaluate_kind_up(out), {"lines": lines}
        if name == "host_sampler":
            p = a.host_sampler_out
            lines = _read(p).splitlines() if os.path.exists(p) else None
            return evaluate_host_sampler(lines, str(facts.get("boot_id")), time.time()), {"file": p}
        # calibration_check
        data = os.path.join(root, ".graybench-data")
        sub = os.path.relpath(os.path.join(os.path.abspath(a.campaign_dir), "admission"), data)
        env = {
            "SVC_IT_MODE": CHECK_MODE,
            "SVC_IT_RATE": str(CHECK_RATE),
            "SVC_IT_SEED": str(a.seed),
            "SVC_IT_DURATION_S": str(CAL_DURATION_S),
            "SVC_IT_WARMUP_S": str(CAL_WARMUP_S),
            "SVC_IT_SAMPLER": "on",
            "SVC_IT_OUT_SUBDIR": sub,
        }
        out = _script(root, "test_svc_healthy.sh", env, 1200)
        m = re.findall(r"^report: (\S+svc_report\.json)$", out, re.M)
        report = json.loads(_read(m[-1])) if m and os.path.exists(m[-1]) else None
        lines = [
            x for x in out.splitlines() if x.startswith(("check ", "IT svc_healthy", "report:"))
        ]
        reasons = evaluate_calibration(out, report)
        ew = None
        desc: dict[str, Any] | None = None
        if m and os.path.exists(m[-1]):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import qualification_report as qr  # noqa: PLC0415

            try:
                run = qr.load_run(os.path.dirname(m[-1]))
                ew = qr.editor_window(
                    qr.parse_editor_records(a.host_sampler_out), run["t_s"], run["t_e"]
                )
                if run["recs"]:
                    desc = host_descriptors(
                        qr.svc_cpu_per_request_window(run),
                        qr.container_window(run),
                        run["t_e"] - run["t_s"],
                        run["n_w"],
                    )
            except (OSError, ValueError, KeyError) as e:
                ew = {"verdict": "no data", "error": str(e)}
        reasons += evaluate_calibration_editor(ew)
        return reasons, {"env": env, "lines": lines, "editor": ew, "host_descriptors": desc}

    failed = None
    for name in STAGES:
        if failed:
            res["checks"].append({"name": name, "status": "NOT RUN", "reasons": []})
            continue
        reasons, detail = stage(name)
        res["checks"].append(
            {"name": name, "status": "FAIL" if reasons else "PASS", "reasons": reasons, **detail}
        )
        if reasons:
            failed = name
    res["admitted"] = failed is None
    res["stop"] = (
        None
        if failed is None
        else {"stage": failed, "reason": res["checks"][STAGES.index(failed)]["reasons"][0]}
    )
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--campaign-dir", required=True)
    ap.add_argument("--rate", type=int, default=None, help="campaign rate (recorded only, D-066)")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--idle-timeout-min", type=int, required=True)
    ap.add_argument("--billing", choices=("free", "paid"), required=True)
    ap.add_argument("--host-sampler-out", default=".graybench-data/host/host.jsonl")
    ap.add_argument("--out", default="")
    ap.add_argument("--experiment", default="", help="expected TESTBED_EXPERIMENT overlay")
    a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data = os.path.join(root, ".graybench-data")
    if not os.path.abspath(a.campaign_dir).startswith(data + os.sep):
        raise SystemExit(f"--campaign-dir must be under {data}")
    res = admit(a, root)
    os.makedirs(a.campaign_dir, exist_ok=True)
    out = a.out or os.path.join(
        a.campaign_dir,
        f"admission-{res['time_utc'].replace('-', '').replace(':', '').lower()}.json",
    )
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    for c in res["checks"]:
        print(
            f"stage {c['name']}: {c['status']}"
            + (f" — {'; '.join(c['reasons'])}" if c["reasons"] else "")
        )
    verdict = "ADMITTED" if res["admitted"] else f"REFUSED (STOP at {res['stop']['stage']})"
    print(f"host admission: {verdict}; result {out}")
    raise SystemExit(0 if res["admitted"] else 1)


if __name__ == "__main__":
    main()
