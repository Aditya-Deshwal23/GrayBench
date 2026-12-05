# GrayBench repository instructions
- Before any change, read the six source-of-truth files at the repository root: project-overview.md, architecture.md, code-standards.md, progress-tracker.md, ai-workflow-rules.md, ui-context.md.
- Work on exactly one task ID from progress-tracker.md per request. Inspect existing code first and list files you will change.
- Never introduce leases, capacity certificates, ML models, global coordinators or new top-level folders.
- Never compare timestamps from different hosts; use the typed clocks in internal/.
- Request class comes only from deploy/classes.yaml; never from client headers.
- The picker must fail open (no destination header) on any error and must never pick outside the allow-list.
- Pure packages (internal/c3cg, internal/prequal, internal/feedback, runner/graybench_runner/analysis.py) do no I/O and read no clock.
- Run `make check` (and `make it` when the task says so) and paste real output. Never claim a command passed without output.
- Update progress-tracker.md only after all acceptance criteria pass; state the evidence level.
- Also read CLAUDE.md and docs/agent/GRAYBENCH_AGENT_BRIEF.md §0 and §W.

## Workspace rules (2026-12-04, D-037)
- After acceptance passes and local commits exist, push exactly `git push origin main` (CLAUDE.md §2 rule 1, D-022); the pre-push hook runs `make check` and blocks a failing push.
- Record task status only as a new row in the progress-tracker.md Status log (D-029); the older instruction to update the tracker after acceptance means append a Status log row.
- Never edit `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench`, `docs/final-package`, `docs/refinement`, `docs/research`, or `docs/history`.
- Append decisions only as new D-rows in the progress-tracker.md Decision log continuation.
- Label claims with evidence: SRC, UNIT, SIM, SEP, PROXY, K8S, or RFAULT; use UNKNOWN or NOT RUN when appropriate.
- Stop without committing if a check fails and its fix is outside scope, a frozen item or decision would change, documents conflict, or a required value is undocumented; report the exact question.
- Append a HANDOFF entry for every task, naming the tool and model as `GitHub Copilot agent mode / <model name>`.
- Version lines, Status log rows, decision rows and HANDOFF entries are append-only: never overwrite or edit an earlier one; correct by appending.
