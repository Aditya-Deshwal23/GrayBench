"""P-M0.2 reproduction cell (P02, tracker M0.2): cell2 / c3caps / seed 50003 through the frozen run3.run_one with
the params of results3/frozen3.json gives np99_aff == 0.595726 (6 d.p.). Imports sim/frozen read-only; writes nothing.
Evidence level: SIM (a simulator run checked by a unit test)."""

import json
import os
import sys

sys.dont_write_bytecode = True
FROZEN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "frozen"))
if FROZEN not in sys.path:
    sys.path.insert(0, FROZEN)

import run3  # noqa: E402  (frozen module, imported read-only)


def test_repro_cell_cell2_c3caps_50003():
    with open(os.path.join(FROZEN, "results3", "frozen3.json"), encoding="utf-8") as f:
        params = json.load(f)["params"]
    m = run3.run_one("cell2", 50003, "c3caps", params)
    assert round(m["np99_aff"], 6) == 0.595726
