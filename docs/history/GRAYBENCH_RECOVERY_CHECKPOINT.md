# GrayBench — recovery checkpoint (2026-11-30)

Integrity and recovery checkpoint taken after the evidence import and before any further project work. Nothing was
implemented, no experiment was run, and no frozen decision, research evidence or source document was changed.

Labels used below: **VERIFIED** = checked by a command in this checkpoint, with the output recorded · **ASSUMPTION** =
inference, not proven · **UNRESOLVED** = open question · **NOT VERIFIED** = could not be checked.

---

## 1. Current directory structure (VERIFIED)

```
GrayBench/                                   (not a git repository)
├── CLAUDE.md                                organisational, editable on request
├── PROJECT_FILE_INDEX.md                    organisational, editable on request
├── GRAYBENCH_RECOVERY_CHECKPOINT.md         this file
├── AMENDMENT_*.md  (7)                      root; restored 2026-11-30 (see §8, item A1)
├── GRAYBENCH_*.md  (6) + README_REFINEMENT.md
├── amendments/                              EMPTY directory left by the reverted move (see §8, item A1)
└── evidence/
    ├── audit6/  (34 files: 13 top-level, results/ 20, tests/ 1)
    └── gobench/ (5 files)
```
56 files in total: 53 from the refinement package plus 3 organisational files; no others.

## 2. Verified imported files (VERIFIED)

Source archive: `~/Downloads/GrayBench_Refinement_2026-11-29.zip` (222 127 bytes, modified 29 Nov 2026 17:21:58).

| Check | Result |
|---|---|
| `unzip -t` archive integrity | No errors detected |
| 53 non-directory archive entries (`.DS_Store` excluded) vs workspace, SHA-256 read directly from the archive | 53 identical, 0 different, 0 missing |
| Path layout | Identical to the archive except the 7 amendment files, which the archive stores under `amendments/` and this workspace keeps at the root |
| 39 evidence files (`evidence/audit6` 34, `evidence/gobench` 5) vs archive, one by one | 39/39 identical (full hashes in the verification output of 2026-11-30) |
| `evidence/audit6/results/` | 20 files, all identical to the archive |
| `AUDIT6_STAMP.json`, `AUDIT6_ADD1_STAMP.json` themselves vs archive | both identical |
| Paths cited in `CLAUDE.md` / `PROJECT_FILE_INDEX.md` | all workspace paths exist; the only non-existent ones are intentionally outside the folder (`~/Downloads/GRAYBENCH_COMPLETE_PROJECT_REPORT.docx`) |

## 3. Missing original research files (VERIFIED absent from the searched locations)

None of these exist in this folder, in the refinement archive, or anywhere found by the search in §4:

| Item | Why it matters |
|---|---|
| `00_GRAYBENCH_FINAL_DECISION.md` | Highest authority (R-001) |
| Final package `01_…`–`16_…` (named in the docs: 03, 04, 05, 06, 07, 08, 09, 10, 13, 15, 16) | Algorithm spec, architecture, protocol, results, D-001…D-020 |
| `architecture.md`, `project-overview.md`, `code-standards.md`, `ai-workflow-rules.md`, `progress-tracker.md`, `ui-context.md` | Source-of-truth files the amendments attach to |
| `DECISION_AND_EVIDENCE.md`, FIXATIONS document, `exp/results3`, `exp/results4` | Earlier decision experiments (sets A, B) and fixations |
| `gb5/` (`PREREG5.md`, `PREREG5_STAMP.json`, `FREEZE5_MANIFEST.json`, `prereg5_config.py`, `c3cg2.py`, `simx.py`, `baselines5.py`, `scen5.py`, `run5.py`, `stats5.py`, `analyze5.py`, `results/tuned5.json`, `results/conf.csv`, `gate5_eval.json`) | PREREG5 study, C3-CG2 reference implementation, stored confirmatory rows |
| `frozen/gripsim2/` (incl. `engine.py`, `estimators.py`, `policies.py`, `model.py`, `caps_policies.py`) and FREEZE3 records | Frozen simulator |
| Research-package tests (`tests/test_caps_exp.py`, `tests/test_switch.py`, …) | Listed in the draft report's Appendix C |

## 4. Available source archives and related material

Searched read-only on 2026-11-30: `~/Desktop`, `~/Downloads`, `~/Documents`, iCloud Drive and other folders under the
home directory (exact list in the git-ignored `LOCAL_PATHS.md`); Spotlight by filename across the home folder (Library excluded except iCloud); Spotlight
full-text for `C3-CG2`, `00_GRAYBENCH_FINAL_DECISION`, `SELECT WITH CONDITIONS`, `PREREG5_STAMP`; the file listings of
every ZIP/TAR archive in those locations; SHA-256 of every file named like a FREEZE5-listed file (`engine.py`,
`estimators.py`, `policies.py`, `c3cg2.py`, `simx.py`, PREREG5/FREEZE5 files, …). `~/.Trash` showed no matching names
(access may be restricted: NOT VERIFIED). No external drives or other cloud accounts were searched.

| Item | Path | Size / date | Status |
|---|---|---|---|
| Refinement archive | `~/Downloads/GrayBench_Refinement_2026-11-29.zip` | 222 127 B, 29 Nov 2026 | VERIFIED source of this workspace |
| Unzipped refinement folder | `~/Downloads/GrayBench_Refinement_2026-11-29/` | — | VERIFIED: `evidence/` identical; `amendments/` empty |
| Loose duplicate of the refinement report | `~/Downloads/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` | 58 246 B | VERIFIED byte-identical to the root copy |
| Draft academic report | `~/Downloads/GRAYBENCH_COMPLETE_PROJECT_REPORT.docx` | 5 235 956 B, 29 Nov 2026 18:21 | Derived document with placeholders; not authoritative. Gives the formal title, the FREEZE5 hash *prefixes* (Appendix B) and states that the evidence is kept in three archives: research evidence package, final decision package, refinement package (Appendix D) |
| CAPS-LB / GRIP predecessor | local folder outside the workspace (path in the git-ignored `LOCAL_PATHS.md`): (`final_project/`, `grip_package_original/`, `CAPS_LB_Final_Research_Package.zip` 4 676 504 B, `…_verified.zip` 4 729 102 B) | 31 Oct – 6 Nov 2026 | See §7. Not GrayBench's frozen simulator. Not imported |
| Same-named source-of-truth files | a blank template folder and three unrelated local projects (paths in `LOCAL_PATHS.md`) | — | VERIFIED: none contains the word "GrayBench"; the template folder is blank. Not GrayBench |
| `00_…`–`19_…` design documents | two unrelated local projects (paths in `LOCAL_PATHS.md`) | — | Different project (HAProxy design set); no "GrayBench" mention. Not the final package |

**Not found anywhere searched:** the research evidence package and the final decision package archives.

## 5. Hash verification results (VERIFIED, with limits)

| Hash source | Files | Result |
|---|---|---|
| `AUDIT6_STAMP.json` `sha256` | `PREREG_AUDIT6.md`, `est2.py`, `aud1.py`, `c3cg2_1_candidate.py`, `common6.py`, `tests/test_audit6.py` | 6/6 match |
| `AUDIT6_ADD1_STAMP.json` `sha256` | `PREREG_AUDIT6_ADD1.md`, `est2b.py`, `est2.py` | 3/3 match |
| `AUDIT6_STAMP.json` `frozen_manifests_sha256` | `PREREG5_STAMP.json` (c875fad3…), `FREEZE5_MANIFEST.json` (48572ac5…) | NOT CHECKABLE — files absent |
| FREEZE5 prefixes quoted in the `.docx` (14 files) | scanned across all searched locations | Only `frozen/gripsim2/estimators.py` (prefix `dc6fad7ef856874d`) matched — by the predecessor's copies (§7). No other match |

What a hash match proves: the stamped files are unchanged since the stamp was written. It does **not** prove that the
experiments reproduce, that the results are correct, or that the stamps were written at the times stated.

## 6. Research reproducibility limitations

- VERIFIED: every AUDIT6 script imports modules from the missing `gb5/` and `frozen/` (`common6.py` adds `../frozen` and
  `../gb5` to the path; imports include `c3cg2`, `simx`, `scen5`, `run5`, `gripsim2.*`). None can run here.
- VERIFIED: the result files `pytest_audit6.txt` (9 passed, 1 xfailed), `pytest_gb5_regression.txt` (11 passed) and
  `candidate_parity.txt` (36/36 identical) are **recorded outputs from 29 Nov 2026**. Nothing was re-executed in this
  checkpoint. No experiment, test or parity result has been independently reproduced.
- VERIFIED: `evidence/gobench/` contains Go test sources and recorded outputs; it was not run in this checkpoint
  (it does not need the missing inputs, but running it was out of scope).
- ASSUMPTION: the PREREG5 claims (worst-case regret 1.10 etc.) are correctly reported in the refinement documents; they
  cannot be checked without `gb5/results/`.

## 7. Predecessor-repository investigation (local predecessor folder; path in `LOCAL_PATHS.md`) — read-only

**Byte identity (VERIFIED).** `gripsim2/estimators.py` has the full SHA-256
`dc6fad7ef856874deb710b2d00fd5533a653cde2c28301f30fe846b2bfdb278e` in all four copies (`final_project/`,
`grip_package_original/`, both CAPS_LB zips) and in the predecessor's own `FREEZE_MANIFEST.json`. It equals the first 16
hex digits (64 bits) recorded for GrayBench's `frozen/gripsim2/estimators.py` in the `.docx`. The full GrayBench hash is
not available, so full byte identity with GrayBench's frozen file is **NOT VERIFIED** (a 64-bit prefix collision by chance
is negligible, but the comparison source is a derived draft document).

**Other files (VERIFIED).**

| File | GrayBench FREEZE5 prefix | Predecessor | Match |
|---|---|---|---|
| `gripsim2/engine.py` | `aa13d373ea78c343` | `272daca07a21d8a7` (`grip_package_original`, own manifest) / `1b4c1d83f23bdb35` (`final_project`, both zips) | No |
| `gripsim2/policies.py` | `d95c9e37d2bb2681` | `8c050ee113a012a4` (all copies) | No |
| `gripsim2/caps_policies.py` | referenced by GrayBench docs | absent | — |
| `ml.py`, `model.py`, `policies_post.py`, `cal.pkl`, `__init__.py` | not listed in the `.docx` | identical across all predecessor copies | not comparable |
| Any file matching another of the 14 FREEZE5 prefixes | — | none found | No |

**Surrounding context (VERIFIED).**
- No git/hg/svn metadata; no revision can be determined. Dating comes only from the predecessor's own manifests
  (`FREEZE_MANIFEST.json` 2026-10-31 03:56:40, `FREEZE_MANIFEST_2.json` 04:07:25, `PREREG_STAMP.json` 04:02:42) and file
  modification times (2–6 Nov 2026). Its `final_project/gripsim2/engine.py` (modified 6 Nov) differs from its own freeze
  manifest; `grip_package_original/` matches it.
- No predecessor file contains "GrayBench", "C3-CG" or `caps_policies`.
- All 13 names that the AUDIT6 code imports from `gripsim2` (`Cells`, `infer`, `K`, `SLO`, `MIX0`, `mu_log`, `AL0`, `S2`,
  `TIMEOUT_MS`, …) occur in the predecessor's modules (text search only; behaviour not compared).
- Of the 34 research-package tests listed in the `.docx` Appendix C, 23 exist by name in the predecessor's `tests/`
  (`test_gripsim2.py`, `test_caps.py`, `test_caps_integration.py`); 11 do not (all of `test_caps_exp.py` and
  `test_switch.py`, which the predecessor lacks).
- The `.docx` describes GrayBench's earlier studies as using "the frozen simulator gripsim2" with seed sets A and B.

**Assessment (ASSUMPTION).** The predecessor is most likely an **earlier snapshot of the same research lineage**
(GRIP / CAPS-LB → GrayBench): same simulator name and module layout, an identical estimator, shared test names. It is
**not** GrayBench's frozen simulator: `engine.py` and `policies.py` differ from the FREEZE5 values, `caps_policies.py` and
11 tests are missing, and it has no `gb5/`. Whether GrayBench's `frozen/` was produced by editing this code, or both
descend from a third version, is **UNRESOLVED**.

**Evidence needed to establish provenance.** The full FREEZE3 and FREEZE5 manifests (full SHA-256 of every frozen file);
the research evidence package archive (`exp/`, PREREG3/4, `DECISION_AND_EVIDENCE.md`); and, ideally, the history or
author's account of how `frozen/gripsim2/engine.py` and `policies.py` changed after 6 Nov 2026.

## 8. Remaining ambiguities

| # | Item | Status |
|---|---|---|
| A1 | The empty `amendments/` directory remains from the reverted move. It was not deleted because this checkpoint forbids deletion | UNRESOLVED — user decision (keep or remove) |
| A2 | Whether the amendment blocks were appended to the six source files | UNKNOWN (files missing) |
| A3 | Formal title comes only from the draft `.docx` | NOT VERIFIED against `project-overview.md` |
| A4 | Path naming: `evidence/audit6` + `gb5/` + `frozen/` (README) vs `sim/gb5`, `sim/audit6` (workflow amendment) | UNRESOLVED; M0.2 task |
| A5 | Milestone wording for the 540-row parity check (M0.2 vs M0.3) | UNRESOLVED, minor |
| A6 | Lineage between the CAPS-LB predecessor and GrayBench's frozen simulator | UNRESOLVED (§7) |

## 9. Exact files that must be obtained manually

These could not be located and must be supplied by the user. They must not be recreated or substituted:

1. The **final decision package** archive ("GrayBench_Final_Package", 29 Nov 2026) containing `00_GRAYBENCH_FINAL_DECISION.md`, `01_…`–`16_…` and `experiments_v2/gb5/` (with `PREREG5.md`, `PREREG5_STAMP.json`, `FREEZE5_MANIFEST.json`, `c3cg2.py`, `simx.py`, `prereg5_config.py`, `baselines5.py`, `scen5.py`, `run5.py`, `stats5.py`, `analyze5.py`, `results/tuned5.json`, `results/conf.csv`, `gate5_eval.json`).
2. The **research evidence package** archive containing `exp/` (the `frozen/gripsim2/` simulator incl. `caps_policies.py`, FREEZE3 records, `results3`, `results4`), `DECISION_AND_EVIDENCE.md` and the FIXATIONS document.
3. The six **source-of-truth files**: `architecture.md`, `project-overview.md`, `code-standards.md`, `ai-workflow-rules.md`, `progress-tracker.md`, `ui-context.md`.

When supplied, each can be checked against hashes already held here: `PREREG5_STAMP.json` must hash to
`c875fad382b7fd18…` and `FREEZE5_MANIFEST.json` to `48572ac5216452dd…` (full values in `evidence/audit6/AUDIT6_STAMP.json`).

## 10. Recommended next steps (none started)

1. User supplies the archives in §9 (any location; they will be read-only inspected first).
2. Verify `PREREG5_STAMP.json` and `FREEZE5_MANIFEST.json` against `AUDIT6_STAMP.json`, then every file against those manifests (22 + 23 files).
3. Only after approval: copy (not move) them into the workspace in a layout the user approves.
4. Only after approval: rerun `evidence/audit6` tests and parity against the original inputs to establish independent reproduction; report actual output.
5. Decide A1 (empty `amendments/`) and whether to initialise git.
6. Then resume the action plan at Step 0 (P1-7) — only on explicit instruction.

---

## Addendum 2026-11-30 — item A1 resolved

At the user's instruction, the empty `amendments/` directory was removed with `rmdir` (it held 0 entries; no file was
deleted). §1 and §8 item A1 above describe the state before this removal. The workspace now has the directories `.`,
`evidence/`, `evidence/audit6/`, `evidence/audit6/results/`, `evidence/audit6/tests/` and `evidence/gobench/`, and 56 files.

## Addendum 2026-11-30 — evidence file reformatted and restored

During tool setup, `make fmt` (then `golangci-lint fmt ./...`) reformatted `evidence/gobench/core_test.go`: whitespace-only
realignment of struct-field comments (lines 15–24); no code or result changed. The file was restored byte-for-byte from
`~/Downloads/GrayBench_Refinement_2026-11-29.zip` the same minute; its SHA-256 is again
`b700726556a398511a81968b8288cde51ab8bd78028df27554acaa42849b7c04`, and all 39 evidence files were re-checked against the
zip (39 identical, 0 different). To prevent a repeat, `evidence/` is now excluded from golangci-lint (linters and
formatters), from ruff, and from the Makefile `fmt` target; a direct `golangci-lint fmt ./...` afterwards left all 39
evidence files unchanged.

## Addendum 2026-11-30 — local paths redacted before publication

Before the first push to the public GitHub repository, at the user's instruction ("Redact, then push"), the names and
paths of unrelated local folders on the development machine were replaced with neutral wording in §4 (search scope,
predecessor row, same-named-files rows) and in the §7 heading of this file, and likewise in `PROJECT_FILE_INDEX.md` §2
and `CLAUDE.md` §2. No finding, hash, count or conclusion was changed. The original paths are kept only on the
development machine in the git-ignored `LOCAL_PATHS.md`.

## Addendum 2026-11-30 — git repository created and pushed

At the user's instruction the workspace was initialised as a git repository (branch `main`) and pushed to the public
GitHub repository https://github.com/Aditya-Deshwal23/GrayBench (first commit `c77f958`). §1 ("not a git repository")
and §10 item 5 ("whether to initialise git") describe the state before this and are kept unchanged as history.

## Addendum 2026-12-03 — missing sources supplied and imported (task R1)

The user supplied `GRAYBENCH_SOURCES_BUNDLE` (location in the git-ignored `LOCAL_PATHS.md`). Its archives were extracted
outside the repository and copied byte-identically into the repo; every copy is recorded in `sim/PROVENANCE.json` and
re-checked by `make verify-frozen` (`tools/verify_frozen.py`). Verification on 2026-12-03 (evidence level `SRC`):

| Check | Result |
|---|---|
| bundle `SHA256SUMS.txt` | 9/9 OK |
| extracted files vs `verification/inner_sha256.txt` (final package 86, research package 58, starter 6) | 150/150 OK |
| `PREREG5_STAMP.json` / `FREEZE5_MANIFEST.json` self-hash vs `evidence/audit6/AUDIT6_STAMP.json` | 2/2 equal (`c875fad3…`, `48572ac5…`) |
| PREREG5_STAMP / FREEZE5 entries (`gb5/` → `sim/gb5/`, `frozen/` → `sim/frozen/`) | 22/22, 23/23 |
| `sim/frozen/FREEZE3_MANIFEST.json` / `PREREG4_STAMP.json` | 17/17, 15/15 |
| repo copies vs archive members (`sim/PROVENANCE.json`) | 147/147 |
| AUDIT6 / AUDIT6_ADD1 stamps (`evidence/audit6`) | 6/6, 3/3 |

Supplied, against §3 and §9: the final decision package (`docs/final-package/`, `sim/gb5/`), the research evidence
package (`sim/frozen/`, `docs/research/`) and the six source-of-truth files (repo root, as of 28 Nov 2026, without the
amendment blocks; R2 appends them). **Not supplied:** the FIXATIONS document — still missing.

Consequences for this record (the sections above are kept unchanged as history):
- `sim/frozen/` (= research package `exp/`) is the authoritative frozen simulator. Reproduction no longer depends on the
  predecessor-folder question of §7 / A6; that lineage question remains open only as history and is not needed.
- A2 is now answerable: the six imported files carry no amendment block; appending them is R2 (Step 0).
- A4 is partly settled: `sim/gb5/` and `sim/frozen/` exist; `evidence/audit6` and `evidence/gobench` move to `sim/` in R3.
- `evidence/audit6` scripts still cannot run in place: `common6.py` expects sibling `../frozen` and `../gb5`, which exist only
  after the R3 move. No frozen simulator or audit test was run in R1 (`NOT RUN`: P-M0.2 / R3 `sim-test`).
- `experiments_v2/gobench/` was not copied: it is an identical subset of `evidence/gobench` (3 files, equal SHA-256).

## Addendum 2026-12-03 (R3 — layout migration; append-only)

This file moved from the repo root to `docs/history/` (decision D-023). The sections above are unchanged history.
- A4 is settled: `evidence/audit6` and `evidence/gobench` are now `sim/audit6` and `sim/gobench` (all 39 files
  byte-identical to the refinement zip; recorded in `sim/PROVENANCE.json`, 186 entries).
- The audit6 scripts now run in place (`../frozen`, `../gb5` resolve to `sim/frozen`, `sim/gb5`): `make sim-test` on
  2026-12-03 in `.venv` (Python 3.13.18, D-024) gave frozen 34 OK, gb5 11 passed, audit6 9 passed + 1 xfailed — the
  same counts as the recorded outputs (`pytest_audit6.txt`, `pytest_gb5_regression.txt`). Evidence level: test
  execution of frozen code (`UNIT`); no new results.
- Old → new paths: `PROJECT_FILE_INDEX.md` §5.

## Addendum 2026-12-03 (R5 — Phase R completed up to R5; append-only)

The sections above are unchanged history. Phase R status after R5 (evidence `SRC` for documents, `UNIT` for tests):
- **R1** imported the missing sources from `GRAYBENCH_SOURCES_BUNDLE` (six source-of-truth files at the root,
  `docs/final-package/`, `docs/research/`, `sim/frozen/`, `sim/gb5/`, `docs/agent/`); 147 copies hash-verified
  (`sim/PROVENANCE.json`). FIXATIONS is still missing.
- **R2** appended Amendment 2026-11-29-R1 to the six files, the decision-log continuation and Appendix AT (D-021);
  push policy recorded as D-022.
- **R3** moved the refinement documents to `docs/refinement/` (+ `amendments/`), this file and the plan to
  `docs/history/`, `evidence/` to `sim/audit6` and `sim/gobench`, and the code to `cmd/`, `internal/`,
  `runner/graybench_runner/` (D-023…D-026; old → new map: `PROJECT_FILE_INDEX.md` §5).
- **R4** reconciled the Gate B0 draft (`experiments/b0-realism/prereg.md` Revision 5, D-027); no B0 data exists.
- **R5** installed the agent context v2 (D-028): `CLAUDE.md` v2, `AGENTS.md`, `.github/copilot-instructions.md`,
  `.github/instructions/{go,python,web}.instructions.md`, `PROJECT_FILE_INDEX.md` v2, `README.md` v2; a dated
  push-policy pointer in the brief and the library; and a B0 prereg note (§13.13, F-POOL read-spill expectation).

Verification on 2026-12-03 (R5, before the commits): `make check` — ruff format/check, golangci-lint 0 issues, mypy
OK, Go tests ok (cmd/loadgen, cmd/picker, cmd/svc, internal/feedback), runner 1 passed, B0 22 passed, golden SKIPPED
(P-M0.3), verify-frozen ALL OK (186/186, 22/22, 23/23, 17/17, 15/15, 6/6, 3/3, 2/2). A path checker over `CLAUDE.md`,
`AGENTS.md`, `README.md` and `PROJECT_FILE_INDEX.md` found 0 missing paths. Final results after the commits: R5 report and
HANDOFF.

**Where each `CLAUDE.md` v1 passage now lives** (v1: `git show a37b4dd:CLAUDE.md`):

| v1 passage | v2 location |
|---|---|
| Header ("read this file, then `PROJECT_FILE_INDEX.md`"; nothing outside the folder counts) | v2 header (brief §0, §W, HANDOFF; index in §3) |
| Rule 1 "Never push" and its 2026-12-03 "Superseded by the user" note | v2 §2 rule 1 = the note, verbatim (D-022); the old rule is superseded |
| Rules 2–4 (no invented results; labels; frozen values) | v2 §2 rules 2–4 |
| §1 identity, decision, SUT, architecture, team | v2 §1; brief §0.1 |
| §1 formal-title source (`.docx`, NOT VERIFIED) and "current status 29–30 Nov" | `PROJECT_FILE_INDEX.md` §2; status now v2 §1, the tracker and HANDOFF; brief §0.4 (history) |
| §2 where things are, with the R1 and R3 notes | v2 §3; `PROJECT_FILE_INDEX.md` §1, §2, §4, §5 |
| §3 authority (R-001) | v2 §4; brief §A1 |
| §4 mandatory reading by task | brief §0.3 (pointer in v2 §3) |
| §5 frozen items 1–12, rejected list, PREREG6 candidates, technical invariants | v2 §5; brief §F1–§F4, §F6 |
| §6 working procedure (incl. "propose restructuring first; move nothing without approval") | v2 §2 rule 5 and §6 (W2); brief §W |
| §7 accuracy rules | v2 §2 rules 2, 3, 10; brief §F5 |
| §8 mandatory verification | v2 §7 (frozen check via `make verify-frozen`) |
| §9 documentation rules (incl. dated handoff notes in the folder) | v2 §8 (`docs/agent/HANDOFF.md`) |
