"""540-row stored-row parity: C3-CG2.1 vs the frozen PREREG5 c3cg2_pg confirmatory rows.

P-M0.2, AT-S02. Like sim/audit6/check_candidate_parity.py, but over every PRIMARY scenario x
confirmatory seeds 72000-72029. Runs sim/audit6/c3cg2_1_candidate.py:C3CG2_1 with the PG options of
run5.conf_arms()["c3cg2_pg"][1] and compares np99_aff with sim/gb5/results/conf.csv (tolerance 1e-12
relative, as in the audit6 script). Bit-identity is counted separately against the exactly parsed
CSV text (pandas float_precision="round_trip"), with the ULP distance per row. The frozen trees are
imported read-only; no bytecode is written. Evidence level: SIM.

Usage: .venv/bin/python tools/sim/parity_c3cg2_1.py --jobs 8 [--out FILE]
Default FILE: sim/golden/results/parity_540.txt. Exit 0 only if every row is within tolerance.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib
import math
import os
import platform
import sys
import time
from multiprocessing import get_context

sys.dont_write_bytecode = True
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
AUDIT6 = os.path.join(ROOT, "sim", "audit6")
CONF_CSV = os.path.join(ROOT, "sim", "gb5", "results", "conf.csv")
DEFAULT_OUT = os.path.join(ROOT, "sim", "golden", "results", "parity_540.txt")
SEEDS = list(range(72000, 72030))
REL_TOL = 1e-12


def _setup() -> None:
    if AUDIT6 not in sys.path:
        sys.path.insert(0, AUDIT6)
    importlib.import_module("common6")  # adds sim/frozen and sim/gb5 to sys.path (read-only)


def run_row(job: tuple[str, int]) -> tuple[str, int, float]:
    _setup()
    simx = importlib.import_module("simx")
    run5 = importlib.import_module("run5")
    cand = importlib.import_module("c3cg2_1_candidate")
    scn5 = importlib.import_module("scen5")
    scn, seed = job
    pg = run5.conf_arms()["c3cg2_pg"][1]
    m = simx.SimX(dict(scn5.SC5[scn]), seed, cand.C3CG2_1, **pg).run()
    return scn, seed, float(m["np99_aff"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    _setup()
    import numpy as np
    import pandas as pd
    import scipy

    scn5 = importlib.import_module("scen5")
    run5 = importlib.import_module("run5")
    conf = pd.read_csv(CONF_CSV, float_precision="round_trip")
    conf = conf[conf.arm == "c3cg2_pg"].set_index(["scenario", "seed"])
    jobs = [(s, sd) for s in scn5.PRIMARY for sd in SEEDS]

    t0 = time.time()
    with get_context("spawn").Pool(args.jobs) as pool:
        out = pool.map(run_row, jobs, chunksize=1)
    wall = time.time() - t0

    lines: list[str] = []
    n_tol = n_exact = 0
    for scn, seed, got in out:
        ref = float(conf.loc[(scn, seed)]["np99_aff"])
        ok = abs(got - ref) <= REL_TOL * max(1.0, abs(ref))
        exact = got == ref
        n_tol += ok
        n_exact += exact
        tag = "IDENTICAL" if exact else ("WITHIN_TOL" if ok else "MISMATCH")
        ulps = abs(got - ref) / math.ulp(ref) if ref else abs(got - ref)
        lines.append(f"{scn}\t{seed}\t{got!r}\t{ref!r}\t{ulps:.0f}\t{tag}")

    head = [
        "# 540-row stored-row parity: C3CG2_1 (sim/audit6/c3cg2_1_candidate.py)"
        " vs sim/gb5/results/conf.csv c3cg2_pg",
        f"# date: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"# environment: Python {platform.python_version()}, numpy {np.__version__}, "
        f"scipy {scipy.__version__}, pandas {pd.__version__};"
        f" {platform.system()} {platform.machine()}",
        f"# cores: {os.cpu_count()} logical; --jobs {args.jobs}; wall time {wall:.1f} s",
        f"# PG options: {run5.conf_arms()['c3cg2_pg'][1]}",
        f"# rows: {len(jobs)} ({len(scn5.PRIMARY)} PRIMARY scenarios"
        f" x seeds {SEEDS[0]}-{SEEDS[-1]})",
        f"# within tolerance (1e-12 relative): {n_tol}/{len(out)};"
        f" bit-identical: {n_exact}/{len(out)}",
        "# evidence level: SIM",
        "scenario\tseed\tnp99_aff_c3cg2_1\tnp99_aff_stored\tulps\tresult",
    ]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(head + lines) + "\n")

    print(
        f"C3CG2_1 vs stored confirmatory c3cg2_pg rows: {n_tol}/{len(out)} within 1e-12 rel;"
        f" {n_exact}/{len(out)} bit-identical; wall {wall:.1f} s, --jobs {args.jobs},"
        f" {os.cpu_count()} cores"
    )
    for ln in lines:
        if ln.endswith("MISMATCH"):
            print("MISMATCH", ln)
    print(f"wrote {os.path.relpath(args.out, ROOT)}")
    return 0 if n_tol == len(out) else 1


if __name__ == "__main__":
    sys.exit(main())
