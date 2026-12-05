"""Low-overhead stall sampler v2 for the svc ITs (P-M1.7b; report-only, changes no behaviour).

  stall_sampler.py --out-dir <dir> --kubectl <path> --context <ctx> --nodes <n1,n2,...>
                   [--max-s 900] [--slow-every 5]

Replaces the P-M1.7 sampler v1 (one `docker exec` per node per second, `docker stats`, one
`kubectl exec … psql` per Postgres sample; its samples.jsonl format is still read by
tools/it/stall_timeline.py). Runs in the foreground until SIGTERM/SIGINT (the IT starts it in the
background and stops it in its EXIT trap); every process it spawns is started once per run:

  node readers  at start, ONE `docker exec -d <node> sh -c <NODE_LOOP>` per kind node (the node
                image's /bin/sh is dash; no busybox). The loop uses shell builtins only (read,
                echo, case, globbing) except `date` and `sleep` (two short-lived processes per
                second inside the node). Every ≈ 1 s it appends one block to
                /tmp/graybench-stall-<run>.log in the node (tmpfs, memory only):
                  T <VM CLOCK_REALTIME, date +%s.%N>
                  SELF <utime> <stime> <cutime> <cstime>   (/proc/<loop pid>/stat, USER_HZ ticks:
                                                            the loop's own CPU incl. date/sleep)
                  PSI cpu|memory|io + the /proc/pressure lines (VM-wide)
                  STAT <first /proc/stat line>              (VM-wide)
                  NODECG + the node cgroup's cpu.stat keys and cpu.pressure
                  CG <path below kubelet-kubepods.slice> + cpu.stat keys (usage_usec,
                     nr_periods, nr_throttled, throttled_usec) and cpu.pressure, for every pod
                     cgroup (all QoS classes) AND every container cgroup (cri-containerd-<id>.scope)
                  E
                It stops at a stop file (or after --max-s iterations), removing its pid file.
  postgres      at start, ONE `kubectl exec -i deploy/postgres -c postgres -- psql … -f -`
                session running PG_SQL with `\\watch i=<slow-every> c=<max-s/slow-every>`; one
                JSON line per tick (pg_time = clock_timestamp(), VM clock) to pg.jsonl.
  host load     in this process: os.getloadavg() (the macOS vm.loadavg sysctl, no process
                spawned) every --slow-every s, with the host-monotonic offset from the anchor,
                to host.jsonl.
  stop          ONE `docker exec <node> sh -c <STOP>` per node: creates the stop file, waits for
                the loop to exit (≤ 3 s), prints the log and deletes it; the output goes to
                node-<node>.log. Then ONE `kubectl exec … psql` that terminates the watch session
                by its application_name (killing the local kubectl does not end the remote psql;
                observed 2026-12-05). `docker cp` is not used: the node's /tmp is a tmpfs mount
                that `docker cp` does not see (checked 2026-12-05).

meta.json records the anchor (host monotonic), each node reader's launch offset, every spawned
process with its host-monotonic offset (to show that none is spawned per second during the run),
and getrusage of this process and its reaped children at exit.

Time alignment (clock rule, architecture.md A3 / D-038): node and pg records carry VM-clock
timestamps (same clock as the loadgen log "time"). Host-load records carry only host-monotonic
offsets from the anchor; stall_timeline.py places them by adding that duration to the first node
block's VM time minus the node reader's launch offset (durations only; no timestamp of one clock
domain is subtracted from a timestamp of another). Alignment error: the docker exec -d start
latency (≈ 0.1 s) plus the 5 s sampling interval.

Standard library only (run with python3 -I).
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import signal
import subprocess
import threading
import time
from typing import Any

KUBEPODS = "/sys/fs/cgroup/kubelet.slice/kubelet-kubepods.slice"
# $1 out file, $2 pid file, $3 max iterations. Builtins only, except date and sleep.
NODE_LOOP = (
    'O=$1; P=$2; N=$3; K="' + KUBEPODS + '"\n'
    'echo $$ >"$P"\n'
    'exec >>"$O"\n'
    'emit() { while IFS= read -r l; do echo "$l"; done <"$1"; }\n'
    "stat_keys() { while read -r k v; do case $k in "
    'usage_usec|nr_periods|nr_throttled|throttled_usec) echo "$k $v";; esac; done <"$1"; }\n'
    'cg() { echo "CG ${1#"$K"/}"; stat_keys "$1/cpu.stat"; emit "$1/cpu.pressure"; }\n'
    "i=0\n"
    'while [ "$i" -lt "$N" ] && [ ! -e "$P.stop" ]; do\n'
    '  echo "T $(date +%s.%N)"\n'
    "  read -r s1 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 s12 s13 s14 s15 s16 s17 rest </proc/$$/stat\n"
    '  echo "SELF $s14 $s15 $s16 $s17"\n'
    '  for r in cpu memory io; do echo "PSI $r"; emit /proc/pressure/$r; done\n'
    '  read -r l </proc/stat; echo "STAT $l"\n'
    "  echo NODECG; stat_keys /sys/fs/cgroup/cpu.stat; emit /sys/fs/cgroup/cpu.pressure\n"
    '  for d in "$K"/kubelet-kubepods-pod*.slice '
    '"$K"/kubelet-kubepods-*.slice/kubelet-kubepods-*-pod*.slice; do\n'
    '    [ -d "$d" ] || continue\n'
    '    cg "$d"\n'
    '    for c in "$d"/cri-containerd-*.scope; do [ -d "$c" ] && cg "$c"; done\n'
    "  done\n"
    "  echo E\n"
    "  i=$((i + 1))\n"
    "  sleep 1\n"
    "done\n"
    'rm -f "$P" "$P.stop"\n'
)
# $1 out file, $2 pid file: stop the loop, wait ≤ 3 s for it to exit, print the log, delete it.
NODE_STOP = (
    'O=$1; P=$2; touch "$P.stop"; i=0\n'
    'while [ -e "$P" ] && [ "$i" -lt 30 ]; do sleep 0.1; i=$((i + 1)); done\n'
    'cat "$O" 2>/dev/null; rm -f "$O" "$P" "$P.stop"\n'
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


class Spawner:
    """Starts every external process and records it (host-monotonic offset from the anchor)."""

    def __init__(self, t0: float) -> None:
        self.t0 = t0
        self.log: list[dict[str, Any]] = []

    def popen(self, what: str, cmd: list[str], **kw: Any) -> subprocess.Popen[Any]:
        self.log.append({"t_s": round(time.monotonic() - self.t0, 3), "what": what})
        return subprocess.Popen(cmd, **kw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--kubectl", required=True)
    ap.add_argument("--context", required=True)
    ap.add_argument("--nodes", required=True)
    ap.add_argument("--max-s", type=int, default=900)
    ap.add_argument("--slow-every", type=int, default=5)
    a = ap.parse_args()
    nodes = [n for n in a.nodes.split(",") if n]
    out = a.out_dir
    os.makedirs(out, exist_ok=True)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: STOP.set())
    tag = f"{os.getpid()}-{int(time.time())}"
    remote_out = f"/tmp/graybench-stall-{tag}.log"
    remote_pid = f"/tmp/graybench-stall-{tag}.pid"

    t0 = time.monotonic()
    sp = Spawner(t0)
    meta: dict[str, Any] = {
        "format": "graybench-stall-sampler v2",
        "nodes": nodes,
        "kubepods": KUBEPODS,
        "slow_every_s": a.slow_every,
        "max_s": a.max_s,
        "launch_t_s": {},
        "errors": [],
    }
    for n in nodes:
        meta["launch_t_s"][n] = round(time.monotonic() - t0, 3)
        p = sp.popen(
            f"docker exec -d {n} (node reader)",
            ["docker", "exec", "-d", n, "sh", "-c", NODE_LOOP, "gbstall"]
            + [remote_out, remote_pid, str(a.max_s)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            _, err = p.communicate(timeout=10)
            if p.returncode != 0:
                meta["errors"].append(f"{n} start rc {p.returncode}: {err[:200]}")
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            meta["errors"].append(f"{n} start timeout")

    pg_app = f"graybench-stall-{tag}"
    pg_conn = f"dbname=graybench application_name={pg_app}"
    meta["pg_application_name"] = pg_app
    pg_out = open(f"{out}/pg.jsonl", "w", encoding="utf-8")
    pg_err = open(f"{out}/pg.stderr", "w", encoding="utf-8")
    pg = sp.popen(
        "kubectl exec -i deploy/postgres psql \\watch (postgres)",
        [a.kubectl, "--context", a.context, "-n", "graybench", "exec", "-i", "deploy/postgres"]
        + ["-c", "postgres", "--", "psql", "-U", "graybench", "-d", pg_conn, "-Atq"]
        + ["-v", "ON_ERROR_STOP=1", "-f", "-"],
        stdin=subprocess.PIPE,
        stdout=pg_out,
        stderr=pg_err,
        text=True,
    )
    assert pg.stdin is not None
    pg.stdin.write(f"{PG_SQL}\n\\watch i={a.slow_every} c={a.max_s // a.slow_every}\n")
    pg.stdin.close()

    meta["t_run_start_s"] = round(time.monotonic() - t0, 3)
    with open(f"{out}/host.jsonl", "w", encoding="utf-8") as host:
        nxt = time.monotonic()
        while not STOP.is_set():
            host.write(
                json.dumps(
                    {"t_host_s": round(time.monotonic() - t0, 3), "loadavg": os.getloadavg()},
                    separators=(",", ":"),
                )
                + "\n"
            )
            host.flush()
            nxt += a.slow_every
            STOP.wait(max(0.0, nxt - time.monotonic()))
    meta["t_run_end_s"] = round(time.monotonic() - t0, 3)

    stops = {
        n: sp.popen(
            f"docker exec {n} (stop + read)",
            ["docker", "exec", n, "sh", "-c", NODE_STOP, "gbstop", remote_out, remote_pid],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for n in nodes
    }
    for n, p in stops.items():
        try:
            log, err = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            log, err = p.communicate()
            meta["errors"].append(f"{n} stop timeout")
        with open(f"{out}/node-{n}.log", "w", encoding="utf-8") as f:
            f.write(log)
        if p.returncode != 0:
            meta["errors"].append(f"{n} stop rc {p.returncode}: {err[:200]}")
    if pg.poll() is None:
        pg.terminate()
        try:
            pg.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pg.kill()
            pg.wait()
    pg_out.close()
    pg_err.close()
    sql = (
        "select count(pg_terminate_backend(pid)) from pg_stat_activity "
        f"where application_name = '{pg_app}'"
    )
    p = sp.popen(
        "kubectl exec deploy/postgres psql (end the watch session)",
        [a.kubectl, "--context", a.context, "-n", "graybench", "exec", "deploy/postgres"]
        + ["-c", "postgres", "--", "psql", "-U", "graybench", "-d", "graybench", "-Atc", sql],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        res, err = p.communicate(timeout=15)
        meta["pg_sessions_terminated"] = res.strip() if p.returncode == 0 else f"rc {err[:200]}"
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        meta["errors"].append("pg session cleanup timeout")

    self_ru = resource.getrusage(resource.RUSAGE_SELF)
    child_ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    run_s = meta["t_run_end_s"] - meta["t_run_start_s"]
    during = [s for s in sp.log if meta["t_run_start_s"] < s["t_s"] < meta["t_run_end_s"]]
    meta.update(
        {
            "spawned": sp.log,
            "spawned_during_run": len(during),
            "spawned_per_s_during_run": len(during) / run_s if run_s > 0 else 0.0,
            "run_s": round(run_s, 3),
            "host_cpu_s_self": round(self_ru.ru_utime + self_ru.ru_stime, 3),
            "host_cpu_s_children": round(child_ru.ru_utime + child_ru.ru_stime, 3),
            "t_end_s": round(time.monotonic() - t0, 3),
        }
    )
    with open(f"{out}/meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)


if __name__ == "__main__":
    main()
