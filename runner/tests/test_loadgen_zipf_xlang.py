"""Cross-language reference test for the loadgen Zipf draw (internal/loadgen/zipf.go, P-M1.6).

Runs the Go dump (TestZipfXLangDump via `go test`) and recomputes, in plain Python, the same
inverse-CDF Zipf: w_k = 1 / (k+1)**s summed left to right, divided by the total, last entry 1;
index(u) = smallest k with u < cdf_k. Checks, for each (keys, s):
- the Go CDF equals the Python CDF (exactly for s = 0 and s = 1.0, the D-027 value; within 1e-12
  relative otherwise, where Go's math.Pow and C's pow may differ in the last bit);
- the Go index of every dumped uniform equals the Python index;
- the CDF matches the analytic pmf (k+1)**-s / H(n, s), H by math.fsum, within 1e-12 relative.
Needs the pinned Go toolchain on PATH (as `make test` does).
"""

from __future__ import annotations

import bisect
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def go_dump(tmp_path: Path) -> list[dict[str, object]]:
    go = shutil.which("go")
    assert go is not None, "go toolchain not on PATH: the cross-language test cannot run"
    out = tmp_path / "zipf_dump.json"
    env = dict(os.environ, GRAYBENCH_ZIPF_XLANG_OUT=str(out), GOTOOLCHAIN="local")
    subprocess.run(
        [go, "test", "./internal/loadgen", "-run", "^TestZipfXLangDump$", "-count=1"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    data: list[dict[str, object]] = json.loads(out.read_text(encoding="utf-8"))
    return data


def reference_cdf(keys: int, s: float) -> list[float]:
    cdf: list[float] = []
    c = 0.0
    for k in range(keys):
        c += 1 / float(k + 1) ** s
        cdf.append(c)
    total = cdf[-1]
    cdf = [x / total for x in cdf]
    cdf[-1] = 1.0
    return cdf


def test_zipf_matches_python_reference(tmp_path: Path) -> None:
    cases = go_dump(tmp_path)
    assert [(c["keys"], c["s"]) for c in cases] == [
        (10000, 1.0),
        (1000, 0.0),
        (1000, 0.5),
        (1000, 1.2),
    ]
    for case in cases:
        keys = case["keys"]
        s_raw = case["s"]  # Go writes 1.0 as 1
        go_cdf = case["cdf"]
        us = case["u"]
        go_idx = case["indices"]
        assert isinstance(keys, int) and isinstance(s_raw, int | float)
        s = float(s_raw)
        assert isinstance(go_cdf, list) and isinstance(us, list) and isinstance(go_idx, list)
        py_cdf = reference_cdf(keys, s)
        if s in (0.0, 1.0):
            assert go_cdf == py_cdf, f"keys {keys} s {s}: CDF differs"
        else:
            worst = max(abs(g - p) / p for g, p in zip(go_cdf, py_cdf, strict=True))
            assert worst <= 1e-12, f"keys {keys} s {s}: CDF relative difference {worst}"
        assert len(us) == len(go_idx) == 20000
        py_idx = [bisect.bisect_right(py_cdf, u) for u in us]
        assert go_idx == py_idx, f"keys {keys} s {s}: indices differ"
        h = math.fsum((k + 1) ** -s for k in range(keys))
        prev = 0.0
        for k, c in enumerate(go_cdf):
            want = (k + 1) ** -s / h
            assert abs((c - prev) - want) / want <= 1e-12 or abs((c - prev) - want) <= 1e-15, (
                f"keys {keys} s {s} k {k}: pmf {c - prev} vs analytic {want}"
            )
            prev = c
