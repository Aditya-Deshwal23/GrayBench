"""Checks that the candidate C3-CG2.1 (share re-base on pod epoch change) reproduces the stored PREREG5 confirmatory rows of
c3cg2_pg exactly (no PREREG5 confirmatory scenario restarts a pod). Reads gb5/results/conf.csv read-only."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common6  # noqa: F401
import pandas as pd
from multiprocessing import Pool
from simx import SimX
from scen5 import SC5, PRIMARY
from run5 import conf_arms
from c3cg2_1_candidate import C3CG2_1
PG = conf_arms()["c3cg2_pg"][1]
conf = pd.read_csv(os.path.join(HERE, "..", "gb5", "results", "conf.csv")); conf = conf[conf.arm == "c3cg2_pg"].set_index(["scenario", "seed"])
def one(a):
    scn, sd = a; m = SimX(dict(SC5[scn]), sd, C3CG2_1, **PG).run(); r = conf.loc[(scn, sd)]
    return scn, sd, m["np99_aff"], r["np99_aff"], abs(m["np99_aff"] - r["np99_aff"]) <= 1e-12 * max(1.0, abs(r["np99_aff"]))
if __name__ == "__main__":
    jobs = [(s, sd) for s in PRIMARY for sd in (72000, 72017)]
    with Pool(2) as p: out = p.map(one, jobs)
    bad = [o for o in out if not o[4]]
    print(f"candidate vs stored confirmatory c3cg2_pg rows: {len(out) - len(bad)}/{len(out)} identical"); [print("MISMATCH", b) for b in bad]
