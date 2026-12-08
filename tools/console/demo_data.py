"""Console demo data: extraction, bundling and validation (task C3 stage 1, D-056, ui-context
Amendment UI-A2).

Contract: ``console/demo-data/CONTRACT.md`` (``graybench.console.demo-data/1``). Three fixtures and
a manifest:

* ``recorded-run.json`` — one recorded healthy run of the P-OPS1a qualification series (codespace,
  profile M4): every request (send time, class, gateway, pod, latency, status) and per-second per-
  pod CPU and per-class p50/p99. The run is chosen by one rule only: the series runs sorted by c_w
  (window svc CPU per request; ties by seed), the lower median (index (n - 1) // 2, i.e. the 10th of
  20). Routing as recorded: Envoy's own balancing, no picker.
* ``routing-proof.json`` — the P-M5.1 integration tests (picker stub on P2, development Mac) from
  their local raw reports, run ids as named in ``deploy/TESTBED.md`` §11.2.
* ``simulation.json`` — frozen ``sim/gb5`` confirmatory results (read-only): C3-CG2 against the
  native and deployable baselines of PREREG5 H3, per PRIMARY scenario.
* ``manifest.json`` — provenance: every source with its SHA-256, run id, seed, machine, commit and
  image tags, the extraction-script commit and whether the tree was clean.

Usage (repository root, ``python3 -I``):
  demo_data.py extract --archive .graybench-data/archive/p-ops1a.tar.gz \
      --it-dir .graybench-data/it \
      --sim-results sim/gb5/results --out console/demo-data/v1
  demo_data.py bundle --fixtures console/demo-data/v1 --out <file.js>
  demo_data.py validate console/demo-data/v1

Every input is opened read-only; the archive is read in memory (never extracted). Standard library
only."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import tarfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = "graybench.console.demo-data/1"
SCRIPT_REL = "tools/console/demo_data.py"
SERIES_DIR = "stability/p-ops1a/p-ops1a-series"
HOST_LOG = "host/p-ops1a-host.jsonl"
RECORDED_MAX_BYTES = 2_000_000
SELECTION_RULE = (
    "P-OPS1a qualification series (20 runs, seeds 91820-91839): runs sorted by c_w_ms "
    "(window svc pod CPU per request, qualification_report.json; ties by seed); the lower median, "
    "index (n - 1) // 2 = the 10th of 20. No other selection."
)
SELECTION_WORDS = (
    "The 20-run healthy series on this machine, sorted by CPU time per request; this run is "
    "the lower "
    "median (10th of 20). No other selection."
)
ROUTING_AS_RECORDED = "Envoy's own balancing (Envoy Gateway default); no picker in the path"
# The P-M5.1 IT runs named in deploy/TESTBED.md section 11.2 (the converged config_dump run, not
# the first attempt).
ROUTING_RUNS = (
    (
        "config_dump",
        "it-config-dump-20261207t130818z",
        "Envoy configuration matches the routing design",
    ),
    (
        "header_order",
        "it-header-order-20261207t130919z",
        "Forged client headers never reach the picker or pod",
    ),
    ("picker_echo", "it-picker-echo-20261207t131112z", "Requests reach the pod the picker chose"),
)
ROUTING_MACHINE = "Development Mac (kind in Docker Desktop)"
ROUTING_NOTE = "Functional check on a development machine, not a measurement"
SIM_FILES = ("conf_means_np99_aff.csv", "conf_effects_v2_vs_all.csv", "conf_regret.csv")
SIM_TABLES = "tables/results_tables.md"
SIM_SUBJECT = "c3cg2_pg"
# PREREG5 H3 "deployable and native" comparators, in the order PREREG5 names them.
SIM_BASELINES = ("lor", "rr", "envoy_od", "orca_cls", "peakpc")
SIM_ARMS: dict[str, str] = {
    "c3cg2_pg": "C3-CG2 (GrayBench picker, one per gateway)",
    "lor": "Least request (Envoy Gateway default)",
    "rr": "Round robin",
    "envoy_od": "Least request + outlier detection",
    "orca_cls": "Per-class load reports (approximation of Envoy CSWRR/ORCA)",
    "peakpc": "Per-class Peak-EWMA",
}
# Plain-words reading of sim/gb5/scen5.py SC5 (PRIMARY family). Fault multiplier = 1 + sigma at
# full ramp; the faulted pod is drawn per seed unless the scenario names it; capacity = per-pod
# concurrency (default 4)
# (sim/frozen/gripsim2/engine.py); default fault window 40-75 s of a 100 s run; 5 pods.
SIM_SCENARIOS: dict[str, tuple[str, str]] = {
    "h2": ("control", "2 gateways, equal shares; no fault"),
    "h4u": ("control", "4 gateways, unequal shares; no fault"),
    "cell2": ("fault", "2 gateways; list requests 8x slower on one pod"),
    "cell4u": ("fault", "4 gateways, unequal shares; list requests 8x slower on one pod"),
    "fleet2": ("control", "2 gateways; every pod 2x slower for all classes"),
    "classw2": ("control", "2 gateways; complex requests 3x slower on every pod"),
    "burst2u": ("control", "2 gateways, unequal shares; load doubles for 25 s"),
    "bypass2": ("fault", "3 gateways, one without the picker; list requests 8x slower on one pod"),
    "capdrop2": (
        "control",
        "2 gateways; per-pod concurrency drops from 4 to 3 at 50 s, unannounced",
    ),
    "cell4e": ("fault", "4 gateways, equal shares; list requests 8x slower on one pod"),
    "cell8z": ("fault", "8 gateways, skewed shares; list requests 8x slower on one pod"),
    "mild2": ("fault", "2 gateways; list requests 2x slower on one pod"),
    "two4u": ("fault", "4 gateways, unequal shares; list requests 6x slower on two pods"),
    "multi4u": ("fault", "4 gateways; list and complex requests 6x slower on one pod"),
    "shift4": ("fault", "4 gateways whose shares reverse mid-run; list 8x slower on one pod"),
    "inter4u": ("fault", "4 gateways; list requests 8x slower on one pod, 4 s on in every 8 s"),
    "cpu4u": ("fault", "4 gateways; CPU contention on one pod (all classes, by CPU use)"),
    "pool2": ("fault", "2 gateways; starved database pool on one pod (database-heavy classes)"),
}

Json = dict[str, Any]


class DemoDataError(Exception):
    """An input does not have the expected content; nothing is written."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def nearest_rank(values: Sequence[int], p: float) -> int:
    """Nearest-rank percentile (as runner collect.py and tools/it/stall_timeline.py):
    sorted[ceil(p n) - 1]."""
    if not values:
        raise DemoDataError("percentile of no values")
    s = sorted(values)
    return s[max(1, math.ceil(p * len(s))) - 1]


def _git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip() if out.returncode == 0 else ""


def script_provenance() -> Json:
    """The extraction script's own commit (last commit touching it), HEAD, and whether the tree
    was clean when the extraction started (read before any output is written)."""
    script = (ROOT / SCRIPT_REL).read_bytes()
    status = _git("status", "--porcelain")
    return {
        "script": SCRIPT_REL,
        "script_sha256": sha256(script),
        "script_commit": _git("log", "-1", "--format=%H", "--", SCRIPT_REL) or None,
        "repo_head": _git("rev-parse", "HEAD") or None,
        "tree_clean": status == "",
    }


# ------------------------------------------------------------------------------------------------
# Recorded run
# ------------------------------------------------------------------------------------------------


class Archive:
    """Read members of a .tar.gz in memory and remember the SHA-256 of every member read."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = sha256(self.data)
        self._tar = tarfile.open(fileobj=io.BytesIO(self.data), mode="r:gz")
        self.names = set(self._tar.getnames())
        self.read_log: dict[str, str] = {}

    def read(self, name: str) -> bytes:
        member = self._tar.getmember(name) if name in self.names else None
        f = self._tar.extractfile(member) if member is not None and member.isfile() else None
        if f is None:
            raise DemoDataError(f"archive {self.path.name}: missing member {name}")
        data = f.read()
        self.read_log[name] = sha256(data)
        return data

    def json(self, name: str) -> Any:
        return json.loads(self.read(name))


def select_run(report: Json) -> tuple[Json, int, int]:
    """(selected run, its 1-based rank, n) by SELECTION_RULE."""
    runs = report.get("runs")
    if not isinstance(runs, list) or not runs:
        raise DemoDataError("qualification_report.json: no runs")
    ranked = sorted(runs, key=lambda r: (float(r["c_w_ms"]), int(r["seed"])))
    index = (len(ranked) - 1) // 2
    return ranked[index], index + 1, len(ranked)


def _ready(pod: Json) -> bool:
    conds = pod.get("status", {}).get("conditions", [])
    return any(c.get("type") == "Ready" and c.get("status") == "True" for c in conds)


def _cpu_m(value: str) -> float:
    return float(value[:-1]) if value.endswith("m") else float(value) * 1000


def pod_cpu_limit_m(pod: Json) -> float:
    """Sum of container CPU limits, native sidecars (initContainers with restartPolicy Always)
    included."""
    spec = pod.get("spec", {})
    containers = list(spec.get("containers", []))
    containers += [c for c in spec.get("initContainers", []) if c.get("restartPolicy") == "Always"]
    total = 0.0
    for c in containers:
        lim = c.get("resources", {}).get("limits", {}).get("cpu")
        if lim is None:
            raise DemoDataError(
                f"pod {pod['metadata']['name']}: container {c['name']} has no CPU limit"
            )
        total += _cpu_m(str(lim))
    return total


def topology(pods: Json) -> tuple[list[Json], list[Json], list[Json]]:
    """(gateways, svc pods, other pods) from a ``kubectl get pods -A -o json`` snapshot.

    Gateway ids follow tools/it/test_svc_healthy.sh: Ready Envoy pods sorted by name, envoy-0,
    envoy-1, ..."""
    items = [p for p in pods.get("items", []) if not p["metadata"].get("deletionTimestamp")]

    def app(p: Json) -> str:
        labels = p["metadata"].get("labels", {})
        return str(labels.get("app.kubernetes.io/name") or labels.get("app") or "")

    envoy = sorted(
        (
            p
            for p in items
            if p["metadata"]["namespace"] == "envoy-gateway-system"
            and p["metadata"]["name"].startswith("envoy-")
            and not p["metadata"]["name"].startswith("envoy-gateway-")
            and _ready(p)
        ),
        key=lambda p: p["metadata"]["name"],
    )
    gateways = [
        {
            "id": f"envoy-{i}",
            "pod": p["metadata"]["name"],
            "node": p["spec"].get("nodeName"),
            "cpu_limit_m": pod_cpu_limit_m(p),
        }
        for i, p in enumerate(envoy)
    ]
    svc = sorted(
        (p for p in items if p["metadata"]["namespace"] == "graybench" and app(p) == "svc"),
        key=lambda p: p["metadata"]["name"],
    )
    pods_out = [
        {
            "uid": p["metadata"]["uid"],
            "name": p["metadata"]["name"],
            "node": p["spec"].get("nodeName"),
            "cpu_limit_m": pod_cpu_limit_m(p),
        }
        for p in svc
    ]
    others = [
        {
            "role": app(p),
            "name": p["metadata"]["name"],
            "node": p["spec"].get("nodeName"),
            "cpu_limit_m": pod_cpu_limit_m(p),
        }
        for p in sorted(items, key=lambda p: p["metadata"]["name"])
        if p["metadata"]["namespace"] == "graybench" and app(p) == "postgres"
    ]
    if len(gateways) != 2 or len(pods_out) != 5:
        raise DemoDataError(
            f"expected 2 Ready Envoy pods and 5 svc pods, got {len(gateways)} and {len(pods_out)}"
        )
    return gateways, pods_out, others


def parse_requests(
    raw_gz: bytes, t0_us: int, classes: list[str], gateways: list[str], pods: list[str]
) -> Json:
    """Column arrays, ordered by send time then loadgen id: t_send_us (from t0), latency_us, class,
    gateway, pod
    (indexes into the given lists; -1 = no pod echo), status (HTTP; 0 = no response), lid."""
    rows: list[tuple[int, int, int, int, int, int, str]] = []
    with gzip.open(io.BytesIO(raw_gz), "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["class"] not in classes:
                raise DemoDataError(f"request {r['lid']}: unknown class {r['class']}")
            if r["gateway"] not in gateways:
                raise DemoDataError(f"request {r['lid']}: unknown gateway {r['gateway']}")
            pod = pods.index(r["pod"]) if r.get("pod") in pods else -1
            done = int(r["t_done_us"] or 0)
            latency = done - int(r["t_send_us"]) if done else -1
            rows.append(
                (
                    int(r["t_send_us"]) - t0_us,
                    latency,
                    classes.index(r["class"]),
                    gateways.index(r["gateway"]),
                    pod,
                    int(r["status"]) if not r.get("err") else 0,
                    str(r["lid"]),
                )
            )
    rows.sort(key=lambda x: (x[0], x[6]))
    keys = ("t_send_us", "latency_us", "class", "gateway", "pod", "status", "lid")
    return {k: [row[i] for row in rows] for i, k in enumerate(keys)}


def per_second_classes(req: Json, classes: list[str], duration_s: int) -> Json:
    """Per send-second (bin k = [k, k+1) s after t0) and class: n and nearest-rank p50/p99 (ms)
    of 2xx responses."""
    lat: dict[tuple[int, int], list[int]] = {}
    for t, latency, c, status in zip(
        req["t_send_us"], req["latency_us"], req["class"], req["status"], strict=True
    ):
        if 200 <= status < 300 and latency >= 0:
            lat.setdefault((t // 1_000_000, c), []).append(latency)
    out: Json = {"n": {}, "p50_ms": {}, "p99_ms": {}}
    for ci, name in enumerate(classes):
        ns: list[int] = []
        p50: list[float | None] = []
        p99: list[float | None] = []
        for k in range(duration_s):
            v = lat.get((k, ci), [])
            ns.append(len(v))
            p50.append(nearest_rank(v, 0.50) / 1000 if v else None)
            p99.append(nearest_rank(v, 0.99) / 1000 if v else None)
        out["n"][name], out["p50_ms"][name], out["p99_ms"][name] = ns, p50, p99
    return out


def check_against_timeline(
    classes_ps: Json, timeline: Json, classes: list[str], duration_s: int
) -> int:
    """Every per-second p50/p99 must equal timeline.json's client-side bins (same rule).

    Returns the number of cells compared."""
    bins = {int(b["k"]): b for b in timeline.get("bins", [])}
    compared = 0
    for name in classes:
        for k in range(duration_s):
            mine = classes_ps["p99_ms"][name][k]
            theirs = bins.get(k, {}).get("classes", {}).get(name)
            if theirs is not None and int(theirs.get("n", 0)) == 0:
                theirs = None  # timeline.json writes an empty bin as n 0 with NaN percentiles
            if mine is None and theirs is None:
                continue
            if mine is None or theirs is None:
                raise DemoDataError(
                    f"second {k} class {name}: present here or in timeline.json only"
                )
            for q, key in (("p50_ms", "p50"), ("p99_ms", "p99")):
                if abs(classes_ps[q][name][k] - float(theirs[key])) > 1e-9:
                    raise DemoDataError(f"second {k} class {name} {q}: differs from timeline.json")
            if classes_ps["n"][name][k] != int(theirs["n"]):
                raise DemoDataError(f"second {k} class {name} n: differs from timeline.json")
            compared += 1
    return compared


def per_second_cpu(timeline: Json, names: list[str], duration_s: int) -> Json:
    """Per second, per pod: CPU cores (pod cgroup, sampler v2, 1 s bins of timeline.json), rounded
    to 0.1 millicore."""
    bins = {int(b["k"]): b for b in timeline.get("bins", [])}
    out: Json = {}
    for name in names:
        series: list[float | None] = []
        for k in range(duration_s):
            cores = bins.get(k, {}).get("pods", {}).get(name, {}).get("cores")
            series.append(round(float(cores), 4) if cores is not None else None)
        out[name] = series
    return out


def _passed(result: str) -> Json:
    m = re.search(r"PASS (\d+)/(\d+) checks", result)
    if not m:
        raise DemoDataError(f"selected run did not pass: {result!r}")
    return {"passed": int(m[1]), "of": int(m[2])}


def build_recorded_run(archive: Archive) -> tuple[Json, Json]:
    """(recorded-run fixture, its manifest entry)."""
    report = archive.json(f"{SERIES_DIR}/qualification_report.json")
    run, rank, n = select_run(report)
    run_id = str(run["run_dir"]).rstrip("/").split("/")[-1]
    base = f"{SERIES_DIR}/{run_id}"
    summary = archive.json(f"{base}/loadgen_summary.json")
    svc_report = archive.json(f"{base}/svc_report.json")
    timeline = archive.json(f"{base}/timeline.json")
    pods_json = archive.json(f"{base}/pods_before.json")
    if summary["run_id"] != run_id or int(summary["seed"]) != int(run["seed"]):
        raise DemoDataError("loadgen_summary.json does not match the selected run")
    gateways, pods, others = topology(pods_json)
    classes = [str(c["class"]) for c in svc_report["classes"]]
    duration_s = int(summary["phases"][-1]["end_s"])
    window = summary["measured_window"]
    req = parse_requests(
        archive.read(f"{base}/requests.jsonl.gz"),
        int(summary["t0_us"]),
        classes,
        [g["id"] for g in gateways],
        [p["uid"] for p in pods],
    )
    if len(req["lid"]) != int(summary["sent"]):
        raise DemoDataError(f"{len(req['lid'])} request records, loadgen sent {summary['sent']}")
    classes_ps = per_second_classes(req, classes, duration_s)
    compared = check_against_timeline(classes_ps, timeline, classes, duration_s)
    cpu_names = (
        [p["name"] for p in pods] + [g["pod"] for g in gateways] + [o["name"] for o in others]
    )
    cpu = per_second_cpu(timeline, cpu_names, duration_s)
    host = [
        json.loads(line)
        for line in archive.read(HOST_LOG).decode().splitlines()
        if '"facts"' in line
    ]
    facts = [h for h in host if h.get("kind") == "facts"]
    if not facts or len({(h["boot_id"], h["cpu_model"]) for h in facts}) != 1:
        raise DemoDataError("host facts missing or not one sitting")
    fact = facts[0]
    images = sorted(
        {
            str(c["image"])
            for p in pods_json["items"]
            if p["metadata"]["namespace"]
            in ("graybench", "envoy-gateway-system", "graybench-system")
            for c in p["spec"].get("initContainers", []) + p["spec"]["containers"]
        }
    )
    date = f"{run_id.split('-')[-1][0:4]}-{run_id.split('-')[-1][4:6]}-{run_id.split('-')[-1][6:8]}"
    machine = (
        f"GitHub Codespace, {fact['nproc']} vCPU ({fact['cpu_model']}), "
        f"{round(int(fact['mem_total_kb']) / 1024 / 1024)} GB"
    )
    fixture: Json = {
        "contract": CONTRACT,
        "kind": "recorded_run",
        "label": "Recorded run",
        "run": {
            "run_id": run_id,
            "date": date,
            "machine": machine,
            "seed": int(summary["seed"]),
            "routing": ROUTING_AS_RECORDED,
            "rate_per_s": float(window["target_rate_per_s"]),
            "duration_s": duration_s,
            "warmup_s": int(window["start_s"]),
            "measured_window_s": [int(window["start_s"]), int(window["end_s"])],
            "sent": int(summary["sent"]),
            "counts_by_status": summary["counts_by_status"],
            "selection": {
                "words": SELECTION_WORDS,
                "rank": rank,
                "of": n,
                "cpu_ms_per_request": float(run["c_w_ms"]),
            },
            "checks_passed": _passed(str(run["result"])),
        },
        "classes": [
            {
                "name": str(c["class"]),
                "slo_ms": float(c["slo_ms"]),
                "target_mean_ms": float(c["target_ms"]),
                "window": {
                    "n": int(c["n"]),
                    "non2xx": int(c["non2xx"]),
                    "mean_ms": float(c["mean_ms"]),
                    "p50_ms": float(c["p50_ms"]),
                    "p99_ms": float(c["p99_ms"]),
                    "max_ms": float(c["max_ms"]),
                },
            }
            for c in svc_report["classes"]
        ],
        "gateways": gateways,
        "pods": pods,
        "other_pods": others,
        "requests": {
            "units": {
                "t_send_us": "µs after the loadgen run start (t0)",
                "latency_us": "µs, send to response",
            },
            "columns": req,
        },
        "per_second": {
            "bin": "1 s of the loadgen run clock: second k = [k, k+1) s after t0; "
            "requests by send time",
            "classes": classes_ps,
            "pod_cpu_cores": cpu,
            "cpu_source": (
                "pod cgroup cpu usage per 1 s bin (stall sampler v2, timeline.json; "
                "alignment to the loadgen clock within the 1 s sampling interval)"
            ),
        },
    }
    entry: Json = {
        "file": "recorded-run.json",
        "label": "Recorded run",
        "run_id": run_id,
        "seed": int(summary["seed"]),
        "machine": machine,
        "host_facts": {
            k: fact[k] for k in ("cpu_model", "kernel", "nproc", "mem_total_kb", "docker_server")
        },
        "images": images,
        "loadgen_version": summary["version"],
        "image_tag_commit_prefix": str(summary["version"]).removesuffix("-dirty"),
        "selection_rule": SELECTION_RULE,
        "checks": {"per_second_vs_timeline_cells": compared, "requests": len(req["lid"])},
        "record": "deploy/TESTBED.md section 13.6 (series), D-055",
        "archive": {"path": ".graybench-data/archive/p-ops1a.tar.gz", "sha256": archive.sha256},
        "sources": [{"path": k, "sha256": v} for k, v in sorted(archive.read_log.items())],
    }
    return fixture, entry


# ------------------------------------------------------------------------------------------------
# Routing proof
# ------------------------------------------------------------------------------------------------

_CHECK = re.compile(r"^check (?P<name>\S+): (?P<result>PASS|FAIL)\b ?(?P<detail>.*)$")


def parse_report(text: str) -> tuple[list[Json], list[str]]:
    """(checks, other lines) of an IT report.txt."""
    checks: list[Json] = []
    other: list[str] = []
    for line in text.splitlines():
        m = _CHECK.match(line)
        if m:
            checks.append({"name": m["name"], "result": m["result"], "detail": m["detail"]})
        elif line.strip():
            other.append(line)
    return checks, other


def build_routing_proof(it_dir: Path) -> tuple[Json, Json]:
    tests: list[Json] = []
    sources: list[Json] = []
    for test, run_id, title in ROUTING_RUNS:
        run = it_dir / test / run_id
        report = run / "report.txt"
        if not report.is_file():
            raise DemoDataError(f"missing {report}")
        data = report.read_bytes()
        sources.append(
            {"path": f".graybench-data/it/{test}/{run_id}/report.txt", "sha256": sha256(data)}
        )
        checks, other = parse_report(data.decode())
        if not checks:
            raise DemoDataError(f"{report}: no check lines")
        stamp = run_id.split("-")[-1]
        item: Json = {
            "test": test,
            "title": title,
            "run_id": run_id,
            "date": f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}",
            "passed": sum(1 for c in checks if c["result"] == "PASS"),
            "checks": checks,
            "notes": other,
        }
        summary_path = run / "loadgen_summary.json"
        if summary_path.is_file():
            sdata = summary_path.read_bytes()
            sources.append(
                {
                    "path": f".graybench-data/it/{test}/{run_id}/loadgen_summary.json",
                    "sha256": sha256(sdata),
                }
            )
            s = json.loads(sdata)
            item["loadgen"] = {
                "seed": int(s["seed"]),
                "sent": int(s["sent"]),
                "rate_per_s": float(s["phases"][-1]["target_rate_per_s"]),
                "image_tag": s["version"],
            }
        head = re.search(r"evaluated first (\d+) .*; matches (\d+)", "\n".join(other))
        if head:
            item["dispatch"] = {"evaluated": int(head[1]), "matched": int(head[2])}
        tests.append(item)
    fixture: Json = {
        "contract": CONTRACT,
        "kind": "routing_proof",
        "label": "Recorded run",
        "machine": ROUTING_MACHINE,
        "note": ROUTING_NOTE,
        "picker": "stub: picks a uniformly random Ready pod (no GrayBench algorithm yet)",
        "tests": tests,
    }
    entry: Json = {
        "file": "routing-proof.json",
        "label": "Recorded run",
        "run_ids": [r[1] for r in ROUTING_RUNS],
        "machine": ROUTING_MACHINE,
        "images": "graybench/{svc,picker,loadgen}:7e9b9e70f17b-dirty "
        "(deploy/TESTBED.md section 11.2)",
        "record": "deploy/TESTBED.md section 11.2, D-049",
        "selection_rule": "the run ids named in deploy/TESTBED.md section 11.2",
        "sources": sources,
    }
    return fixture, entry


# ------------------------------------------------------------------------------------------------
# Simulation
# ------------------------------------------------------------------------------------------------


def _csv(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode())))


def parse_worst_case(markdown: str) -> dict[str, Json]:
    """T-B rows of results_tables.md: arm -> worst-case regret, 95 % interval, worst scenario."""
    out: dict[str, Json] = {}
    in_tb = False
    for line in markdown.splitlines():
        if line.startswith("### "):
            in_tb = line.startswith("### T-B.")
            continue
        m = re.match(r"^\| \d+ \| (\S+) \| ([\d.]+) \| \[([\d.]+), ([\d.]+)\] \| (\S+) \|$", line)
        if in_tb and m:
            out[m[1]] = {
                "value": float(m[2]),
                "lo": float(m[3]),
                "hi": float(m[4]),
                "scenario": m[5],
            }
    return out


def build_simulation(results: Path, provenance: list[Json]) -> tuple[Json, Json]:
    known = {str(p["repo_path"]): str(p["sha256"]) for p in provenance}
    blobs: dict[str, bytes] = {}
    sources: list[Json] = []
    for name in (*SIM_FILES, SIM_TABLES):
        rel = f"sim/gb5/results/{name}"
        data = (results / name).read_bytes()
        digest = sha256(data)
        if known.get(rel) != digest:
            raise DemoDataError(f"{rel}: SHA-256 differs from sim/PROVENANCE.json")
        blobs[name] = data
        sources.append({"path": rel, "sha256": digest, "provenance": "sim/PROVENANCE.json"})
    means = {r["scenario"]: r for r in _csv(blobs["conf_means_np99_aff.csv"])}
    regret = {r["scenario"]: r for r in _csv(blobs["conf_regret.csv"])}
    effects = {
        (r["scenario"], r["b"]): r
        for r in _csv(blobs["conf_effects_v2_vs_all.csv"])
        if r["a"] == SIM_SUBJECT and r["metric"] == "np99_aff"
    }
    worst = parse_worst_case(blobs[SIM_TABLES].decode())
    arms = [SIM_SUBJECT, *SIM_BASELINES]
    if set(means) != set(SIM_SCENARIOS) or set(regret) != set(SIM_SCENARIOS):
        raise DemoDataError("scenario set differs from the PRIMARY family")
    scenarios: list[Json] = []
    for sc, (role, words) in SIM_SCENARIOS.items():
        scenarios.append(
            {
                "id": sc,
                "role": role,
                "description": words,
                "np99_aff": {a: float(means[sc][a]) for a in arms},
                "regret": {a: float(regret[sc][a]) for a in arms},
                "vs": {
                    b: {
                        "pct": float(effects[(sc, b)]["pct"]),
                        "lo": float(effects[(sc, b)]["lo"]),
                        "hi": float(effects[(sc, b)]["hi"]),
                        "wins": int(effects[(sc, b)]["wins"]),
                        "n": int(effects[(sc, b)]["n"]),
                    }
                    for b in SIM_BASELINES
                },
            }
        )
    fixture: Json = {
        "contract": CONTRACT,
        "kind": "simulation",
        "label": "Simulation",
        "study": "Pre-registered confirmatory simulation (frozen simulator); 30 paired seeds; "
        "18 scenarios",
        "metric": {
            "id": "np99_aff",
            "words": "p99 latency of the affected request classes divided by their latency target, "
            "over the fault "
            "window (lower is better; 1.0 = at the target)",
            "unit": "× target",
        },
        "effect": "mean change of C3-CG2 against the baseline, paired by seed, with its 95 % "
        "interval (Student t)",
        "regret": "scenario mean ÷ the best of all 17 simulated policies in that scenario"
        " (1.0 = the best)",
        "arms": [{"id": a, "name": SIM_ARMS[a]} for a in arms],
        "subject": SIM_SUBJECT,
        "scenarios": scenarios,
        "worst_case_regret": {a: worst[a] for a in arms},
    }
    entry: Json = {
        "file": "simulation.json",
        "label": "Simulation",
        "record": "sim/gb5/PREREG5.md; results/tables/results_tables.md T-B",
        "scenarios_from": "sim/gb5/scen5.py SC5 (PRIMARY), words written for the console",
        "sources": sources,
    }
    return fixture, entry


# ------------------------------------------------------------------------------------------------
# Writing, bundling, validation
# ------------------------------------------------------------------------------------------------


def dumps(obj: Any, compact: bool) -> bytes:
    if compact:
        return (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    return (json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode()


def extract(archive_p: Path, it_dir: Path, sim_results: Path, out: Path) -> Json:
    if not archive_p.is_file():
        raise DemoDataError(f"missing archive {archive_p}")
    generated_by = script_provenance()  # the tree state before anything is written
    provenance = json.loads((ROOT / "sim" / "PROVENANCE.json").read_text(encoding="utf-8"))
    built = [
        build_recorded_run(Archive(archive_p)),
        build_routing_proof(it_dir),
        build_simulation(sim_results, provenance),
    ]
    out.mkdir(parents=True, exist_ok=True)
    entries: list[Json] = []
    for fixture, entry in built:
        data = dumps(fixture, compact=fixture["kind"] == "recorded_run")
        (out / entry["file"]).write_bytes(data)
        entries.append({**entry, "bytes": len(data), "sha256": sha256(data)})
    manifest: Json = {
        "contract": CONTRACT,
        "generated_by": generated_by,
        "fixtures": entries,
    }
    (out / "manifest.json").write_bytes(dumps(manifest, compact=False))
    problems = validate(out)
    if problems:
        raise DemoDataError("; ".join(problems))
    return manifest


def bundle(fixtures: Path, out: Path) -> None:
    """One JS file: window.GRAYBENCH_DEMO = {manifest, recorded_run, routing_proof, simulation}."""
    parts = {
        "manifest": "manifest.json",
        "recorded_run": "recorded-run.json",
        "routing_proof": "routing-proof.json",
        "simulation": "simulation.json",
    }
    obj = {k: json.loads((fixtures / v).read_text(encoding="utf-8")) for k, v in parts.items()}
    text = (
        "// Generated by tools/console/demo_data.py bundle from console/demo-data/v1"
        " (do not edit).\n"
        "window.GRAYBENCH_DEMO = "
        + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


_CODES = re.compile(
    r"\b(?:SRC|UNIT|SIM|SEP|PROXY|K8S(?:-dev)?|RFAULT|CUST|PROD)\b|\b[DR]-0\d\d\b|\bAT-[A-Z]\d\d\b"
    r"|\bP-(?:M|OPS)[0-9.a-z]+\b|\bM\d+\.\d+\b|\bG-(?:A|B0|C0|P|B2)\b|\bGate [A-Z]"
)
_LABELS = {
    "recorded_run": "Recorded run",
    "routing_proof": "Recorded run",
    "simulation": "Simulation",
}


def _texts(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [t for v in obj.values() for t in _texts(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in _texts(v)]
    return []


def validate(directory: Path) -> list[str]:
    """Contract checks; returns the problems found (empty = valid)."""
    problems: list[str] = []
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"manifest.json: {error}"]
    if manifest.get("contract") != CONTRACT:
        problems.append("manifest.json: wrong contract")
    files = {e.get("file"): e for e in manifest.get("fixtures", [])}
    for name in ("recorded-run.json", "routing-proof.json", "simulation.json"):
        entry = files.get(name)
        path = directory / name
        if entry is None or not path.is_file():
            problems.append(f"{name}: missing")
            continue
        data = path.read_bytes()
        if sha256(data) != entry.get("sha256") or len(data) != entry.get("bytes"):
            problems.append(f"{name}: SHA-256 or size differs from manifest.json")
        if not entry.get("sources") or not all(s.get("sha256") for s in entry["sources"]):
            problems.append(f"{name}: sources without SHA-256")
        fx = json.loads(data)
        if fx.get("contract") != CONTRACT or _LABELS.get(fx.get("kind")) != fx.get("label"):
            problems.append(f"{name}: contract, kind or label wrong")
        shown = {k: v for k, v in fx.items() if k not in ("requests",)}
        hits = sorted({m.group(0) for t in _texts(shown) for m in _CODES.finditer(t)})
        if hits:
            problems.append(
                f"{name}: evidence, decision or test codes in UI text: {', '.join(hits)}"
            )
        if fx.get("kind") == "recorded_run":
            if len(data) > RECORDED_MAX_BYTES:
                problems.append(f"{name}: {len(data)} bytes > {RECORDED_MAX_BYTES}")
            cols = fx["requests"]["columns"]
            lengths = {len(v) for v in cols.values()}
            if len(lengths) != 1 or lengths.pop() != fx["run"]["sent"]:
                problems.append(f"{name}: request columns do not all have run.sent rows")
            if cols["t_send_us"] != sorted(cols["t_send_us"]):
                problems.append(f"{name}: requests not ordered by send time")
            if any(k not in fx["run"] for k in ("date", "machine", "run_id")):
                problems.append(f"{name}: run without date, machine or run id")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Console demo data (contract graybench.console.demo-data/1)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("extract", help="extract the fixtures and manifest")
    ex.add_argument("--archive", type=Path, required=True)
    ex.add_argument("--it-dir", type=Path, required=True)
    ex.add_argument("--sim-results", type=Path, required=True)
    ex.add_argument("--out", type=Path, required=True)
    bu = sub.add_parser("bundle", help="wrap the fixtures into one JS file for static prototypes")
    bu.add_argument("--fixtures", type=Path, required=True)
    bu.add_argument("--out", type=Path, required=True)
    va = sub.add_parser("validate", help="check a fixture directory against the contract")
    va.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "extract":
            manifest = extract(args.archive, args.it_dir, args.sim_results, args.out)
            for e in manifest["fixtures"]:
                print(f"{e['file']}: {e['bytes']} bytes, sha256 {e['sha256']}")
            return 0
        if args.cmd == "bundle":
            bundle(args.fixtures, args.out)
            print(f"wrote {args.out}")
            return 0
        problems = validate(args.directory)
        for p in problems:
            print(f"demo-data: {p}", file=sys.stderr)
        print("demo-data: valid" if not problems else f"demo-data: {len(problems)} problem(s)")
        return 0 if not problems else 1
    except (DemoDataError, OSError, KeyError, ValueError) as error:
        print(f"demo-data: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
