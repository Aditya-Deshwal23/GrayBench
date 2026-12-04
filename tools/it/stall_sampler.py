"""Background stall sampler for the svc ITs (P-M1.7; report-only, changes no behaviour).

  stall_sampler.py --out <samples.jsonl> --kubectl <path> --context <ctx> --nodes <n1,n2,...>
                   [--interval 1] [--slow-every 5]

Writes one JSON object per line until SIGTERM/SIGINT (the IT stops it in a trap):

  kind "node"   every interval, one per kind node, from one `docker exec <node> sh -c …`:
                vm_time (the VM kernel's CLOCK_REALTIME via `date +%s.%N`),
                /proc/pressure/{cpu,memory,io} (VM-wide), /proc/stat cpu line (VM-wide), the node
                container cgroup's cpu.stat + cpu.pressure, and cpu.stat + cpu.pressure of every
                pod cgroup under kubelet-kubepods.slice (all QoS classes; keyed by pod UID).
                exec_ms = host-monotonic round trip of the docker exec (upper bound; a duration,
                not a timestamp).
  kind "dstats" `docker stats --no-stream` for the node containers (own thread; ≈ 1–2 s a call).
  kind "host"   every slow-every intervals: macOS `sysctl -n vm.loadavg`.
  kind "pg"     every slow-every intervals: pg_stat_checkpointer, pg_stat_wal and pg_stat_activity
                counts by state (client backends, own backend excluded) through
                `kubectl exec deploy/postgres`; pg_time = clock_timestamp() of the server
                (VM clock).

Time alignment (clock rule, architecture.md A3 / D-038): node and pg records carry VM-clock wall
timestamps, the same clock domain as the loadgen pod's log "time" field (same VM kernel). host and
dstats records carry only the loop iteration index ("iter"); the timeline assigns them the VM time
of the node record of that iteration. No macOS-clock timestamp is ever subtracted from a VM-clock
timestamp.

Every external command has an explicit timeout; a failed or timed-out sample is recorded as
{"error": …} and skipped. Standard library only (run with python3 -I).
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import threading
import time
from typing import Any

KUBEPODS = "/sys/fs/cgroup/kubelet.slice/kubelet-kubepods.slice"
NODE_SCRIPT = (
    "date +%s.%N; "
    'for r in cpu memory io; do echo "PSI $r"; cat /proc/pressure/$r; done; '
    "echo STAT; head -1 /proc/stat; "
    "echo NODECG; cat /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/cpu.pressure; "
    f"for d in {KUBEPODS}/kubelet-kubepods-pod*.slice "
    f"{KUBEPODS}/kubelet-kubepods-*.slice/kubelet-kubepods-*-pod*.slice; do "
    '[ -d "$d" ] || continue; echo "POD ${d##*/}"; '
    'cat "$d/cpu.stat" "$d/cpu.pressure" 2>/dev/null; done'
)
PG_SQL = (
    "select json_build_object("
    "'pg_time', extract(epoch from clock_timestamp()),"
    "'ckpt', (select row_to_json(c) from (select num_timed, num_requested, num_done,"
    " write_time, sync_time, buffers_written from pg_stat_checkpointer) c),"
    "'wal_bytes', (select wal_bytes from pg_stat_wal),"
    "'states', (select coalesce(json_object_agg(s, n), '{}'::json) from"
    " (select coalesce(state, 'null') s, count(*) n from pg_stat_activity"
    " where backend_type = 'client backend' and pid <> pg_backend_pid() group by 1) a))"
)

STOP = threading.Event()


def run(cmd: list[str], timeout: float) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return -1, "timeout"
    return r.returncode, r.stdout


def parse_psi(line: str) -> tuple[str, dict[str, float]]:
    # "some avg10=0.00 avg60=0.09 avg300=0.39 total=1184003473"
    kind, *kv = line.split()
    return kind, {k: float(v) for k, v in (x.split("=") for x in kv)}


def parse_node(out: str) -> dict[str, Any]:
    lines = out.splitlines()
    rec: dict[str, Any] = {"vm_time": float(lines[0]), "psi": {}, "node_cg": {}, "pods": {}}
    cur: dict[str, Any] | None = None
    section = ""
    for line in lines[1:]:
        if line.startswith("PSI "):
            section = line[4:]
            rec["psi"][section] = {}
            cur = rec["psi"][section]
            continue
        if line == "STAT":
            section = "STAT"
            continue
        if line == "NODECG":
            cur = rec["node_cg"]
            section = "CG"
            continue
        if line.startswith("POD "):
            # kubelet-kubepods-pod<uid>.slice or kubelet-kubepods-burstable-pod<uid>.slice
            name = line[4:]
            uid = name.rsplit("pod", 1)[1].removesuffix(".slice").replace("_", "-")
            cur = rec["pods"].setdefault(uid, {})
            section = "CG"
            continue
        if section == "STAT":
            f = line.split()
            # cpu user nice system idle iowait irq softirq steal guest guest_nice (USER_HZ ticks)
            rec["proc_stat_cpu"] = [int(x) for x in f[1:]]
            continue
        if cur is None:
            continue
        if line.startswith(("some ", "full ")):
            kind, vals = parse_psi(line)
            if section.startswith(("cpu", "memory", "io")) and section in rec["psi"]:
                cur[kind] = vals
            else:
                cur[f"psi_{kind}"] = vals
        else:
            k, _, v = line.partition(" ")
            if v.strip().lstrip("-").isdigit():
                cur[k] = int(v)
    return rec


class Writer:
    def __init__(self, path: str) -> None:
        self.f = open(path, "a", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, rec: dict[str, Any]) -> None:
        with self.lock:
            self.f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            self.f.flush()

    def close(self) -> None:
        with self.lock:
            self.f.close()


def dstats_loop(w: Writer, nodes: list[str], it_ref: list[int]) -> None:
    fmt = "{{json .}}"
    while not STOP.is_set():
        i0 = it_ref[0]
        rc, out = run(["docker", "stats", "--no-stream", "--format", fmt, *nodes], timeout=8)
        rec: dict[str, Any] = {"kind": "dstats", "iter": i0, "iter_end": it_ref[0]}
        if rc != 0:
            rec["error"] = out[:200] or f"rc {rc}"
        else:
            rows = [json.loads(x) for x in out.splitlines() if x.strip()]
            rec["rows"] = {
                r["Name"]: {"cpu_pct": float(r["CPUPerc"].rstrip("%")), "mem": r["MemUsage"]}
                for r in rows
            }
        w.write(rec)
        STOP.wait(0.2)


def slow_tasks(w: Writer, i: int, kubectl: str, ctx: str) -> None:
    rc, out = run(["sysctl", "-n", "vm.loadavg"], timeout=2)
    rec: dict[str, Any] = {"kind": "host", "iter": i}
    if rc == 0:
        rec["loadavg"] = [float(x) for x in out.strip().strip("{}").split()]
    else:
        rec["error"] = out[:200]
    w.write(rec)
    rc, out = run(
        [
            kubectl,
            "--context",
            ctx,
            "-n",
            "graybench",
            "exec",
            "deploy/postgres",
            "-c",
            "postgres",
            "--",
            "psql",
            "-U",
            "graybench",
            "-d",
            "graybench",
            "-Atqc",
            PG_SQL,
        ],
        timeout=4,
    )
    rec = {"kind": "pg", "iter": i}
    try:
        rec.update(json.loads(out) if rc == 0 else {"error": out[:200] or f"rc {rc}"})
    except json.JSONDecodeError:
        rec["error"] = out[:200]
    w.write(rec)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--kubectl", required=True)
    ap.add_argument("--context", required=True)
    ap.add_argument("--nodes", required=True)
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--slow-every", type=int, default=5)
    a = ap.parse_args()
    nodes = [n for n in a.nodes.split(",") if n]
    w = Writer(a.out)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: STOP.set())
    it_ref = [0]
    threading.Thread(target=dstats_loop, args=(w, nodes, it_ref), daemon=True).start()
    slow: threading.Thread | None = None
    nxt = time.monotonic()
    i = 0
    while not STOP.is_set():
        it_ref[0] = i
        t_start = time.monotonic()
        procs = {
            n: subprocess.Popen(
                ["docker", "exec", n, "sh", "-c", NODE_SCRIPT],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            for n in nodes
        }
        if i % a.slow_every == 0 and (slow is None or not slow.is_alive()):
            slow = threading.Thread(
                target=slow_tasks, args=(w, i, a.kubectl, a.context), daemon=True
            )
            slow.start()
        for n, p in procs.items():
            rec: dict[str, Any] = {"kind": "node", "iter": i, "node": n}
            try:
                out, _ = p.communicate(timeout=2)
                # Host-monotonic duration (one clock domain): an upper bound of this exec's
                # round trip, a VM responsiveness indicator.
                rec["exec_ms"] = round((time.monotonic() - t_start) * 1000, 1)
                rec.update(
                    parse_node(out) if p.returncode == 0 else {"error": f"rc {p.returncode}"}
                )
            except subprocess.TimeoutExpired:
                p.kill()
                p.communicate()
                rec["error"] = "timeout"
            except (ValueError, IndexError) as e:
                rec["error"] = f"parse: {e}"
            w.write(rec)
        i += 1
        nxt += a.interval
        STOP.wait(max(0.0, nxt - time.monotonic()))
    if slow is not None:
        slow.join(timeout=5)
    w.close()


if __name__ == "__main__":
    main()
