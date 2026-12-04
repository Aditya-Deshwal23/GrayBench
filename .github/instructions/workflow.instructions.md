---
applyTo: "**"
---
# GrayBench task workflow
- W1: inspect `git status`, recent `git log`, branch, and `make verify-frozen`; read applicable sources and task sections in full.
- Check task prerequisites and status in the tracker; run `rg` for existing implementations before creating files.
- W2: state planned files, invariants, and verification in the reply; stop only for the repository STOP conditions.
- W3: implement the smallest complete change for one bounded task; preserve behavior outside scope.
- Never edit frozen trees: `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench`, `docs/final-package`, `docs/refinement`, `docs/research`, `docs/history`.
- W4: run the requested tests and `make check`; run `make verify-frozen`; for cluster work run the specified `make it TEST=<name>`.
- Capture real command output; never claim checks passed without observing it, and never weaken or remove a failing test.
- W5: sync `PROJECT_FILE_INDEX.md` rows for added/moved files and update `README.md` when component folders change.
- Sync `deploy/VERSIONS.md` for pins and `experiments/SEED_REGISTRY.md` before allocating or using seeds.
- Sync the relevant agent-brief section and version line for contract changes; task status goes only in the tracker Status log after acceptance.
- Append decisions only to the tracker Decision log continuation; update Appendix AT status only with evidence.
- Append a HANDOFF entry per task with evidence, commits, open items, decisions, and next prompt; name tool and model.
- W6: report task, before-state, files, commands/output, tests, acceptance, evidence, decisions, context sync, limitations, and next prompt.
- Commit only explicit task paths; never stage secrets, raw run data, `LOCAL_PATHS.md`, `.venv/`, `.tools/`, `bin/`, or `.claude/settings.local.json`.
- After acceptance and local commits, push exactly `git push origin main`; the pre-push hook runs `make check`.
- Never force-push; never push if a check or `make verify-frozen` fails.
