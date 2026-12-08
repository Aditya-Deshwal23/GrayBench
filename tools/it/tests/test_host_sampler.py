"""Unit tests for tools/it/host_sampler.py (P-OPS1a, D-054; deploy/TESTBED.md §13.3)."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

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
