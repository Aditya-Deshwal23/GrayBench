# GrayBench — HANDOFF (session log; newest first; append only)

Format: brief §W6. Each entry: what was done (with evidence level), commits, open items, pending decisions, next prompt.

## 2026-12-03 14:55 IST — R1 — Claude Code / Opus 5.5

Done: imported the missing authoritative sources from `GRAYBENCH_SOURCES_BUNDLE` (evidence: `SRC`).
- Bundle 9/9 OK; extracted archives vs `inner_sha256.txt` 150/150; PREREG5_STAMP 22/22, FREEZE5 23/23, FREEZE3 17/17,
  PREREG4_STAMP 15/15; both manifest self-hashes = AUDIT6 values; copies vs sources 147/147 (`sim/PROVENANCE.json`).
- New: `sim/frozen`, `sim/gb5`, `sim/README_experiments_v2.md`, `docs/final-package`, `docs/research`, the six
  source-of-truth files at the root (unamended), `docs/agent/` (brief, library, this file), `tools/verify_frozen.py`,
  `make verify-frozen` (all OK; negative test on a scratch copy: tampered byte, corrupt manifest and missing file each
  give a FAIL line and exit 1).
- Tooling: ruff and golangci-lint exclude `sim/` and `docs/`; `.gitignore` adds `.pytest_cache/`,
  `.claude/settings.local.json`, `experiments/*/raw/**` (except `manifest.json`).
- Context: `PROJECT_FILE_INDEX.md` §4 (new) and §2/§3 updates; checkpoint addendum 2026-12-03; `CLAUDE.md` §2 note;
  brief §A3 W17 citation corrected (requirement is in `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md:349`).
- Push policy: user-authored in `CLAUDE.md` rule 1 (commit `9536314`, 2026-12-03). The user asked that no push-policy
  notes be written into `CLAUDE.md`, the brief or the library; the brief/library "No push" lines are therefore still
  present and are superseded by `CLAUDE.md` rule 1. The decision row "Push policy" goes in R2 right after D-021.

Commit(s): `bebf3c4` (import), plus the R1 tools/context commit that contains this entry; pushed per `CLAUDE.md` rule 1
after the pre-push gate (SHA in the R1 report).

Open / blocked:
- FIXATIONS document: not in the bundle; still missing (CLAUDE.md §5 item 8 cites "FIXATION 4").
- Stale push statements left unchanged (outside R1's allowed file set): `README.md:55`, `Makefile:2` (still true of
  make), brief §0.2 item 4 and §W6, library S0 rule 4, S1 step 4 and per-prompt "No push." lines, library
  Appendix A rule 1 / Appendix B. R5 rewrites CLAUDE.md, AGENTS.md and README.
- `README.md` folder table does not yet list `sim/`, `docs/` (R3/R5).
- `evidence/audit6` scripts still cannot run in place (`../frozen`, `../gb5` exist only after the R3 move). No frozen
  simulator or audit test has been run (`NOT RUN`; python3.13 lacks numpy/scipy/pandas/sklearn/matplotlib/pytest).
- C1 (Docker resources) UNKNOWN: Docker daemon not running at R0.

Findings from R0 for R3 (`~/GrayBench-import/R0_REPORT.md`, outside the repo):
- Move **all six** `service/feedback/*` files to `internal/feedback/` unchanged; split the middleware into
  `internal/svc/` in P-M1.4 together with the W11 boundary fix and typed clocks (`middleware_test.go` uses the
  unexported `newClockWithSource`, so a separate move would not compile — R0 risk R-a).
- `experiments/README.md` already exists: R3 updates it (brief §R2 / R3 step 6 say "create").
- Decision numbers shift if "Push policy" takes D-022: refer to Phase R decisions by name.
- W1–W17 (brief §A3) — R0 report §6 has the evidence (file:line) and alternatives; all still apply:
  W1 layout → §R1 tree, `docs/` the only new top-level folder · W2 Python 3.13.18 everywhere · W3 `internal/c3cg` ·
  W4 `runner/graybench_runner` + console script `graybench` · W5 specified make targets + `up`/`down` aliases ·
  W6 B0 faults F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE (F-MEM control, F-NET dropped; reverses the 2026-11-30 F-NET
  approval) · W7 B0 run length: user decides in R4 · W8 `experiments/b0-realism/prereg.md` · W9 Toxiproxy sidecar
  per pod · W10 faultd in-process `internal/faultd` · W11 middleware boundary per architecture §5.1 · W12 tracker §2
  status cells and Appendix AT status updatable · W13 540-row parity in M0.2 · W14 `x-loadgen-id` · W15 second
  application optional, decide at G-P · W16 still true after W1 · W17 Appendix AT (citation fixed above).

Decisions pending: "Push policy" D-row (R2, after D-021); W1–W17 (R3/R4); C1 measurement (P-M1.1).

Next prompt: R2.    Notes for the next session: run `make verify-frozen` first; the six root files must only grow
(prefix check).
