"""Linux host sampler for host qualification (P-OPS1a, D-054; deploy/TESTBED.md §13.3).

  host_sampler.py --out <file.jsonl> [--interval-s 1] [--max-s 21600]

The Linux counterpart of the Mac's powermetrics log (report-only; changes no behaviour). Runs in
the foreground until SIGTERM/SIGINT or --max-s; started once, detached (setsid + nohup), before the
first measured run of a qualification attempt and stopped after its last run. Appends JSON lines,
flushed after each line:

  {"kind": "facts", "when": "start"|"stop", "t": …, "boot_id": …, "cpu_model": …, "kernel": …,
   "nproc": …, "mem_total_kb": …, "docker_server": …, "codespace": …}
      once at start and once at stop (the one-sitting check of D-054: same boot_id and CPU model);
  {"kind": "sample", "t": …, "cpu": [user, nice, system, idle, iowait, irq, softirq, steal,
   guest, guest_nice], "psi_cpu": {"some": {"avg10", "avg60", "avg300", "total"}, "full": {…}},
   "psi_io": {…}, "psi_memory": {…}, "loadavg": [l1, l5, l15], "procs": "running/total"}
      every --interval-s seconds: the aggregate "cpu" line of /proc/stat (USER_HZ ticks, incl.
      steal), /proc/pressure/cpu, /proc/pressure/io and /proc/pressure/memory (total in µs; an
      absent file gives {}; io and memory since P-OPS1b, D-058 (g)) and /proc/loadavg.

"t" is time.time() (CLOCK_REALTIME of this kernel). The kind nodes are containers on the same
kernel and CLOCK_REALTIME is not namespaced, so "t" and the sampler v2 node blocks' VM time
(`date +%s.%N` in a node) are one clock domain (clock rule R-007); tools/it/qualification_report.py
compares them directly. The tick schedule is monotonic (no drift; a late tick is not repeated).
Standard library only (run with python3 -I).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import signal
import subprocess
import time
from typing import IO, Any


def read_cpu(text: str) -> list[int]:
    """The aggregate "cpu" line of /proc/stat as 10 integers (missing trailing fields are 0)."""
    for line in text.splitlines():
        if line.startswith("cpu "):
            vals = [int(x) for x in line.split()[1:]]
            return (vals + [0] * 10)[:10]
    raise ValueError("no aggregate cpu line in /proc/stat")


def read_psi(text: str) -> dict[str, dict[str, float]]:
    """/proc/pressure/{cpu,io,memory} → {"some": {...}, "full": {...}} (cpu may omit "full")."""
    out: dict[str, dict[str, float]] = {}
    for line in text.splitlines():
        kind, *kv = line.split()
        if kind in ("some", "full"):
            out[kind] = {k: float(v) for k, v in (x.split("=", 1) for x in kv)}
    return out


def read_loadavg(text: str) -> tuple[list[float], str]:
    f = text.split()
    return [float(x) for x in f[:3]], f[3]


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def facts(when: str) -> dict[str, Any]:
    model = ""
    mem = 0
    try:
        for line in _read("/proc/cpuinfo").splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
        for line in _read("/proc/meminfo").splitlines():
            if line.startswith("MemTotal:"):
                mem = int(line.split()[1])
    except OSError:
        pass
    try:
        boot_id = _read("/proc/sys/kernel/random/boot_id").strip()
    except OSError:
        boot_id = ""
    try:
        r = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        docker = r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        docker = ""
    return {
        "kind": "facts",
        "when": when,
        "t": time.time(),
        "boot_id": boot_id,
        "cpu_model": model,
        "kernel": platform.release(),
        "nproc": os.cpu_count(),
        "mem_total_kb": mem,
        "docker_server": docker,
        "codespace": os.environ.get("CODESPACE_NAME", ""),
    }


def sample() -> dict[str, Any]:
    t = time.time()
    rec: dict[str, Any] = {"kind": "sample", "t": t, "cpu": read_cpu(_read("/proc/stat"))}
    for res in ("cpu", "io", "memory"):
        try:
            rec[f"psi_{res}"] = read_psi(_read(f"/proc/pressure/{res}"))
        except OSError:
            rec[f"psi_{res}"] = {}
    rec["loadavg"], rec["procs"] = read_loadavg(_read("/proc/loadavg"))
    return rec


def write(fh: IO[str], rec: dict[str, Any]) -> None:
    fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
    fh.flush()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--interval-s", type=float, default=1.0)
    ap.add_argument("--max-s", type=float, default=21600.0)
    a = ap.parse_args()
    stop = False

    def on_signal(_signum: int, _frame: object) -> None:
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "a", encoding="utf-8") as fh:
        write(fh, facts("start"))
        t0 = time.monotonic()
        k = 0
        while not stop and time.monotonic() - t0 < a.max_s:
            write(fh, sample())
            k += 1
            nxt = t0 + k * a.interval_s
            now = time.monotonic()
            if nxt <= now:  # late: skip missed ticks, never burst
                k = int((now - t0) / a.interval_s) + 1
                nxt = t0 + k * a.interval_s
            while not stop and time.monotonic() < nxt:
                time.sleep(min(0.2, max(0.0, nxt - time.monotonic())))
        write(fh, facts("stop"))


if __name__ == "__main__":
    main()
