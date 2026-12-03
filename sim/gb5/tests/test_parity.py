"""Golden parity: the extension must not change anything when its options are off.
(1) SimX + frozen arms reproduces stored set-A confirmatory rows exactly; (2) SimX + C3CG2 with the v1 option set reproduces the
stored C3-CG (c3caps) rows exactly, through both the v1 code path and the generic v2 code path (forced by a z equal to 1.645 + 0)."""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common  # noqa: F401
import pandas as pd
from simx import SimX
from scen3 import SC3
import run3
from c3cg2 import C3CG2

STORE = pd.read_csv(os.path.join(common.FROZEN, "results3", "test3_by_seed.csv"))
P3 = json.load(open(os.path.join(common.FROZEN, "results3", "frozen3.json")))["params"]
CASES = [("cell2", 50003), ("cell4u", 50001), ("h4u", 50011), ("burst2u", 50007), ("bypass2", 50009), ("capdrop2", 50002)]


def close(a, b): return abs(a - b) <= 1e-12 * max(1.0, abs(b))   # CSV round-trip of a float can move the last bit


def stored(scn, arm, seed):
    r = STORE[(STORE.scenario == scn) & (STORE.arm == arm) & (STORE.seed == seed)].iloc[0]; return r


def test_simx_frozen_arms_identical():
    for scn, sd in CASES[:4]:
        for arm in ("lor", "peakpc", "prequal", "c3", "c3caps"):
            cls, kw, adm = run3.arm(arm, P3); m = SimX(dict(SC3[scn]), sd, cls, **kw).run(); r = stored(scn, arm, sd)
            assert close(m["np99_aff"], r["np99_aff"]) and m["n"] == r["n"], (scn, arm, sd, m["np99_aff"], r["np99_aff"])


def test_c3cg2_v1_options_identical():
    for scn, sd in CASES:
        m = SimX(dict(SC3[scn]), sd, C3CG2).run(); r = stored(scn, "c3caps", sd)
        assert close(m["np99_aff"], r["np99_aff"]) and close(m["good_aff"], r["good_aff"]) and m["exclusions"] == r["exclusions"], (scn, sd, m["np99_aff"], r["np99_aff"])


def test_generic_code_paths_identical_to_v1():
    # force the generic route()/actions() code paths with options numerically equal to v1
    for scn, sd in CASES[:3]:
        m = SimX(dict(SC3[scn]), sd, C3CG2, generic=True).run()
        r = stored(scn, "c3caps", sd)
        assert close(m["np99_aff"], r["np99_aff"]) and m["exclusions"] == r["exclusions"], (scn, sd, m["np99_aff"], r["np99_aff"])
