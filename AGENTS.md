# AGENTS.md — GrayBench
Before any change, read: `CLAUDE.md`; `docs/agent/GRAYBENCH_AGENT_BRIEF.md` §0 and §W; the newest entry of `docs/agent/HANDOFF.md`; and, when your task touches them, the six source-of-truth files at the root (project-overview, architecture, code-standards, progress-tracker, ai-workflow-rules, ui-context).
Work on exactly one task prompt from `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md`. Inspect first and list the files you will change.
Never edit `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench` or `docs/{final-package,refinement,research,history}`.
Never invent results. Label evidence (SRC/UNIT/SIM/SEP/PROXY/K8S/RFAULT). Push per CLAUDE.md §2 rule 1 (D-022).
After every change, run the context sync in the brief §W5 (index, tracker, decisions, versions, seeds, HANDOFF).
