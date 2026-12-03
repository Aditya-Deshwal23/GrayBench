"""Writes the SYNTHETIC (fake) CSV fixtures used by test_analyze_b0.py.

Every file starts with the line "# SYNTHETIC — FAKE DATA — NOT B0 RESULTS". The numbers are
constructed so that the expected outcome of each fixture is known exactly; they say nothing
about real B0 behaviour. Regenerate (from the repo root) with:
    .venv/bin/python experiments/b0-realism/tests/make_fixtures.py
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
MARKER = "# SYNTHETIC — FAKE DATA — NOT B0 RESULTS\n"

# Class and fault names as in B0-CONFIG.json (prereg Revision 5); the numbers are still fake.
CLASSES = ["read", "list", "search", "export"]
CLASS_BASE = {"read": 1.0, "list": 2.0, "search": 3.0, "export": 0.5}
FAULTS = ["F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE"]
AFFECTED = {
    "F-CPU": "search",
    "F-POOL": "list",
    "F-LOCK": "export",
    "F-DEP": "export",
    "F-CACHE": "read",
}
CONTROLS = ["F-MEM"]  # within-pod all-class control: reported, never counted in H1
CONTROL_MULT = 1.5
PAIR_SEEDS = [1, 2, 3]
AA_SEEDS = [11, 12, 13]
N_PER_RUN = 100  # counted requests per run and class
WARMUP_S, MEASURE_S = 60, 180

# Multiplier applied to (fault type, class) in the fault arm.
PASS = {f: {k: (3.0 if k == AFFECTED[f] else 1.10) for k in CLASSES} for f in FAULTS}
FAIL = {f: dict(m) for f, m in PASS.items()}
FAIL["F-LOCK"]["export"] = 1.8  # affected class below 2x
FAIL["F-DEP"]["list"] = 1.40  # an unaffected class above 1.25x
FAIL["F-CACHE"]["read"] = 1.99  # affected class just below 2x
# The control slows every class; it must not change the H1 count in either direction.
for _m in (PASS, FAIL):
    for _c in CONTROLS:
        _m[_c] = {k: CONTROL_MULT for k in CLASSES}
AA_EPS_OK = [0.02, -0.03, 0.01]  # A/A differences straddling 0
AA_EPS_SHIFTED = [0.30, 0.35, 0.28]  # A/A arm a systematically slower


def run_rows(arm, fault, seed, mult_by_class, seed_factor):
    rows = []
    for k in CLASSES:
        scale = CLASS_BASE[k] * seed_factor * mult_by_class.get(k, 1.0)
        for i in range(N_PER_RUN):  # in-window, 2xx: latencies 10..1000 µs scaled
            t = WARMUP_S + (i + 0.5) * MEASURE_S / N_PER_RUN
            rows.append((arm, fault, seed, k, round(t, 3), round((i + 1) * 10 * scale, 6), 200))
        for j in range(5):  # warm-up outliers: must be ignored
            rows.append((arm, fault, seed, k, 10 + j, 1e9, 200))
        for j in range(5):  # in-window non-2xx: must be ignored
            rows.append((arm, fault, seed, k, WARMUP_S + 1 + j, 1e9, 503))
    return rows


def build(fault_mult, aa_eps):
    rows = []
    for idx, s in enumerate(PAIR_SEEDS):
        sf = 1.0 + 0.05 * idx
        rows += run_rows("baseline", "none", s, {}, sf)
        for f in FAULTS + CONTROLS:
            rows += run_rows("fault", f, s, fault_mult[f], sf)
    for idx, s in enumerate(AA_SEEDS):
        sf = 1.0 + 0.07 * idx
        rows += run_rows("aa_b", "none", s, {}, sf)
        rows += run_rows("aa_a", "none", s, {}, sf * (1.0 + aa_eps[idx]))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["run_id", "arm", "fault_type", "seed", "class", "t_rel_s", "latency_us", "status"])
    for r in rows:
        arm, fault, seed, k, t, lat, st = r
        w.writerow([f"{arm}-{fault}-{seed}", arm, fault, seed, k, t, lat, st])
    return MARKER + buf.getvalue()


def test_config():
    real = json.loads((HERE.parent / "B0-CONFIG.json").read_text(encoding="utf-8"))
    cfg = dict(real)
    cfg.update(
        status="TEST-ONLY (synthetic fixtures)",
        classes=CLASSES,
        affected_class=AFFECTED,
        control_fault_types=CONTROLS,
        pair_seeds=PAIR_SEEDS,
        R_B0_rps="TEST-ONLY",
        target_pods={f: "TEST-ONLY" for f in FAULTS + CONTROLS},
        aa_seeds=AA_SEEDS,
        warmup_s=WARMUP_S,
        measure_s=MEASURE_S,
        noise_gate_in_b0=False,
    )
    return cfg


def main():
    FIXTURES.mkdir(exist_ok=True)
    (FIXTURES / "synthetic_pass.csv").write_text(build(PASS, AA_EPS_OK), encoding="utf-8")
    (FIXTURES / "synthetic_fail_two_of_five.csv").write_text(
        build(FAIL, AA_EPS_OK), encoding="utf-8"
    )
    (FIXTURES / "synthetic_aa_shifted.csv").write_text(
        build(PASS, AA_EPS_SHIFTED), encoding="utf-8"
    )
    (FIXTURES / "test_config.json").write_text(
        json.dumps(test_config(), indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
