"""Golden-vector drift check (P-M0.3; used by `make golden`).

Compares two vector directories (normally sim/golden/vectors and a fresh `generate.py --out TMP`):
- the same files, the same JSON structure (keys, key order, list lengths, value types);
- integers, strings, booleans and nulls exactly: states, decisions, candidates, transition reasons,
  counters;
- every recorded random draw (the "u" list of a request) exactly;
- every other float within 1e-12 relative, with an absolute floor of 1e-12 below magnitude 1
  (|a - b| <= 1e-12 * max(1, |a|, |b|), the convention of tools/sim/parity_c3cg2_1.py), because libm
  exp/log may differ in the last place between platforms (P-M0.2: classw2/72004 at 41 ULP);
- "provenance" (platform, Python, numpy) is not compared.

Usage: python sim/golden/compare.py EXPECTED_DIR ACTUAL_DIR    (exit 0 only if nothing drifted)
       python sim/golden/compare.py --regenerate EXPECTED_DIR   (`make golden`: generate.py into a
           TemporaryDirectory, compare, and let TemporaryDirectory remove it)
"""

from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import tempfile
from typing import Any

REL_TOL = 1e-12
EXACT_KEYS = {"u"}  # request draws
SKIP_KEYS = {"provenance"}


def load(path: str) -> Any:
    with open(path, "rb") as f:
        data = f.read()
    if path.endswith(".gz"):
        data = gzip.decompress(data)
    return json.loads(data)


class Diff:
    def __init__(self) -> None:
        self.floats = 0
        self.inexact = 0
        self.max_rel = 0.0
        self.errors: list[str] = []

    def fail(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def walk(self, a: Any, b: Any, where: str, exact: bool) -> None:
        if type(a) is not type(b):
            self.fail(where, f"type {type(a).__name__} != {type(b).__name__}")
        elif isinstance(a, dict):
            if list(a) != list(b):
                self.fail(where, f"keys {list(a)} != {list(b)}")
                return
            for k in a:
                if k not in SKIP_KEYS:
                    self.walk(a[k], b[k], f"{where}.{k}", exact or k in EXACT_KEYS)
        elif isinstance(a, list):
            if len(a) != len(b):
                self.fail(where, f"length {len(a)} != {len(b)}")
                return
            for i, (x, y) in enumerate(zip(a, b, strict=True)):
                self.walk(x, y, f"{where}[{i}]", exact)
        elif isinstance(a, float):
            self.floats += 1
            if a == b:
                return
            if exact:
                self.fail(where, f"draw {a!r} != {b!r}")
                return
            scale = max(1.0, abs(a), abs(b))
            rel = abs(a - b) / scale
            self.inexact += 1
            self.max_rel = max(self.max_rel, rel)
            if rel > REL_TOL:
                self.fail(where, f"{a!r} != {b!r} (|d|/max(1,|x|) = {rel:.3g})")
        elif a != b:
            self.fail(where, f"{a!r} != {b!r}")


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--regenerate":
        gen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generate.py")
        with tempfile.TemporaryDirectory(prefix="golden-") as tmp:
            out = os.path.join(tmp, "vectors")
            subprocess.run([sys.executable, gen, "--out", out], check=True)
            return compare(argv[2], out)
    if len(argv) != 3:
        print(__doc__)
        return 2
    return compare(argv[1], argv[2])


def compare(exp_dir: str, act_dir: str) -> int:
    exp_files, act_files = sorted(os.listdir(exp_dir)), sorted(os.listdir(act_dir))
    d = Diff()
    if exp_files != act_files:
        missing = sorted(set(exp_files) - set(act_files))
        extra = sorted(set(act_files) - set(exp_files))
        d.fail("files", f"missing {missing[:5]} ({len(missing)}), extra {extra[:5]} ({len(extra)})")
    for fn in sorted(set(exp_files) & set(act_files)):
        d.walk(load(os.path.join(exp_dir, fn)), load(os.path.join(act_dir, fn)), fn, False)
        if len(d.errors) > 20:
            break
    n = len([f for f in exp_files if f != "INDEX.json"])
    if d.errors:
        print(f"golden: DRIFT in {exp_dir} vs {act_dir} ({len(d.errors)} shown):")
        for e in d.errors[:20]:
            print("  " + e)
        return 1
    print(
        f"golden: {n} vectors + INDEX.json match (structure, states, decisions, reasons, draws "
        f"exact; {d.floats} floats, {d.inexact} differ in the last places, max |d|/max(1,|x|) "
        f"{d.max_rel:.3g} <= {REL_TOL:g})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
