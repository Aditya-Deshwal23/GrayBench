"""Unit tests for tools/it/b0_pilot.sh (P-M2.3b; D-063 pilot, D-062 noise-void rules).

The IT, the editor check and the Postgres row count are replaced by stubs (PILOT_IT, PILOT_EDITOR,
PILOT_ITEMS); the stub editor answers from a script of verdicts, one per run in order.
"""

from __future__ import annotations

import os
import pathlib
import stat
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parent / "b0_pilot.sh"


def stub(path: pathlib.Path, body: str) -> str:
    path.write_text("#!/usr/bin/env bash\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def run(tmp: pathlib.Path, verdicts: list[str], seeds: str = "1 2 3", rates: str = "55 60 65"):
    out = tmp / "pilot"
    calls = tmp / "calls"
    (tmp / "verdicts").write_text("\n".join(verdicts) + "\n", encoding="utf-8")
    it = stub(
        tmp / "it.sh",
        f'echo "$SVC_IT_SEED $SVC_IT_RATE $SVC_IT_DURATION_S $SVC_IT_WARMUP_S" >> {calls}\n'
        f'd={out}/run-$SVC_IT_SEED-$RANDOM; mkdir -p "$d"\n'
        'echo "IT svc_healthy (it): PASS 6/6 checks"\necho "report: $d/svc_report.json"\n',
    )
    ed = stub(
        tmp / "ed.sh",
        f'n=$(wc -l < {calls}); v=$(sed -n "${{n}}p" {tmp}/verdicts)\n'
        'echo "editor $v"\n'
        'case "$v" in "within cap") exit 0;; noise-void) exit 3;; *) exit 4;; esac\n',
    )
    env = {
        **os.environ,
        "PILOT_DIR": str(out),
        "PILOT_IT": it,
        "PILOT_EDITOR": ed,
        "PILOT_ITEMS": "200000",
        "PILOT_IDLE_S": "0",
        "PILOT_SEEDS": seeds,
        "PILOT_RATES": rates,
    }
    r = subprocess.run(
        ["bash", str(SCRIPT), str(tmp / "host.jsonl")],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    rows = (out / "series.tsv").read_text(encoding="utf-8").splitlines()
    call_lines = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
    return r, [x.split("\t") for x in rows[1:]], call_lines


def test_all_within_cap(tmp_path: pathlib.Path) -> None:
    r, rows, calls = run(tmp_path, ["within cap"] * 3)
    assert r.returncode == 0 and "PILOT FINISHED" in r.stdout
    assert calls == ["1 55 240 60", "2 60 240 60", "3 65 240 60"]
    assert [(x[0], x[5], x[6], x[7]) for x in rows] == [
        ("1", "55", "1", "within cap"),
        ("2", "60", "1", "within cap"),
        ("3", "65", "1", "within cap"),
    ]
    assert all(x[4] == "baseline" and "PASS 6/6" in x[2] for x in rows)


def test_noise_void_is_kept_and_repeated_with_the_same_seed_and_rate(
    tmp_path: pathlib.Path,
) -> None:
    r, rows, calls = run(tmp_path, ["within cap", "noise-void", "within cap", "within cap"])
    assert r.returncode == 0 and "noise-void runs: 1" in r.stdout
    assert calls == ["1 55 240 60", "2 60 240 60", "2 60 240 60", "3 65 240 60"]
    assert [(x[0], x[6], x[7]) for x in rows] == [
        ("1", "1", "within cap"),
        ("2", "1", "noise-void"),
        ("2", "2", "within cap"),
        ("3", "1", "within cap"),
    ]


def test_stop_when_the_repeat_is_noise_void(tmp_path: pathlib.Path) -> None:
    r, rows, calls = run(tmp_path, ["noise-void", "noise-void"])
    assert r.returncode == 1 and "the repeat is also noise-void" in r.stdout
    assert len(calls) == 2 and len(rows) == 2


def test_stop_at_three_noise_void_runs(tmp_path: pathlib.Path) -> None:
    v = ["noise-void", "within cap", "noise-void", "within cap", "noise-void"]
    r, rows, calls = run(tmp_path, v, seeds="1 2 3 4", rates="55 60 65 55")
    assert r.returncode == 1 and "noise-void count reached 3" in r.stdout
    assert len(calls) == 5 and "PILOT FINISHED" not in r.stdout


def test_stop_without_editor_data(tmp_path: pathlib.Path) -> None:
    r, rows, calls = run(tmp_path, ["within cap", "no data"])
    assert r.returncode == 1 and "no editor data" in r.stdout
    assert len(calls) == 2


def test_stop_when_items_is_wrong(tmp_path: pathlib.Path) -> None:
    env_items = os.environ.get("PILOT_ITEMS")
    os.environ["PILOT_ITEMS"] = "0"
    try:
        out = tmp_path / "pilot"
        r = subprocess.run(
            ["bash", str(SCRIPT), str(tmp_path / "host.jsonl")],
            capture_output=True,
            text=True,
            env={
                **os.environ,
                "PILOT_DIR": str(out),
                "PILOT_IT": "/bin/false",
                "PILOT_IDLE_S": "0",
            },
            timeout=60,
            check=False,
        )
    finally:
        if env_items is None:
            os.environ.pop("PILOT_ITEMS")
        else:
            os.environ["PILOT_ITEMS"] = env_items
    assert r.returncode == 1 and "items = '0'" in r.stdout
