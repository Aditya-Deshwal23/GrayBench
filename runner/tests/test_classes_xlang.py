"""Cross-language test: Go (internal/classes) and Python (graybench_runner.classes) must agree
exactly.

Runs the Go dump (TestXLangDump via `go test`) and compares, value by value, with the Python loader:
the class of the 50 shared (method, path) pairs, the table hash (or rejection) of every fixture and
of deploy/classes.yaml, and the RFC 8785 output (or rejection) of every JCS edge case. Needs the
pinned Go toolchain on PATH (as `make test` does).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from graybench_runner import classes

from tests.test_classes import canonical_case, read_jcs, read_pairs

ROOT = Path(__file__).resolve().parents[2]


def go_dump(tmp_path: Path) -> dict[str, object]:
    go = shutil.which("go")
    assert go is not None, "go toolchain not on PATH: the cross-language test cannot run"
    out = tmp_path / "go_dump.json"
    env = dict(os.environ, GRAYBENCH_CLASSES_XLANG_OUT=str(out), GOTOOLCHAIN="local")
    subprocess.run(
        [go, "test", "./internal/classes", "-run", "^TestXLangDump$", "-count=1"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    data: dict[str, object] = json.loads(out.read_text(encoding="utf-8"))
    return data


def test_go_and_python_agree(tmp_path: Path) -> None:
    d = go_dump(tmp_path)
    assert d["language"] == "go"

    table = classes.load(ROOT / "deploy" / "classes.yaml")
    py_pairs = [[m, p, classes.classify(table, m, p) or "-"] for m, p, _ in read_pairs()]
    assert len(py_pairs) == 50
    assert d["pairs"] == py_pairs

    go_hash = d["hash"]
    assert isinstance(go_hash, dict)
    testdata = ROOT / "internal" / "classes"
    py_hash = {}
    for rel in go_hash:
        try:
            py_hash[rel] = classes.load(testdata / rel).hash
        except classes.ClassTableError:
            py_hash[rel] = "ERROR"
    assert go_hash == py_hash
    expected_files = {f"testdata/{p.name}" for p in (testdata / "testdata").glob("*.yaml")}
    expected_files.discard("testdata/jcs_cases.yaml")
    expected_files.add("../../deploy/classes.yaml")
    assert set(go_hash) == expected_files
    assert go_hash["testdata/valid.yaml"] == go_hash["../../deploy/classes.yaml"] != "ERROR"

    cases, want = read_jcs()
    py_jcs = {name: canonical_case(src) for name, src in cases}
    assert d["jcs"] == py_jcs == want
