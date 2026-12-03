"""C3-CG2.1 golden-vector generator (P-M0.3; tracker M0.3 + amendment; AT-U01 inputs).
Evidence level: SIM.

Drives the reference `C3CG2_1` (PG options, expo 1.0) inside the frozen simulator through the
recording subclasses of `recorder.py` and writes schema-1 vectors (`SCHEMA.md`) to
sim/golden/vectors/. Deterministic: the same code, Python and platform give byte-identical files;
another platform may differ in the last places of floats only (`compare.py`).

Scenarios are small dicts derived from `sim/gb5/scen5.py:SC5` entries (short durations). Seeds come
from the block 91000-91099 (experiments/SEED_REGISTRY.md), allocated to the cases in order.

Usage: .venv/bin/python sim/golden/generate.py [--out DIR] [--jobs N] [--only CASE,...] [--summary]
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import platform
import re
import sys
from dataclasses import dataclass, field
from multiprocessing import get_context
from typing import Any

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import recorder  # noqa: E402  (sets up the read-only frozen import path)
from scen import F  # noqa: E402  (frozen sim/frozen/scen.py)
from scen5 import SC5  # noqa: E402  (frozen sim/gb5/scen5.py)

SCHEMA_VERSION = 1
WINDOW_MAX = (
    800  # events per vector (the prompt allows at most 2 000); each run is split into equal windows
)
SEED_BLOCK = (91000, 91099)  # experiments/SEED_REGISTRY.md, registered 2026-12-03 (P-M0.3)
DEFAULT_OUT = os.path.join(HERE, "vectors")
GZIP = True  # SCHEMA.md "Files": .json.gz, mtime 0, because the plain set would exceed 20 MB
VECTOR_FILE = re.compile(r"^[a-z0-9_]+__[0-9]+__w[0-9]{2}\.json(\.gz)?$")


@dataclass(frozen=True)
class Case:
    name: str
    base: str  # SC5 entry the scenario is derived from
    over: dict[str, Any]
    n_seeds: int
    prop: str  # expected property, asserted by tests/test_generate.py
    counter_reset: bool = (
        False  # SimXCounterReset: a pod restart also restarts its admission counter
    )
    extra: dict[str, Any] = field(default_factory=dict)


def cell(
    sigma: float, cls: int, rep: Any = "rand", t0: float = 2000.0, t1: float = 1e12, **kw: Any
) -> dict[str, Any]:
    """A cell fault (one pod, one class), multiplier 1 + sigma: scen.F with these defaults."""
    return F("cell", sigma, cls=cls, rep=rep, t0=t0, t1=t1, **kw)  # type: ignore[no-any-return]


# Rates: lam is arrivals per ms (SC5 default 0.2). Detection cases use 0.15 (an x8 class-1 fault was
# excluded in 10 of 10 exploratory seeds at that rate); at 0.08 the ranking steers class-1 traffic
# off the slow pod after a few receipts and the cell stays unaccused (05 section 6).
CASES: list[Case] = [
    Case(
        "cell_abrupt",
        "cell2",
        dict(T=9000.0, lam=0.15, faults=[cell(7.0, 1)]),
        5,
        "single-cell fault (abrupt, x8 on class 1 of a random pod): the faulty cell goes "
        "FULL->EXCLUDED in at least one run, never while its multiplier is <= 1.4",
    ),
    Case(
        "cell_gradual",
        "cell2",
        dict(T=10000.0, lam=0.15, faults=[cell(7.0, 1, ramp=4000.0)]),
        5,
        "single-cell fault (gradual, 4 s ramp to x8): the faulty cell goes FULL->EXCLUDED in at "
        "least one run, never while its multiplier is <= 1.4",
    ),
    Case(
        "fleet_wide",
        "fleet2",
        dict(T=8000.0, lam=0.08, faults=[F("fleet", 1.0, t0=2000.0, t1=1e12, ramp=1000.0)]),
        5,
        "fleet-wide slowdown (x2, all pods, all classes): zero FULL->EXCLUDED transitions",
    ),
    Case(
        "class_wide",
        "classw2",
        dict(T=8000.0, lam=0.08, faults=[F("class", 2.0, cls=4, t0=2000.0, t1=1e12, ramp=500.0)]),
        5,
        "class-wide slowdown (x3 on class 4, all pods): zero FULL->EXCLUDED transitions",
    ),
    Case(
        "shared_r3",
        "cell2",
        dict(R=3, T=8000.0, lam=0.05, faults=[cell(7.0, 1, rep=0), cell(7.0, 1, rep=1)]),
        5,
        "two of R=3 pods faulty for class 1: accused_1 never reaches ceil(R/2)=2, at most "
        "floor(R/2)=1 class-1 cell is EXCLUDED, and only a faulty pod is ever excluded",
    ),
    Case(
        "r2_never",
        "cell2",
        dict(R=2, T=8000.0, lam=0.035, faults=[cell(7.0, 1, rep=0)]),
        5,
        "R=2 with a x8 cell fault: zero FULL->EXCLUDED transitions",
    ),
    Case(
        "cap_r5",
        "cell2",
        dict(
            T=14000.0,
            lam=0.15,
            faults=[
                cell(7.0, 1, rep=0, t1=7000.0),
                cell(7.0, 1, rep=1, t1=7000.0),
                cell(15.0, 1, rep=2, t0=7000.0),
            ],
        ),
        3,
        "three class-1 faults with R=5 (pods 0,1 from 2 s to 7 s, pod 2 from 7 s): excluded_1 "
        "never exceeds floor(R/2)=2 and reaches it in at least one run; pod 2 is excluded only "
        "when fewer than 2 class-1 cells are EXCLUDED",
    ),
    Case(
        "util_high",
        "cell2",
        dict(T=7000.0, lam=0.2, C=2, faults=[cell(7.0, 1)]),
        3,
        "util_high (C=2 slots per pod, load ~0.9): at least half of the gateway ticks before T are "
        "util_high; no FULL->EXCLUDED on a util_high tick and no probe while the routing gateway "
        "is util_high",
    ),
    Case(
        "sparse",
        "cell2",
        dict(T=10000.0, lam=0.02, faults=[cell(5.0, 5)]),
        5,
        "sparse evidence (W<3): a class with fewer than 3 cells of W >= 3 has beta=0; empty cells "
        "have mu=beta+alpha and V=tg2",
    ),
    Case(
        "stage_recovery",
        "cell2",
        dict(T=24000.0, lam=0.15, faults=[cell(7.0, 1, t1=9000.0)]),
        3,
        "fault ends at 9 s: the faulty cell recovers FULL->EXCLUDED->STAGE->FULL in at least one "
        "run",
    ),
    Case(
        "epoch_restart",
        "restart2",
        dict(
            T=11000.0,
            lam=0.15,
            faults=[cell(7.0, 1, rep=2, t1=5000.0)],
            pod_restarts=[(5000.0, 2), (7000.0, 0), (9000.0, 4)],
        ),
        3,
        "three pod restarts (the admission counter restarts too): each reset re-bases cnt_snap to "
        "the receipt's acnt (R-004), leaves the pod's cells FULL, and share updates resume within "
        "8 admissions",
        counter_reset=True,
    ),
    Case(
        "shares_unequal",
        "cell4u",
        dict(T=12000.0, lam=0.08, faults=[cell(7.0, 1)]),
        5,
        "unequal gateway shares (.55/.25/.15/.05): at the last tick before T each gateway's mean "
        "share estimate is within 0.1 of its weight",
    ),
    Case(
        "shares_shift",
        "shift4",
        dict(
            T=16000.0,
            lam=0.08,
            faults=[cell(7.0, 1)],
            gateway_weights=[(0.0, [0.55, 0.25, 0.15, 0.05]), (6000.0, [0.05, 0.15, 0.25, 0.55])],
        ),
        5,
        "gateway shares shift at 6 s: gateway 0's mean share estimate falls by >= 0.15 and gateway "
        "3's rises by >= 0.3 (last tick before 6 s vs last tick before T)",
    ),
    Case(
        "censor",
        "fleet2",
        dict(T=10000.0, lam=0.12, faults=[F("fleet", 7.0, t0=2000.0, t1=1e12, ramp=300.0)]),
        3,
        "overload (fleet x8 from 2 s): requests expire before service and enter as censored "
        "residual +2.5",
    ),
    Case(
        "spoof_plaus",
        "spoof2",
        dict(
            T=12000.0,
            lam=0.15,
            faults=[cell(7.0, 1, rep=2)],
            spoof=dict(pod=2, factor=0.125, t0=0.0, t1=1e9),
        ),
        5,
        "pod 2 under-reports service time x0.125 while x8 slow for class 1: the plausibility bound "
        "is active (L - wait > svc) in every run and cell (2,1) is excluded in at least one run",
    ),
    Case(
        "stale_i6",
        "cell2",
        dict(T=10000.0, lam=0.05, faults=[cell(7.0, 1)]),
        5,
        "stale ticks (I6): the case has FULL cells with lb > ln 1.5 and no fresh receipt, and such "
        "a tick never changes the bad counter",
    ),
]


def allocate_seeds() -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    nxt = SEED_BLOCK[0]
    for c in CASES:
        out[c.name] = list(range(nxt, nxt + c.n_seeds))
        nxt += c.n_seeds
    if nxt - 1 > SEED_BLOCK[1]:
        raise RuntimeError("seed block 91000-91099 exhausted")
    return out


def scenario(c: Case) -> dict[str, Any]:
    sc = dict(SC5[c.base])
    sc.update(c.over)
    sc["aff"] = []  # analysis metadata of SC5 only; never read by a policy
    return sc


def pg_options() -> dict[str, Any]:
    from prereg5_config import PG

    return dict(PG, expo=1.0)


def jsonable(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    return x


def summarize(events: list[dict[str, Any]]) -> dict[str, Any]:
    n = {"q": 0, "r": 0, "x": 0, "t": 0}
    tr: dict[str, int] = {}
    censored = probes = resets = util_high_ticks = gw_ticks = 0
    for ev in events:
        n[ev["e"]] += 1
        if ev["e"] == "q" and ev["mir"]:
            probes += 1
        elif ev["e"] == "r":
            resets += ev["reset"]
            for t in ev.get("tr", []):
                tr[t[4]] = tr.get(t[4], 0) + 1
        elif ev["e"] == "x" and ev["r"] is not None:
            censored += 1
        elif ev["e"] == "t":
            for gw in ev["gw"]:
                gw_ticks += 1
                util_high_ticks += 1 if gw["util_high"] else 0
                for t in gw["tr"]:
                    tr[t[4]] = tr.get(t[4], 0) + 1
    return {
        "events": len(events),
        "requests": n["q"],
        "receipts": n["r"],
        "cancels": n["x"],
        "ticks": n["t"],
        "transitions": dict(sorted(tr.items())),
        "resets": resets,
        "censored": censored,
        "probes": probes,
        "util_high_gw_ticks": util_high_ticks,
        "gw_ticks": gw_ticks,
    }


def provenance() -> dict[str, str]:
    import numpy

    return {
        "platform": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(),
        "numpy": numpy.__version__,
    }


def vector_name(case: str, seed: int, w: int) -> str:
    return f"{case}__{seed}__w{w:02d}.json" + (".gz" if GZIP else "")


def encode(obj: Any) -> bytes:
    return (
        json.dumps(obj, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n"
    ).encode("ascii")


def write_bytes(path: str, data: bytes) -> None:
    if path.endswith(".gz"):
        data = gzip.compress(data, compresslevel=9, mtime=0)
    with open(path, "wb") as f:
        f.write(data)


def run_one(job: tuple[str, int, str]) -> list[dict[str, Any]]:
    name, seed, out_dir = job
    from gripsim2 import policies as P
    from gripsim2.model import GMEAN, K

    c = next(cc for cc in CASES if cc.name == name)
    sc = scenario(c)
    opts = pg_options()
    simcls = recorder.RecSimXCounterReset if c.counter_reset else recorder.RecSimX
    # pass 1 counts the events; pass 2 records with equal windows of at most WINDOW_MAX events
    probe = simcls(dict(sc), seed, recorder.RecC3CG2_1, **opts)
    probe.run()
    n = len(probe._gold.events)
    nwin = -(-n // WINDOW_MAX)
    bounds = frozenset((w * n) // nwin for w in range(nwin))
    sim = simcls(sc, seed, recorder.RecC3CG2_1, boundaries=bounds, **opts)
    sim.run()
    gold = sim._gold
    if len(gold.events) != n or len(gold.windows) != nwin:
        raise RuntimeError(f"{name}/{seed}: the two passes differ")
    pol0 = gold.pols[0]
    model = {
        "R": sim.R,
        "C": sim.C,
        "G": sim.G,
        "K": K,
        "tick_ms": sim.tick_ms,
        "allow": list(range(sim.R)),
        "calib": {"a": P.A[:K], "b": P.B[:K], "s2": P.S2[:K], "alpha0": P.AL0[: sim.R]},
        "gmean": GMEAN,
        "consts": pol0.consts(),
        "delta_ms": 0.0,
        "faults": [list(f) for f in sim.flist],
    }
    nwin = len(gold.windows)
    meta = []
    for w, (start, snap) in enumerate(gold.windows):
        end = gold.windows[w + 1][0] if w + 1 < nwin else len(gold.events)
        events = gold.events[start:end]
        vec = {
            "schema": SCHEMA_VERSION,
            "kind": "graybench-golden-vector",
            "case": c.name,
            "property": c.prop,
            "seed": seed,
            "window": w,
            "windows": nwin,
            "first_event": start,
            "provenance": provenance(),
            "source": {
                "policy": "sim/audit6/c3cg2_1_candidate.py:C3CG2_1",
                "options": opts,
                "simulator": "SimXCounterReset" if c.counter_reset else "SimX",
                "scenario_from": f"sim/gb5/scen5.py:SC5[{c.base!r}]",
                "generator": "sim/golden/generate.py",
            },
            "scenario": jsonable(sc),
            "model": jsonable(model),
            "init": snap,
            "events": events,
            "summary": summarize(events),
        }
        fname = vector_name(c.name, seed, w)
        write_bytes(os.path.join(out_dir, fname), encode(vec))
        meta.append({"file": fname, "case": c.name, "seed": seed, "window": w, **vec["summary"]})
    return meta


def per_seed(meta: list[dict[str, Any]], case: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for m in meta:
        if m["case"] == case:
            agg = out.setdefault(str(m["seed"]), {})
            for k, n in m["transitions"].items():
                agg[k] = agg.get(k, 0) + n
    return {s: dict(sorted(t.items())) for s, t in out.items()}


def generate(out_dir: str, jobs: int, only: list[str] | None = None) -> list[dict[str, Any]]:
    seeds = allocate_seeds()
    names = [c.name for c in CASES if not only or c.name in only]
    work = [(n, s, out_dir) for n in names for s in seeds[n]]
    if jobs > 1:
        with get_context("spawn").Pool(jobs) as pool:
            parts = pool.map(run_one, work, chunksize=1)
    else:
        parts = [run_one(w) for w in work]
    meta = [m for part in parts for m in part]
    index = {
        "schema": SCHEMA_VERSION,
        "kind": "graybench-golden-index",
        "generator": "sim/golden/generate.py",
        "provenance": provenance(),
        "window_max": WINDOW_MAX,
        "seed_block": list(SEED_BLOCK),
        "cases": {
            c.name: {
                "property": c.prop,
                "from": c.base,
                "seeds": seeds[c.name],
                "counter_reset": c.counter_reset,
                "transitions_per_seed": per_seed(meta, c.name),
            }
            for c in CASES
            if c.name in names
        },
        "vectors": meta,
    }
    with open(os.path.join(out_dir, "INDEX.json"), "wb") as f:
        f.write(
            json.dumps(index, indent=1, ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
        )
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1))
    ap.add_argument("--only", default="")
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()
    import run5  # frozen; the tuned confirmatory arm must equal PG + expo 1.0

    if run5.conf_arms()["c3cg2_pg"][1] != pg_options():
        raise SystemExit("PG options differ from run5.conf_arms()['c3cg2_pg']")
    out = os.path.abspath(args.out)
    if os.path.isdir(
        out
    ):  # replace an earlier generation; refuse a directory holding anything else
        names = os.listdir(out)
        other = [fn for fn in names if fn != "INDEX.json" and not VECTOR_FILE.match(fn)]
        if other:
            raise SystemExit(f"{out} holds files that are not golden vectors: {other[:3]}")
        for fn in names:
            os.remove(os.path.join(out, fn))
    else:
        os.makedirs(out)
    only = [s for s in args.only.split(",") if s] or None
    meta = generate(out, args.jobs, only)
    size = sum(os.path.getsize(os.path.join(out, m["file"])) for m in meta)
    print(f"wrote {len(meta)} vectors ({size / 1e6:.2f} MB) + INDEX.json to {out}")
    if args.summary:
        for m in meta:
            print(json.dumps(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
