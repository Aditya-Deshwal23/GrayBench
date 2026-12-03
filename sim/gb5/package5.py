"""Packaging only (written after the confirmatory and stress analyses; changes no result).

Builds results/benchmark_summary.json from the frozen analysis outputs and the Go microbenchmark.
Usage: python3 package5.py OUT_JSON [GO_BENCH_TXT]
"""
import json, os, re, sys, hashlib
import pandas as pd

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
out = sys.argv[1]
gob = sys.argv[2] if len(sys.argv) > 2 else None


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


g = json.load(open(os.path.join(RES, "gate5_eval.json")))
t = json.load(open(os.path.join(RES, "tuned5.json")))
stamp = json.load(open(os.path.join(os.path.dirname(RES), "PREREG5_STAMP.json")))
S = {
    "schema": "graybench.benchmark_summary/1",
    "evidence_level": "Simulator-tested (discrete-event simulator); no Envoy, Envoy Gateway or Kubernetes run",
    "prereg": {"file": "PREREG5.md", "stamp_file": "PREREG5_STAMP.json",
               "stamped_at": stamp["written"], "note": stamp["note"],
               "prereg_sha256": stamp["sha256"]["gb5/PREREG5.md"], "files_stamped": len(stamp["sha256"]),
               "freeze_manifest_sha256": sha(os.path.join(os.path.dirname(RES), "FREEZE5_MANIFEST.json"))},
    "seed_sets": {"development": "70000-70007", "validation": "71000-71011", "confirmatory": "72000-72029",
                  "stress_exploratory": "73000-73019", "estimator_bench": "74000+",
                  "historical_immutable": {"set_A": "50000-50015", "set_B": "60000-60015"}},
    "validation": {"tuned_parameters": t["chosen"], "worst_case_regret": t["validation_worst_case_regret"],
                   "final_algorithm": t["final_algorithm"], "rule": t["rule"]},
    "confirmatory": {
        "runs": g["rows"], "failed_runs": g["failed_runs"], "simulated_requests": g["requests"],
        "arms": g["arms"], "scenarios": g["scenarios"], "primary_metric": "np99_aff = affected-class p99 / class SLO",
        "worst_case_regret": g["worst_case_regret"],
        "hypotheses": {k: {kk: vv for kk, vv in g[k].items() if kk in ("passed", "n_pass", "needed", "n_fail", "wins",
                                                                     "losses", "sh_better", "sh_worse", "a", "b", "c",
                                                                     "max_excluded_frac", "max_probe_load_frac",
                                                                     "false_excl_per_run_controls")}
                       for k in ["H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"]},
        "decision": g["decision"], "R2_max_regret_le_2": g["R2_max_regret_le_2"],
        "rec_s_missing_frac": g["rec_s_missing_frac"],
        "mean_np99_aff": pd.read_csv(os.path.join(RES, "conf_means_np99_aff.csv"), index_col=0).round(4).to_dict(),
    },
}
sp = os.path.join(RES, "stress_means_np99_aff.csv")
if os.path.exists(sp):
    MS = pd.read_csv(sp, index_col=0)
    R = MS.div(MS.min(axis=1), axis=0)
    st = pd.read_csv(os.path.join(RES, "stress.csv"))
    S["stress_exploratory"] = {
        "runs": int(len(st)), "failed_runs": int((st.status != "ok").sum()), "seeds": "73000-73019",
        "note": "exploratory: no Holm-controlled claims",
        "worst_case_regret": {a: {"value": round(float(R[a].max()), 4), "worst_scenario": R[a].idxmax()} for a in R.columns},
        "mean_np99_aff": MS.round(4).to_dict(),
    }
eb = os.path.join(RES, "estbench.csv")
if os.path.exists(eb):
    e = pd.read_csv(eb)
    h = e[e.f == 1.0].groupby("rule").apply(lambda d: d.false_events.sum() / d.cell_hours.sum())
    S["estimator_bench_EST1"] = {"false_accusations_per_healthy_cell_hour": h.round(4).to_dict(),
                                 "detect_within_60s_by_rule_rate_f": e[e.f > 1.0].groupby(["rule", "rate", "f"]).detected.mean().round(3).reset_index().to_dict("records")}
if gob and os.path.exists(gob):
    rows = []
    for ln in open(gob):
        m = re.match(r"^(Benchmark\S+?)(?:-\d+)?\s+(\d+)\s+([\d.]+) ns/op(?:\s+([\d.]+) B/op)?(?:\s+(\d+) allocs/op)?", ln)
        if m:
            rows.append({"name": m.group(1), "iterations": int(m.group(2)), "ns_per_op": float(m.group(3)),
                         "bytes_per_op": float(m.group(4)) if m.group(4) else None,
                         "allocs_per_op": int(m.group(5)) if m.group(5) else None})
    cpu = [ln.split(":", 1)[1].strip() for ln in open(gob) if ln.startswith("cpu:")]
    S["go_decision_core_microbenchmark"] = {"evidence_level": "Unit-tested / microbenchmark of a Go re-implementation of the decision core; not the simulator, not a picker process",
                                           "cpu": cpu[0] if cpu else None, "results": rows}
json.dump(S, open(out, "w"), indent=1, default=str)
print("wrote", out)
