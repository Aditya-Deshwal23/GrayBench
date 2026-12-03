"""Gate B0 analysis, as pre-registered in experiments/b0-realism/prereg.md (§3.1, §8, §13).

Standard library only. Input: per-request CSV with columns
    run_id, arm, fault_type, seed, class, t_rel_s, latency_us, status
Output: a JSON report (stdout or --out).

Files whose comment lines mark them SYNTHETIC are refused unless --allow-synthetic is given,
and their report is labelled "synthetic": true. AT-R03 / AT-R04 are reported as NOT COMPUTED:
they need logged receipts and the replay harness, which do not exist yet.
Control fault types (Revision 5: F-MEM) are reported with the same paired ratios but never
counted towards H1.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

SYNTHETIC_MARKER = "SYNTHETIC"
EPS = 1e-12  # floating-point tolerance for the inclusive threshold comparisons
ARMS = {"baseline", "fault", "aa_a", "aa_b"}
REQUIRED_CONFIG = (
    "fault_types",
    "affected_class",
    "classes",
    "percentile",
    "warmup_s",
    "measure_s",
    "pair_seeds",
    "aa_seeds",
    "R_B0_rps",
    "target_pods",
)


class AnalysisError(Exception):
    """Raised for invalid input or an incomplete pre-registration."""


@dataclass(frozen=True)
class Row:
    arm: str
    fault_type: str
    seed: int
    cls: str
    t_rel_s: float
    latency_us: float
    status: int


# ---------------------------------------------------------------- statistics


def p_nearest_rank(values: list[float], q: float) -> float:
    """Nearest-rank percentile: the ceil(q*n)-th smallest value (PREREG §3.1 item 3)."""
    if not values:
        raise AnalysisError("percentile of an empty sample")
    if not 0 < q <= 1:
        raise AnalysisError(f"percentile {q} outside (0, 1]")
    ordered = sorted(values)
    rank = math.ceil(q * len(ordered))
    return ordered[rank - 1]


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularised incomplete beta function (Lentz's method)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def t_cdf(t: float, df: int) -> float:
    """CDF of Student's t distribution."""
    x = df / (df + t * t)
    tail = 0.5 * _betainc(df / 2.0, 0.5, x)
    return 1.0 - tail if t >= 0 else tail


def t_quantile(p: float, df: int) -> float:
    """Quantile of Student's t distribution, by bisection on t_cdf."""
    if not 0 < p < 1 or df < 1:
        raise AnalysisError(f"bad t quantile request p={p} df={df}")
    lo, hi = -1e3, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def mean_ci(values: list[float], level: float) -> tuple[float, float, float]:
    """Mean and two-sided t-interval."""
    n = len(values)
    if n < 2:
        raise AnalysisError("a confidence interval needs at least 2 paired values")
    m = sum(values) / n
    var = sum((v - m) ** 2 for v in values) / (n - 1)
    half = t_quantile(0.5 + level / 2.0, n - 1) * math.sqrt(var / n)
    return m, m - half, m + half


# ---------------------------------------------------------------- input


def read_rows(path: str, allow_synthetic: bool) -> tuple[list[Row], bool]:
    synthetic = False
    data_lines: list[str] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("#"):
                if SYNTHETIC_MARKER in line.upper():
                    synthetic = True
                continue
            data_lines.append(line)
    if synthetic and not allow_synthetic:
        raise AnalysisError(
            f"{path} is marked SYNTHETIC (fake test data); refusing without --allow-synthetic"
        )
    rows = []
    for rec in csv.DictReader(data_lines):
        try:
            row = Row(
                arm=rec["arm"],
                fault_type=rec["fault_type"],
                seed=int(rec["seed"]),
                cls=rec["class"],
                t_rel_s=float(rec["t_rel_s"]),
                latency_us=float(rec["latency_us"]),
                status=int(rec["status"]),
            )
        except (KeyError, ValueError) as exc:
            raise AnalysisError(f"malformed row {rec!r}: {exc}") from exc
        if row.arm not in ARMS:
            raise AnalysisError(f"unknown arm {row.arm!r}")
        rows.append(row)
    return rows, synthetic


def check_config(cfg: dict) -> None:
    missing = [k for k in REQUIRED_CONFIG if cfg.get(k) is None]
    missing += [
        f"affected_class.{f}" for f, c in (cfg.get("affected_class") or {}).items() if c is None
    ]
    if missing:
        raise AnalysisError("pre-registration incomplete; unset values: " + ", ".join(missing))
    ft = cfg["frozen_thresholds"]
    if len(cfg["fault_types"]) != ft["fault_types_total"]:
        raise AnalysisError("number of fault types differs from the frozen total")
    if set(cfg["affected_class"]) != set(cfg["fault_types"]):
        raise AnalysisError("affected_class must name exactly the configured fault types")
    if set(cfg.get("control_fault_types") or []) & set(cfg["fault_types"]):
        raise AnalysisError("a control fault type must not be counted as an H1 fault type")


# ---------------------------------------------------------------- analysis


def run_p99(rows: Iterable[Row], cfg: dict) -> dict[tuple[str, str, int, str], float]:
    """p99 per (arm, fault_type, seed, class) over the measurement window, 2xx only."""
    lo, hi = cfg["warmup_s"], cfg["warmup_s"] + cfg["measure_s"]
    samples: dict[tuple[str, str, int, str], list[float]] = defaultdict(list)
    for r in rows:
        if lo <= r.t_rel_s < hi and 200 <= r.status < 300:
            samples[(r.arm, r.fault_type, r.seed, r.cls)].append(r.latency_us)
    return {key: p_nearest_rank(v, cfg["percentile"]) for key, v in samples.items()}


def _get(p99: dict, key: tuple) -> float:
    if key not in p99:
        raise AnalysisError(f"no counted requests for {key}")
    return p99[key]


def paired_ratios(p99: dict, f: str, cfg: dict) -> dict[str, dict]:
    """Per class: geometric-mean paired ratio fault/baseline over the pair seeds (§3.1 4-5)."""
    level = cfg["frozen_thresholds"]["aa_ci_level"]
    per_class = {}
    for k in cfg["classes"]:
        logs = [
            math.log(_get(p99, ("fault", f, s, k)) / _get(p99, ("baseline", "none", s, k)))
            for s in cfg["pair_seeds"]
        ]
        m, lo, hi = mean_ci(logs, level)
        per_class[k] = {
            "gm_ratio": math.exp(m),
            "ci95": [math.exp(lo), math.exp(hi)],
            "n_seeds": len(logs),
            "_mean_log": m,
        }
    return per_class


def analyse(rows: list[Row], cfg: dict) -> dict:
    check_config(cfg)
    ft = cfg["frozen_thresholds"]
    level = ft["aa_ci_level"]
    p99 = run_p99(rows, cfg)
    classes = cfg["classes"]

    faults = {}
    for f in cfg["fault_types"]:
        affected = cfg["affected_class"][f]
        per_class = paired_ratios(p99, f, cfg)
        # Thresholds are compared on the log scale; EPS only absorbs floating-point rounding so
        # that a ratio of exactly 2.0 or 1.25 meets the inclusive bounds ("≥", "≤").
        class_specific = per_class[affected]["_mean_log"] >= math.log(
            ft["affected_class_min_ratio"]
        ) - EPS and all(
            v["_mean_log"] <= math.log(ft["other_class_max_ratio"]) + EPS
            for k, v in per_class.items()
            if k != affected
        )
        for v in per_class.values():
            del v["_mean_log"]
        faults[f] = {
            "affected_class": affected,
            "classes": per_class,
            "class_specific": class_specific,
        }

    controls = {}
    for f in cfg.get("control_fault_types") or []:
        per_class = paired_ratios(p99, f, cfg)
        for v in per_class.values():
            del v["_mean_log"]
        controls[f] = {"role": "control, not counted in H1", "classes": per_class}

    n_pass = sum(1 for v in faults.values() if v["class_specific"])
    h1 = {
        "fault_types_class_specific": n_pass,
        "required": ft["fault_types_required_to_pass"],
        "passed": n_pass >= ft["fault_types_required_to_pass"],
    }

    aa_classes = {}
    for k in classes:
        diffs = [
            math.log(_get(p99, ("aa_a", "none", s, k)))
            - math.log(_get(p99, ("aa_b", "none", s, k)))
            for s in cfg["aa_seeds"]
        ]
        m, lo, hi = mean_ci(diffs, level)
        aa_classes[k] = {"mean_log_diff": m, "ci95": [lo, hi], "includes_0": lo <= 0.0 <= hi}
    aa = {"classes": aa_classes, "passed": all(v["includes_0"] for v in aa_classes.values())}

    noise = {"AT-R03": "NOT COMPUTED", "AT-R04": "NOT COMPUTED"}
    gate = cfg.get("noise_gate_in_b0")
    if gate is None:
        decision = "UNDECIDED (C1)"
    elif gate is False:
        decision = "PASS" if h1["passed"] and aa["passed"] else "FAIL"
    else:
        decision = "INCOMPLETE (noise gate not computable)"

    return {
        "faults": faults,
        "controls": controls,
        "H1": h1,
        "AA": aa,
        "noise_gate": noise,
        "B0_decision": decision,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--requests", required=True)
    ap.add_argument("--out")
    ap.add_argument("--allow-synthetic", action="store_true")
    args = ap.parse_args(argv)
    try:
        with open(args.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
        rows, synthetic = read_rows(args.requests, args.allow_synthetic)
        report = analyse(rows, cfg)
    except AnalysisError as exc:
        print(f"analyze_b0: {exc}", file=sys.stderr)
        return 2
    report = {"synthetic": synthetic, "config_status": cfg.get("status"), **report}
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
