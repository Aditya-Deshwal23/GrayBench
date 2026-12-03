---
applyTo: "{runner,sim/golden,console/api}/**/*.py"
---
# GrayBench Python rules (condensed from code-standards.md §4 and §9; the source wins on any difference)
- Never edit sim/frozen, sim/gb5, sim/audit6, sim/gobench or docs/{final-package,refinement,research,history}.
- Python 3.13.18 in .venv (D-024); package runner/graybench_runner, console script graybench; ruff and mypy --strict.
- Purity: analysis core functions (analysis.py, stats.py, replay.py) take inputs and return outputs — no I/O, no clock reads, injected seeded randomness, no logging inside.
- Units in names (code-standards §4 rule 2): every duration name ends in its unit (ms, us, s), every rate in per_s; log-space values start with log.
- Never subtract timestamps from different hosts or clock domains.
- Runner: kubectl operations 60 s with readiness checks; retry idempotent reads up to 3 times with backoff; never retry a fault injection without first reading fault state. Steps are idempotent and resumable, keyed by (experiment, scenario, arm, seed).
- Config: YAML validated against a schema at load; unknown keys are errors. Determinism: the workload is a pure function of (seed, scenario); arms with the same seed see the same workload.
- Experiments: experiments/<id>/ holds experiment.yaml, prereg.md and FREEZE.json (SHA-256 of code tree, images, manifests, parameters, prereg); a confirmatory run refuses to start if the tree differs from FREEZE.json. Validation and confirmatory seeds are disjoint and registered in experiments/SEED_REGISTRY.md before use; never tune on confirmatory seeds.
- Data: raw per-request logs as compressed JSONL (never committed); per-run summary rows carry every architecture §9 metric and the run status; failed or excluded runs stay with a reason. Every reported number comes from a script over raw files — never hand-typed.
- Tests: pytest (+ hypothesis) asserting behaviour; run make check and paste real output. Never weaken or delete a failing test.
