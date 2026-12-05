"""Per-run stall timeline for the svc ITs (P-M1.7; report-only: no IT pass criterion uses it).

  stall_timeline.py <run_dir> <sampler_dir | samples.jsonl | -> <loadgen.log> <pods.json> \
                    [<pods.json> …]

Reads <run_dir>/requests.jsonl.gz + loadgen_summary.json, the sampler output — v2 (P-M1.7b,
tools/it/stall_sampler.py): a directory with meta.json, node-<node>.log, pg.jsonl, host.jsonl; v1
(P-M1.7): one samples.jsonl file — the loadgen pod log (`kubectl logs --timestamps`, for the
"schedule ready" line) and one or more `kubectl get pods -A -o json` snapshots (pod UID →
namespace/name/app). Writes <run_dir>/timeline.json and prints a compact summary ("#\t…" lines):
one line per 1 s bin (sent, completed, non-2xx, per-class p50/p99, client side), then the episodes.
With "-" instead of a samples file (sampler off) only the client-side bins and episodes are
produced.

Bins are 1 s of the loadgen run clock: bin k = [k, k+1) s after t0 (requests by t_send_us − t0_us,
completions by t_done_us − t0_us; both loadgen-monotonic). Sampler records are placed on the same
bins through the VM clock: the "schedule ready" log record's "time" (Go time.Now() in the loadgen
pod), the sampler's vm_time (`date` in a kind node) and pg_time (Postgres clock_timestamp()) all
read the same VM kernel CLOCK_REALTIME, so differences are taken within one clock domain only
(architecture.md A3, D-038). host/dstats records are placed through the VM time of their sampler
iteration (v1), or by the anchor rule of stall_sampler.py v2 (host-monotonic duration since the
node reader's launch added to its first VM time). Alignment error: the gap between the
"schedule ready" log call and t0 (no I/O between them) plus the 1 s sampling interval; the
episode window is therefore ±2 s.

Stall episodes (P-M1.7 prompt §2b; thresholds fixed here before any Phase 2 data):
  * per class, the run median of the per-bin p99 (bins with ≥ 1 2xx response of that class);
  * a bin is a stall bin if ≥ 2 classes have per-bin p99 > 2 × their run median, or the bin has
    any non-2xx;
  * consecutive stall bins form one episode; its window is [first − 2, last + 2].
Co-occurrence indicators per episode window (and their base rate over 1-bin windows around
non-stall bins):
  throttle_svc / throttle_pg  a svc / the postgres pod had Δnr_throttled ≥ THROTTLE_BURST in one
                              sample
  vm_psi_jump                 VM-wide /proc/pressure/cpu "some" ≥ PSI_JUMP in a 1 s sample
                              (Δtotal / Δt)
  vm_psi_avg10_max            max VM cpu some avg10 (%) — the literal QUOTA rule needs < 10
  idle_pods_psi               ≥ half of the idle pods (kube-system add-ons, local-path) had
                              cpu.pressure some ≥ IDLE_PSI in one sample
  host_load_spike             a macOS 1-min load sample (±3 s; sampled every 5 s) ≥ run median +
                              HOST_LOAD_JUMP
  pg_checkpoint               a Postgres sample interval overlapping the window shows num_done/
                              num_requested/num_timed, buffers_written, write_time or sync_time
                              increasing
  pg_active_spike             non-idle client backends ≥ max(PG_ACTIVE_MIN, 2 × run median)
  exec_spike                  docker exec round trip ≥ 3 × its run median (context only)
  bystander_psi               in one sample, ≥ half of the unthrottled bystander pods (Envoy, EG
                              controller, idle add-ons; Δnr_throttled = 0 in that sample) had
                              cpu.pressure some ≥ IDLE_PSI. Added 2026-12-05 after a controlled
                              check on this kernel (6.12 linuxkit): one busy pod capped at 100m on
                              an otherwise idle VM raised VM-wide cpu "some" from 0.7 % to 15.4 %
                              (avg10 13.86): CFS throttling alone inflates VM PSI, so VM PSI is not
                              a clean VM-starvation signal here (deploy/TESTBED.md "P-M1.7
                              stabilisation").
Indicators for the PRIMARY attribution rule (user decision, 2026-12-05; fixed before any Phase 2
data was read):
  never-throttled pods        pods with Δnr_throttled = 0 over the whole load window [0, duration)
                              (Envoy, loadgen, depstub, EG controller, add-ons, …)
  unthrottled_rise            in one sample of the window, a never-throttled pod's cpu.pressure
                              some ≥ max(IDLE_PSI, 2 × that pod's run median) — PSI "some" is the
                              time its runnable tasks wait for a CPU, i.e. its scheduling latency —
                              for any Envoy or loadgen pod, or for ≥ half of all never-throttled
                              pods. (No per-request latency of Envoy or loadgen itself is recorded;
                              the docker exec round trip, exec_spike, is the VM-responsiveness
                              latency check and is counted with it by the series report.)
  host_load_within            every macOS load1 sample in the window (±3 s) within
                              [1 − HOST_BAND, 1 + HOST_BAND] × the run median; host_load_high: one
                              above (1 + HOST_BAND) × the run median
  thr_ms_max                  context: largest throttled time (ms) of one svc or postgres pod in
                              one sample of the window
v2 adds (report-only): container-level cpu.stat/cpu.pressure per bin ("containers", mapped to
pod/container names through containerStatuses[].containerID of the pods snapshots), per-episode
container throttling, the node reader's loop lag (VM-clock interval − 1 s; a VM responsiveness
context value; exec_spike stays a v1-only indicator) and the reader loops' own CPU ("sampler").
Standard library only (python3 -I).
"""

from __future__ import annotations

import gzip
import json
import math
import os
import statistics
import sys
from datetime import datetime
from typing import Any

THROTTLE_BURST = 2  # throttled CFS periods (of ≈ 10 per second) in one 1 s sample
PSI_JUMP = 0.10  # VM cpu "some" stall fraction in one 1 s sample
IDLE_PSI = 0.01
HOST_LOAD_JUMP = 1.0
HOST_BAND = 0.5  # primary rule: macOS load within the run baseline ±50 %
PG_ACTIVE_MIN = 4
WINDOW = 2
USER_HZ = 100
IDLE_NS = {"kube-system", "local-path-storage"}
BYSTANDERS = ("envoy", "eg-controller", "idle")
IDLE_BUSY = ("etcd-", "kube-apiserver-", "kube-controller-manager-", "kube-scheduler-")


def pct(v: list[float], p: float) -> float:
    if not v:
        return math.nan
    s = sorted(v)
    return s[max(1, math.ceil(p / 100 * len(s))) - 1]


def role(ns: str, name: str, app: str) -> str:
    if ns == "graybench" and app in ("svc", "postgres", "depstub", "loadgen", "postgres-migrate"):
        return app
    if ns == "envoy-gateway-system":
        return "envoy" if app == "envoy" else "eg-controller"
    if ns in IDLE_NS and not name.startswith(IDLE_BUSY):
        return "idle"
    return "system"


def parse_vm_time(rfc3339: str) -> float:
    # Go RFC3339Nano, e.g. 2026-12-04T18:13:51.807461128Z → epoch seconds (VM CLOCK_REALTIME)
    head, _, frac = rfc3339.rstrip("Z").partition(".")
    base = datetime.fromisoformat(head + "+00:00").timestamp()
    return base + (float("0." + frac) if frac else 0.0)


def schedule_ready_time(log_path: str) -> float:
    for line in open(log_path, encoding="utf-8"):
        i = line.find("{")
        if i < 0:
            continue
        try:
            rec = json.loads(line[i:])
        except json.JSONDecodeError:
            continue
        if rec.get("msg") == "schedule ready":
            return parse_vm_time(rec["time"])
    raise SystemExit(f"no 'schedule ready' line in {log_path}")


def load_pods(paths: list[str]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for p in paths:
        for it in json.load(open(p, encoding="utf-8"))["items"]:
            md = it["metadata"]
            app = md.get("labels", {}).get("app.kubernetes.io/name", "")
            out[md["uid"]] = {
                "ns": md["namespace"],
                "name": md["name"],
                "app": app,
                "role": role(md["namespace"], md["name"], app),
                "node": it["spec"].get("nodeName", ""),
            }
    return out


def load_containers(paths: list[str]) -> dict[str, dict[str, str]]:
    """containerd ID → pod UID / container name, from the pods snapshots."""
    out: dict[str, dict[str, str]] = {}
    for p in paths:
        for it in json.load(open(p, encoding="utf-8"))["items"]:
            st = it.get("status", {})
            for c in (st.get("containerStatuses") or []) + (st.get("initContainerStatuses") or []):
                cid = c.get("containerID", "").rpartition("://")[2]
                if cid:
                    out[cid] = {"pod_uid": it["metadata"]["uid"], "container": c["name"]}
    return out


def _cg_uid(path: str) -> str:
    # …/kubelet-kubepods[-<qos>]-pod<uid with _>.slice → pod UID
    slice_ = [x for x in path.split("/") if "-pod" in x][-1]
    return slice_.rsplit("pod", 1)[1].removesuffix(".slice").replace("_", "-")


def parse_v2_node(text: str, node: str) -> list[dict[str, Any]]:
    """Parse one node reader log (stall_sampler.py v2) into v1-shaped node records.

    Only blocks closed by "E" are kept (the last one may be cut off at stop)."""
    recs: list[dict[str, Any]] = []
    rec: dict[str, Any] | None = None
    cur: dict[str, Any] | None = None
    psi_res = ""
    for line in text.splitlines():
        if line.startswith("T "):
            rec = {
                "kind": "node",
                "node": node,
                "iter": len(recs),
                "vm_time": float(line[2:]),
                "psi": {},
                "node_cg": {},
                "pods": {},
                "containers": {},
            }
            cur, psi_res = None, ""
            continue
        if rec is None:
            continue
        if line == "E":
            recs.append(rec)
            rec, cur = None, None
        elif line.startswith("SELF "):
            rec["self_ticks"] = sum(int(x) for x in line.split()[1:5])
        elif line.startswith("PSI "):
            psi_res = line[4:]
            cur = rec["psi"].setdefault(psi_res, {})
        elif line.startswith("STAT "):
            rec["proc_stat_cpu"] = [int(x) for x in line.split()[2:]]
            cur, psi_res = None, ""
        elif line == "NODECG":
            cur, psi_res = rec["node_cg"], ""
        elif line.startswith("CG "):
            path = line[3:]
            psi_res = ""
            if "/cri-containerd-" in path:
                cid = path.rpartition("/cri-containerd-")[2].removesuffix(".scope")
                cur = rec["containers"].setdefault(cid, {"pod": _cg_uid(path)})
            else:
                cur = rec["pods"].setdefault(_cg_uid(path), {})
        elif cur is not None and line.startswith(("some ", "full ")):
            kind, vals = parse_psi(line)
            cur[kind if psi_res else f"psi_{kind}"] = vals
        elif cur is not None:
            k, _, v = line.partition(" ")
            if v.strip().lstrip("-").isdigit():
                cur[k] = int(v)
    return recs


def parse_psi(line: str) -> tuple[str, dict[str, float]]:
    # "some avg10=0.00 avg60=0.09 avg300=0.39 total=1184003473"
    kind, *kv = line.split()
    return kind, {k: float(v) for k, v in (x.split("=") for x in kv)}


def load_samples(path: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Sampler records in the v1 shape plus the v2 meta ({} for v1 or no sampler).

    "-": no sampler; a directory: v2 (stall_sampler.py, P-M1.7b); a file: v1 samples.jsonl."""
    if path == "-":
        return [], {}
    if not os.path.isdir(path):
        return [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()], {}
    meta = json.load(open(f"{path}/meta.json", encoding="utf-8"))
    recs: list[dict[str, Any]] = []
    first_vm: dict[str, float] = {}
    for n in meta["nodes"]:
        try:
            text = open(f"{path}/node-{n}.log", encoding="utf-8").read()
        except OSError:
            continue
        nrs = parse_v2_node(text, n)
        if nrs:
            first_vm[n] = nrs[0]["vm_time"]
        recs.extend(nrs)
    for line in open(f"{path}/pg.jsonl", encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            recs.append({"kind": "pg", **json.loads(line)})
    # Host load: duration since the first node reader's launch, added to its first VM time.
    ref = next((n for n in meta["nodes"] if n in first_vm), None)
    if ref is not None:
        for line in open(f"{path}/host.jsonl", encoding="utf-8"):
            if line.strip():
                h = json.loads(line)
                vm = first_vm[ref] + (h["t_host_s"] - meta["launch_t_s"][ref])
                recs.append({"kind": "host", "vm_time": vm, "loadavg": h["loadavg"]})
    return recs, meta


def build(run_dir: str, samples_p: str, log_p: str, pods_ps: list[str]) -> dict[str, Any]:
    summary = json.load(open(f"{run_dir}/loadgen_summary.json", encoding="utf-8"))
    t0 = int(summary["t0_us"])
    dur = float(summary["measured_window"]["end_s"])
    nb = int(math.ceil(dur))
    t_ready = schedule_ready_time(log_p)
    pods = load_pods(pods_ps)
    ctrs = load_containers(pods_ps)

    # --- requests ------------------------------------------------------------------------
    classes: list[str] = []
    lat: dict[tuple[int, str], list[float]] = {}
    sent: dict[int, int] = {}
    done: dict[int, int] = {}
    bad: dict[int, int] = {}
    with gzip.open(f"{run_dir}/requests.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["class"] not in classes:
                classes.append(r["class"])
            ks = (r["t_send_us"] - t0) // 1_000_000
            sent[ks] = sent.get(ks, 0) + 1
            if r["t_done_us"]:
                kd = (r["t_done_us"] - t0) // 1_000_000
                done[kd] = done.get(kd, 0) + 1
            if 200 <= r["status"] < 300 and not r["err"]:
                lat.setdefault((ks, r["class"]), []).append(
                    (r["t_done_us"] - r["t_send_us"]) / 1000
                )
            else:
                bad[ks] = bad.get(ks, 0) + 1
    classes.sort()

    # --- sampler -------------------------------------------------------------------------
    recs, smeta = load_samples(samples_p)
    nodes_recs: dict[str, list[dict[str, Any]]] = {}
    iter_vm: dict[int, float] = {}
    for r in recs:
        if r["kind"] == "node" and "error" not in r:
            nodes_recs.setdefault(r["node"], []).append(r)
            iter_vm.setdefault(r["iter"], r["vm_time"])
    bins: dict[int, dict[str, Any]] = {}

    def b(k: int) -> dict[str, Any]:
        return bins.setdefault(k, {"k": k, "nodes": {}, "pods": {}, "containers": {}})

    def kb(vm: float) -> int:
        return math.floor(vm - t_ready)

    vm_done = False
    for node, rs in sorted(nodes_recs.items()):
        rs.sort(key=lambda r: r["iter"])
        for a, z in zip(rs, rs[1:], strict=False):
            dt = z["vm_time"] - a["vm_time"]
            if dt <= 0:
                continue
            x = b(kb((a["vm_time"] + z["vm_time"]) / 2))
            nb_ = x["nodes"].setdefault(node, {})
            nb_["cores"] = (z["node_cg"]["usage_usec"] - a["node_cg"]["usage_usec"]) / 1e6 / dt
            nb_["psi_some"] = (
                (z["node_cg"]["psi_some"]["total"] - a["node_cg"]["psi_some"]["total"]) / 1e6 / dt
            )
            nb_["exec_ms"] = z.get("exec_ms")
            if "self_ticks" in z:  # v2: node reader loop lag and own CPU
                nb_["loop_lag_ms"] = (dt - 1.0) * 1000
                nb_["loop_cores"] = (z["self_ticks"] - a.get("self_ticks", 0)) / USER_HZ / dt
            for cid, cz in z.get("containers", {}).items():
                ca = a.get("containers", {}).get(cid)
                if not ca or "usage_usec" not in cz or "usage_usec" not in ca:
                    continue
                pm = pods.get(cz["pod"], {"name": cz["pod"][:8], "role": "unknown"})
                cname = ctrs.get(cid, {}).get("container", cid[:12])
                x["containers"][f"{pm['name']}/{cname}"] = {
                    "role": pm["role"],
                    "cores": (cz["usage_usec"] - ca["usage_usec"]) / 1e6 / dt,
                    "d_throttled": cz.get("nr_throttled", 0) - ca.get("nr_throttled", 0),
                    "d_periods": cz.get("nr_periods", 0) - ca.get("nr_periods", 0),
                    "throttled_ms": (cz.get("throttled_usec", 0) - ca.get("throttled_usec", 0))
                    / 1000,
                    "psi_some": (
                        cz.get("psi_some", {}).get("total", 0)
                        - ca.get("psi_some", {}).get("total", 0)
                    )
                    / 1e6
                    / dt,
                }
            if (
                not vm_done
            ):  # VM-wide values are identical on every node: take them from the first node
                for res in ("cpu", "memory", "io"):
                    x[f"vm_psi_{res}_some"] = (
                        (z["psi"][res]["some"]["total"] - a["psi"][res]["some"]["total"]) / 1e6 / dt
                    )
                x["vm_psi_cpu_avg10"] = z["psi"]["cpu"]["some"]["avg10"]
                ps_a, ps_z = a["proc_stat_cpu"], z["proc_stat_cpu"]
                d = [q - p for p, q in zip(ps_a, ps_z, strict=False)]
                x["vm_busy_cores"] = (sum(d) - d[3] - d[4]) / USER_HZ / dt
                x["vm_steal_cores"] = (d[7] if len(d) > 7 else 0) / USER_HZ / dt
            for uid, pz in z["pods"].items():
                pa = a["pods"].get(uid)
                if not pa or "usage_usec" not in pz or "usage_usec" not in pa:
                    continue
                meta = pods.get(uid, {"ns": "?", "name": uid[:8], "app": "", "role": "unknown"})
                x["pods"][meta["name"]] = {
                    "role": meta["role"],
                    "cores": (pz["usage_usec"] - pa["usage_usec"]) / 1e6 / dt,
                    "d_throttled": pz.get("nr_throttled", 0) - pa.get("nr_throttled", 0),
                    "d_periods": pz.get("nr_periods", 0) - pa.get("nr_periods", 0),
                    "throttled_ms": (pz.get("throttled_usec", 0) - pa.get("throttled_usec", 0))
                    / 1000,
                    "psi_some": (
                        (
                            pz.get("psi_some", {}).get("total", 0)
                            - pa.get("psi_some", {}).get("total", 0)
                        )
                        / 1e6
                        / dt
                    ),
                }
        vm_done = True
    host = []
    for r in recs:
        if r["kind"] == "host" and "loadavg" in r and ("vm_time" in r or r["iter"] in iter_vm):
            k = kb(r["vm_time"] if "vm_time" in r else iter_vm[r["iter"]])
            b(k)["host_load1"] = r["loadavg"][0]
            host.append((k, r["loadavg"][0]))
        elif r["kind"] == "dstats" and "rows" in r and r["iter"] in iter_vm:
            end_vm = iter_vm.get(r["iter_end"], iter_vm[r["iter"]])
            k = kb((iter_vm[r["iter"]] + end_vm) / 2)
            b(k)["dstats_cpu_pct"] = {n: v["cpu_pct"] for n, v in r["rows"].items()}
    pg = sorted(
        (r for r in recs if r["kind"] == "pg" and "pg_time" in r), key=lambda r: r["pg_time"]
    )
    pg_iv = []
    for a, z in zip(pg, pg[1:], strict=False):
        ca, cz = a["ckpt"], z["ckpt"]
        ck = {k: cz[k] - ca[k] for k in ca}
        active = sum(v for s, v in z["states"].items() if s != "idle")
        pg_iv.append(
            {
                "k0": kb(a["pg_time"]),
                "k1": kb(z["pg_time"]),
                "ckpt": ck,
                "wal_bytes": z["wal_bytes"] - a["wal_bytes"],
                "active": active,
                "checkpoint": any(ck[k] > 0 for k in ck),
            }
        )
    for iv in pg_iv:
        b(iv["k1"])["pg"] = {
            "active": iv["active"],
            "checkpoint": iv["checkpoint"],
            "ckpt": iv["ckpt"],
            "wal_bytes": iv["wal_bytes"],
        }

    for k in range(nb):
        x = b(k)
        x["sent"] = sent.get(k, 0)
        x["completed"] = done.get(k, 0)
        x["non2xx"] = bad.get(k, 0)
        x["classes"] = {}
        for c in classes:
            v = lat.get((k, c), [])
            x["classes"][c] = {"n": len(v), "p50": pct(v, 50), "p99": pct(v, 99)}
    for k, n in done.items():
        if k >= nb:
            b(k)["completed"] = n

    # --- episodes ------------------------------------------------------------------------
    med = {
        c: statistics.median(
            [bins[k]["classes"][c]["p99"] for k in range(nb) if bins[k]["classes"][c]["n"] > 0]
            or [math.nan]
        )
        for c in classes
    }
    stall = []
    for k in range(nb):
        over = [
            c
            for c in classes
            if bins[k]["classes"][c]["n"] > 0 and bins[k]["classes"][c]["p99"] > 2 * med[c]
        ]
        bins[k]["stall_classes"] = over
        bins[k]["stall"] = len(over) >= 2 or bins[k]["non2xx"] > 0
        if bins[k]["stall"]:
            stall.append(k)
    episodes: list[list[int]] = []
    for k in stall:
        if episodes and k == episodes[-1][-1] + 1:
            episodes[-1].append(k)
        else:
            episodes.append([k])

    host_med = statistics.median([v for _, v in host]) if host else math.nan
    pg_active_med = statistics.median([iv["active"] for iv in pg_iv]) if pg_iv else 0
    exec_all = [
        v.get("exec_ms") for x in bins.values() for v in x["nodes"].values() if v.get("exec_ms")
    ]
    exec_med = statistics.median(exec_all) if exec_all else math.nan
    idle_names = sorted(
        {n for x in bins.values() for n, p in x["pods"].items() if p["role"] == "idle"}
    )
    # never-throttled pods over the load window, with each pod's run median PSI some
    seen: dict[str, dict[str, Any]] = {}
    for k in range(nb):
        for n, p in bins[k]["pods"].items():
            v = seen.setdefault(n, {"role": p["role"], "thr": 0, "psi": []})
            v["thr"] += p["d_throttled"]
            v["psi"].append(p["psi_some"])
    never_thr = {
        n: {"role": v["role"], "psi_median": statistics.median(v["psi"])}
        for n, v in sorted(seen.items())
        if v["thr"] == 0
    }

    def indicators(k0: int, k1: int) -> dict[str, Any]:
        ks = [k for k in range(k0 - WINDOW, k1 + WINDOW + 1) if k in bins]
        xs = [bins[k] for k in ks]
        thr = {"svc": 0, "postgres": 0}
        thr_pods: dict[str, int] = {}
        for x in xs:
            for n, p in x["pods"].items():
                if p["role"] in thr and p["d_throttled"] >= THROTTLE_BURST:
                    thr[p["role"]] += 1
                    thr_pods[n] = max(thr_pods.get(n, 0), p["d_throttled"])
        psi = [x["vm_psi_cpu_some"] for x in xs if "vm_psi_cpu_some" in x]
        avg10 = [x["vm_psi_cpu_avg10"] for x in xs if "vm_psi_cpu_avg10" in x]
        idle_hit = False
        by_hit = False
        by_max = 0.0
        for x in xs:
            hits = [n for n in idle_names if x["pods"].get(n, {}).get("psi_some", 0) >= IDLE_PSI]
            if idle_names and len(hits) * 2 >= len(idle_names):
                idle_hit = True
            by = [
                p for p in x["pods"].values() if p["role"] in BYSTANDERS and p["d_throttled"] == 0
            ]
            by_max = max([by_max] + [p["psi_some"] for p in by])
            if by and sum(p["psi_some"] >= IDLE_PSI for p in by) * 2 >= len(by):
                by_hit = True
        hl = [v for kk, v in host if k0 - WINDOW - 1 <= kk <= k1 + WINDOW + 1]
        un_hit = False
        un_max = 0.0
        un_pods: dict[str, float] = {}
        for x in xs:
            rise = []
            for n, m in never_thr.items():
                v = x["pods"].get(n, {}).get("psi_some")
                if v is None:
                    continue
                un_max = max(un_max, v)
                if v >= max(IDLE_PSI, 2 * m["psi_median"]):
                    rise.append(n)
                    un_pods[n] = max(un_pods.get(n, 0.0), v)
            key = [n for n in rise if never_thr[n]["role"] in ("envoy", "loadgen")]
            if key or (never_thr and len(rise) * 2 >= len(never_thr)):
                un_hit = True
        thr_ms = [p["throttled_ms"] for x in xs for p in x["pods"].values() if p["role"] in thr]
        pgs = [iv for iv in pg_iv if iv["k0"] <= k1 + WINDOW and iv["k1"] >= k0 - WINDOW]
        ex = [v.get("exec_ms") or 0 for x in xs for v in x["nodes"].values()]
        c_thr: dict[str, int] = {}
        for x in xs:
            for n, c in x.get("containers", {}).items():
                if c["d_throttled"] >= THROTTLE_BURST:
                    c_thr[n] = max(c_thr.get(n, 0), c["d_throttled"])
        lag = [v["loop_lag_ms"] for x in xs for v in x["nodes"].values() if "loop_lag_ms" in v]
        role_max: dict[str, float] = {}
        for x in xs:
            for p in x["pods"].values():
                role_max[p["role"]] = max(role_max.get(p["role"], 0.0), p["cores"])
        return {
            "throttle_svc": thr["svc"] > 0,
            "throttle_pg": thr["postgres"] > 0,
            "throttled_pods": thr_pods,
            "vm_psi_jump": bool(psi) and max(psi) >= PSI_JUMP,
            "vm_psi_some_max": max(psi) if psi else math.nan,
            "vm_psi_avg10_max": max(avg10) if avg10 else math.nan,
            "idle_pods_psi": idle_hit,
            "bystander_psi": by_hit,
            "bystander_psi_max": by_max,
            "host_load_max": max(hl) if hl else math.nan,
            "host_load_spike": bool(hl) and max(hl) >= host_med + HOST_LOAD_JUMP,
            "host_load_within": bool(hl)
            and all((1 - HOST_BAND) * host_med <= v <= (1 + HOST_BAND) * host_med for v in hl),
            "host_load_high": bool(hl) and max(hl) > (1 + HOST_BAND) * host_med,
            "unthrottled_rise": un_hit,
            "unthrottled_psi_max": un_max,
            "unthrottled_rise_pods": {n: round(v, 4) for n, v in sorted(un_pods.items())},
            "thr_ms_max": max(thr_ms, default=0.0),
            "pg_checkpoint": any(iv["checkpoint"] for iv in pgs),
            "pg_active_max": max((iv["active"] for iv in pgs), default=0),
            "pg_active_spike": any(
                iv["active"] >= max(PG_ACTIVE_MIN, 2 * pg_active_med) for iv in pgs
            ),
            "exec_spike": bool(ex) and max(ex) >= 3 * exec_med,
            "throttled_containers": c_thr,
            "loop_lag_ms_max": max(lag, default=math.nan),
            "envoy_cores_max": role_max.get("envoy", math.nan),
            "loadgen_cores_max": role_max.get("loadgen", math.nan),
            "vm_busy_cores_max": max((x.get("vm_busy_cores", 0) for x in xs), default=math.nan),
        }

    ep_out = []
    for e in episodes:
        k0, k1 = e[0], e[-1]
        ep_out.append(
            {
                "start": k0,
                "end": k1,
                "duration_s": k1 - k0 + 1,
                "non2xx": sum(bins[k]["non2xx"] for k in e),
                "classes": sorted({c for k in e for c in bins[k]["stall_classes"]}),
                **indicators(k0, k1),
            }
        )
    base_keys = (
        "throttle_svc",
        "throttle_pg",
        "vm_psi_jump",
        "idle_pods_psi",
        "bystander_psi",
        "host_load_spike",
        "pg_checkpoint",
        "pg_active_spike",
        "exec_spike",
        "unthrottled_rise",
        "host_load_within",
        "host_load_high",
    )
    quiet = [k for k in range(WINDOW, nb - WINDOW) if not any(abs(k - s) <= WINDOW for s in stall)]
    base = {key: 0 for key in base_keys}
    quiet_thr_ms = []
    for k in quiet:
        ind = indicators(k, k)
        quiet_thr_ms.append(ind["thr_ms_max"])
        for key in base_keys:
            base[key] += bool(ind[key])

    # Per-second CPU use per pod during the load window [0, nb)
    cpu: dict[str, dict[str, Any]] = {}
    for k in range(nb):
        for n, p in bins[k]["pods"].items():
            c = cpu.setdefault(
                n, {"role": p["role"], "cores": [], "d_throttled": 0, "d_periods": 0}
            )
            c["cores"].append(p["cores"])
            c["d_throttled"] += p["d_throttled"]
            c["d_periods"] += p["d_periods"]
    ctr: dict[str, dict[str, Any]] = {}
    for k in range(nb):
        for n, c in bins[k].get("containers", {}).items():
            v = ctr.setdefault(
                n, {"role": c["role"], "d_throttled": 0, "d_periods": 0, "thr_s": 0.0, "psi": []}
            )
            v["d_throttled"] += c["d_throttled"]
            v["d_periods"] += c["d_periods"]
            v["thr_s"] += c["throttled_ms"] / 1000
            v["psi"].append(c["psi_some"])
    vm_psi = [bins[k]["vm_psi_cpu_some"] for k in range(nb) if "vm_psi_cpu_some" in bins[k]]
    loop_cores: dict[str, list[float]] = {}
    lags: list[float] = []
    for k in range(nb):
        for node, v in bins[k]["nodes"].items():
            if "loop_cores" in v:
                loop_cores.setdefault(node, []).append(v["loop_cores"])
                lags.append(v["loop_lag_ms"])
    sampler = (
        {
            "format": smeta.get("format"),
            "loop_cores_mean": {n: statistics.fmean(v) for n, v in sorted(loop_cores.items())},
            "loop_lag_ms": {"p50": pct(lags, 50), "p99": pct(lags, 99), "max": max(lags)}
            if lags
            else {},
            "spawned_during_run": smeta.get("spawned_during_run"),
            "spawned_per_s_during_run": smeta.get("spawned_per_s_during_run"),
            "host_cpu_s_self": smeta.get("host_cpu_s_self"),
            "host_cpu_s_children": smeta.get("host_cpu_s_children"),
            "run_s": smeta.get("run_s"),
            "errors": smeta.get("errors"),
        }
        if smeta
        else {}
    )
    return {
        "format": "graybench-stall-timeline v2",
        "sampler_info": sampler,
        "vm_psi_cpu_some": {"p50": pct(vm_psi, 50), "p99": pct(vm_psi, 99), "max": max(vm_psi)}
        if vm_psi
        else {},
        "containers": {
            n: {
                "role": v["role"],
                "d_throttled": v["d_throttled"],
                "d_periods": v["d_periods"],
                "throttled_s": v["thr_s"],
                "psi_some_p50": pct(v["psi"], 50),
                "psi_some_max": max(v["psi"]),
            }
            for n, v in sorted(ctr.items())
        },
        "run_dir": run_dir,
        "seed": summary["seed"],
        "sampler": samples_p != "-",
        "t_ready_vm": t_ready,
        "duration_s": dur,
        "thresholds": {
            "stall": "≥ 2 classes per-bin p99 > 2 × run median, or any non-2xx",
            "THROTTLE_BURST": THROTTLE_BURST,
            "PSI_JUMP": PSI_JUMP,
            "IDLE_PSI": IDLE_PSI,
            "HOST_LOAD_JUMP": HOST_LOAD_JUMP,
            "PG_ACTIVE_MIN": PG_ACTIVE_MIN,
            "WINDOW": WINDOW,
        },
        "class_median_p99_ms": med,
        "host_load1_median": host_med,
        "pg_active_median": pg_active_med,
        "exec_ms_median": exec_med,
        "idle_pods": idle_names,
        "never_throttled_pods": never_thr,
        "quiet_thr_ms_max": quiet_thr_ms,
        "episodes": ep_out,
        "quiet_windows": len(quiet),
        "base_counts": base,
        "cpu": {
            n: {
                "role": c["role"],
                "p50": pct(c["cores"], 50),
                "p99": pct(c["cores"], 99),
                "max": max(c["cores"]),
                "n": len(c["cores"]),
                "d_throttled": c["d_throttled"],
                "d_periods": c["d_periods"],
            }
            for n, c in sorted(cpu.items())
        },
        "bins": [bins[k] for k in sorted(bins)],
    }


def fmt_flags(e: dict[str, Any]) -> str:
    keys = (
        "throttle_svc",
        "throttle_pg",
        "vm_psi_jump",
        "idle_pods_psi",
        "bystander_psi",
        "host_load_spike",
        "pg_checkpoint",
        "pg_active_spike",
        "exec_spike",
        "unthrottled_rise",
        "host_load_high",
    )
    return ",".join(k for k in keys if e[k]) or "-"


def main() -> None:
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    run_dir, samples_p, log_p, *pods_ps = sys.argv[1:]
    t = build(run_dir, samples_p, log_p, pods_ps)
    json.dump(
        t,
        open(f"{run_dir}/timeline.json", "w", encoding="utf-8"),
        indent=None,
        separators=(",", ":"),
    )
    eps = t["episodes"]
    cls = list(t["class_median_p99_ms"])
    print("#\t  bin | sent | done | non-2xx | " + " | ".join(f"{c} p50/p99 ms" for c in cls))
    for x in t["bins"]:
        if "classes" not in x:
            continue
        print(
            f"#\t  {x['k']:>3} | {x['sent']:>3} | {x['completed']:>3} | {x['non2xx']} | "
            + " | ".join(
                f"{x['classes'][c]['p50']:.1f}/{x['classes'][c]['p99']:.1f}"
                if x["classes"][c]["n"]
                else "-"
                for c in cls
            )
            + (" | STALL " + ",".join(x["stall_classes"]) if x["stall"] else "")
        )
    print(
        f"#\tstall timeline (report-only): {len(eps)} episodes, "
        f"{sum(e['duration_s'] for e in eps)} stall s of {int(t['duration_s'])}; "
        "class median p99 (ms) "
        + ", ".join(f"{c} {v:.1f}" for c, v in t["class_median_p99_ms"].items())
        + f"; host load1 median {t['host_load1_median']:.2f}"
    )
    for e in eps:
        print(
            f"#\t  episode [{e['start']}, {e['end']}] {e['duration_s']} s, "
            f"non-2xx {e['non2xx']}, classes {e['classes']}; flags {fmt_flags(e)}; "
            f"VM PSI some max {e['vm_psi_some_max']:.1%} avg10 max {e['vm_psi_avg10_max']:.1f}; "
            f"bystander PSI max {e['bystander_psi_max']:.1%}; never-throttled PSI max "
            f"{e['unthrottled_psi_max']:.1%}; host load within ±50 % {e['host_load_within']}; "
            f"throttled {e['throttled_pods']}"
        )
    roles: dict[str, list[str]] = {}
    for c in t["cpu"].values():
        if c["role"] in ("svc", "postgres", "envoy", "loadgen", "depstub"):
            roles.setdefault(c["role"], []).append(
                f"{c['p50']:.3f}/{c['p99']:.3f} thr {c['d_throttled']}/{c['d_periods']}"
            )
    for r, v in sorted(roles.items()):
        print(f"#\t  cpu {r} p50/p99 cores per pod: " + "; ".join(v))
    thr_c = {n: c for n, c in t["containers"].items() if c["d_throttled"]}
    if t["containers"]:
        print(
            "#\t  containers throttled (periods, s): "
            + (
                "; ".join(
                    f"{n} {c['d_throttled']}/{c['d_periods']} {c['throttled_s']:.1f}"
                    for n, c in thr_c.items()
                )
                or "none"
            )
        )
    si = t["sampler_info"]
    if si:
        print(
            f"#\t  sampler {si['format']}: loop CPU (cores) "
            + ", ".join(f"{n} {v:.4f}" for n, v in si["loop_cores_mean"].items())
            + f"; loop lag ms {si['loop_lag_ms']}; host processes spawned during the run "
            f"{si['spawned_during_run']}; host CPU s self/children "
            f"{si['host_cpu_s_self']}/{si['host_cpu_s_children']}; errors {si['errors']}"
        )
    print(
        f"#\t  base rates over {t['quiet_windows']} quiet windows: "
        + ", ".join(f"{k} {v}" for k, v in t["base_counts"].items())
    )
    print(f"#\ttimeline: {run_dir}/timeline.json")


if __name__ == "__main__":
    main()
