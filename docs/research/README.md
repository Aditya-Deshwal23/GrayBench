# GrayBench research evidence package

Evidence behind the GrayBench decision. Start with `DECISION_AND_EVIDENCE.md`. The implementation plan is the separate six-file handoff (`graybench-copilot-starter.zip`).

| Path | Contents |
|---|---|
| `DECISION_AND_EVIDENCE.md` | decision, input audit, candidate comparison, ORCA/C3/Prequal challenge, chronology and deviations, all results tables, novelty ledger, what was not executed |
| `PRIOR_ART_MATRIX.csv` | 37 sources; last column = evidence quality (V = primary source or official docs read; S = abstract or search result only) |
| `exp/gripsim2/` | event-driven simulator, estimators, all policies (`policies.py`, `policies_post.py`, `caps_policies.py`, `switch_policies.py`) |
| `exp/caps/controller.py` | the CAPS reference controller, byte-identical to the uploaded CAPS package |
| `exp/tests/` | 34 unit tests |
| `exp/PREREG3.md`, `PREREG3_ADDENDUM.md`, `FREEZE3_MANIFEST.json` | decision experiment pre-registration, addendum and freeze manifest |
| `exp/PREREG4.md`, `PREREG4_STAMP.json` | operator experiment pre-registration (fresh seeds) |
| `exp/results3/` | set A: validation and confirmatory per-run CSVs, tuned/frozen parameters, gate evaluation |
| `exp/results4/` | set B: per-run CSV, gate evaluation, exploratory comparison vs deployable configurations |
| `exp/figures/` | `fig1_minimax_regret.png`, `fig2_per_scenario.png` (generated from the CSVs) |
| `audits/` | CAPS defect reproduction (script + JSON) and multi-gateway contamination audit (script output + CSV) |
| `tools/make_tables.py` | generates every table in the report |
| `reproduce.sh` | tests + bit-for-bit re-runs + re-derived gates/tables + defect audit; `./reproduce.sh full` re-runs everything (hours) |

Evidence level of everything here: **Simulator-tested** (performance) or **Unit-tested** (invariants and defects). Nothing here ran on Envoy, Envoy Gateway or Kubernetes.
