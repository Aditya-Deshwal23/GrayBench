"""Linux host sampler for host qualification (P-OPS1a, D-054; deploy/TESTBED.md §13.3).

  host_sampler.py --out <file.jsonl> [--interval-s 1] [--max-s 21600] [--agent-pid <pid>]
  host_sampler.py --list-editor [--agent-pid <pid>]      (print the editor set once and exit)
  host_sampler.py --find-agent <pid>                      (print the `claude` ancestor of <pid>)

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

  {"kind": "editor", "t": …, "uptime_s": …, "editor_cpu_s": …, "editor_procs": n,
   "agent_cpu_s": …, "agent_child_cpu_s": …, "agent_procs": 0|1, "server_mains": n,
   "ext_hosts": n, "pty_hosts": n}
      every 5 s (P-M2.3b, D-062; the 1 s samples are unchanged): cumulative CPU seconds of the
      editor set and of the agent since the sampler started. Editor set = every VS Code server main
      (cmdline runs out/server-main.js) and all its descendants, minus every process below a pty
      host (cmdline --type=ptyHost); the pty host itself counts with its own utime + stime only
      (its cutime/cstime hold the reaped processes below it). Every other member counts utime +
      stime + cutime + cstime (/proc/<pid>/stat), as per-pid deltas between scans (pid and
      starttime identify a process; a member born after the previous scan counts from 0, one
      that existed but joined the set later from its first scan). A vanished member's last-seen
      total is deducted from the child-time delta of its nearest surviving ancestor in the set
      (never below 0), so it is never counted again through that ancestor's cutime/cstime.
      Agent = --agent-pid (the Claude Code CLI process): its own utime + stime ("agent_cpu_s");
      its cutime + cstime (reaped children) separately ("agent_child_cpu_s").
  {"kind": "editor_set", "t": …, "members": [{"pid", "ppid", "type", "args"}…]}
      at the first scan and whenever the set of (pid, type) changes; args cut to 100 characters.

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
from collections.abc import Callable
from dataclasses import dataclass
from typing import IO, Any

EDITOR_EVERY_S = 5.0
ARGS_MAX = 100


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


# --- editor and agent CPU (P-M2.3b, D-062) ------------------------------------------------------


@dataclass(frozen=True)
class Proc:
    pid: int
    ppid: int
    comm: str
    utime: int
    stime: int
    cutime: int
    cstime: int
    starttime: int


def parse_stat(pid: int, text: str) -> Proc:
    """/proc/<pid>/stat → Proc (fields 4, 14–17 and 22 of proc(5); comm may contain spaces)."""
    head, _, tail = text.rpartition(")")
    comm = head.split("(", 1)[1] if "(" in head else ""
    f = tail.split()
    return Proc(pid, int(f[1]), comm, int(f[11]), int(f[12]), int(f[13]), int(f[14]), int(f[19]))


def scan_procs(proc_root: str = "/proc") -> dict[int, Proc]:
    out: dict[int, Proc] = {}
    for name in os.listdir(proc_root):
        if not name.isdigit():
            continue
        try:
            out[int(name)] = parse_stat(int(name), _read(f"{proc_root}/{name}/stat"))
        except (OSError, ValueError, IndexError):
            continue  # exited during the scan
    return out


def read_args(pid: int, proc_root: str = "/proc") -> tuple[str, ...]:
    """argv of a process (NUL-separated /proc/<pid>/cmdline); () if unreadable."""
    try:
        with open(f"{proc_root}/{pid}/cmdline", "rb") as fh:
            raw = fh.read()
    except OSError:
        return ()
    return tuple(x.decode("utf-8", "replace") for x in raw.split(b"\0") if x)


def is_server_main(argv: tuple[str, ...]) -> bool:
    """A VS Code server main: an argv element (not a shell script text) is …/out/server-main.js."""
    return any(a.endswith("/out/server-main.js") and " " not in a for a in argv)


def proc_type(argv: tuple[str, ...]) -> str:
    for a in argv:
        if a.startswith("--type=") and " " not in a:
            return a.split("=", 1)[1]
    if is_server_main(argv):
        return "server-main"
    return os.path.basename(argv[0]) if argv else "?"


Key = tuple[int, int]  # (pid, starttime)


def editor_members(
    procs: dict[int, Proc], args_of: Callable[[int], tuple[str, ...]]
) -> tuple[dict[int, str], list[int]]:
    """{pid: type} of the editor set and the server-main pids (D-062: server main and every
    descendant, minus every process below a pty host; the pty host itself is a member)."""
    children: dict[int, list[int]] = {}
    for p in procs.values():
        children.setdefault(p.ppid, []).append(p.pid)
    mains = sorted(pid for pid in procs if is_server_main(args_of(pid)))
    members: dict[int, str] = {}
    stack = list(mains)
    while stack:
        pid = stack.pop()
        if pid in members:
            continue
        kind = proc_type(args_of(pid))
        members[pid] = kind
        if kind != "ptyHost":  # nothing below a pty host belongs to the editor
            stack.extend(children.get(pid, []))
    return members, mains


class EditorMeter:
    """Cumulative editor and agent CPU (ticks) by per-pid deltas between scans (D-062)."""

    def __init__(self, agent_pid: int | None, hz: int) -> None:
        self.agent_pid = agent_pid
        self.hz = hz
        self.prev: dict[Key, tuple[int, int, int]] = {}  # key → (ppid, own, child) ticks
        self.prev_uptime: float | None = None
        self.editor_ticks = 0.0
        self.agent: tuple[Key, int, int] | None = None  # (key, own, child) at the last scan
        self.agent_ticks = 0.0
        self.agent_child_ticks = 0.0
        self.agent_alive = False

    def update(self, procs: dict[int, Proc], members: dict[int, str], uptime_s: float) -> None:
        cur: dict[Key, tuple[int, int, int]] = {}
        for pid, kind in members.items():
            p = procs[pid]
            child = 0 if kind == "ptyHost" else p.cutime + p.cstime
            cur[(pid, p.starttime)] = (p.ppid, p.utime + p.stime, child)
        alive = {(p.pid, p.starttime) for p in procs.values()}
        if self.prev_uptime is not None:
            deduct: dict[Key, int] = {}
            prev_by_pid = {k[0]: k for k in self.prev}
            for key, (ppid, own, child) in self.prev.items():
                if key in alive:
                    continue  # still running (a member that left the set is just dropped)
                anc = prev_by_pid.get(ppid)
                seen: set[Key] = set()
                while anc is not None and anc not in cur and anc not in alive and anc not in seen:
                    seen.add(anc)
                    anc = prev_by_pid.get(self.prev[anc][0])
                if anc is not None and anc in cur:
                    deduct[anc] = deduct.get(anc, 0) + own + child
            for key, (_ppid, own, child) in cur.items():
                if key in self.prev:
                    _, own0, child0 = self.prev[key]
                    self.editor_ticks += (own - own0) + max(0, child - child0 - deduct.get(key, 0))
                elif key[1] / self.hz > self.prev_uptime:  # born after the previous scan
                    self.editor_ticks += own + max(0, child - deduct.get(key, 0))
        self.prev = cur
        self.prev_uptime = uptime_s
        a = procs.get(self.agent_pid) if self.agent_pid is not None else None
        self.agent_alive = a is not None
        if a is not None:
            key = (a.pid, a.starttime)
            own, child = a.utime + a.stime, a.cutime + a.cstime
            if self.agent is not None and self.agent[0] == key:
                self.agent_ticks += own - self.agent[1]
                self.agent_child_ticks += child - self.agent[2]
            self.agent = (key, own, child)

    def record(
        self, t: float, uptime_s: float, members: dict[int, str], mains: int
    ) -> dict[str, Any]:
        kinds = list(members.values())
        return {
            "kind": "editor",
            "t": t,
            "uptime_s": uptime_s,
            "editor_cpu_s": self.editor_ticks / self.hz,
            "editor_procs": len(members),
            "agent_cpu_s": self.agent_ticks / self.hz,
            "agent_child_cpu_s": self.agent_child_ticks / self.hz,
            "agent_procs": 1 if self.agent_alive else 0,
            "server_mains": mains,
            "ext_hosts": kinds.count("extensionHost"),
            "pty_hosts": kinds.count("ptyHost"),
        }


def editor_set_record(
    t: float,
    procs: dict[int, Proc],
    members: dict[int, str],
    args_of: Callable[[int], tuple[str, ...]],
) -> dict[str, Any]:
    return {
        "kind": "editor_set",
        "t": t,
        "members": [
            {
                "pid": pid,
                "ppid": procs[pid].ppid,
                "type": kind,
                "args": " ".join(args_of(pid))[:ARGS_MAX],
            }
            for pid, kind in sorted(members.items())
        ],
    }


def find_agent(pid: int, proc_root: str = "/proc") -> int | None:
    """The nearest ancestor (or pid itself) whose comm is "claude" (the Claude Code CLI)."""
    seen: set[int] = set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        try:
            p = parse_stat(pid, _read(f"{proc_root}/{pid}/stat"))
        except (OSError, ValueError, IndexError):
            return None
        if p.comm == "claude":
            return pid
        pid = p.ppid
    return None


class EditorScanner:
    """One scan of /proc → (members, mains) with a cmdline cache keyed by (pid, starttime)."""

    def __init__(self, proc_root: str = "/proc") -> None:
        self.root = proc_root
        self.cache: dict[Key, tuple[str, ...]] = {}

    def scan(
        self,
    ) -> tuple[dict[int, Proc], dict[int, str], list[int], Callable[[int], tuple[str, ...]]]:
        procs = scan_procs(self.root)
        keys = {(p.pid, p.starttime) for p in procs.values()}
        self.cache = {k: v for k, v in self.cache.items() if k in keys}

        def args_of(pid: int) -> tuple[str, ...]:
            k = (pid, procs[pid].starttime)
            if k not in self.cache:
                self.cache[k] = read_args(pid, self.root)
            return self.cache[k]

        members, mains = editor_members(procs, args_of)
        return procs, members, mains, args_of


def read_uptime(proc_root: str = "/proc") -> float:
    return float(_read(f"{proc_root}/uptime").split()[0])


def write(fh: IO[str], rec: dict[str, Any]) -> None:
    fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
    fh.flush()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out")
    ap.add_argument("--interval-s", type=float, default=1.0)
    ap.add_argument("--max-s", type=float, default=21600.0)
    ap.add_argument("--agent-pid", type=int, default=None)
    ap.add_argument("--list-editor", action="store_true")
    ap.add_argument("--find-agent", type=int, default=None)
    a = ap.parse_args()
    if a.find_agent is not None:
        found = find_agent(a.find_agent)
        print(found if found is not None else "")
        return
    if a.list_editor:
        procs, members, mains, args_of = EditorScanner().scan()
        print(json.dumps(editor_set_record(time.time(), procs, members, args_of)["members"]))
        print(f"server mains {mains}; agent pid {a.agent_pid}")
        return
    if not a.out:
        ap.error("--out is required")
    hz = os.sysconf("SC_CLK_TCK")
    scanner = EditorScanner()
    meter = EditorMeter(a.agent_pid, hz)
    last_set: list[tuple[int, str]] | None = None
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
        every = max(1, round(EDITOR_EVERY_S / a.interval_s))
        while not stop and time.monotonic() - t0 < a.max_s:
            write(fh, sample())
            if k % every == 0:
                procs, members, mains, args_of = scanner.scan()
                up = read_uptime()
                meter.update(procs, members, up)
                now = time.time()
                cur_set = sorted(members.items())
                if cur_set != last_set:
                    write(fh, editor_set_record(now, procs, members, args_of))
                    last_set = cur_set
                write(fh, meter.record(now, up, members, len(mains)))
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
