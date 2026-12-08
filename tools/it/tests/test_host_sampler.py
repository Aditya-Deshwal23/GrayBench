"""Unit tests for tools/it/host_sampler.py (P-OPS1a, D-054; deploy/TESTBED.md §13.3)."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from typing import Any

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import host_sampler as hs  # noqa: E402

STAT = """cpu  28850 264 21761 997877 21125 0 2541 37 0 0
cpu0 7000 60 5400 249000 5300 0 600 9 0 0
intr 1 2 3
"""


def test_read_cpu() -> None:
    assert hs.read_cpu(STAT) == [28850, 264, 21761, 997877, 21125, 0, 2541, 37, 0, 0]
    assert hs.read_cpu("cpu  1 2 3 4\n") == [
        1,
        2,
        3,
        4,
        0,
        0,
        0,
        0,
        0,
        0,
    ]  # old kernels: fewer fields
    with pytest.raises(ValueError):
        hs.read_cpu("cpu0 1 2 3\n")


def test_read_psi_and_loadavg() -> None:
    psi = hs.read_psi(
        "some avg10=0.31 avg60=0.43 avg300=1.21 total=61942367\n"
        "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n"
    )
    assert psi["some"]["total"] == 61942367 and psi["some"]["avg10"] == pytest.approx(0.31)
    assert psi["full"]["total"] == 0
    assert hs.read_psi("some avg10=1.00 avg60=0.00 avg300=0.00 total=5\n") == {
        "some": {"avg10": 1.0, "avg60": 0.0, "avg300": 0.0, "total": 5.0}
    }
    assert hs.read_loadavg("0.51 0.75 0.59 5/532 7675\n") == ([0.51, 0.75, 0.59], "5/532")
    io = hs.read_psi(  # /proc/pressure/io and /proc/pressure/memory have the same format
        "some avg10=0.00 avg60=0.12 avg300=0.08 total=2117731\n"
        "full avg10=0.00 avg60=0.05 avg300=0.03 total=1003320\n"
    )
    assert io["some"]["total"] == 2117731 and io["full"]["avg60"] == pytest.approx(0.05)


@pytest.mark.skipif(not os.path.exists("/proc/stat"), reason="Linux /proc only")
def test_runs_and_stops(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "host.jsonl"
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            str(HERE.parent / "host_sampler.py"),
            "--out",
            str(out),
            "--interval-s",
            "0.2",
            "--max-s",
            "1.0",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stderr
    recs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert recs[0]["kind"] == "facts" and recs[0]["when"] == "start"
    assert recs[-1]["kind"] == "facts" and recs[-1]["when"] == "stop"
    assert recs[0]["boot_id"] and recs[0]["boot_id"] == recs[-1]["boot_id"]
    samples = [x for x in recs if x["kind"] == "sample"]
    assert 4 <= len(samples) <= 6
    ts = [x["t"] for x in samples]
    assert ts == sorted(ts) and len(samples[0]["cpu"]) == 10 and len(samples[0]["loadavg"]) == 3
    for res in ("cpu", "io", "memory"):  # {} where the kernel has no PSI file
        assert isinstance(samples[0][f"psi_{res}"], dict)


# --- editor and agent CPU (P-M2.3b, D-062): fixture /proc trees ---------------------------------

HZ = 100
NODE = "/vscode/bin/linux-x64/abc/node"


def stat_line(
    pid: int, comm: str, ppid: int, ut: int, st: int, cut: int, cst: int, start: int
) -> str:
    return f"{pid} ({comm}) S {ppid} 0 0 0 0 0 0 0 0 0 {ut} {st} {cut} {cst} 20 0 1 0 {start} 0 0\n"


P = tuple[int, str, int, int, int, int, int, int, tuple[str, ...]]


def make_proc(root: pathlib.Path, procs: list[P], uptime: float) -> None:
    """A fake /proc: <pid>/stat, <pid>/cmdline and uptime (old pid directories removed)."""
    root.mkdir(exist_ok=True)
    for d in root.iterdir():
        if d.is_dir():
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
    (root / "uptime").write_text(f"{uptime} 0.0\n", encoding="utf-8")
    for pid, comm, ppid, ut, st, cut, cst, start, argv in procs:
        d = root / str(pid)
        d.mkdir()
        (d / "stat").write_text(
            stat_line(pid, comm, ppid, ut, st, cut, cst, start), encoding="utf-8"
        )
        (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")


def main_p(ut: int = 0) -> P:
    return (100, "MainThread", 1, ut, 0, 0, 0, 10, (NODE, "/vscode/out/server-main.js", "--log"))


def ext_p(ut: int = 0, cut: int = 0) -> P:
    return (
        101,
        "MainThread",
        100,
        ut,
        0,
        cut,
        0,
        11,
        (NODE, "/x/bootstrap-fork", "--type=extensionHost"),
    )


def pty_p(ut: int = 0, cut: int = 0) -> P:
    return (
        102,
        "MainThread",
        100,
        ut,
        0,
        cut,
        0,
        12,
        (NODE, "/x/bootstrap-fork", "--type=ptyHost"),
    )


BELOW_PTY: list[P] = [
    (103, "bash", 102, 50, 5, 900, 100, 13, ("/bin/bash", "--init-file", "x")),
    (104, "claude", 103, 400, 40, 7000, 600, 14, ("claude", "--permission-mode", "auto")),
    # a shell whose -c script text mentions server-main.js is not a server main
    (
        105,
        "bash",
        104,
        1,
        1,
        0,
        0,
        15,
        ("/bin/bash", "-c", "grep out/server-main.js --type=ptyHost x"),
    ),
]


def meter_run(
    tmp: pathlib.Path, scans: list[tuple[float, list[P]]], agent: int | None = None
) -> list[dict[str, Any]]:
    root = tmp / "proc"
    sc = hs.EditorScanner(str(root))
    m = hs.EditorMeter(agent, HZ)
    out = []
    for up, procs in scans:
        make_proc(root, procs, up)
        p, members, mains, _ = sc.scan()
        m.update(p, members, hs.read_uptime(str(root)))
        out.append(m.record(up, up, members, len(mains)))
    return out


def test_parse_stat_comm_with_spaces_and_parens() -> None:
    p = hs.parse_stat(7, "7 (a) b)) S 3 0 0 0 0 0 0 0 0 0 11 12 13 14 20 0 1 0 99 0 0\n")
    assert (p.comm, p.ppid, p.utime, p.stime, p.cutime, p.cstime, p.starttime) == (
        "a) b)",
        3,
        11,
        12,
        13,
        14,
        99,
    )


def test_editor_members_excludes_everything_below_the_pty_host(tmp_path: pathlib.Path) -> None:
    root = tmp_path / "proc"
    other = (200, "postgres", 1, 5, 5, 0, 0, 9, ("postgres",))
    git = (106, "git", 101, 1, 1, 0, 0, 16, ("git", "status"))
    make_proc(root, [main_p(), ext_p(), pty_p(), *BELOW_PTY, git, other], 100.0)
    procs, members, mains, args_of = hs.EditorScanner(str(root)).scan()
    assert mains == [100]
    assert members == {100: "server-main", 101: "extensionHost", 102: "ptyHost", 106: "git"}
    rec = hs.editor_set_record(1.0, procs, members, args_of)
    assert [m["pid"] for m in rec["members"]] == [100, 101, 102, 106]
    assert all(len(m["args"]) <= hs.ARGS_MAX for m in rec["members"])
    assert hs.find_agent(105, str(root)) == 104  # the claude ancestor of a shell below it
    assert hs.find_agent(200, str(root)) is None


def test_pty_host_counts_own_time_only(tmp_path: pathlib.Path) -> None:
    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p(), pty_p(ut=10), *BELOW_PTY]),
            # a shell below the pty host exits and is reaped: pty cutime +955 must not count
            (105.0, [main_p(), ext_p(), pty_p(ut=12, cut=955), BELOW_PTY[1], BELOW_PTY[2]]),
        ],
    )
    assert recs[0]["editor_cpu_s"] == 0.0  # first scan = baseline
    assert recs[1]["editor_cpu_s"] == pytest.approx(2 / HZ)
    assert (recs[1]["editor_procs"], recs[1]["ext_hosts"], recs[1]["pty_hosts"]) == (3, 1, 1)


def test_reaped_child_counted_once(tmp_path: pathlib.Path) -> None:
    def git(ut: int) -> P:
        return (106, "git", 101, ut, 0, 0, 0, 16, ("git", "fetch"))

    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p(ut=100), git(10)]),
            (105.0, [main_p(), ext_p(ut=100), git(30)]),  # git +20
            # git exited with 35 ticks and was reaped: ext cutime +35, of which 30 were counted
            (110.0, [main_p(), ext_p(ut=100, cut=35)]),
        ],
    )
    assert recs[1]["editor_cpu_s"] == pytest.approx(20 / HZ)
    assert recs[2]["editor_cpu_s"] == pytest.approx(25 / HZ)  # + the 5-tick tail only


def test_short_lived_child_between_scans_counts_through_cutime(tmp_path: pathlib.Path) -> None:
    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p(ut=100)]),
            (105.0, [main_p(), ext_p(ut=101, cut=7)]),  # a child lived and was reaped in between
        ],
    )
    assert recs[1]["editor_cpu_s"] == pytest.approx(8 / HZ)


def test_vanished_parent_and_child_are_not_counted_again(tmp_path: pathlib.Path) -> None:
    def lang(ut: int, cut: int) -> P:
        return (107, "node", 101, ut, 0, cut, 0, 17, (NODE, "/x/server.js"))

    def helper(ut: int) -> P:
        return (108, "helper", 107, ut, 0, 0, 0, 18, ("helper",))

    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p(), lang(40, 0), helper(5)]),
            (105.0, [main_p(), ext_p(), lang(50, 0), helper(9)]),  # +10 +4
            # both exit; lang reaped helper (12 at exit), ext reaped lang (53 own + 12 child)
            (110.0, [main_p(), ext_p(cut=65)]),
        ],
    )
    assert recs[1]["editor_cpu_s"] == pytest.approx(14 / HZ)
    # 65 − (50 + 0) − 9 = 6 ticks of tails (lang 3, helper 3); nothing counted twice
    assert recs[2]["editor_cpu_s"] == pytest.approx(20 / HZ)


def test_new_pid_counts_from_zero_only_if_born_after_the_previous_scan(
    tmp_path: pathlib.Path,
) -> None:
    born = (109, "node", 101, 30, 0, 0, 0, int(102.0 * HZ), (NODE, "/x/new.js"))
    # existed since uptime 0.5 s but became a member only now (reparented into the set)
    adopted = (110, "node", 101, 500, 0, 0, 0, 50, (NODE, "/x/old.js"))
    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p()]),
            (105.0, [main_p(), ext_p(), born, adopted]),
            (
                110.0,
                [
                    main_p(),
                    ext_p(),
                    born[:3] + (31,) + born[4:],
                    adopted[:3] + (504,) + adopted[4:],
                ],
            ),
        ],
    )
    assert recs[1]["editor_cpu_s"] == pytest.approx(30 / HZ)  # born: all its CPU; adopted: baseline
    assert recs[2]["editor_cpu_s"] == pytest.approx(35 / HZ)


def test_pid_reuse_is_a_new_process(tmp_path: pathlib.Path) -> None:
    def git(ut: int, start: int) -> P:
        return (106, "git", 101, ut, 0, 0, 0, start, ("git",))

    recs = meter_run(
        tmp_path,
        [
            (100.0, [main_p(), ext_p(), git(40, 16)]),
            # pid 106 reused by a process born at 103 s; the old one (40) was reaped into ext (42)
            (105.0, [main_p(), ext_p(cut=42), git(3, int(103.0 * HZ))]),
        ],
    )
    assert recs[1]["editor_cpu_s"] == pytest.approx(5 / HZ)  # old tail 2 + new 3


def test_empty_editor_set_and_agent(tmp_path: pathlib.Path) -> None:
    def agent(ut: int, cut: int) -> P:
        return (104, "claude", 1, ut, 0, cut, 0, 14, ("claude",))

    recs = meter_run(
        tmp_path,
        [(100.0, [agent(400, 7000)]), (105.0, [agent(450, 7300)]), (110.0, [])],
        agent=104,
    )
    assert [r["editor_procs"] for r in recs] == [0, 0, 0]
    assert [r["editor_cpu_s"] for r in recs] == [0.0, 0.0, 0.0]
    assert recs[1]["agent_cpu_s"] == pytest.approx(0.5)
    assert recs[1]["agent_child_cpu_s"] == pytest.approx(3.0)
    assert (recs[1]["agent_procs"], recs[2]["agent_procs"]) == (1, 0)
    assert recs[2]["agent_cpu_s"] == pytest.approx(0.5)  # gone: no further CPU


@pytest.mark.skipif(not os.path.exists("/proc/self/stat"), reason="Linux /proc only")
def test_live_scan_smoke() -> None:
    procs, members, mains, _ = hs.EditorScanner().scan()
    assert os.getpid() in procs
    assert set(mains) <= set(members)
