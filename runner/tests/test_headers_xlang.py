"""Cross-language test: the early-removal header list in Go (internal/feedback/headers.go,
canonical) and its Python mirror (graybench_runner.headers) must be identical, in order. Runs
the Go dump (TestHeadersXLangDump via `go test`); needs the pinned Go toolchain on PATH (as
`make test` does).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from graybench_runner import headers

ROOT = Path(__file__).resolve().parents[2]


def test_go_and_python_header_lists_agree(tmp_path: Path) -> None:
    go = shutil.which("go")
    assert go is not None, "go toolchain not on PATH: the cross-language test cannot run"
    out = tmp_path / "headers.json"
    env = dict(os.environ, GRAYBENCH_HEADERS_XLANG_OUT=str(out), GOTOOLCHAIN="local")
    subprocess.run(
        [go, "test", "./internal/feedback", "-run", "^TestHeadersXLangDump$", "-count=1"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    go_list = json.loads(out.read_text(encoding="utf-8"))
    assert go_list == list(headers.EARLY_REMOVED_REQUEST_HEADERS)
    assert all(
        h == "x-gateway-destination-endpoint" or h.startswith("x-graybench-") for h in go_list
    )
