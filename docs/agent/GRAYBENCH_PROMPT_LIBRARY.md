# GrayBench Prompt Library

`v1.0 · 2026-12-01 · companion to docs/agent/GRAYBENCH_AGENT_BRIEF.md (v1.0)`

Every prompt below is written for **Claude Code (Opus)**, but works in any coding agent (Copilot agent, Cursor, Codex,
Cline). No prompt relies on chat memory: each one makes the agent inspect the repository first, and each one ends with a
context sync so the next session (any account, any tool) starts from accurate files.

## How to use

1. **Start of every session** (new chat, new account or new tool): paste **S0**. Wait for its state report.
2. **Paste exactly one task prompt**, in the order of the table below.
3. **When the agent stops at its plan step (W2)** to ask for approval, read the plan and answer "approve" (or correct
   it).
4. **End of every session:** paste **S1**.
5. **Something looks wrong?** Paste **S2**. Examples: the agent contradicts the repo, instructions got mixed, a command
   failed and was glossed over.
6. **You want to change a frozen item or a decision:** paste **S3**.

2026-12-03: push policy is D-022 / CLAUDE.md §2 rule 1.

Rules:
- Never paste two task prompts at once.
- Never skip a gate.
- If a prompt's acceptance criteria fail, do not move on: fix it with a follow-up request in the same chat, or use S2.

**Placeholder.** `<BUNDLE_DIR>` = the folder where you unzipped `GRAYBENCH_SOURCES_BUNDLE.zip`. Keep it **outside** the
repo, for example `~/GrayBench-import/GRAYBENCH_SOURCES_BUNDLE`. Replace the placeholder before pasting.

**Stops.** Prompts marked **STOP** in the table always pause for your approval before they change anything important
(moves, deletions, authoritative documents, decisions, experiment runs).

**Decision numbers.** Later prompts refer to these workspace decisions by number. The numbers are the expected ones when
Phase R runs in order. If the log already uses a number, take the next free one and read every later reference by the
decision's **name**:

| Expected | Name | Created by |
|---|---|---|
| D-021 | Step 0 applied | R2 |
| D-022 | Layout | R3 |
| D-023 | Python version | R3 |
| D-024 | Names (core package, runner/CLI, make targets, B0 folder) | R3 |
| D-025 | Context policy (status cells, HANDOFF, decision numbering) | R3 |
| D-026 | B0 reconciliation, including the workload values, intensities and seeds | R4 |

## Order of prompts

| # | Prompt | Tracker | Month | Needs | STOP for you | Evidence target |
|---|---|---|---|---|---|---|
| — | S0 / S1 / S2 / S3 | — | any | — | S2, S3 | — |
| 1 | R0 Audit (read-only) | — | now | bundle unzipped | report only | SRC |
| 2 | R1 Import sources | — | now | R0 | yes | SRC |
| 3 | R2 Step 0 amendments | Step 0 | now | R1 | yes | SRC |
| 4 | R3 Layout migration | — | now | R2 | yes (decisions D-022…D-025) | UNIT |
| 5 | R4 Reconcile the B0 draft | M2.3 prep | now | R3 | yes (B0 values) | SRC |
| 6 | R5 Context files and agent instructions | M0.1 rest | now | R4 | yes (CLAUDE.md v2) | SRC |
| 7 | R6 CI and cross-platform tools | M0.1 rest | now | R5 | — | UNIT |
| 8 | P-M0.2 Frozen simulator in the repo | M0.2 | 1 | R6 | — | UNIT/SIM |
| 9 | P-M0.3 Golden vectors from C3-CG2.1 | M0.3 | 1 | M0.2 | — | UNIT/SIM |
| 10 | P-M1.1 Testbed foundation | M1.1 | 1 | R6 | yes (cluster recreation) | K8S |
| 11 | P-M1.2 Class table | M1.2 | 1–2 | M1.1 | yes (mix, sizes) | UNIT |
| 12 | P-M1.6 loadgen | M1.6 | 2 | M1.2 | — | UNIT → K8S |
| 13 | P-M1.3 svc | M1.3 | 2 | M1.6 | — | K8S |
| 14 | P-M1.4 Feedback middleware v2 | M1.4 | 2 | M1.3 | — | UNIT → K8S |
| 15 | P-M1.5 faultd | M1.5 | 2–3 | M1.4 | — | K8S |
| 16 | P-M2.1 Runner core | M2.1 | 2–3 | M1.5 | — | UNIT → K8S |
| 17 | P-M2.2 Analysis and statistics port | M2.2 | 2–3 | M0.2 | — | UNIT |
| 18 | P-M2.3a Replay and noise tooling | M2.3 | 3 | M2.2 | — | UNIT/SIM |
| 19 | P-M2.3b B0 pilot, final prereg, freeze | M2.3 | 3 | M2.3a | yes (pilot run, freeze) | K8S |
| 20 | P-M2.3c Run Gate B0 | M2.3 / G-B0 | 3 | M2.3b | yes (start) | RFAULT |
| 21 | P-M3 Gate A kit | M3 / G-A | 1–3 (parallel) | R5 | — | — |
| 22 | P-M4.1 Native arms | M4.1 | 3–5 | M2.1 | — | K8S |
| 23 | P-M4.2 ORCA emitter | M4.2 | 3–5 | M4.1 | — | K8S |
| 24 | P-M4.3 Peak-EWMA arm or P3 | M4.3 | 4–5 | M4.1 | yes (P3 decision) | K8S |
| 25 | P-M5.1 Picker stub and integration spike | M5.1 | 2–5 | M1.3 (early start allowed) | — | PROXY/K8S |
| 26 | P-M5.2 Receipt transport and binding | M5.2 | 4–5 | M5.1, M1.4 | yes (transport decision) | PROXY |
| 27 | P-M5.3 Gate C0 | M5.3 / G-C0 | 5 | M5.2 | yes (freeze, start) | PROXY/K8S |
| 28 | P-PREREG6 (only if AT-R03 or AT-R04 fails) | — | after B0 | B0 report | yes | SIM |
| 29 | P-M6.0 Real calibration and EST-1 on real receipts | M6 | 6 | B0 data | — | RFAULT (exploratory) |
| 30–34 | P-M6.1 … P-M6.5 Go core | M6.1–M6.5 | 6–8 | M0.3 | — | UNIT |
| 35–39 | P-M7.1 … P-M7.5 Picker service | M7.1–M7.5 | 8–10 | M6.5, C0 | — | K8S |
| 40–46 | P-M8.0 … P-M8.6 Picker on the testbed | M8 | 10–12 | M7 | yes (enforce) | RFAULT |
| 47 | P-GP Gate G-P | G-P | 12 | M8 | yes | — |
| 48 | P-M9 Prequal-style arm | M9 | 12–13 | M7 | — | UNIT/K8S |
| 49 | P-APP2 Second application (optional) | — | 13–14 | G-P | yes | K8S |
| 50 | P-M10.1 Validation tuning | M10.1 | 13–14 | M8, M9 | — | RFAULT |
| 51 | P-M10.2 PREREG-R and FREEZE-R | M10.2 | 15 | M10.1 | yes | — |
| 52 | P-M11.1 Confirmatory runs | M11.1 | 16–17 | M10.2 | yes (start) | RFAULT |
| 53 | P-M11.2 Analysis, H6, G-B2 | M11.2–3 / G-B2 | 17–18 | M11.1 | yes | RFAULT |
| 54 | P-M12.0 Console design language (UI-A1) | M12 | from 10 | M7.4 | yes | — |
| 55–59 | P-M12.1 … P-M12.5 Console | M12.1–12.5 | 10–20 | M12.0 | — | UNIT |
| 60 | P-M13 Robustness and scale | M13 | 17–20 | M11 | — | RFAULT |
| 61–66 | P-M14.1 … P-M14.6 Packaging, paper, demo, thesis, security, release | M14 | 20–24 | — | yes (publish) | — |
| 67 | P-OPS1 Linux testbed host (optional) | — | any | R6 | yes | K8S |
| 68 | P-STAGE1 Stage-1 assessment toolkit (optional) | — | after B0 | M2.3c | yes | RFAULT |

**Ordering notes.**
- Gate A (P-M3) runs in parallel with M1–M2; it is people work.
- The integration spike P-M5.1 may start as soon as svc exists (P-M1.3), because `00` §5 calls it "the single most
  informative real experiment". Gate C0's deadline is month 5.
- The console API can start once M7.4 exists. The web UI follows the frozen sequencing (ui-context §12).

**Standard opening.** Every task prompt starts with the same "STANDARD OPENING" block: inspect the whole repo first, then
decide, then sync context. It is deliberately repeated, so that each prompt works on its own in a fresh chat.

---

## S0 — Session bootstrap (paste first in every new chat)

```text
GRAYBENCH SESSION BOOTSTRAP (S0) — READ-ONLY. Make no changes in this step.

You are joining GrayBench, a two-year research project: a pre-registered empirical study of class-aware self-healing
load balancing (Envoy Gateway on Kubernetes). You have NO memory of earlier sessions and must not pretend to.
Everything you state about this project must come from files in this repository (or from the bundle folder I name).
If a fact is not in a file, it is UNKNOWN.

1. Find the agent brief, in this order:
   a) docs/agent/GRAYBENCH_AGENT_BRIEF.md;
   b) any GRAYBENCH_AGENT_BRIEF.md in the repo: find . -name GRAYBENCH_AGENT_BRIEF.md -not -path './.git/*';
   c) <BUNDLE_DIR>/agent/GRAYBENCH_AGENT_BRIEF.md, if I gave a bundle path.
   If none exists, STOP and ask me for it. Do not continue from memory or guesses.
2. Read in full, in this order:
   - CLAUDE.md;
   - brief §0 and §W;
   - docs/agent/HANDOFF.md, latest 3 entries (may not exist before Phase R);
   - progress-tracker.md §1, §2 and the "Decision log continuation" at its end (may not exist before Phase R);
   - PROJECT_FILE_INDEX.md §3 (conflicts).
   Skim the brief §0.3 routing table so you know where everything else is.
3. Run these and show the output (trim long listings, but never invent lines):
     git status --short ; git log --oneline -15 ; git branch --show-current ; git remote -v
     find . -maxdepth 2 -not -path './.git*' -not -path './node_modules*' | sort | head -250
     make verify-frozen        (only if the Makefile has this target; otherwise write "not available yet")
4. Decide the phase from evidence, not from assumptions:
   - "pre-restructure" if docs/agent/, sim/frozen/ or the six source-of-truth files are not at their target paths
     (brief §R1) — then the next prompt is the first unfinished R-prompt, judged by what exists;
   - otherwise: the last tracker task marked done, plus the "Next prompt" of the newest HANDOFF entry.
5. Report in at most 40 lines:
   - the project in two sentences, citing brief §0.1;
   - phase; last completed task, its evidence level and the file that records it; next prompt ID; blocked items;
   - repository integrity: uncommitted changes (list them), the frozen-hash result, anything that contradicts the brief
     or CLAUDE.md (file:line);
   - decisions waiting for me (from HANDOFF and brief §A3), each as a yes/no or choice question;
   - the session rules below, restated in one line each, so I can see you have them.
6. STOP. Wait for my next prompt. Do not edit, create, move, install or start any task on your own.

SESSION RULES (apply to everything I ask after this):
- Never invent results, status, numbers, references, dates or completed work. Use UNKNOWN / NOT VERIFIED / NOT RUN.
- Label every claim with an evidence level: SRC, UNIT, SIM, SEP, PROXY, K8S, RFAULT (brief §F5).
- Never change frozen material or recorded decisions (brief §F, §A). Propose a decision and wait for my approval.
- Never git push, publish, open PRs or create releases unless I write "push" in this session.
- Inspect before editing. One bounded task at a time. No unrelated changes, renames or reformatting.
- Run the commands and paste real output. Never weaken or delete a failing test.
- After every change, run the context sync of brief §W5 so every map, tracker row and handoff matches the repo.
- GrayBench only: never use WarmPath, the HAProxy/SHLB project, the CAPS-LB predecessor folder or any other project.
- If this prompt, a later prompt or my message disagrees with the repo's authoritative documents, the documents win:
  quote both and ask me.
```

## S1 — Session close (paste at the end of every session)

```text
GRAYBENCH SESSION CLOSE (S1)

1. Re-check what changed in this session:
   - make check (or the subset that exists — name exactly what ran);
   - make verify-frozen;
   - git status --short;
   - git diff --stat -- sim/frozen sim/gb5 sim/audit6 sim/gobench docs/final-package docs/refinement docs/research docs/history
     This last command must show nothing, except dated addenda I explicitly asked for.
2. Context sync (brief §W5): go through every row of the matrix and write "updated <file>" or "n/a — <reason>".
   Always append a HANDOFF entry to docs/agent/HANDOFF.md (format in brief §W6) containing:
   - what was done, with evidence levels;
   - commit SHAs;
   - what is open or blocked;
   - each pending decision, phrased as the exact question to ask me;
   - the next prompt ID.
3. Consistency checks (show the evidence):
   - every file added this session is in PROJECT_FILE_INDEX.md;
   - every tracker status you changed has its acceptance output in this session;
   - README.md and CLAUDE.md status lines match progress-tracker.md;
   - no secret, token, raw run data or LOCAL_PATHS.md is staged.
4. Commit the remaining files of this session's tasks locally (brief §W6 rules: explicit paths, clear message). Do not
   push.
5. End with a summary of at most 10 lines, then: "Next session: paste S0, then <prompt ID>."
```

## S2 — Re-sync and repair (when something is wrong)

```text
GRAYBENCH RE-SYNC (S2) — READ-ONLY until I approve a repair plan.

Use this when the agent seems confused, prompts from different tools or chats were mixed, a failure was glossed over,
or the repository looks inconsistent.

1. Do S0 steps 1–3.
2. Audit the last 15 commits (or since <sha> if I give one) and the working tree. For each commit, give:
   - its files;
   - the prompt or task it belongs to (from the message or HANDOFF);
   - whether it followed the brief: read-only trees untouched, tests run with output, context synced.
   Flag each of these:
   a) files outside the target layout (brief §R1) or duplicated components;
   b) anything implementing a rejected mechanism (brief §F2). Search with
      rg -n -i "G_eff|geff|VOI|EnvoyPatchPolicy|C3Caps|2\.326|lease|certificate|redis|kafka|etcd|raft|hedg|retry"
      and judge every hit in context;
   c) numbers in documents with no raw file behind them; status claims without evidence;
   d) edits inside sim/frozen, sim/gb5, sim/audit6, sim/gobench, docs/final-package, docs/refinement, docs/research
      (run make verify-frozen and git log -p on those paths);
   e) secrets or local paths committed;
   f) tests that were weakened, skipped or deleted (git log -p -- '*_test.go' 'tests/');
   g) prompts from other tools whose instructions conflict with the brief (look for stray instruction files:
      .cursorrules, .github/*, AGENTS.md, *.prompt.md).
3. Compare the context files with reality:
   - PROJECT_FILE_INDEX.md against the actual files;
   - tracker statuses against their evidence;
   - HANDOFF "Next prompt" against the actual state;
   - README.md and CLAUDE.md status lines;
   - the brief §0.4 snapshot (historical; check only that later files supersede it).
4. Write a numbered repair plan of the smallest safe steps. Each step gives: what, why (finding number), files, how to
   verify it, and whether it is reversible. Rules for the plan:
   - nothing is deleted without my approval;
   - frozen files are restored only from git history or the bundle, with SHA-256 verified;
   - no history rewriting (no rebase, reset --hard or force) unless I explicitly approve that exact command.
   STOP and wait.
5. After I approve: apply the plan step by step; after each step, verify (W4) and sync context (W5); then report (W6)
   and commit locally.
```

## S3 — Decision or change request

```text
GRAYBENCH DECISION / CHANGE REQUEST (S3)

I want to change: <describe the change>.

1. Find every place where this is defined or relied on. Search with rg across:
   - the six source-of-truth files;
   - docs/final-package, docs/refinement and the brief;
   - code, tests, manifests and experiments.
   Quote each place as file:line.
2. Classify the item:
   - frozen (brief §F1–F4)?
   - a recorded decision (D-/R-)?
   - a gate threshold, a pre-registered value, or only a convention?
   Name its authority level (brief §A1).
3. If it is frozen, pre-registered or a gate threshold, state plainly:
   - what the documents require (usually a recorded decision BEFORE any affected data, and for algorithm changes a new
     pre-registered study such as PREREG6);
   - the risks to validity, comparability with PREREG5 and the claims.
   Do not change anything.
4. Draft:
   - the decision row (brief §A4: next free D-number, date, decision, evidence, supersedes, reversible?);
   - the dated amendment block text, if a source-of-truth file is affected;
   - the exact list of files, tests and brief sections that would change.
   STOP and wait for me to write "APPROVE D-0NN".
5. After approval:
   a) append the decision;
   b) append the amendment;
   c) change code and tests;
   d) update the brief section and its version line;
   e) run W4–W6 and commit locally.
```

---

# Phase R — Restructure (run once, in order)

Phase R reconciles the repo with the approved design, imports the missing authoritative sources and installs the agent
context. It writes **no feature code**.

## R0 — Repository audit (read-only)

```text
GRAYBENCH TASK R0 — Audit the repository against the approved design. READ-ONLY: no edits, no commits.

STANDARD OPENING:
- Before anything else, inspect the whole repository state: brief §W1 (git status/log, directory tree,
  make verify-frozen if present).
- Read the files listed below in full, and search (rg) for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After any change, run the brief §W5 context sync across the whole repo.
- The brief is at docs/agent/GRAYBENCH_AGENT_BRIEF.md, or until Phase R ends at <BUNDLE_DIR>/agent/.

Background:
- The repo (main@f9f7083 or later) was started from simplified prompts that used a folder layout differing from the
  frozen design, and before the authoritative documents were available.
- I have now unzipped GRAYBENCH_SOURCES_BUNDLE at <BUNDLE_DIR>. It contains:
  - the missing final decision package, research evidence package and six source-of-truth files (in archives/);
  - the agent brief and this prompt library (agent/);
  - verification notes (verification/).

Read first:
- <BUNDLE_DIR>/README_IMPORT.md, <BUNDLE_DIR>/verification/VERIFICATION_2026-11-30.md;
- brief §0, §W, §A, §R1, §R2;
- CLAUDE.md, PROJECT_FILE_INDEX.md;
- GRAYBENCH_RECOVERY_CHECKPOINT.md (§3, §8, every addendum);
- PLAN.md §3.6 and §4;
- experiments/b0/PREREG-B0.md §11–§12;
- README.md, Makefile, deploy/VERSIONS.md.

Do:
1. Verify the bundle (read-only):
     cd <BUNDLE_DIR> && shasum -a 256 -c SHA256SUMS.txt
   Every line must say OK. Otherwise STOP and report.
2. Extract archives/graybench-copilot-starter.zip and archives/GrayBench_Refinement_2026-11-29.zip into a temporary
   directory OUTSIDE the repo. Use python3 -I with zipfile, not unzip. Then:
   - compare every refinement file in the repo (root *.md, evidence/**) with the archive by SHA-256 (the archive keeps
     the amendments under amendments/);
   - check the AUDIT6 stamps (evidence/audit6/AUDIT6_STAMP.json: 6 files; AUDIT6_ADD1_STAMP.json: 3 files).
3. Inventory: git ls-files with sizes. For every tracked file decide:
   - its target path per brief §R2 (or "stays");
   - whether it is frozen/read-only;
   - whether it is code that must later be reworked, and by which prompt (brief §G2).
4. Divergences: for each item W1–W17 in brief §A3, show the evidence in the repo (file:line) and whether it still
   applies.
5. Review the existing code and config against the source documents you can now read in the temp copy
   (architecture.md §4–§5, §10; code-standards.md §2–§4, §8; ai-workflow-rules.md §7):
   - service/feedback: measurement boundary, clock typing, receipt v2 fields;
   - Makefile targets;
   - deploy/: EnvoyProxy replicas, Toxiproxy topology, namespace layout;
   - runner layout;
   - the B0 draft values.
   For each, say keep / move / rework-later (with prompt ID) / remove (needs my approval).
6. Output:
   a) a table "current path → target path → action → prompt that does it";
   b) the decisions I must approve before R3 (W1–W17, each with its proposed resolution and the alternative);
   c) the files that would be moved, and the files that would be removed;
   d) risks you see in the restructure (for example tests that will break) and how R3 should handle them.

STOP. Do not modify anything. Do not commit. Next prompt: R1.
```

## R1 — Import the missing authoritative sources

```text
GRAYBENCH TASK R1 — Import the missing authoritative sources (copy and verify only).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: I have read the R0 report.
Approval: this step adds about 25 MB of frozen files. Show the W2 plan, then wait for my "approve".
Input: <BUNDLE_DIR> (archives/, agent/, verification/, SHA256SUMS.txt).
Read first: <BUNDLE_DIR>/README_IMPORT.md; brief §A2, §R1, §R2, §F1; evidence/audit6/AUDIT6_STAMP.json.

Do:
1. Verify the bundle: cd <BUNDLE_DIR> && shasum -a 256 -c SHA256SUMS.txt — all OK, or STOP.
2. Extract the three archives into a temporary directory OUTSIDE the repo:
     GrayBench_Final_Package.zip, graybench-research-evidence.zip, graybench-copilot-starter.zip
   - Use python3 -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" <zip> <dir>.
   - Ignore __MACOSX/ and .DS_Store.
   - Check every extracted file against <BUNDLE_DIR>/verification/inner_sha256.txt.
3. Verify the frozen manifests in the extracted copies. Any mismatch → STOP and report. Never "fix" a frozen file.
   - SHA-256 of gb5/PREREG5_STAMP.json and gb5/FREEZE5_MANIFEST.json must equal the two values under
     "frozen_manifests_sha256" in evidence/audit6/AUDIT6_STAMP.json. Read them from that file and compare.
   - Every entry of PREREG5_STAMP (22) and FREEZE5 (23): "gb5/X" → <final>/experiments_v2/gb5/X;
     "frozen/X" → <research>/exp/X.
   - <research>/exp/FREEZE3_MANIFEST.json (17 entries) and exp/PREREG4_STAMP.json (15 entries).
4. Copy byte-identically (cp -p), then verify the SHA-256 of every copy against its source:
   - sim/frozen/ ← <research>/exp/ (the whole folder);
   - sim/gb5/ ← <final>/experiments_v2/gb5/ (the whole folder, including results/);
   - sim/README_experiments_v2.md ← <final>/experiments_v2/README.md;
   - docs/final-package/ ← <final>/00_…16_*.md, README_GRAYBENCH_FINAL_PACKAGE.md and results/ (tables, figures,
     gate5_eval.json, benchmark_summary.json, tuned5.json);
   - docs/research/ ← <research>/DECISION_AND_EVIDENCE.md, PRIOR_ART_MATRIX.csv, README.md;
   - docs/research/package-extras/ ← <research>/audits/, tools/, reproduce.sh, requirements.txt;
   - repo root ← the six files from graybench-copilot-starter.zip: project-overview.md, architecture.md,
     code-standards.md, progress-tracker.md, ai-workflow-rules.md, ui-context.md (byte-identical; no amendment yet —
     that is R2);
   - docs/agent/GRAYBENCH_AGENT_BRIEF.md and docs/agent/GRAYBENCH_PROMPT_LIBRARY.md ← <BUNDLE_DIR>/agent/.
   Do NOT copy <final>/experiments_v2/gobench/: it is a subset of evidence/gobench. Prove it (SHA-256 of go.mod,
   bench.txt and core_test.go are equal) and record it in provenance.
   Do NOT move evidence/ yet; R3 does that.
5. Write sim/PROVENANCE.json, sorted by repo_path. One object per copied file (sim/**, docs/final-package/**,
   docs/research/**, the six root files):
     {"repo_path", "source_archive", "source_archive_sha256", "path_in_archive", "bytes", "sha256"}
   The six root files will grow in R2, so for them bytes/sha256 describe the ORIGINAL content; add
   "check": "prefix" for those six.
6. Write tools/verify_frozen.py (Python standard library only; runs as python3 -I tools/verify_frozen.py; exit code 0
   only if everything passes). It prints one line per check, "OK n/n" or the failing paths:
   a) every sim/PROVENANCE.json entry: exact sha256, or for "check":"prefix" the first <bytes> bytes hash to sha256;
   b) PREREG5_STAMP (22) and FREEZE5 (23) with "gb5/…" → sim/gb5/… and "frozen/…" → sim/frozen/…;
   c) sim/frozen/FREEZE3_MANIFEST.json (17) and sim/frozen/PREREG4_STAMP.json (15);
   d) AUDIT6_STAMP (6) and AUDIT6_ADD1_STAMP (3), relative to the audit6 folder — evidence/audit6 now, sim/audit6
      after R3; accept whichever exists, and fail if both or neither exist;
   e) AUDIT6 "frozen_manifests_sha256" (2) against sim/gb5.
   Add the Makefile target:  verify-frozen: ; python3 -I tools/verify_frozen.py
7. Keep tooling off the frozen trees NOW, before any fmt or lint run:
   - .golangci.yml: add sim and docs to both linters.exclusions.paths and formatters.exclusions.paths;
   - pyproject.toml ruff: extend-exclude sim/frozen, sim/gb5, sim/audit6, sim/gobench, docs;
   - the Makefile fmt target must only name GrayBench's own packages.
   Prove it: run the formatter in check/diff mode, or on the explicit package list, and show that git status reports
   no change under sim/ or docs/.
8. .gitignore: ignore __pycache__/ and .pytest_cache/ everywhere, but never a frozen file. Then show that
   git status --short --ignored sim docs | grep '^!!' lists only caches.

Verify:
- make verify-frozen → every line OK;
- git diff --stat shows only: new files, Makefile, .golangci.yml, pyproject.toml, .gitignore and the context files
  below.

Context sync (in addition to brief §W5):
- PROJECT_FILE_INDEX.md: add a section "Imported <date> from GRAYBENCH_SOURCES_BUNDLE (sim/PROVENANCE.json)" listing
  every new folder with its authority level (brief §A2); mark the former "missing" rows as supplied.
- GRAYBENCH_RECOVERY_CHECKPOINT.md: dated addendum with the sources supplied, the verification counts, and the note that
  sim/frozen is the authoritative frozen simulator (the predecessor-folder question of §7 is no longer needed for
  reproduction).
- docs/agent/HANDOFF.md: create it, with the first entry.
- CLAUDE.md §2 ("missing files"): append a dated note that the files are now in the repo, pointing to
  sim/PROVENANCE.json. R5 rewrites CLAUDE.md fully.

Commit locally (two commits; no push):
  (1) "sim/docs: import frozen sources from GRAYBENCH_SOURCES_BUNDLE (R1)" — copied files and PROVENANCE.json only;
  (2) "tools: verify_frozen, tooling exclusions, context updates (R1)".

Acceptance:
- all manifests verified; PROVENANCE entries = files copied;
- formatters and linters never touch sim/ or docs/;
- no pre-existing file changed except Makefile, .golangci.yml, pyproject.toml, .gitignore, PROJECT_FILE_INDEX.md,
  CLAUDE.md and GRAYBENCH_RECOVERY_CHECKPOINT.md.

Next prompt: R2.
```

## R2 — Step 0: amend the six source-of-truth files

```text
GRAYBENCH TASK R2 — Step 0 (action plan P1-7): append the 2026-11-29 amendments to the six source-of-truth files and
continue the decision log.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R1 is committed and make verify-frozen passes.
Approval: this edits authoritative files, append-only. Show the W2 plan with the exact text you will append (first and
last lines of each block), then wait for my "approve".

Read first:
- brief §A1–§A4;
- the seven AMENDMENT_*.md files (repo root);
- GRAYBENCH_P0_P1_P2_ACTION_PLAN.md: P1-7 and the milestone table row "Step 0";
- progress-tracker.md §8–§10;
- docs/final-package/16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md §1 and §3;
- GRAYBENCH_REFINEMENT_DECISION_LOG.md;
- GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md.

Do:
1. For each of the six files (project-overview, architecture, code-standards, progress-tracker, ai-workflow-rules,
   ui-context), append the content of AMENDMENT_<name>.md:
   - leave out its FIRST line only when that line is the instruction comment "<!-- Append this block, unchanged, … -->";
   - keep exactly one blank line between the old end of the file and the appended block;
   - change nothing above the appended block. Prove it: the first <original bytes> of each file still hash to the
     sha256 recorded in sim/PROVENANCE.json.
2. progress-tracker.md — after its amendment block, append "## Decision log continuation (append-only, started
   <date>)". Use the table header of brief §A4, then:
   a) a note line: "D-006…D-011 are recorded in docs/final-package/16_… §1; Amendment 2026-11-29-R1 names
      D-012…D-020, copied below";
   b) D-012…D-020 copied verbatim from 16 (one row each, same wording, date 2026-11-29);
   c) R-001…R-022, one row each: ID | 2026-11-29 | the decision's first sentence | "see
      docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md" | Supersedes as written there | Reversible as written there.
      Use the docs/refinement path even though the file moves there only in R3, and say so in a note.
3. progress-tracker.md — then append "## Appendix AT — acceptance tests (copied <date> from
   GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md; Status is updated only with evidence)". Include every AT-U, AT-S, AT-I, AT-K,
   AT-R, AT-O, AT-X and AT-P row with these columns: ID | requirement | pass criterion | gate | status (as in the
   matrix) | evidence (empty).
4. Do NOT append AMENDMENT_final-package.md to anything in docs/final-package. It says "or keep this file next to the
   package": R3 moves it to docs/refinement/amendments/, and PROJECT_FILE_INDEX maps it to the package.
5. Append the first workspace decision to the continuation (next free number, normally D-021):
     "Step 0 applied on <date>: amendment blocks appended to the six source-of-truth files without their one-line
     instruction comment; D-012…D-020, R-001…R-022 and Appendix AT appended to progress-tracker.md" |
     evidence: commit + user approval quote | supersedes: — | reversible: no (append-only)

Verify:
- grep -l "Amendment 2026-11-29-R1" project-overview.md architecture.md code-standards.md progress-tracker.md ai-workflow-rules.md ui-context.md | wc -l → 6;
- the prefix-hash check for all six (tools/verify_frozen.py already does it → make verify-frozen OK);
- a small script that checks every Markdown table you appended has a constant column count — show its output.

Context sync:
- PROJECT_FILE_INDEX.md (the six files: "amended <date>, Amendment 2026-11-29-R1 appended");
- HANDOFF;
- brief §A3: mark W17 as applied only if I approved it.

Commit locally: "docs: Step 0 — append 2026-11-29 amendments, decision log continuation, Appendix AT (R2)". No push.

Acceptance: 6/6 files amended; prefixes intact; the tracker holds D-012…D-020, R-001…R-022, D-021 and Appendix AT; no
other file changed apart from the context files.

Next prompt: R3.
```

## R3 — Layout migration (structure only; behaviour unchanged)

```text
GRAYBENCH TASK R3 — Move the repository to the approved layout (brief §R1/§R2) without changing any behaviour.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R2 is committed.
Read first:
- brief §A3 (W1–W16), §R1–§R5;
- code-standards.md §2–§4 with its amendment;
- ai-workflow-rules.md §5;
- the Makefile, go.mod, pyproject.toml, .golangci.yml, .gitignore, every *_test.go, runner/, scripts/, deploy/,
  experiments/.

STEP A — decisions (STOP for approval). Present these four rows, ready to append to the decision log continuation,
with the alternatives:
- D-022 Layout: adopt brief §R1. The only new top-level folder is docs/. Frozen evidence code lives in
  sim/{frozen,gb5,audit6,gobench}. faultd runs inside svc (internal/faultd; no binary). Toxiproxy becomes a sidecar per
  svc pod from P-M1.3. Experiment folders are experiments/<id>/. Also record a dated amendment "Amendment
  <date>-W1 (workspace layout; append-only)" to be appended to code-standards.md, naming §2 as superseded only where it
  differs.
- D-023 Python: Python 3.13 (3.13.18 if available; record the exact version) for the runner, the console API and the
  frozen-simulator environment. This supersedes the VERSIONS.md pin 3.14.7. Exact frozen-simulator pins:
  numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, pandas 3.0.5, matplotlib 3.11.2, pytest 9.1.1.
  Alternative: keep 3.14 for the runner and use a separate 3.13 virtualenv for sim.
- D-024 Names:
  - the Go core package is internal/c3cg, implementing C3-CG2.1;
  - the Python package is runner/graybench_runner, with console script "graybench" (equal to
    python -m graybench_runner);
  - the action-plan spellings map as in brief §R4;
  - make targets per brief §R4, keeping up/down as aliases;
  - the B0 folder is experiments/b0-realism with prereg.md.
- D-025 Context policy:
  - progress-tracker.md §2 status cells and Appendix AT status may be updated with evidence; everything else is
    append-only;
  - docs/agent/HANDOFF.md is the session log;
  - new decisions continue as D-0NN in the progress-tracker.md continuation.
Also list every file that will be REMOVED and wait for approval: faultd/main.go, faultd/main_test.go,
experiments/prereg/README.md, experiments/results/README.md, picker/README.md (its text becomes the package comment
of internal/picker/doc.go), and any empty folders.

STEP B — after my approval, apply with git mv wherever the file survives (this keeps history):
1. Documents:
   - root GRAYBENCH_*.md (6) and README_REFINEMENT.md → docs/refinement/;
   - AMENDMENT_*.md (7) → docs/refinement/amendments/;
   - GRAYBENCH_RECOVERY_CHECKPOINT.md → docs/history/;
   - PLAN.md → docs/history/PLAN_2026-11-30.md.
2. Evidence: evidence/audit6 → sim/audit6; evidence/gobench → sim/gobench. Then:
   - make verify-frozen must still pass (the AUDIT6 stamps are relative to the folder);
   - update tools/verify_frozen.py if it hard-codes paths;
   - the audit6 tests must still import ../frozen and ../gb5 — they now resolve to sim/frozen and sim/gb5.
3. Go:
   - service/main.go → cmd/svc/main.go;
   - loadgen/main.go → cmd/loadgen/main.go, with its test beside it;
   - service/feedback/{clock.go, receipt.go} and their tests → internal/feedback/;
   - service/feedback/middleware.go and middleware_test.go → internal/svc/ (package svc; it imports
     graybench/internal/feedback);
   - cmd/picker/main.go: create the same "skeleton, not implemented" banner pattern as the other commands;
   - internal/{classes,c3cg,prequal,picker,faultd,loadgen}/doc.go: package comments only, stating purpose and purity
     rules (brief §R1), with no code.
   Fix imports. Behaviour must not change in this step: W11's boundary fix belongs to P-M1.4.
4. Python: runner/{__init__,__main__}.py → runner/graybench_runner/; runner/tests stays.
   - pyproject.toml: project name "graybench"; requires-python per D-023; package discovery for runner/graybench_runner;
     [project.scripts] graybench = "graybench_runner.cli:main";
   - add cli.py with argparse subcommands that print "not implemented (task <ID>)" and exit 2: validate, freeze, run,
     collect, report, replay, power, tune, arms, mode, c0, ha, scenario, seeds;
   - optional dependency group "dev" (pytest, hypothesis, mypy, ruff, pyyaml, jsonschema) with exact pins recorded in
     deploy/VERSIONS.md;
   - sim/requirements-frozen.txt with the D-023 pins;
   - .python-version and ruff target-version per D-023.
   - Create .venv (git-ignored):
       python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev]' -r sim/requirements-frozen.txt
     Record the exact versions installed.
5. Scripts and deploy: scripts/up.sh → tools/kind-up.sh; scripts/down.sh → tools/kind-down.sh; deploy/manifests/* →
   deploy/testbed/. Keep 30-toxiproxy.yaml until P-M1.3, with a header comment saying so.
6. Experiments:
   - experiments/b0 → experiments/b0-realism, and PREREG-B0.md → prereg.md;
   - update the Makefile and test paths;
   - re-stamp the draft freeze as a new revision: FREEZE-B0-DRAFT.json gets "Revision 4 (<date>): path change only,
     no content change"; the hashes of the renamed files are unchanged except the file names;
   - create experiments/README.md (the layout of an experiment folder, brief §E9) and experiments/SEED_REGISTRY.md
     (the brief §F6 table, with Source and "registered <date>" columns).
7. Makefile (brief §R4). Targets:
   - build — cmd/...
   - test — go test ./... -race -count=1; pytest runner; experiments/b0-realism/tests
   - lint — golangci-lint, ruff check, mypy for graybench_runner
   - fmt and fmt-check — own code only
   - verify-frozen
   - golden — prints "golden: SKIPPED — no vectors yet (P-M0.3)" and exits 0 until P-M0.3
   - sim-test — the frozen suites in .venv: sim/frozen unittest set, sim/gb5 pytest, sim/audit6 pytest
   - check — fmt-check lint test golden verify-frozen
   - kind-up and kind-down, with up/down aliases
   - it — runs tools/it/test_$(TEST).sh; "no tests yet" until P-M1.1
   - tools, tool-versions, clean
   No target may write into sim/ (other than sim/golden later) or docs/.
8. Update every path reference in: README.md, CLAUDE.md, PROJECT_FILE_INDEX.md, tools/*.sh, deploy/VERSIONS.md,
   experiments/b0-realism/* and the docs/history addenda. Do not edit frozen documents. Their old path mentions stay as
   history, and PROJECT_FILE_INDEX maps old names to new paths.
9. Append the D-022…D-025 rows and the code-standards.md "Amendment <date>-W1" block.

Verify:
- make build; make test; make lint; make verify-frozen; make sim-test (this needs .venv; it runs the frozen tests and is
  expected to report frozen 34 OK, gb5 11 passed, audit6 9 passed + 1 xfailed — paste the real output);
- git status clean after the commits;
- git log --follow on two moved files shows their history.

Context sync: PROJECT_FILE_INDEX.md (every moved file, with old → new), README.md (folder table rewritten for the new
layout), CLAUDE.md paths, HANDOFF, and the brief §A3 statuses (W1–W5, W8, W10, W12, W16 → "decided D-0NN").

Commit locally, in small commits (docs moves; sim moves; Go moves; Python; tooling; context). No push.

Acceptance:
- the layout matches brief §R1 for every existing component;
- all pre-existing tests pass unchanged in behaviour (same counts as before, plus the frozen suites);
- make verify-frozen and make sim-test pass;
- no file content changed except imports, paths and package names (show git diff -M --stat).

Next prompt: R4.
```

## R4 — Reconcile the Gate B0 draft with the source documents

```text
GRAYBENCH TASK R4 — Reconcile experiments/b0-realism (DRAFT) with the now-available source documents. No runs, no
final freeze.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R3 is committed.
Read first:
- experiments/b0-realism/{prereg.md, B0-CONFIG.json, FREEZE-B0-DRAFT.json, analyze_b0.py, tests/};
- architecture.md §4, §5, §9, §10 and amendments A2–A4, A10;
- docs/final-package/07_EXPERIMENTAL_PROTOCOL.md §1–§2, §4, §7, §9;
- ai-workflow-rules.md P12 and its amendment (P12 lines);
- the acceptance-test rows AT-R01…AT-R04 in progress-tracker.md Appendix AT;
- docs/refinement/GRAYBENCH_P0_P1_P2_ACTION_PLAN.md P0-3;
- R-009 and R-017;
- sim/frozen/gripsim2/model.py lines 1–30 (the stylised simulator class model);
- brief §E5 and §A3 (W6, W7, W14).

Do:
1. A reconciliation table: every item of the draft (§2–§9, §12) against its source, with the status
   CONFIRMED / CONFLICT / NOW RESOLVABLE / STILL OPEN, and the evidence (file:section).
2. Proposals for every CONFLICT / RESOLVABLE / OPEN item. Mark each PROPOSED; none is final until I approve:
   a) W6 fault set:
      - H1 set = F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE (architecture §10, 07 §2);
      - F-MEM is a within-pod all-class control, run and reported but not counted;
      - F-NET is dropped (not in the catalogue);
      - the F-DBPOOL name becomes F-POOL.
   b) Affected class per fault (architecture §10): F-CPU→search; F-POOL→list; F-LOCK→export; F-DEP→export;
      F-CACHE→read; F-MEM→none (control).
   c) W7 run length: the draft's 60 s warm-up + 180 s measure (approved 2026-11-30, before P12 was available) vs P12's
      "120 s runs". Show the cost of each (runs × minutes) and the effect on export-class p99 sample counts. I decide.
   d) Fault mechanisms and intensities, fixed now, BEFORE any fault has ever run (so they cannot be tuned on data).
      Base them on the 07 §2 simulator analogues. Proposed:
      - F-CPU: 2 busy goroutines per CPU of the pod's limit;
      - F-POOL: hold N = 6 of 8 connections in an open transaction;
      - F-LOCK: export mutex held 75 ms of every 100 ms;
      - F-DEP: Toxiproxy latency toxic of 3 × the depstub base delay, 0 jitter;
      - F-CACHE: cache disabled, entries flushed;
      - F-MEM: 90 % of the memory limit;
      - all faults: ramp 0.3 s; active for the whole measurement window; on target pod index chosen by a recorded
        seeded draw.
      For each, give the rationale (simulator analogue: "σ 4 → list ×3.4", etc.).
   e) Testbed workload parameters (not in any document). Proposed, derived from the stylised simulator model:
      - mix: read 38 %, list 38 % (list 24 + write 14), search 22 % (search 12 + complex 10), export 2 %;
      - size: lognormal(0, 0.5), clipped to [0.05, 20];
      - size exponents: read 0.0, list 0.5, search 0.3, export 0.7;
      - read keys: Zipf(s = 1.0) over 10 000 keys; LRU capacity 2 000;
      - target healthy mean service times near the simulator's stylised means (read 12, list 35, search 70,
        export 260 ms), recorded as calibration targets, not thresholds.
      Mark all of it PROPOSED.
   f) A calibration arm for AT-R03/R04: 5 healthy runs, seeds 90200–90204, used only to fit the residual model
      (a_k, b_k, s²_k, α⁰_b) for the replay. Never used for H1 or A/A.
   g) Receipt logging in the A/A and calibration runs (svc --feedback=log, no header; W14 x-loadgen-id join).
   h) Seeds: keep 90000–90009 (pairs) and 90100–90109 (A/A); add 90200–90204 (calibration) and 90900–90909 (pilot,
      for R_B0 only). Register all of them in experiments/SEED_REGISTRY.md once approved.
   i) The input format of analyze_b0.py vs the runner's loadgen JSONL (brief §E9): specify the conversion the runner
      will perform (P-M2.1/P-M2.3b). analyze_b0.py stays the B0 analysis script.
3. STOP. Show the proposals as a diff of prereg.md and B0-CONFIG.json (not applied), and list every question for me.
4. After my approval:
   - apply the prereg.md changes as a dated "Revision 5 (<date>)" with the approval quote;
   - update B0-CONFIG.json: fault_types; affected_class; classes; the "pilot", "calibration" and "intensities" blocks;
     null where still open (R_B0, target pods);
   - update analyze_b0.py and its tests only where the fault list or class names changed. The tests still use only
     the SYNTHETIC fixtures, regenerated with make_fixtures.py if needed;
   - re-stamp FREEZE-B0-DRAFT.json as revision 5;
   - append D-026 (B0 reconciliation, listing each approved value) to the decision log continuation;
   - register the seeds.

Verify: the experiments/b0-realism tests pass (paste the output); make verify-frozen; prereg.md still says DRAFT.

Context sync: HANDOFF ("B0 still needs: R_B0 pilot, target pods, final freeze — P-M2.3b"), PROJECT_FILE_INDEX, brief
§E5 (update the draft-status paragraph and its version line).

Commit locally: "exp: reconcile B0 draft with source documents (R4)". No push.

Next prompt: R5.
```

## R5 — Agent context files

```text
GRAYBENCH TASK R5 — Install the permanent agent context: CLAUDE.md v2, AGENTS.md, .github instructions,
PROJECT_FILE_INDEX v2, README v2, HANDOFF.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R4 is committed.
Read first:
- the current CLAUDE.md, PROJECT_FILE_INDEX.md and README.md;
- ai-workflow-rules.md §1–§6 and its amendment;
- code-standards.md §2–§12;
- ui-context.md §2, §6, §8;
- docs/agent/GRAYBENCH_PROMPT_LIBRARY.md, Appendix A (CLAUDE.md v2) and Appendix B (AGENTS.md);
- brief §0, §W, §A.

Do:
1. CLAUDE.md v2: start from Appendix A of the prompt library.
   - Fill <placeholders> from the repo: dates, decision numbers actually used, current status.
   - Keep every standing rule of the current CLAUDE.md. Where v2 drops a sentence, say where its content now lives.
   - At most 200 lines.
   - Show the full diff against the current CLAUDE.md and STOP for my approval before writing.
2. AGENTS.md: from Appendix B, at most 10 lines.
3. .github/copilot-instructions.md: copy EXACTLY the block in ai-workflow-rules.md §5. Then add one line:
     "- Also read CLAUDE.md and docs/agent/GRAYBENCH_AGENT_BRIEF.md §0 and §W."
   That added line is a workspace addition (W16); record it in the D-025 row's notes or append a new D-row.
   .github/instructions/go.instructions.md (applyTo "**/*.go"), python.instructions.md
   (applyTo "{runner,sim/golden,console/api}/**/*.py") and web.instructions.md (applyTo "console/web/**"):
   - condense code-standards §4–§7 (Go), §4/§9 (Python) and ui-context §2/§6/§8 (web);
   - each file says "Never edit sim/frozen, sim/gb5, sim/audit6, sim/gobench or docs/{final-package,refinement,
     research,history}".
4. PROJECT_FILE_INDEX.md v2: regenerate it as a complete map of every tracked file outside sim/frozen, sim/gb5 and
   node_modules. Those trees and large data folders are listed as one row each, with file counts and their manifest.
   Columns: path | category | purpose | authority (brief §A1 level) | status (frozen / read-only / editable /
   generated) | relationships (supersedes / amended-by / derived-from) | use when.
   Keep §2 ("referenced but not in the repo", now mostly empty) and §3 (conflicts: carry forward every entry, mark
   resolved ones with the decision ID, add any new ones).
5. README.md v2: project one-liner and status; how to start a session (S0 in docs/agent/GRAYBENCH_PROMPT_LIBRARY.md);
   folder table (brief §R1); make targets; versions; the rules. No claims beyond the evidence.
6. docs/agent/HANDOFF.md: make sure it exists with entries for R1–R5. The newest entry says the next prompt is R6.
7. docs/history/GRAYBENCH_RECOVERY_CHECKPOINT.md: append the addendum "Phase R completed up to R5" (what moved and
   where; verification results).

Verify:
- wc -l CLAUDE.md (≤ 200) and AGENTS.md (≤ 10);
- every path mentioned in CLAUDE.md, AGENTS.md, README.md and PROJECT_FILE_INDEX.md exists (write a small checker and
  show its output);
- make verify-frozen.

Context sync: the brief version line; brief §0.4 gets the note "superseded by HANDOFF from <date>" (keep the old
snapshot as history).

Commit locally: "docs: agent context v2 — CLAUDE.md, AGENTS.md, .github, index, README (R5)". No push.

Next prompt: R6.
```

## R6 — CI, cross-platform tool pins and a green `make check`

```text
GRAYBENCH TASK R6 — CI workflow, linux/amd64 tool pins and a green make check (tracker M0.1 remainder).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R5 is committed.
Read first: code-standards.md §3, §10; progress-tracker.md M0.1; ai-workflow-rules.md P01; tools/install.sh;
deploy/VERSIONS.md; the Makefile; brief §R4–§R6.

Do:
1. tools/install.sh: add linux/amd64 pins for golangci-lint, ruff, kind, kubectl and helm.
   - Use the SAME versions as darwin/arm64.
   - Take each SHA-256 from the project's official checksum file or release page; record each URL and date in
     deploy/VERSIONS.md.
   - The script selects by uname and refuses any other platform.
2. .github/workflows/ci.yml, on push and pull_request:
   - actions/checkout;
   - Go from go.mod (actions/setup-go with go-version-file);
   - Python per D-023 (actions/setup-python, exact version);
   - pip install -e '.[dev]' -r sim/requirements-frozen.txt;
   - ./tools/install.sh;
   - make check;
   - make sim-test.
   Pin every action by full commit SHA, with a comment naming the version. Record the SHAs in VERSIONS.md.
   No secrets. A nightly "it" job is NOT added yet; P-M1.1 decides.
3. make check must be green locally. Fix only genuine problems in GrayBench's own code; never touch frozen trees, never
   disable a check to get green. golden prints SKIPPED until P-M0.3 — that is expected and must say so.
4. progress-tracker.md M0.1 row: done only if every acceptance criterion holds:
   - "make check green on empty packages";
   - files match code-standards §2 as amended by D-022;
   - the Go toolchain version recorded in §1.
   If a criterion cannot be met, leave it in-progress and explain why.

Verify:
- make check (paste the full summary);
- make sim-test (paste the counts);
- yamllint or actionlint on ci.yml if available; otherwise say NOT RUN.

Context sync: VERSIONS.md, the tracker (M0.1), HANDOFF, PROJECT_FILE_INDEX (ci.yml).

Commit locally: "ci: workflow and linux/amd64 tool pins; make check green (R6)". Do not push — the workflow runs only
when I push.

Next prompt: P-M0.2.
```

---

# Phase M0 — Frozen simulator and golden vectors

## P-M0.2 — Frozen simulator in the repo

```text
GRAYBENCH TASK P-M0.2 — Verify the frozen simulator inside the repo and extend the stored-row parity (tracker M0.2).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisites: R6 is done; .venv exists with the D-023 pins; make verify-frozen passes.
Read first:
- ai-workflow-rules.md P02 and its amendment;
- progress-tracker.md M0.2 and its amendment;
- brief §C4, §F1, §R5;
- sim/README_experiments_v2.md;
- sim/gb5/reproduce_v2.sh (read only, do not run it in "full" mode);
- sim/audit6/check_candidate_parity.py;
- sim/frozen/tests/.

Do (create files only under sim/ root (new files), tools/ and tests; never edit sim/frozen, sim/gb5, sim/audit6 or
sim/gobench):
1. sim/README.md. It explains:
   - what each subfolder is;
   - that the frozen trees are never edited or "improved";
   - the exact environment (D-023);
   - how to run each frozen suite;
   - the evidence level of everything in sim/ (SIM and UNIT only).
2. Re-run the frozen suites in .venv and paste the real output:
     (cd sim/frozen && ../../.venv/bin/python -m unittest tests.test_gripsim2 tests.test_caps tests.test_caps_integration tests.test_caps_exp tests.test_switch)
       expected 34 OK
     (cd sim/gb5 && ../../.venv/bin/python -m pytest -q tests/)
       expected 11 passed
     (cd sim/audit6 && ../../.venv/bin/python -m pytest -q -rxX tests/)
       expected 9 passed, 1 xfailed — the xfail is finding A-3 and is correct
3. Reproduction cell (P02): add sim/golden/tests/test_repro_cell.py (sim/golden/ is editable). It imports the frozen
   modules read-only (sys.path to sim/frozen) and asserts that scenario cell2, arm c3caps, seed 50003, run through
   run3.run_one with the params from results3/frozen3.json, gives np99_aff == 0.595726 to 6 d.p.
4. Stored-row parity on all 540 rows (W13, AT-S02 extension): add tools/sim/parity_c3cg2_1.py. It is like
   sim/audit6/check_candidate_parity.py, but runs every PRIMARY scenario × seeds 72000–72029, and:
   - runs C3CG2_1 with the PG options from run5.conf_arms()["c3cg2_pg"][1];
   - compares np99_aff with sim/gb5/results/conf.csv, tolerance 1e-12 relative;
   - uses a --jobs N flag;
   - writes sim/golden/results/parity_540.txt containing the date, environment and counts.
   Expected: 540/540 identical (a scratch copy on 2026-11-30 measured 127 s on 2 cores). Any mismatch: STOP and
   report; do not adjust anything.
5. Makefile:
   - sim-test also runs test_repro_cell;
   - new target sim-parity, which runs the 540-row script (slow, not part of check);
   - verify-frozen stays in check.

Acceptance (tracker M0.2 and its amendment):
- pytest/unittest pass with the counts above;
- the repro cell matches;
- 540/540 parity;
- hashes match FREEZE3/PREREG5/AUDIT6 (make verify-frozen);
- evidence level UNIT/SIM.

Context sync:
- tracker M0.2 → done (date, evidence UNIT/SIM, commit);
- Appendix AT: AT-S01 and AT-S02 re-verified in the repo on <date>;
- PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "sim: frozen suites, repro cell, 540-row C3-CG2.1 parity (P-M0.2)". No push.

Next prompt: P-M0.3.
```

## P-M0.3 — Golden vectors from C3-CG2.1

```text
GRAYBENCH TASK P-M0.3 — Golden-vector generator for the Go core, from C3-CG2.1 (tracker M0.3 and its amendment;
AT-U01 inputs).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M0.2 is done.
Read first:
- brief §C (all of it), §F4;
- docs/final-package/04_FINAL_ALGORITHM_DESIGN.md, 05_MATHEMATICAL_MODEL.md;
- sim/gb5/c3cg2.py (the whole file), sim/gb5/simx.py, sim/gb5/prereg5_config.py, sim/gb5/run5.py, sim/gb5/scen5.py;
- sim/frozen/gripsim2/caps_policies.py (class C3Caps), sim/frozen/gripsim2/estimators.py, sim/frozen/gripsim2/engine.py;
- sim/audit6/c3cg2_1_candidate.py, sim/audit6/est2.py (an example of driving the estimator outside the full
  simulator);
- ai-workflow-rules.md P03 and its amendment.

Rules:
- NEVER edit frozen files. All new code lives in sim/golden/ and imports the frozen modules read-only.
- The generator must reuse the reference code and contain no algorithm logic of its own.
- The source is C3CG2_1 with the PG options and expo 1.0. Never C3Caps or v1.

Do:
1. Study how C3CG2 is driven by the simulator: route(), on_dispatch(), on_finish(), observe(), publish(),
   on_tick()/actions(), update_tokens(), mirror_targets(), reset_pod(). Write sim/golden/DESIGN.md (one page):
   - which hooks you record and why;
   - where randomness is consumed (which RNG objects and calls);
   - how the Go side will replay those draws.
2. sim/golden/recorder.py: recorder subclasses (for example class RecC3CG2_1(C3CG2_1)) that call super() and record:
   - every input event: request (class, size, gateway, candidates/allow-list, local outstanding vector, time);
   - every receipt as observed (pod, class, svc, wait, qlen, inf, acnt, epoch, L, censored);
   - every tick: time, μ, V, lb, ub, W, state per cell; guards (accused, excluded, R, util_high, occupancy); probe
     tokens and bucket; share estimates and snapshots per gateway×pod;
   - every decision: chosen pod, ψ per candidate, reason;
   - every transition, with its reason;
   - EVERY random draw, in order, with its purpose label.
   If a draw cannot be captured without editing frozen code, use a recording wrapper around the RNG object passed in
   (for example a random.Random subclass that logs draws) and explain this in DESIGN.md.
3. sim/golden/generate.py — deterministic. It writes sim/golden/vectors/<case>.json, using schema version 1 defined in
   sim/golden/SCHEMA.md. Cases: ≥ 200 vectors in total. Each case gives ≥ 1 seed; use seeds from a NEW registered block
   (allocate 91000–91099 in experiments/SEED_REGISTRY.md first). Cover at least:
   - a single-cell fault (abrupt and gradual);
   - fleet-wide slowdown → no exclusion;
   - class-wide slowdown → no exclusion;
   - two pods faulty for one class with R = 3 → shared-failure guard;
   - R = 2 → never excludes;
   - the cap at ⌊R/2⌋;
   - util_high → no exclusion and no probes;
   - sparse evidence (W < 3);
   - recovery through STAGE;
   - ≥ 3 pod-epoch changes (including C3-CG2.1's counter re-base, from SimXCounterReset);
   - unequal and shifting gateway shares;
   - receipt censoring;
   - a plausibility-bound (fast-lying pod) case;
   - stale ticks (I6: no new receipt ⇒ no bad tick).
   Use the simulator scenario machinery (scen5 SC5 entries or small derived scenario dicts defined in generate.py) with
   short durations. A vector holds the sequence of events with the expected outputs after each event. Keep files small:
   split long runs into windows of at most 2 000 events.
4. sim/golden/tests/test_generate.py:
   - running the generator twice gives byte-identical files;
   - each named case shows its expected property, for example "fleet-wide: zero FULL→EXCLUDED transitions";
   - the vectors load and satisfy the schema.
5. Makefile golden target: regenerate into a temp dir, diff against sim/golden/vectors/ (it fails on drift), then run
   the Go parity tests. Until P-M6.2 there are none: print "Go parity: no tests yet (P-M6.2)".

Acceptance (tracker M0.3 and its amendment; action plan "M0" exit):
- ≥ 200 vectors, including ≥ 3 epoch-change vectors and the negatives;
- deterministic;
- properties asserted;
- generated from C3CG2_1;
- make check green.

Context sync: tracker M0.3 → done; SEED_REGISTRY; PROJECT_FILE_INDEX (sim/golden/**); brief §C4 (the vector schema
location); HANDOFF.

Commit locally: "sim: C3-CG2.1 golden-vector generator and vectors (P-M0.3)". No push.

Next prompt: P-M1.1 (testbed). The Go core P-M6.x uses these vectors.
```

---

# Phase M1 — Testbed foundation (order: M1.1, M1.2, M1.6, M1.3, M1.4, M1.5)

## P-M1.1 — Testbed foundation (C1 check, 2 Envoy replicas, docs verification, data path)

```text
GRAYBENCH TASK P-M1.1 — Complete the kind + Envoy Gateway testbed foundation (tracker M1.1; ai-workflow P05 and its
amendment).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: R6 is done; Docker is running.
Approval: this may delete and recreate the kind cluster (no experiment data exists yet). STOP at W2 for my "approve".

Read first:
- brief §S2, §S6, §R5;
- deploy/VERSIONS.md, deploy/kind/cluster.yaml, deploy/testbed/*, tools/kind-up.sh, tools/kind-down.sh;
- architecture.md §2, §3.1 and amendment A6;
- docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §9 (all rows) and the sources list;
- progress-tracker.md M1.1 and §5;
- 00 §1 (C1).

Do:
1. C1 check. Write deploy/TESTBED.md with:
   - machine model, CPU cores (sysctl -n hw.ncpu, or nproc), RAM, OS version;
   - Docker Desktop CPUs and memory;
   - the verdict "C1 met / not met" with the numbers.
   If C1 is not met, say so plainly and point to P-OPS1. Never round up.
2. Envoy replicas.
   - In deploy/testbed (the EnvoyProxy object), set 2 Envoy replicas, explicit CPU/memory requests and limits, and a
     spread across the two worker nodes.
   - Verify every field name against the Envoy Gateway v1.9 API reference (versioned docs page) BEFORE writing it.
     Record the URL and access date in deploy/VERSIONS.md.
3. Run-data path.
   - Add kind extraMounts so that pods can write run files to the host. A hostPath on the workers maps to a git-ignored
     host folder, for example <repo>/.graybench-data. kind needs an absolute host path, so render
     deploy/kind/cluster.yaml from a template in tools/kind-up.sh, and keep the template in git.
   - Verify with a test pod that writes a file and check it from the host.
   - If extraMounts cannot work, STOP and propose an alternative (for example a collector that uses kubectl cp).
4. Re-verify refinement report §9 against EG v1.9.4 (amendment P05). For EVERY row:
   - open the v1.9 documentation (versioned URLs) and, where it exists, the v1.9.4 API reference;
   - record: row, claim, v1.9 doc URL, access date, finding, status (VERIFIED-DOCS-v1.9 | DIFFERENT | NOT DOCUMENTED |
     NEEDS CLUSTER TEST).
   Write the results to deploy/EG_V1_9_4_DOC_CHECK.md. This is documentation evidence (SRC) only; the cluster tests come
   at C0.
5. Integration test harness: tools/it/test_kind_up.sh. Each test script prints a final line
   "IT <name>: PASS|FAIL <details>" and returns 0 only on PASS. It checks:
   - the Gateway is Programmed=True;
   - 2 Envoy pods are Ready on different nodes;
   - the run-data mount writes to the host;
   - every image matches the pinned digest in VERSIONS.md.
   make it TEST=kind_up runs it.
6. Idempotency: run make kind-down, then make kind-up twice in a row from clean. Record both times; it must be under
   10 minutes on this machine. Then run make it TEST=kind_up.

Acceptance (tracker M1.1):
- make kind-up from clean in under 10 minutes;
- versions and image digests recorded;
- 2 Envoy replicas;
- every §9 row recorded with a v1.9 source;
- the IT passes;
- evidence level K8S (cluster only).

Context sync: VERSIONS.md, TESTBED.md, tracker M1.1, PROJECT_FILE_INDEX, brief §S2 (the data path and C1 status), a
D-row if any §9 row is DIFFERENT for v1.9 (it may change C0 plans), HANDOFF.

Commit locally: "deploy: 2 Envoy replicas, run-data mount, EG v1.9.4 doc check, kind_up IT (P-M1.1)". No push.

Next prompt: P-M1.2.
```

## P-M1.2 — Class table

```text
GRAYBENCH TASK P-M1.2 — deploy/classes.yaml, its schema, and Go + Python loaders that agree exactly (tracker M1.2;
ai-workflow P04).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.1 is done; the R4 decision D-026 records the approved workload values (mix, sizes, size exponents,
keys).
Read first:
- architecture.md §4, §5.2;
- code-standards.md §4.8, §5;
- experiments/b0-realism/prereg.md (Revision 5) and B0-CONFIG.json;
- brief §S3, §R3;
- internal/classes/doc.go.

Specification (classes.yaml, schema_version 1; values from architecture §4 plus D-026):
  schema_version: 1
  classes:
    - name: read           # unique, [a-z][a-z0-9_]*
      method: GET
      path: /api/read      # exact match; unique (method, path)
      slo_ms: 100
      route_timeout_ms: 300        # must equal 3 × slo_ms
      idempotent: true
      resource: cache              # cache | db_pool | cpu | dependency
      mix: 0.38                    # all classes sum to 1 ± 1e-9
      size: {dist: lognormal, mu: 0.0, sigma: 0.5, min: 0.05, max: 20.0}
      size_exponent: 0.0
      params: {keys: 10000, zipf_s: 1.0}      # class-specific; schema per resource
      probe: {method: GET, path: /api/read, query: "size=1&key=0"}
    (list: 250 ms, db_pool; search: 400 ms, cpu; export: 1500 ms, dependency — with the D-026 values.
     If a value is missing from D-026, STOP and ask; never invent it.)

Build:
1. deploy/classes.yaml as above, and deploy/classes.schema.json (JSON Schema 2020-12) with additionalProperties:false at
   every level.
2. internal/classes (Go):
   - Load(path) parses the YAML (sigs.k8s.io/yaml or yaml.v3 decoding into structs with unknown fields rejected),
     validates every rule above and returns a Table;
   - (*Table).Classify(method, path string) (name string, ok bool): exact path match, ignores the query string,
     takes no headers;
   - (*Table).Hash() string: SHA-256 of canonical JSON (sorted keys, no whitespace, numbers in shortest round-trip form,
     UTF-8);
   - SchemaVersion constant.
   The loader reads a file; everything else is pure.
3. runner/graybench_runner/classes.py: the same API (load, classify, table_hash), with schema validation via
   jsonschema plus the extra rules (sum of mix; 3 × SLO).
4. Shared fixtures in internal/classes/testdata/: valid.yaml, and invalid_{duplicate_path, missing_slo, unknown_key,
   bad_version, timeout_mismatch, mix_sum}.yaml, plus hash_golden.txt (the hash of valid.yaml).
5. Cross-language test: Go and Python must agree on 50 generated (method, path) pairs — the same pair list in a
   testdata file, including query strings and unknown paths — and on the table hash.
6. Record any new Go/Python dependency with its exact version in deploy/VERSIONS.md.

Tests:
- table tests per rule, in both languages;
- classify ignores query strings and is case-sensitive on path, uppercase on method;
- every invalid fixture is rejected with a clear message naming the field;
- the hash is stable and equal across languages.

Commands: make check (paste the output).

Acceptance (tracker M1.2): invalid files rejected with clear errors; both loaders agree on 50 paths and on the hash;
evidence UNIT.

Non-goals: HTTPRoute generation (P-M1.3), picker config.

Context sync: tracker M1.2, PROJECT_FILE_INDEX, brief §S3 (the final class table and its hash), VERSIONS.md, HANDOFF.

Commit locally: "core: class table, schema, Go/Python loaders (P-M1.2)". No push.

Next prompt: P-M1.6.
```

## P-M1.6 — loadgen

```text
GRAYBENCH TASK P-M1.6 — Open-loop load generator (tracker M1.6; ai-workflow P09).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.2 is done.
Read first:
- architecture.md §2 (loadgen row), §9;
- code-standards.md §4 (rules 2, 3, 9);
- docs/final-package/07_EXPERIMENTAL_PROTOCOL.md §1, §3, §4 (common random numbers);
- brief §E9, §S3, §F4 (I10);
- cmd/loadgen/*, internal/loadgen/doc.go.

Build (Go; cmd/loadgen does flags and wiring only; the logic lives in internal/loadgen):
1. The input is a run spec JSON written by the runner:
   {run_id, scenario, seed, classes_path, phases[{start_s, rate_per_s}], duration_s, warmup_s,
    targets[{gateway_id, addr: "ip:port", share}], host_header, timeout_ms_by_class, max_inflight, out_dir}.
   Reject unknown keys. Shares sum to 1.
2. Schedule = a pure function of (seed, scenario, spec):
   - Poisson arrivals (exponential gaps, piecewise-constant rate);
   - class ~ mix;
   - size ~ lognormal clipped to [min, max];
   - read key ~ Zipf(s) over [0, keys);
   - gateway ~ shares.
   Each dimension has its own stream: math/rand/v2 ChaCha8 seeded by SHA-256(seed ‖ scenario ‖ stream-name), so that
   changing one dimension never shifts the others (common random numbers, 07 §4). Precompute the whole schedule.
3. Open-loop sender:
   - one dispatcher sleeps until each arrival on the monotonic clock and starts the request in its own goroutine; it
     never waits for responses;
   - if the in-flight count reaches max_inflight, the arrival is recorded with err="client_overload" and not sent;
     report the count (it must be 0 in valid runs);
   - HTTP/1.1 keep-alive client per target with sensible pool sizes and an explicit per-request timeout =
     timeout_ms_by_class[class] + 500 ms;
   - request: GET <path>?size=<x>&key=<k>, header x-loadgen-id: <seed>-<seq> (W14), Host = host_header. Never send any
     x-graybench-* header.
4. Measurement on one clock: type LoadgenMonoUs int64 (or the shared typed-clock package from P-M1.4, if it exists).
   - t_send_us is taken immediately before the request is issued; t_done_us after the full body is read or on error.
   - Record: status code; pod from the x-graybench-pod response header (testbed only); err class (timeout | reset |
     refused | other).
5. Output: out_dir/requests.jsonl.gz, one line per arrival:
     {rid, lid, class, size, gateway, t_send_us, t_done_us, status, pod, err}
   (rid = the x-request-id response header if present, else empty), plus loadgen_summary.json with: achieved rate per
   phase, counts by status, dropped client_overload, the schedule hash, and the version.
6. Container image: distroless/static, non-root, read-only rootfs, pinned base digest (VERSIONS.md).
   - Add a make images target that builds and loads all images into kind.
   - Add a Kubernetes Job template under deploy/testbed/ (or the Helm testbed profile, if it exists) that the runner
     fills in.

Tests:
- the same (seed, scenario, spec) gives an identical schedule (hash);
- shares within 1 % over 100 000 draws;
- the mix within 1 %;
- changing the gateway shares does not change arrival times or classes (CRN);
- an in-process fake server measures the achieved rate within 2 % at 1 000 req/s for 10 s;
- open loop: a fake server that delays 500 ms does not reduce the send rate;
- the JSONL schema round-trips.

Integration: tools/it/test_loadgen_rate.sh runs the Job in kind at 1 000 req/s for 60 s against the Gateway. Statuses
do not matter yet (no backend). It reports the achieved rate (must be within 2 %) and dropped = 0.

Commands: make check; make images; make it TEST=loadgen_rate (paste the output).

Acceptance (tracker M1.6): same seed ⇒ identical schedule; achieved rate within 2 % at 1 000 req/s; open loop proven;
evidence UNIT plus K8S.

Context sync: tracker M1.6, VERSIONS.md (images, dependencies), PROJECT_FILE_INDEX, brief §E9 if the format changed,
HANDOFF.

Commit locally: "loadgen: open-loop CRN generator, JSONL, image, IT (P-M1.6)". No push.

Next prompt: P-M1.3.
```

## P-M1.3 — svc: four classes on real resources

```text
GRAYBENCH TASK P-M1.3 — svc with four request classes on distinct real resources, dependency stub, per-pod Toxiproxy
sidecar, Postgres schema, testbed Helm profile and generated HTTPRoutes (tracker M1.3; ai-workflow P06).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.6 is done.
Read first:
- architecture.md §2, §4, §5.1, §10, §12 and amendments A6/A7;
- code-standards.md §4, §7, §10;
- deploy/classes.yaml;
- D-026 (workload values);
- brief §S1–§S3, §S7, §R3;
- cmd/svc, internal/svc (it has the moved middleware), deploy/testbed/*.

Build:
1. cmd/svc flags (validated; unknown flags are errors):
   --role=service|depstub, --classes, --listen=:8080, --admin-listen=127.0.0.1:9091 (reserved for faultd in P-M1.5),
   --concurrency=8, --db-dsn-file, --dep-url=http://127.0.0.1:20001, --cache-capacity, --echo-pod=true|false,
   --feedback=off (wired in P-M1.4), --data-dir.
   - The pod UID comes from the downward API env POD_UID; it is required in the service role.
   - Readiness: classes loaded, DB pool can ping, Toxiproxy proxy present.
   - Endpoints /healthz and /readyz.
2. internal/svc:
   - admission semaphore (size = concurrency) in front of every class handler. In this task it only limits
     concurrency; the receipts come in P-M1.4;
   - handlers:
     • read: LRU cache (capacity from flags) keyed by key; on a miss, SELECT by primary key from Postgres, then cache;
       a cache on/off switch exists (used by F-CACHE later);
     • list: SELECT … ORDER BY id LIMIT n with n = round(base_rows × size^exponent) through a pgx pool with
       MaxConns = MinConns = 8 (pinned pgx/v5);
     • search: a deterministic CPU scoring loop, iterations = base_iters × size^exponent (for example SHA-256 rounds over
       a fixed seed buffer); no sleeping;
     • export: GET dep-url/dep?bytes=… through the local Toxiproxy link, holding exportMu only around a small in-memory
       copy step (this is the mutex F-LOCK will hold).
   - response header x-graybench-pod: <POD_UID> only when --echo-pod=true (testbed);
   - depstub role: GET /dep?bytes=N waits a base delay (plus a size-dependent part per D-026) and returns N bytes. The
     waiting uses a timer, not CPU.
   - The calibration constants (base_rows, base_iters, base delay) are testbed parameters. Choose them so each class's
     HEALTHY mean is near its D-026 calibration target on this machine, then record the chosen values and the measured
     means in deploy/TESTBED.md and classes.yaml params. Never claim they match the simulator; they are calibration
     targets.
3. Postgres: schema and seed data via a migration Job (items table, rows sized for list and read; a deterministic seed).
   The password comes from Secret graybench/postgres-auth (generated in-cluster; never in the repo).
4. Toxiproxy as a sidecar in every svc pod (W9), with the pinned digest. Config at start: proxy "dep",
   listen 127.0.0.1:20001, upstream depstub.graybench.svc:8080; its API on 127.0.0.1:8474, reachable only inside the
   pod. Remove deploy/testbed/30-toxiproxy.yaml (approved in D-022).
5. Helm chart deploy/helm/graybench with profile=testbed:
   - svc Deployment: 5 replicas; CPU/memory requests = limits, values recorded in TESTBED.md; spread across workers;
     securityContext non-root, read-only rootfs, no privilege escalation;
   - depstub Deployment;
   - Postgres (moved from deploy/testbed);
   - the migration Job;
   - Services;
   - every object labelled app.kubernetes.io/part-of=graybench and app.kubernetes.io/managed-by=graybench.
   Profile product comes later (P-M7.5) and must never contain svc, faultd, loadgen or Postgres.
6. Routes generated from classes.yaml by runner code: runner/graybench_runner/routes.py, exposed as the CLI
   subcommand "graybench routes render".
   - Output: one HTTPRoute per class (Exact path match, timeouts.request = route_timeout_ms, backendRef svc:8080),
     annotated with the class-table hash.
   - Also a ClientTrafficPolicy on the Gateway with spec.headers.earlyRequestHeaders.remove listing
     x-gateway-destination-endpoint and every x-graybench-* header name. Keep the canonical list in
     internal/feedback/headers.go and a Python mirror; a test checks that both lists agree.
   - Verify every field name against the EG v1.9 API reference and note it in deploy/EG_V1_9_4_DOC_CHECK.md.
   - A golden test pins the rendered YAML.
   - make deploy-testbed = images + helm upgrade --install (testbed profile) + routes.
7. Unit tests per handler, with fakes (DB via an interface; dependency via httptest); the semaphore bound; cache
   on/off; the echo header on/off.

Integration: tools/it/test_svc_healthy.sh uses loadgen at 300 req/s total for 60 s with the D-026 mix through the
Gateway. Report a per-class p50/p99 table; every class's p99 must be within its SLO; 100 % of responses carry
x-graybench-pod; 0 non-2xx.

Commands: make check; make deploy-testbed; make it TEST=svc_healthy (paste the table).

Acceptance (tracker M1.3): healthy p99 within SLO at 300 req/s for every class; pod UID echoed; evidence K8S.

Non-goals: feedback receipts, faults, picker.

Context sync: tracker M1.3, VERSIONS.md (pgx, images, the Toxiproxy sidecar digest), TESTBED.md (calibration constants
and measured healthy means, labelled K8S), classes.yaml params, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "svc: four classes on real resources, depstub, toxiproxy sidecar, helm testbed profile, routes
(P-M1.3)". No push.

Next prompt: P-M1.4.
```

## P-M1.4 — Feedback middleware (receipt v2) and the receipt log

```text
GRAYBENCH TASK P-M1.4 — Feedback middleware producing receipt v2 on the pod's monotonic clock, plus the testbed receipt
log (tracker M1.4 and its amendment; ai-workflow P07; fixes W11).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.3 is done.
Read first:
- architecture.md §5 and amendments A2–A4;
- docs/final-package/06_FINAL_SYSTEM_ARCHITECTURE.md §4;
- code-standards.md §4.3 and its amendment (typed clocks, PlausibleService), §5;
- brief §S4, §E9, §F4 (I8, I11);
- internal/feedback/*, internal/svc/middleware*.go (moved code from the earlier repo).

Build:
1. Typed clocks in internal/feedback (pure):
   - types PodMonoUs, PodDurUs, PickerMonoMs, PickerDurUs, LoadgenMonoUs, each a distinct named int64;
   - constructors only from the owning clock source (for example a PodClock interface with NowUs() PodMonoUs);
   - Sub methods only within one type;
   - PlausibleService(l PickerDurUs, w, s PodDurUs) PodDurUs implements S_eff = max(s, l − w − δ) with
     δ = max(1 ms, 0.1 %·l). This is the only cross-domain function.
   Keep or replace the existing domain-tagged Clock code, but remove any duplicate concept. Explain the choice in the
   package comment.
2. Receipt type and codec (encoder now; the full validating parser is P-M6.1, but a minimal round-trip parser is
   allowed for tests):
   - exact v=2 wire format per brief §S4, with the fields in that order;
   - ep = process start in unix seconds, captured once (identifier only);
   - acnt = admissions since process start, uint64 atomic;
   - inf = admitted and not finished after this response;
   - qlen = waiting at the semaphore when the response is written;
   - out ∈ {ok, err, cancel}.
3. Middleware in internal/svc (fixes W11):
   - wait_us = accepted by the server (middleware entry) → semaphore acquired (handler start);
   - svc_us = handler start → handler end;
   - both on the pod clock;
   - cancellation of the request context → out=cancel; a 5xx from the handler → out=err.
4. Modes: --feedback=off|header|log|both.
   - header: adds x-graybench-feedback to the response (used later only with the picker);
   - log: appends one JSONL record per request to data-dir/<run_id>/receipts-<POD_UID>.jsonl.gz, with the receipt
     fields + lid (from x-loadgen-id; W14) + t_pod_us (PodMonoUs at response). Buffered writer, flushed on shutdown and
     on run end;
   - the run_id comes from a file or env the runner sets;
   - off ⇒ no header and no log.
   B0 runs use log (no header reaches clients).
5. Never log query strings, auth/cookie headers or client IPs (T16).

Tests (injected clocks; table-driven):
- the admission wait is counted only before handler start; DB/lock/dependency waits are inside svc_us;
- the cancel and err outcomes;
- the header is absent when off and present when header;
- the log record matches the header fields;
- acnt is monotonic and inf/qlen are consistent under concurrency (-race);
- encode → parse round-trip;
- PlausibleService: worked numbers including the δ floor at small L;
- a compile/AST test (AT-U09) that fails if code outside PlausibleService converts or mixes PodDurUs and PickerDurUs
  (scan the Go AST for conversions between the clock types).

Integration: tools/it/test_receipts_log.sh. At 300 req/s for 60 s with --feedback=log, join the receipts to the loadgen
records by lid and show:
- the join rate (≥ 99 % of 2xx requests);
- that svc_us + wait_us ≤ the loadgen latency for ≥ 99.9 % of joined requests (the remainder must be explained);
- that no x-graybench-feedback header reached the client.

Commands: make check; make deploy-testbed; make it TEST=receipts_log.

Acceptance (tracker M1.4 and its amendment): boundary tests pass; outcome codes; single-clock types (AT-U09 test
present); header removed when off; receipt logging available for A/A; evidence UNIT plus K8S.

Context sync: tracker M1.4, Appendix AT (AT-U09: implemented, Go unit level), brief §S4/§E9 if anything was refined,
PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "svc/feedback: typed clocks, receipt v2, middleware boundaries, receipt log (P-M1.4)". No push.

Next prompt: P-M1.5.
```

## P-M1.5 — faultd

```text
GRAYBENCH TASK P-M1.5 — faultd: real resource faults inside svc, with an authenticated, unexposed admin API (tracker
M1.5; ai-workflow P08).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.4 is done.
Read first:
- architecture.md §10, §12;
- docs/final-package/07_EXPERIMENTAL_PROTOCOL.md §2;
- D-026 (approved intensities and ramp);
- brief §E5 (fault table), §S7 (T11);
- docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §5 (T11);
- internal/faultd/doc.go, internal/svc.

Build (internal/faultd; wired into cmd/svc in the service role only):
1. A Fault interface: Start(params, ramp, maxDuration) / Stop() / Status(). Stop is idempotent, and a stopped fault
   leaves the pod exactly healthy again. Every fault has a mandatory maximum duration (auto-stop) — a safety rule.
2. The faults (intensities from D-026; never hard-code other values):
   - F-CPU: k busy goroutines (within the pod's cgroup CPU limit; GOMAXPROCS follows the limit), ramped by adding
     goroutines;
   - F-POOL: acquire N connections from the pgx pool and hold each in an open transaction (BEGIN, then idle) until
     stop;
   - F-LOCK: every period P, hold exportMu for duty × P;
   - F-DEP: through the local Toxiproxy API (127.0.0.1:8474) add a latency toxic to proxy "dep" (direction and
     attributes per the Toxiproxy docs for the pinned version — verify and record); stop removes it;
   - F-CACHE: switch the read cache off and flush it; stop turns it back on (cold);
   - F-MEM: allocate and touch memory up to pct of the cgroup memory limit (read memory.max); never exceed it; stop
     frees the memory and calls debug.FreeOSMemory.
3. Admin API on 127.0.0.1:9091 ONLY (never the pod IP; never in any Service or HTTPRoute):
   - POST /v1/faults/{id}/start {params, ramp_ms, max_duration_ms}; POST /v1/faults/{id}/stop; GET /v1/faults;
   - bearer token compared in constant time, read from a mounted Secret file (graybench/faultd-token, created by
     tools/kind-up.sh with a random value and never written to the repo); 401 without it;
   - the runner reaches the API via kubectl port-forward (RBAC-controlled).
4. A NetworkPolicy denies all ingress to port 9091. Check whether kind's CNI enforces NetworkPolicy on this version:
   test it, record the result, and if it does not enforce, say so — localhost binding plus the token remain the
   controls.
5. Fault log: data-dir/<run_id>/faults-<POD_UID>.jsonl with {fault, phase: start|ramp_step|stop|auto_stop, params,
   t_pod_us, wall}.
6. A runner-side client stub: runner/graybench_runner/faults.py with start/stop/status via port-forward and the token.
   The full use is in P-M2.1.

Tests:
- unit, per fault: start/stop/ramp/idempotent stop/auto-stop, using fakes for the pool, Toxiproxy and memory;
- 401 without the token;
- the admin port not reachable on the pod IP (integration);
- F-MEM never exceeds its target.

Integration: tools/it/test_faults_smoke.sh runs each fault on one pod for 60 s at 300 req/s. Report per-class p99 under
the fault vs a paired no-fault run, as NUMBERS ONLY with no threshold. Label the data "smoke (not B0)"; it is not used
to choose intensities (those are already fixed in D-026). Every fault must start and stop cleanly, with log entries
present.

Commands: make check; make deploy-testbed; make it TEST=faults_smoke.

Acceptance (tracker M1.5): every fault starts, ramps and stops cleanly and is logged; an unauthenticated call is
refused; the port is not reachable from other pods; evidence K8S (the faults run, but this is not the B0 test).

Context sync: tracker M1.5, Appendix AT (AT-X04: partially — 401 verified; the NetworkPolicy result recorded),
VERSIONS.md, TESTBED.md, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "faultd: six real faults, admin API, token, NetworkPolicy, smoke IT (P-M1.5)". No push.

Next prompt: P-M2.1 (P-M2.2 may run in parallel).
```

---

# Phase M2 — Runner, analysis and Gate B0

## P-M2.1 — Runner core

```text
GRAYBENCH TASK P-M2.1 — Runner: spec, freeze, orchestrate, collect and report skeleton, plus a smoke experiment
(tracker M2.1; ai-workflow P10).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.5 is done.
Read first:
- architecture.md §3.3, §9;
- code-standards.md §4 (rules 5–8), §9;
- docs/final-package/07_EXPERIMENTAL_PROTOCOL.md §4, §8;
- sim/frozen/run3.py (the resumable pattern; read only);
- brief §E9, §F6, §R4;
- runner/graybench_runner/*, experiments/README.md, experiments/SEED_REGISTRY.md.

Build (Python; pure logic separated from I/O; mypy strict):
1. spec.py: the experiment.yaml schema (validated; unknown keys are errors):
     id, kind (smoke | realism | aa | calibration | validation | confirmatory | c0 | ha | other),
     prereg (path; required unless kind = smoke), classes (path),
     topology {gateways, envoy_replicas, svc_replicas, shares},
     arms {name: {manifests: dir | null, params: {}}},
     scenarios {name: {load: {phases}, faults: [{fault, pod_index | pod_index_seed, start_s, ramp_ms, duration_s,
       params_ref}]}},
     seeds {registry_block, list},
     run {warmup_s, measure_s, cooldown_s},
     order (rule),
     analysis {script, config}.
   Every seed listed must lie inside a registered SEED_REGISTRY block (checked).
2. freeze.py: graybench freeze <exp> writes FREEZE.json:
     git commit; dirty=false (required for realism, calibration, aa, validation, confirmatory, c0, ha);
     SHA-256 of prereg, experiment.yaml, the analysis script and config, classes.yaml (and its table hash), every
     rendered manifest of every arm, the image digests read from the cluster;
     tool versions; time.
   graybench run refuses to start when anything differs from FREEZE.json, except for kind=smoke.
3. orchestrate.py: graybench run <exp> [--dry-run] [--only scenario/arm/seed]. The plan is scenarios × arms × seeds in
   the declared order. It is resumable through raw/state.jsonl keyed by (scenario, arm, seed). Each run:
   a) baseline check;
   b) apply the arm (kubectl apply -f rendered manifests; wait for Accepted/Programmed and readiness, with timeouts);
   c) write run.json; set the svc run_id and feedback mode (svc config, then a rollout or reload as designed);
   d) start the loadgen Job with its spec;
   e) schedule the faults (faults.py, via port-forward), always stopping them in finally;
   f) wait for the end;
   g) collect the files from the data mount into raw/<run_id>/;
   h) roll back to baseline and verify it;
   i) append the state entry and the manifest.json entries (bytes, SHA-256).
   Failed runs are kept, with status and reason. Nothing is ever deleted.
   kubectl calls go through a wrapper (kube.py) with explicit timeouts (60 s) and up to 3 retries for reads only.
4. collect.py: per run, a basic pure summary (counts, p50/p99 per class, non-2xx, dropped). The full metrics come in
   P-M2.2. It also does the conversion to the B0 analysis CSV schema (experiments/b0-realism/prereg.md §8): run_id,
   arm, fault_type, seed, class, t_rel_s, latency_us, status, where t_rel_s is relative to the run's first send on the
   loadgen clock.
5. report.py: graybench report <exp> calls the experiment's analysis script and writes results/report.md. Every number
   comes from files.
6. seeds.py: graybench seeds check|allocate (allocation appends to SEED_REGISTRY.md only with --confirm).
7. experiments/smoke/: experiment.yaml (kind smoke) with 1 seed (allocated from a new block), 2 short scenarios
   (healthy; F-CPU on pod 0), arm baseline, 60 s runs.

Tests:
- spec validation;
- freeze detects a dirty tree and a changed file;
- the plan order is deterministic;
- resume after a simulated interruption (fake kube) does not rerun finished runs and keeps failed ones;
- faults are always stopped on exceptions;
- the CSV conversion.

Commands:
- make check;
- graybench run experiments/smoke --dry-run (paste the plan);
- graybench run experiments/smoke (real, about 5 minutes) — paste state.jsonl and the summary;
- graybench report experiments/smoke.

Acceptance (tracker M2.1): resumable runs; FREEZE refuses a dirty tree; baseline arm only; the smoke runs complete,
are collected and rolled back; evidence UNIT plus K8S.

Context sync: tracker M2.1, SEED_REGISTRY (the smoke block), PROJECT_FILE_INDEX, brief §R4/§E9 if refined, HANDOFF.

Commit locally: "runner: spec, freeze, orchestrate, collect, report, smoke (P-M2.1)". No push.

Next prompt: P-M2.2 (if not done), then P-M2.3a.
```

## P-M2.2 — Analysis and statistics port

```text
GRAYBENCH TASK P-M2.2 — Pure analysis and statistics with golden tests against the stored simulator results (tracker
M2.2; ai-workflow P11; 07 §7).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M0.2 is done.
Read first:
- architecture.md §9;
- docs/final-package/07 §6–§7;
- sim/frozen/analyze3.py, sim/frozen/analyze4.py;
- sim/gb5/stats5.py, sim/gb5/analyze5.py, sim/gb5/results/gate5_eval.json (structure);
- brief §E1, §E2.

Build (runner/graybench_runner; pure modules with no I/O, injected RNG):
1. stats.py:
   - paired log-ratio mean with a Student-t 95 % CI (df = n − 1, never 1.96), back-transformed to %;
   - two-sided p;
   - Holm–Bonferroni within a family;
   - one-sided non-inferiority t against +5 %;
   - paired bootstrap of worst-case regret (2 000 resamples, seeded) with percentile intervals;
   - Cohen's d_z;
   - the power/n formula of brief §E8.
   Port the logic of stats5.py and the analyze scripts faithfully: same formulas, same RNG usage, same resampling
   order, so that results reproduce exactly.
2. analysis.py — per-run metrics from per-request records (brief §E1):
   - np99_aff (window = arrival in the fault window; failures and timeouts at 3 × SLO);
   - good_aff, good_unaff, np99_unaff;
   - time-to-steer and time-to-restore (1 s bins on the loadgen clock; fair share = 1/R_k, or per declared shares);
   - false-exclusion episodes (picker audit vs faultd log; pod × class × 10 s);
   - probe load; added latency;
   - regret and worst-case regret tables.
   Inputs are typed records; no file reading.
3. Golden tests:
   a) from sim/frozen/results4/test4_by_seed.csv, recompute the fields of sim/frozen/results4/gate4_eval.json to
      ≤ 1e-9 (P11);
   b) from sim/gb5/results/conf.csv, recompute in gate5_eval.json at least: H3 worst-case regret c3cg2_pg = 1.096 and
      its interval [1.065, 1.202] (exact if the bootstrap is ported faithfully — report the exact digits); the
      Peak-EWMA 2.451 and LeastRequest 3.928 points; the H5 per-scenario upper bounds. If an interval differs, find out
      why (RNG order) before you conclude anything; never change the expected values;
   c) property test (hypothesis, or a 1 000-trial loop): the t-interval covers the true mean of synthetic normal paired
      data in ≥ 93 % of trials.

Commands: make check (paste the golden results).

Acceptance (tracker M2.2): reproduces the gate4_eval.json values to 1e-9 from test4_by_seed.csv; the gate5 headline
values reproduce; coverage ≥ 93 %; analysis.py is pure; evidence UNIT.

Context sync: tracker M2.2, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "runner: pure statistics and metrics with golden reproduction (P-M2.2)". No push.

Next prompt: P-M2.3a.
```

## P-M2.3a — Replay harness and slow-noise estimator (AT-R03/R04 tooling)

```text
GRAYBENCH TASK P-M2.3a — Build the tooling for AT-R03 (slow-noise sd) and AT-R04 (frozen-rule replay of false
accusations), and validate it on simulated streams with known noise (action plan P0-3; R-009).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M2.2 and P-M1.4 are done.
Read first:
- docs/refinement/GRAYBENCH_P0_P1_P2_ACTION_PLAN.md P0-3;
- docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §3 A-2 (derivation Var = σ²θ/(θ+τ));
- sim/audit6/est2.py, analyze_est2.py, PREREG_AUDIT6.md (how EST-2 drives the frozen estimator with receipt streams);
- sim/gb5/c3cg2.py (actions: fresh flags, bad_ticks = 2, guards);
- sim/frozen/gripsim2/estimators.py;
- brief §C1–§C3, §E5.

Build:
1. runner/graybench_runner/replay.py, exposed as "graybench replay". Inputs: receipt logs and loadgen logs of healthy
   runs, plus calibration parameters. Steps:
   - join the receipts to loadgen records by lid; order the events by the loadgen t_done_us (one clock);
   - compute residuals with the calibration (a_k, b_k, s²_k, α⁰_b) fitted by calibrate.py on CALIBRATION runs only
     (OLS of log svc time on log size, 3 rounds of 3-MAD trimming);
   - feed the events into the FROZEN estimator and the frozen accusation rule (z 1.645, ln 1.5, 2 fresh ticks, guards),
     importing the frozen modules read-only exactly as est2.py does — no reimplementation of the rule. If an adapter is
     needed, it lives in runner/graybench_runner/replay_adapter.py and is tested against est2's own outputs on est2's
     synthetic streams (identical counts on the same seeds);
   - output replay_false_accusations.csv (per cell: healthy cell-hours, accusations, rate) and a summary with a 95 %
     interval (the method stated in the file; Poisson exact for counts).
2. runner/graybench_runner/noise.py — AT-R03 estimator:
   - per cell, the time series of decayed means at ticks;
   - the empirical variance minus the i.i.d. prediction (s²_k/W averaged);
   - slow-noise sd = sqrt(max(0, excess));
   - aggregated per class and per pod, with bootstrap intervals over runs.
   Document the formula in the module docstring, with the derivation reference (report §3 A-2).
3. Validation on simulated streams (label every result SIM): generate synthetic healthy receipt streams with known OU
   noise (σ ∈ {0, 0.10, 0.15, 0.30}, θ ∈ {2 s, 5 s}), using est2's generator logic imported read-only or reproduced in a
   test helper with a citation. Show that:
   - noise.py recovers σ within its interval;
   - replay.py reproduces EST-2's per-condition false-accusation rates within their 95 % intervals (report §3 tables)
     on the same seeds.
   Use NEW seeds from a registered block for any new simulation.

Tests: the replay adapter's parity with est2; noise-estimator recovery; the join logic; deterministic outputs.

Commands: make check; graybench replay --selftest (runs the SIM validation; paste the table).

Acceptance: the tooling reproduces EST-2 behaviour on simulated streams (SIM) and is ready for B0 A/A data; no frozen
file is edited; evidence UNIT/SIM.

Context sync: tracker (an M2.3 sub-note), Appendix AT (AT-R03/R04 tooling ready; still NOT RUN on real data),
SEED_REGISTRY, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "runner: replay harness and slow-noise estimator, validated on SIM streams (P-M2.3a)". No push.

Next prompt: P-M2.3b.
```

## P-M2.3b — B0 pilot, final pre-registration and freeze

```text
GRAYBENCH TASK P-M2.3b — Measure R_B0 in a pilot (non-B0 seeds), fix the target pods, finalise PREREG-B0 and freeze it.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M2.1, P-M2.2 and P-M2.3a are done; the testbed is healthy (make it TEST=svc_healthy passes today).
Approval: the pilot runs the testbed. STOP at W2 for my "approve". The freeze in step 4 needs a second "approve".

Read first:
- experiments/b0-realism/{prereg.md (Revision 5), B0-CONFIG.json, FREEZE-B0-DRAFT.json};
- brief §E5, §F6;
- the D-026 decision row.

Do:
1. Pilot (seeds 90900–90909 only; registered as "B0 pilot"; never part of B0):
   - a baseline arm at a ladder of total rates (for example 100, 150, 200, 250, 300 req/s), 120 s each;
   - measure the mean svc-pod CPU utilisation (from the cgroup stats or metrics; record the method);
   - R_B0 = the rate whose baseline pod CPU is closest to 0.5, by the approved rule.
   Record the pilot data under experiments/b0-realism/pilot/ (manifest and summary; raw files git-ignored), labelled
   "pilot, not B0".
2. Target pods: draw a pod index per fault type with a recorded RNG seed (from the pilot block). Same index for all seeds
   of that fault type (approved draft §4).
3. Write experiments/b0-realism/experiment.yaml:
   - arms: baseline; fault arms (F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE, F-MEM-control); aa_a, aa_b; calibration;
   - seeds per D-026;
   - run timing per the W7 decision;
   - the order rule (baseline and fault runs of a seed back-to-back; fault order randomised with the seed);
   - svc feedback mode = log for all arms (the receipts are needed for AT-R03/R04, and harmless elsewhere).
   Fill B0-CONFIG.json (R_B0, target pods; no nulls left).
4. Final prereg: prereg.md Revision 6 = FINAL. Fill every remaining value; add the analysis plan for AT-R03/R04
   (P-M2.3a tools, calibration runs only for fitting); keep the frozen thresholds verbatim; the status line says FINAL.
   STOP for my "approve"; then:
     graybench freeze experiments/b0-realism   → FREEZE.json (FREEZE-B0-DRAFT.json stays as history)
   Record the freeze hash as a decision row (D-0NN "PREREG-B0 frozen") BEFORE any B0 run.

Verify: graybench run experiments/b0-realism --dry-run (paste the full plan and the run count/time estimate); the B0
analysis tests pass; make verify-frozen.

Acceptance: R_B0 and target pods recorded with their evidence; the prereg is FINAL and hashed; the plan is shown; no B0
seed has been used.

Context sync: SEED_REGISTRY (pilot block used), tracker (M2.3 in-progress), PROJECT_FILE_INDEX, HANDOFF ("next:
P-M2.3c, about N hours of runtime").

Commit locally: "exp: B0 pilot, final prereg, FREEZE (P-M2.3b)". No push.

Next prompt: P-M2.3c.
```

## P-M2.3c — Run Gate B0 and record the decision

```text
GRAYBENCH TASK P-M2.3c — Execute the frozen Gate B0 experiment, analyse it with the frozen scripts, and record the gate
outcome (tracker M2.3; G-B0; ai-workflow P12 and its amendment).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M2.3b is done; FREEZE.json is recorded in the decision log.
Approval: STOP at W2 with the run plan; start only after my "approve".

Read first: experiments/b0-realism/{prereg.md, experiment.yaml, FREEZE.json}; brief §E5, §G1; progress-tracker.md §4
(kill rules).

Do:
1. graybench run experiments/b0-realism. It refuses to start if anything differs from FREEZE. Monitor it.
   - If a run fails, keep it, record the reason, and continue only as the prereg says (§9/§10).
   - Any deviation from the prereg is recorded as a dated deviation entry (prereg §10) at the moment it happens.
2. When every planned run is done or accounted for:
   - collect into the B0 CSV;
   - python3 experiments/b0-realism/analyze_b0.py --config experiments/b0-realism/B0-CONFIG.json --requests <csv>
     --out results/b0_report.json (frozen script);
   - graybench replay on the calibration and A/A receipts for AT-R03/AT-R04;
   - graybench report experiments/b0-realism → results/report.md.
   Every number in the report is generated from files, and the report states its evidence level (RFAULT).
3. The report must contain:
   - per fault type: affected and other-class ratios with intervals and the class-specific verdict;
   - H1 (≥ 3 of 5);
   - A/A per class (CI includes 0?);
   - the B0 decision (PASS/FAIL);
   - AT-R03 and AT-R04 values with intervals and their PASS/FAIL against 0.10 and 0.02 (reported; they gate enforce
     mode);
   - F-MEM control results;
   - failed runs;
   - deviations;
   - environment (FREEZE hash).
4. Record:
   - a D-row "Gate B0 outcome", quoting the decision rule and the result;
   - tracker M2.3 status (done when the report exists — the outcome can be PASS or FAIL);
   - Appendix AT: AT-R01, AT-R02, AT-R03, AT-R04 with evidence;
   - the gate consequences:
     • FAIL → re-scope to a fault-characterisation study (RR-04) — write the consequence and STOP; ask me before any
       further plan change;
     • AT-R03 or AT-R04 FAIL → no enforce mode; P-PREREG6 becomes required before M8.2;
     • A/A FAIL → the prereg remedy (investigate noise; re-run under a dated addendum with new seeds).

Acceptance: the report is complete and every number is traceable; the gate outcome is recorded whatever it is; failed
runs are listed; evidence RFAULT.

Context sync: tracker, Appendix AT, CLAUDE.md §1 status line, README status, brief §0.4/§E5 note, PROJECT_FILE_INDEX
(results), HANDOFF.

Commit locally: "exp: Gate B0 results and decision (P-M2.3c)". The raw data stays git-ignored; the manifest is
committed. No push.

Next prompt: if AT-R03/R04 failed → P-PREREG6 (in parallel with M4/M5); otherwise P-M4.1 / P-M5.1.
```

## P-M3 — Gate A interview kit (people work, supported by the agent)

```text
GRAYBENCH TASK P-M3 — Prepare and run the Gate A customer-validity process (tracker M3; G-A). NEVER invent interviews,
quotes or participants.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first:
- progress-tracker.md §6 (the protocol and the 7 questions, verbatim);
- project-overview.md §3;
- docs/refinement/GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md §1–§2;
- docs/final-package/13_SERVICE_AND_PRODUCT_SCOPE.md.

Build in experiments/gate-a/ (no personal data in git):
1. README.md: the purpose, the pass rule (≥ 5 of 8 report a class-specific slowdown on a subset of pods in the last 12
   months that needed manual action, AND can name the endpoint family and the workaround), the timeline (months 1–3)
   and the consequence if it fails (drop product framing; the study continues).
2. recruiting.md: who qualifies (persona: platform/SRE of a multi-tenant B2B SaaS API on Kubernetes behind Envoy-based
   ingress with ≥ 2 replicas), channels, and an outreach message template (plain, honest, no product promises; it says
   this is student research).
3. consent.md: the consent text (notes only; recording only with explicit consent; anonymised IDs; the right to
   withdraw).
4. guide.md: the 7 questions from tracker §6 VERBATIM, the probes, the timing (30 minutes) and what not to ask (no
   leading questions about GrayBench).
5. notes/TEMPLATE.md: the anonymised ID (P01…P08), date, role category, company size band (no names), verbatim answers
   per question, and coding fields:
   - Q1/Q2: class-specific? yes/no/unclear;
   - manual action? yes/no;
   - can name the family? yes/no;
   - workaround named? yes/no.
6. tools: experiments/gate-a/tally.py reads notes/P*.md coding fields and prints the pass count with the rule applied.
   Its tests use a fixture folder clearly marked SYNTHETIC.
7. .gitignore: experiments/gate-a/private/ (the real contact list stays local only).

Process rules for later sessions:
- I (the human) run the interviews and paste or write the notes. The agent may help anonymise and code them, quoting
  only what I provided.
- Coding disagreements are listed, not resolved silently.

Acceptance: the kit exists; tally tested on synthetic fixtures; no real data invented.

Context sync: tracker M3 (in-progress until 8 interviews are done; then done with the result), PROJECT_FILE_INDEX,
HANDOFF. When the result is known: a D-row "Gate A outcome" and the consequence.

Commit locally: "exp: Gate A interview kit (P-M3)". No push.
```

---

# Phase M4 — Native baselines (the competitors)

## P-M4.1 — LeastRequest, outlier detection and BackendUtilization arms

```text
GRAYBENCH TASK P-M4.1 — Native Envoy Gateway arms with verified field names, applied and rolled back by the runner
(tracker M4.1; ai-workflow P13; R-015).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M2.1 is done.
Read first:
- architecture.md §11;
- docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §9 (BackendUtilization row) and §11 (strongest competitors);
- action plan P1-8;
- R-015;
- deploy/EG_V1_9_4_DOC_CHECK.md;
- brief §E3.

Do:
1. Before writing YAML, open the EG v1.9 API reference (versioned) and record in deploy/EG_V1_9_4_DOC_CHECK.md the exact
   fields for:
   - BackendTrafficPolicy loadBalancer types (LeastRequest, BackendUtilization);
   - the BackendUtilization settings (metricNamesForComputingUtilization, blackoutPeriod, weightUpdatePeriod,
     weightExpirationPeriod, errorUtilizationPenaltyPercent, keepResponseHeaders — whichever exist in v1.9);
   - passive health checks / outlier detection (consecutive 5xx and related fields).
2. Arms (rendered from classes.yaml by the runner, one policy per class HTTPRoute):
   - deploy/arms/lor/ — LeastRequest, explicit;
   - deploy/arms/outlier/ — LeastRequest plus passive outlier detection; the frozen tuned value is
     consecutive-5xx = 5 (tuned5.json: envoy_od 5); record the remaining fields as defaults;
   - deploy/arms/orca_inflight/ and deploy/arms/orca_svc/ — BackendUtilization with named metric
     named_metrics.<class>_util, one per ORCA metric variant (the emitter is in P-M4.2). The tuning settings are left
     for M10 (equal budget ≤ 3).
   Every object is labelled app.kubernetes.io/managed-by=graybench and carries arm=<name>.
3. runner/graybench_runner/arms.py, CLI "graybench arms list|render|apply|rollback|validate":
   - apply waits for Accepted/Programmed and checks the Envoy config dump (egctl or the admin endpoint) shows the
     expected LB policy;
   - rollback removes only this arm's objects and verifies baseline;
   - validate = a schema check plus a dry-run apply on the server.

Tests:
- render golden files;
- the apply/rollback logic with fake kube;
- integration tools/it/test_arms_native.sh: each arm applies and rolls back cleanly 5 times in a row, with policy
  status Accepted and the config dump confirming the LB type;
- under F-CPU on one pod with lor and outlier, report per-class p99 (numbers only; no claims).

Commands: make check; make it TEST=arms_native.

Acceptance (tracker M4.1): the policies are Accepted/Programmed, and 5 clean apply/rollback cycles per arm. Request
share changes for ORCA are verified in P-M4.2. Evidence K8S.

Context sync: tracker M4.1, EG doc check, PROJECT_FILE_INDEX, brief §E3 (verified field names), HANDOFF.

Commit locally: "deploy: native arms lor, outlier, orca (P-M4.1)". No push.

Next prompt: P-M4.2.
```

## P-M4.2 — Per-class ORCA emitter in svc

```text
GRAYBENCH TASK P-M4.2 — Per-request ORCA load reports from svc, in two metric variants (tracker M4.2; ai-workflow P14;
R-015).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M4.1 is done.
Read first: architecture.md §11; report §9 (BackendUtilization); the Envoy ORCA documentation for the pinned Envoy
version (find it; record the URL and date); brief §E3.

Do:
1. Verify and record the ORCA per-request report header name and the TEXT (or JSON/binary) format accepted by the pinned
   Envoy, and whether EG strips it from client responses (keepResponseHeaders). Write the findings, with URLs, into
   deploy/EG_V1_9_4_DOC_CHECK.md.
2. internal/svc: an ORCA emitter, active only when --orca=inflight|svc (default off). It reports named_metrics.<class>_util
   as either:
   - inflight: the class's admitted-and-unfinished requests on this pod ÷ C;
   - svc: the class EWMA of svc_us ÷ its calibrated healthy mean (from TESTBED.md calibration; same evidence family as
     C3-CG2's receipts — R-015).
   Clamp the values to [0, configured max]. No emitter overhead when off.
3. The arms in deploy/arms/orca_* set the svc flag through the runner (svc config per arm), so baseline runs never emit
   ORCA.

Tests: unit tests for the format (golden strings) and the value computation.
Integration tools/it/test_orca_weights.sh: with orca_inflight, F-CPU on one pod, show from the Envoy admin stats or
config dump that that pod's weight (or its share of search) moves. Paste the numbers.

Commands: make check; make it TEST=orca_weights.

Acceptance (tracker M4.2): the format is verified against the pinned docs; weights are observed to move; evidence K8S.

Context sync: tracker M4.2, EG doc check, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "svc: ORCA emitter (inflight, svc variants) (P-M4.2)". No push.

Next prompt: P-M4.3.
```

## P-M4.3 — Per-class Peak-EWMA (contrib) or the P3 decision

```text
GRAYBENCH TASK P-M4.3 — Run the strongest simulated competitor, per-class Peak-EWMA, on the pinned stack; otherwise
prepare the documented P3 standalone-Envoy fallback for ALL arms (tracker M4.3; ai-workflow P15; R-015).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M4.1 is done.
Approval: if the outcome requires moving all arms to P3, that is a decision — STOP and ask.
Read first:
- architecture.md §11 (Peak-EWMA bullet);
- report §9 (the Peak-EWMA row);
- the Envoy Peak-EWMA contrib docs (pinned version; record the URL);
- EG v1.9 EnvoyProxy (image override) and EnvoyPatchPolicy docs;
- tuned5.json (Peak-EWMA τ = 30 s);
- brief §E3, §F2. EnvoyPatchPolicy is rejected only for the P2 picker integration; it is allowed here for a testbed-only
  competitor arm.

Do:
1. Check, on the pinned versions:
   a) whether EnvoyProxy can run the matching Envoy contrib distroless image (the same Envoy version; pinned digest);
   b) whether the contrib Peak-EWMA LB policy plus its companion filter can be installed per class cluster (for example
      via EnvoyPatchPolicy), with the config dump showing it active.
2. If both hold: build deploy/arms/peakewma_cls/ (per class; the decay parameter equals the frozen τ 30 s as the
   starting point; tuning ≤ 3 settings happens in M10). Integration test: under F-CPU on one pod the arm steers search
   away (report shares). Note in VERSIONS.md that the contrib image is testbed-only (AT-X05).
3. If either fails: write the evidence (exact errors and doc references) and propose a D-row: "per-class Peak-EWMA not
   possible on EG v1.9.4 → all arms run on P3 standalone Envoy <version> for the real study (R-015)". Do not build P3
   yet; P-M5.1 covers P3 for the picker. Draft deploy/p3/README.md describing the work it implies.

Commands: make check; make it TEST=arm_peakewma (if built).

Acceptance (tracker M4.3): the arm runs end to end, or a decision entry explains the P3 consequence; evidence K8S or
SRC.

Context sync: tracker M4.3, VERSIONS.md, EG doc check, the decision log (if P3), brief §E3, HANDOFF.

Commit locally: "deploy: per-class Peak-EWMA arm (or P3 decision) (P-M4.3)". No push.

Next prompt: P-M5.1 (if not started).
```

---

# Phase M5 — Gate C0: integration, fail-open, spoofing, overhead

## P-M5.1 — Picker stub and integration spike (P2 first, then P1)

```text
GRAYBENCH TASK P-M5.1 — Minimal picker (a random allow-listed endpoint) behind Envoy Gateway ext_proc, with Endpoint
Override (P2) and, if supported, InferencePool (P1). This is the integration spike (tracker M5.1; ai-workflow P16 and
its amendment; R-002, R-003, R-014).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.3 is done (svc echoes the pod). This prompt may run before B0 finishes.
Read first:
- architecture.md §7 and amendments A6–A8;
- docs/final-package/06 §2, §9;
- report §5 (T1, T2, T13, T14) and §9 (all rows and the P2 checklist);
- action plan P0-1, P0-2;
- deploy/EG_V1_9_4_DOC_CHECK.md;
- brief §S5, §S6, §E6;
- internal/picker/doc.go, cmd/picker.

Build:
1. The ext_proc protos: pin github.com/envoyproxy/go-control-plane to the version matching Envoy distroless-v1.39.6
   (record the mapping and the evidence in VERSIONS.md), plus grpc.
2. internal/picker (I/O allowed), used by cmd/picker:
   - a gRPC ExternalProcessor server;
   - on request_headers: derive the class from method + path (internal/classes). Unknown class ⇒ return no header;
   - choose a uniformly random endpoint from the allow-list (seeded RNG, I10) and set x-gateway-destination-endpoint
     to "ip:port";
   - a 5 ms budget wrapper: any error, panic (recovered at the handler boundary), budget overrun or empty allow-list ⇒
     return an empty mutation (fail-open) and increment graybench_failopen_total{reason};
   - allow-list: a client-go informer on EndpointSlices of Service graybench/svc, Ready endpoints only, staleness gauge;
     stale > 30 s ⇒ fail-open with reason allowlist_stale;
   - RBAC: get/list/watch on EndpointSlices and Services in namespace graybench only;
   - its own Deployment in graybench-system, 1 replica for now (HA comes in M7.5);
   - a test-only flag --inject-delay-ms (for AT-I03) that is impossible to enable in the product profile (a build tag or
     a profile check);
   - a gateway id per ext_proc connection = peer address. Verify that Envoy opens one gRPC stream per HTTP request and
     reuses connections; record what you observe.
3. P2 arm deploy/arms/c3cg_pergw/ (stub mode). Field names verified on the v1.9 API reference:
   - EnvoyExtensionPolicy per class HTTPRoute: ext_proc to the picker Service; failOpen: true; messageTimeout: 10ms;
     processingMode.request: {} (request headers only, for now);
   - BackendTrafficPolicy Endpoint Override reading the header x-gateway-destination-endpoint, with fallback LB
     LeastRequest;
   - the ClientTrafficPolicy early removal list (it already exists from P-M1.3: verify it covers the override header).
4. P1 (only if EG v1.9.4 supports the InferencePool and the Endpoint Picker contract): build deploy/arms/c3cg_p1/ with
   failureMode FailOpen and, if allowed, a metadata source. Otherwise record "P1 not supported on EG v1.9.4" with
   evidence.
5. Integration tests in tools/it/, each runnable alone:
   - test_picker_echo.sh (AT-I01): 10 000 requests; the share where the svc echo (x-graybench-pod → IP via the
     EndpointSlice) equals the picked endpoint (from a picker decision log keyed by rid_hash) is ≥ 99.9 %;
   - test_config_dump.sh (AT-I07): the Envoy config dump contains failure_mode_allow: true, the configured timeout and
     the processing mode;
   - test_header_order.sh (AT-I09): with the picker in a debug mode that records the headers it RECEIVES (test only;
     values hashed), forged x-gateway-destination-endpoint and x-graybench-* headers are absent from the ext_proc
     request message and from the upstream request (svc logs the received header names in test mode).

Commands: make check; make images; make it TEST=picker_echo; make it TEST=config_dump; make it TEST=header_order.

Acceptance (tracker M5.1): endpoint echo match ≥ 99.9 % of 10 000 on at least P2; the config defaults are overridden;
header order verified; the paths tried and their outcomes recorded; evidence PROXY plus K8S.

Context sync:
- tracker M5.1;
- Appendix AT (AT-I01, AT-I07, AT-I09 results — still pending the full C0 run in P-M5.3);
- VERSIONS.md, EG doc check;
- a D-row for each finding that differs from the documents;
- PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "picker: ext_proc stub, allow-list, fail-safe; P2 arm; C0 spike ITs (P-M5.1)". No push.

Next prompt: P-M5.2.
```

## P-M5.2 — Receipt transport, binding and leak-freedom

```text
GRAYBENCH TASK P-M5.2 — Decide and implement the receipt transport (in-band, out-of-band with nonce, or shadowMode),
with receipt binding and zero leaks (tracker M5.2; action plan P1-4, P1-5, P1-6; R-006, R-008).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M5.1 and P-M1.4 are done.
Approval: the transport choice is a decision. STOP with the measured comparison and wait for my approval.
Read first:
- action plan P1-4, P1-5, P1-6;
- report §5 (T4, T8, T9, T13, T14), §9 (the lateResponseHeaders, response-headers and flags rows);
- architecture.md §5.2 and amendment A4;
- brief §S4.

Do:
1. Measure, on the testbed, each candidate:
   (a) in-band: processingMode.response: {} (response headers); the picker reads x-graybench-feedback and removes it
       through a header mutation. Find out whether a header still reaches the client when the picker is killed or slow
       during the response phase, and whether lateResponseHeaders (or another EG mechanism) removes it AFTER ext_proc
       on v1.9.4;
   (b) out-of-band: in the request phase the picker sets a random nonce header (x-graybench-nonce — add it to the
       early-removal list); svc echoes the nonce in a receipt sent over gRPC to the picker (svc --feedback=oob); receipts
       without an outstanding nonce are dropped; per-pod limit ≤ dispatched + 10 %;
   (c) ext_proc shadowMode for receipts, plus a separate removal mechanism, if v1.9.4 has one.
   For each: leaks across picker states (healthy / killed / slow beyond messageTimeout), added p50/p99/p99.9 latency
   at 1 000 req/s per gateway, receipt acceptance rate, and implementation complexity.
2. Record AT-I10: are Envoy response flags (UT, UR/UC, UF) and the served host (selected_host_key or an equivalent
   attribute) available to the picker on this path? Show the evidence (attributes in the ext_proc messages).
   - If the flags are unavailable ⇒ censoring OFF (R-006).
   - If the served host is unavailable ⇒ fallback-served receipts are dropped (R-008).
3. STOP: present the comparison table and the recommendation (0 leaks is mandatory; then the lowest latency).
4. After approval, implement the chosen transport in internal/picker (receipt ingestion through
   internal/feedback.Parse — a minimal version now; the full validation is P-M6.1) and in internal/svc.
   - Binding:
     • in-band: by the gRPC stream of that request;
     • out-of-band: by nonce only;
     • never x-request-id.
   - Duplicate rid floods cannot misattribute.
   Write a D-row "receipt transport" with the measured evidence.

Tests:
- unit tests for nonce issuing, expiry and flood limits (AT-U14, AT-U15 at unit level);
- integration tools/it/test_leak.sh (AT-I05: 0 feedback headers at clients in all three picker states);
- tools/it/test_binding.sh (AT-I06: fallback receipts rejected, or attributed to the Envoy-reported host).

Commands: make check; make it TEST=leak; make it TEST=binding.

Acceptance (tracker M5.2): a decision-log entry with measured evidence; AT-I05 = 0 leaks; AT-I06 behaviour as designed;
AT-I10 recorded; evidence PROXY.

Context sync: tracker M5.2, Appendix AT (I05, I06, I10), brief §S4 (the chosen transport), the svc feedback modes in
TESTBED.md, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "picker/svc: receipt transport <choice>, binding, leak tests (P-M5.2)". No push.

Next prompt: P-M5.3.
```

## P-M5.3 — Gate C0

```text
GRAYBENCH TASK P-M5.3 — Pre-register, freeze and run the full Gate C0 suite AT-I01…I11 in three picker states, select
the path, and record the gate outcome (tracker M5.3; G-C0; R-013, R-014).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M5.2 is done.
Approval: STOP after writing the prereg (before the freeze), and again before starting the runs.
Read first:
- the acceptance-test rows AT-I01…I11 (Appendix AT);
- architecture.md §7 and amendment A6;
- 00 §1 (C3);
- progress-tracker.md §4 (the G-C0 rule);
- R-013, R-014;
- brief §E6, §G1.

Do:
1. experiments/c0/:
   - prereg.md: the purpose; the pass criteria copied verbatim from the matrix; the picker states (healthy; killed —
     kill the pod mid-run; slow — --inject-delay-ms=50 beyond messageTimeout); load (1 000 req/s per gateway for
     AT-I08, 2 gateways, the D-026 mix); seeds (a new registered block); counts per test; the path-selection rule (all
     pass → the lowest added latency, tie-break P2); the consequences (fail → P3, no deployability claims); the record
     of which class-aware native fallback the path can use while the picker is down (D-020, C5);
   - experiment.yaml;
   - analysis script (pure functions in runner/; tested).
   STOP for approval, then: graybench freeze experiments/c0, and a D-row "PREREG-C0 frozen".
2. Run every suite on each candidate path that passed P-M5.1 (P2, and P1 if supported), each in the three states:
   - AT-I01 dispatch accuracy;
   - AT-I02 kill → 0 added non-2xx;
   - AT-I03 slow → added p99 ≤ messageTimeout + 1 ms, 0 non-2xx;
   - AT-I04 1 000 forged override headers per state → 0 forged dispatches;
   - AT-I05 leaks;
   - AT-I06 binding;
   - AT-I07 config;
   - AT-I08 added latency (shadow vs baseline, same seed) p99 ≤ 2 ms and p99.9 ≤ 5 ms;
   - AT-I09 header order;
   - AT-I10 flags/host recorded;
   - AT-I11 a forged class header changes nothing.
3. graybench report experiments/c0 → results/report.md. It contains a table per path × test × state, the measured
   numbers, PASS/FAIL, the selected path, and the proposed messageTimeout value for FREEZE-R (from the latency data).
4. Record:
   - a D-row "Gate C0 outcome", with the selected path or the P3 consequence;
   - the tracker (M5.1–M5.3 rows; the G-C0 line);
   - Appendix AT I01–I11 with evidence.
   If it fails: write the consequence and STOP; ask me before any re-plan.

Acceptance: the C0 report is complete and the gate outcome recorded; evidence PROXY plus K8S.

Context sync: tracker, Appendix AT, CLAUDE.md §1 status, README status, brief §S6 (the selected path, messageTimeout
candidate), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "exp: Gate C0 prereg, results, path selection (P-M5.3)". No push.

Next prompt: P-M6.0 (and P-PREREG6 if the noise gate failed at B0).
```

## P-PREREG6 — Conditional: only if AT-R03 or AT-R04 failed at B0

```text
GRAYBENCH TASK P-PREREG6 — Pre-registered simulation study of the noise-robust candidates, run ONLY because the B0
noise gate failed (action plan P1-10, P1-2, P2-2; R-009, R-010, R-011).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: the B0 report shows AT-R03 or AT-R04 FAIL (quote it). If neither failed, STOP: this prompt must not run.
Approval: the prereg must be approved and stamped before ANY run.
Read first:
- action plan P1-10, P1-2, P2-2;
- report §3 (A-2, A-5, A-9);
- sim/audit6/PREREG_AUDIT6*.md, est2b.py, aud1.py;
- the B0 results (slow-noise sd per class/pod, θ estimates);
- brief §F3, §F6.

Do:
1. sim/gripsim3/ — a NEW simulator version. It imports or subclasses sim/frozen and sim/gb5 read-only; it never edits
   them. It adds:
   - per-cell and per-pod OU noise calibrated from the B0 A/A measurements (record the calibration);
   - a spoofed-wait pod.
   FREEZE3 and PREREG5 stay untouched (make verify-frozen).
2. sim/prereg6/PREREG6.md, written and SHA-256-stamped BEFORE any run. It contains:
   - the candidates:
     • γ-based class attribution + a slower pod-level rule (α_b significant for ≥ 10 s) + a variance floor from A/A;
     • cand_probe_hot (budgeted probes under util_high);
     • (optional) the epoch-age warm-up threshold;
   - hypotheses with the acceptance thresholds from P1-10:
     • ≤ 0.02 false accusations per healthy cell-hour under calibrated noise;
     • single-cell 2× detection within 60 s at 1 receipt/s ≥ 0.9;
     • whole-pod 2× detection within 60 s ≥ 0.9;
     • PREREG5 primary scenarios non-inferior (+5 %);
     • for cand_probe_hot: non-inferiority +5 % on np99 and a restore-time improvement;
   - seeds from 80000+ (dev / validation / confirmatory sub-blocks registered first);
   - adoption only on validation seeds and before PREREG-R.
3. After approval and the stamp: dev → validation → freeze → confirmatory, exactly like PREREG5. The runner is
   resumable; failed runs are kept.
4. Report (SIM, every number by script). If a candidate passes, propose a decision "C3-CG3" (new SUT version) with all
   the consequences: new golden vectors; the Go core changes; the PREREG-R implications. STOP for my decision.
   If none passes by G-P (month 12), the G-P rule applies (stop C3-CG development on safety grounds; the study continues
   with native and Prequal-style arms).

Acceptance: the prereg is stamped before runs; the report is complete; nothing frozen changed; evidence SIM.

Context sync: SEED_REGISTRY, tracker (the PREREG6 row), the decision log, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "sim: PREREG6 gripsim3 study (P-PREREG6)". No push.
```

---

# Phase M6 — Go core of C3-CG2.1 (pure, golden parity)

## P-M6.0 — Calibration on real data and EST-1 on real receipts (exploratory)

```text
GRAYBENCH TASK P-M6.0 — Calibrate the residual model from real healthy runs and repeat EST-1 on real receipt streams
(roadmap month 6; exploratory; 12 §3 ML stop rule).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M2.3c is done (B0 calibration and A/A receipts exist).
Read first:
- docs/final-package/15 (month 6 row);
- 05_MATHEMATICAL_MODEL.md §6 (the detectability boundary);
- 12_AI_ML_DECISION.md §3;
- sim/gb5/estbench.py (EST-1);
- runner calibrate/replay modules;
- brief §C2.

Do:
1. Fit the residual model on the B0 calibration runs ONLY: a_k, b_k (OLS of log svc time on log size, 3 rounds of
   3-MAD trimming), s²_k, α⁰_b. Report the fit quality per class: residual QQ summary; the residual structure against
   size and time-of-run.
2. ML stop rule (12 §3): decide whether the real service times are strongly non-log-linear in gateway-visible features
   AND whether that would cost ≥ 10 % np99 in validation. This prompt can only estimate the first part; state the
   conclusion and its evidence. If both parts look likely, STOP and tell me (a pre-declared ML check would follow; it is
   not planned).
3. EST-1 on real streams: replay healthy real receipts with injected synthetic slowdowns (2×, 3×, 8× multipliers applied
   to selected cells offline — label this SEMI-SYNTHETIC) to estimate the detection probability within 60 s against the
   per-cell receipt rate. Compare with the detectability boundary f_min(λ) ≈ 1.5·exp(z·s_k/√(λτ)) of 05 §6, computed
   from the formula with the REAL s_k. Note: the table in 05 §6 prints 2.31 at 0.5 receipts/s, but the formula gives
   ≈ 2.25 (1.5·exp(1.645·0.35/√2)). Use the formula and report the difference; do not edit 05. Use new registered
   seeds for the injection draws.
4. Write experiments/m6-calibration/report.md: exploratory, never confirmatory; every number by script.

Acceptance: the calibration parameters are stored (results/calibration.json, with hashes) for the picker config of M7;
the report exists; the ML-stop-rule conclusion is stated; evidence RFAULT (exploratory) / semi-synthetic labelled.

Context sync: tracker (an M6 note), SEED_REGISTRY, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "exp: real calibration and EST-1 on real receipts (P-M6.0)". No push.

Next prompt: P-M6.1.
```

## P-M6.1 — Feedback codec, validation, censoring classes, fuzzing (pure)

```text
GRAYBENCH TASK P-M6.1 — internal/feedback: the full receipt parser and validator with reason codes, v1+v2, size caps,
censoring classification, typed-clock enforcement and fuzzing (tracker M6.1; ai-workflow P18; AT-U09, AT-U10, AT-U12;
P1-11, P2-1).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M1.4 and P-M5.2 are done.
Read first:
- brief §S4 (the full contract);
- architecture.md §5.2 and amendments A2–A4;
- 06 §4;
- code-standards.md §4 and its amendment;
- the AT-U09, U10, U12, U14 rows;
- internal/feedback/*.

Build (pure; no I/O, no clock reads, no logging):
1. Parse(raw string, ctx ValidateCtx) (Receipt, Reason).
   - ValidateCtx carries: the derived class; the dispatched pod; the last seen epoch per pod and the last acnt per
     (pod, epoch); C; and whether the served host is known.
   - Reasons, matching the graybench_receipts_total{result} labels: accepted | parse | pod_mismatch | stale_epoch |
     implausible | rate_limited | no_nonce, plus finer internal codes (missing_field, non_integer, negative,
     svc_too_large, class_mismatch, unknown_version, inf_too_large, acnt_decreasing, too_long, too_many_unknown_keys),
     each mapped to one metric label.
   - Rules exactly as in brief §S4, with the size cap of 512 B and > 8 unknown keys rejected.
   - v=1 accepted (flagged: no share/occupancy update); v=2 as specified.
2. Censor classification: ClassifyOutcome(flags EnvoyFlags, available bool) → CensorUpstream | NotCensored | Disabled.
   UT, UR/UC and UF are censored; DC and other downstream outcomes are not; available=false ⇒ Disabled (R-006).
3. PlausibleService is already present (P-M1.4); add property tests: monotone in l; never below s; δ floor.
4. The AT-U09 enforcement test exists or is improved: an AST scan in a test fails on any conversion between
   PodDurUs/PodMonoUs and PickerDurUs/PickerMonoMs/LoadgenMonoUs outside PlausibleService.

Tests:
- a table test per rule (every reason reachable);
- the censoring table (AT-U12);
- the round-trip property;
- fuzz: go test ./internal/feedback -run=^$ -fuzz=FuzzParse -fuzztime=10m (AT-U10: 0 crashes; also check allocations
  per parse ≤ 4 KB with testing.AllocsPerRun/benchmem);
- a seed corpus committed in testdata/fuzz.

Commands: go test ./internal/feedback -race -count=1; the fuzz command above (paste its last lines); make check.

Acceptance (tracker M6.1): never panics; every rejection reason covered; AT-U09, U10 and U12 pass at unit level;
evidence UNIT.

Context sync: tracker M6.1, Appendix AT (U09, U10, U12 → PASSED UNIT with date), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "core: receipt parser/validator, censoring classes, fuzz (P-M6.1)". No push.

Next prompt: P-M6.2.
```

## P-M6.2 — Cells, inference and the share estimator (golden parity)

```text
GRAYBENCH TASK P-M6.2 — internal/c3cg (pure): decayed cell statistics, residuals, weighted medians, the two-way robust
backbone, shrinkage, posterior variance, the share estimator with the C3-CG2.1 re-base; golden parity on the inference
vectors (tracker M6.2; ai-workflow P19 and its amendment; AT-U01 partial; AT-U02).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M0.3 (vectors) and P-M6.1 are done.
Read first:
- brief §C (all of it);
- 04 §2–§4;
- 05;
- sim/gb5/c3cg2.py (on_finish, publish, observe, on_tick, the share code, reset_pod);
- sim/audit6/c3cg2_1_candidate.py;
- sim/frozen/gripsim2/estimators.py;
- sim/golden/{DESIGN.md, SCHEMA.md, vectors/};
- code-standards.md §4.1–§4.3.

Rules:
- Pure: time is passed in (PickerMonoMs); randomness comes through an injected interface; float64 throughout; no
  globals; no logging (functions return reason codes).
- Port the reference arithmetic exactly, in the same operation order where floating-point results depend on it.
- Where 04 prose and the code differ, follow the code and record the difference in internal/c3cg/REFERENCE_NOTES.md.

Build:
- Params, with the frozen values from brief §C1 as constants. A test asserts every constant equals the value in
  sim/gb5/prereg5_config.py and the reference defaults (parse them or hard-code them with a citation comment).
- Cells: W, M, last update, fresh flag; Decay(now); Add(r, now).
- Residual(svcMs, sizeX, calib, class, pod): clip to [−1.2, 2.5] with the 0.5 ms floor.
- WeightedMedian, with the reference's exact tie rules.
- Backbone (β_k, α_b; W ≥ 3 cells, weights min(W, 10), ≥ 3 cells else 0); Shrink (μ, V).
- ShareEstimator per gateway×pod: o, own, snapshots, EWMA 0.3, Δacnt ≥ 8, floor 0.02; ResetPod re-bases the snapshots
  (C3-CG2.1); uint64 modular deltas; a decreasing acnt within an epoch is rejected.
- Calibration struct (a_k, b_k, s²_k, α⁰_b), loaded by the caller (not by this package).

Tests:
- golden parity on every inference vector: μ, V, W, β, α, lb, ub, share estimates per tick, |Δ| ≤ 1e-9; the failure
  output prints a readable diff (vector, event index, field, expected, got);
- unit tests: medians with ties and sparse cells; decay; clip;
- AT-U02: after a counter reset the snapshot is ≤ the counter within one receipt, and updates resume within 8
  admissions;
- a benchmark of the tick at R = 30, K = 20.

Commands: make golden (now runs the Go parity tests); go test ./internal/c3cg -race -count=1; make check.

Acceptance (tracker M6.2): golden parity on the inference vectors; AT-U02 passes (Go); evidence UNIT.

Context sync: tracker M6.2, Appendix AT (U01 partial, U02 Go PASSED), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "core: cells, inference, share estimator with golden parity (P-M6.2)". No push.

Next prompt: P-M6.3.
```

## P-M6.3 — Attribution, state machine, guards and cap release

```text
GRAYBENCH TASK P-M6.3 — internal/c3cg: per-class attribution, the FULL/EXCLUDED/STAGE machine with every guard, the I6
fresh-evidence rule, the epoch reset and the cap release under churn, with reason codes (tracker M6.3; ai-workflow P20
and its amendment; AT-U03, U06, U07, U08; R-005).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M6.2 is done.
Read first:
- brief §C3, §F4;
- 04 §4 on_tick;
- sim/gb5/c3cg2.py (actions; the fresh flags; bad_ticks);
- action plan P0-4;
- the AT-U03, U06, U07, U08 rows.

Build (pure):
1. Attribution per class: peer = median_b μ; lb and ub with z = 1.645; accused_k.
2. util_high input: computed from the occupancy (pod-reported in-flight) and the model term exactly as the reference
   does. Port the reference's EWMA constants; never invent them.
3. The state machine with all transitions and dwell times (brief §C3), and per-cell counters (bad, good, time in state,
   fresh receipts since STAGE). Every transition returns a reason code and the evidence snapshot (μ, V, lb, ub, W, guard
   values) for the audit log.
4. Guards use R_k(now) = the allow-listed Ready pods for the class route, passed in by the caller (R-005).
5. Cap release (P0-4): after every allow-list event and every tick, while excluded_k > ⌊R_k/2⌋, move EXCLUDED → STAGE,
   smallest lb first; reason cap_release. Removed pods drop their cells; new pods start FULL.
6. Epoch reset: any state → FULL, cells cleared (I8).

Tests:
- golden parity on the state vectors (exact states, transitions and reasons);
- property tests (pgregory.net/rapid):
  • AT-U03: ≥ 10 000 random interleavings of accusations, ticks and allow-list adds/removes — after EVERY event,
    excluded_k ≤ ⌊R_k/2⌋ and candidates ≥ ⌈R_k/2⌉;
  • I4: never exclude while util_high;
  • I5: never exclude when accused ≥ ⌈R/2⌉;
  • I6 / AT-U07: ticks without new evidence never exclude (regression for CAPS defect #2);
  • AT-U06: R = 2 never excludes; R = 3 excludes at most one;
  • AT-U08: an EXCLUDED cell with 120 s and no receipts stays EXCLUDED.

Commands: go test ./internal/c3cg -race -count=1 -rapid.checks=10000; make golden; make check.

Acceptance (tracker M6.3): golden parity; the property tests for I3–I6 pass; evidence UNIT.

Context sync: tracker M6.3, Appendix AT (U03, U06, U07, U08 → PASSED UNIT), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "core: attribution, state machine, guards, cap release (P-M6.3)". No push.

Next prompt: P-M6.4.
```

## P-M6.4 — Probes, scoring, candidates, censoring and plausibility (decision parity)

```text
GRAYBENCH TASK P-M6.4 — internal/c3cg: the probe budget and tokens, util_high blocking, candidate selection with the
STAGE probability, ψ scoring with share-aware outstanding (x = 1), seeded tie-breaks, censored evidence and the
plausibility bound; exact decision parity; a worked-example test; the latency benchmark (tracker M6.4; ai-workflow P21
and its amendment; AT-U01, AT-U13, AT-U17; I7, I11).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M6.3 is done.
Read first:
- brief §C1, §C2;
- 04 §4 (on_request, maybe_probe);
- sim/gb5/c3cg2.py (route, pred_rank, update_tokens, mirror_targets);
- sim/gobench/core_test.go and latency_test.go (the earlier benchmark arithmetic — for comparison only, it is not the
  reference);
- the AT-U13, U17 rows.

Build (pure):
- Candidates(k, allowList, states, rng): FULL ∪ STAGE with probability 0.25 (an RNG draw per STAGE pod, in the
  reference order); empty ⇒ all allow-listed.
- Score: ŝ_b, Ô_b, ψ_b exactly as in brief §C2 (x = 1); argmin with the seeded tie-break as in the reference.
- Probe tokens: 3 % of arrivals to non-FULL cells ∝ V, cap 3. Fleet bucket: refill 0.015·C·R·Δt, cap 1 slot-second;
  cost max(0.01, ŝ/1000) slot-seconds. No tokens while util_high (AT-U17, frozen behaviour). A probe is only for
  idempotent classes and for EXCLUDED/STAGE cells.
- Censored evidence (+2.5), driven by the P-M6.1 classification.
- The plausibility bound via feedback.PlausibleService (I11).
- A Decide() API returning (chosen pod | none, reason, ψ per candidate, probe target or none). The picker wraps it.

Tests:
- exact golden parity on decisions (chosen pod, probe targets) with the recorded RNG draws replayed (AT-U01 complete);
- property I7: probe slot-seconds over any rolling 10 s ≤ 1.5 % of C·R·10 (+ 1 slot-second);
- a worked-example test, derived from the PYTHON REFERENCE (not from architecture §6.8, which is v1 and cubic): build a
  small case (3 pods, 2 classes, 2 gateways with unequal shares, one class fault), run it through the reference to get
  the numbers, and hand-check each arithmetic step in comments;
- AT-U13: a benchmark of Decide() at R = 30, K = 20, reporting p50/p99/p99.9 per call (target p99 ≤ 2 µs, measured on
  this machine; report it, do not tune the frozen logic to hit it).

Commands: make golden; go test ./internal/c3cg -race -count=1; go test -run=^$ -bench=Decide -benchmem ./internal/c3cg;
make check.

Acceptance (tracker M6.4): decision parity exact; I7 property holds; worked example passes; AT-U13 measured; evidence
UNIT.

Context sync: tracker M6.4, Appendix AT (U01 PASSED UNIT; U13 measured; U17), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "core: probes, scoring, decisions with exact parity (P-M6.4)". No push.

Next prompt: P-M6.5.
```

## P-M6.5 — Golden suite in CI

```text
GRAYBENCH TASK P-M6.5 — make golden in make check and CI; drift fails with a readable diff; prove it with a deliberate
perturbation (tracker M6.5; ai-workflow P22).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M6.4 is done.
Do:
1. make golden:
   - regenerate the vectors from sim (in .venv) into a temp dir;
   - byte-compare them with sim/golden/vectors;
   - run go test ./internal/c3cg -run Golden.
   On any drift, print the vector, event and field.
2. CI runs make golden (it is part of make check).
3. Perturbation proof: on a throwaway branch, change one constant (for example z = 1.645 → 1.6449) and show the failing
   output; then delete the branch. Do not commit the perturbation.

Acceptance (tracker M6.5): make golden is green; the perturbation fails as expected (output pasted).

Context sync: tracker M6.5, the Appendix AT summary, HANDOFF.

Commit locally: "ci: golden parity gate (P-M6.5)". No push.

Next prompt: P-M7.1.
```

---

# Phase M7 — Picker service

## P-M7.1 — ext_proc server with the C3-CG2.1 core

```text
GRAYBENCH TASK P-M7.1 — Replace the random stub with C3-CG2.1 decisions: receipt ingestion on the chosen transport, the
allow-list, the 5 ms fail-safe, the class-table hash check and feedback removal (tracker M7.1 and its amendment;
ai-workflow P23; AT-U03, U04, U05; R-022).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M6.5 and the Gate C0 outcome (path selected) are done.
Read first:
- brief §S4, §S5, §S6, §F4;
- 06 §3, §6;
- architecture.md §13 and amendment A8;
- action plan P2-4;
- the Gate C0 report;
- internal/picker (the stub);
- internal/c3cg;
- the M6.0 calibration (results/calibration.json).

Build (internal/picker; the pure core stays untouched):
1. A state holder per picker process:
   - per-gateway load state, keyed by the Envoy peer address;
   - the shared evidence table: c3cg Cells and states;
   - the calibration (loaded from a ConfigMap file with its hash);
   - a ticker every 500 ms on the picker monotonic clock (PickerMonoMs), injected into the core.
   Concurrency is explicit (a mutex or sharding); the decision path never blocks on the tick for more than the budget —
   measure it.
2. The request phase:
   - class from method + path;
   - Decide() from internal/c3cg;
   - set the destination header (or none);
   - record what is needed to bind the response (the stream, or the nonce from P-M5.2).
3. The response or receipt phase:
   - feedback.Parse with the ValidateCtx;
   - PlausibleService using the picker-observed L, from request headers to response headers on the picker clock;
   - censoring per the C0 finding on flag availability;
   - publish the evidence;
   - remove x-graybench-feedback if in-band.
4. The fail-safe wrapper:
   - any error, panic, budget overrun, unknown route, empty candidate set, allow-list stale > 30 s or degraded mode ⇒ no
     header;
   - graybench_failopen_total{reason} incremented.
   GrayBench never returns a non-2xx itself.
5. Class-table hash: compare the hash annotated on the HTTPRoutes (read-only watch) with the picker's own table. A
   mismatch ⇒ force shadow mode and expose graybench_class_table_hash_info (R-022).
6. Allow-list churn: on every EndpointSlice change, call the core's allow-list event (cap release, cell drop, new pods
   FULL) using R_k(now).

Tests:
- unit, with a fake ext_proc stream: request → decision → response → evidence; every fail-open reason;
- AT-U04 (property: never outside the allow-list);
- AT-U05 (client headers never change the decision: the same request with or without forged headers ⇒ identical
  decision);
- AT-U03 at the service level (churn sequence through the informer fake);
- kind integration tools/it/test_picker_c3cg_basic.sh: I1, I2 and I9 hold under load. Also a single-cell F-CPU fault
  with enforce allowed ONLY IF the enforce gate has passed — otherwise run in shadow mode and report the would-be
  decisions.

Commands: make check; make images; make it TEST=picker_c3cg_basic.

Acceptance (tracker M7.1): the I1, I2 and I9 integration tests pass; AT-U03 passes; the decision latency histogram is
exported; evidence K8S.

Context sync: tracker M7.1, Appendix AT (U03, U04, U05), PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "picker: C3-CG2.1 service, fail-safe, class hash, churn (P-M7.1)". No push.

Next prompt: P-M7.2.
```

## P-M7.2 — Modes, hot reload, canary, audit

```text
GRAYBENCH TASK P-M7.2 — Modes baseline/shadow/canary(p)/enforce, hot-reloaded from a ConfigMap and audited; the
"graybench mode" CLI; the receipt flood and censoring checks (tracker M7.2; ai-workflow P24; AT-U12, U14, U15 at service
level; AT-U10 in CI).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.1 is done.
Read first: architecture.md §7.1; brief §S5; ui-context.md §2 (the console never changes modes; the CLI does);
runner/graybench_runner.

Build:
1. Picker config in a ConfigMap: mode, canary_pct, scope, budget_ms, the calibration reference and the class-table hash.
   - Validated (unknown keys ⇒ reject the new config and keep the old one).
   - Hot reload is atomic at the next decision.
   - Every change writes an audit record: time, old → new, actor (a ConfigMap annotation set by the CLI), and the
     config hash.
2. Modes:
   - baseline: the runner removes the ext_proc policy; the picker sees no traffic;
   - shadow: decide and log {rid_hash, would_pick, state_hash}; return no header;
   - canary(p): the header only when hash(rid) mod 100 < p — the hash function is documented and stable, and rid is
     Envoy's generated request ID;
   - enforce.
3. CLI "graybench mode baseline|shadow|canary N|enforce":
   - patches the ConfigMap and annotates the actor;
   - for baseline, also performs the rollback order (mode first, then restore the Service backendRef / remove the
     policies);
   - waits for confirmation from /v1/state;
   - prints the elapsed time.
   Enforce is REFUSED unless one of these holds:
   (a) the enforce-gate record exists (brief §E7): the CLI checks the decision log for the enforce-gate D-row;
   (b) the runner is executing a test of the STAMPED M8 safety protocol that requires enforce (the run's
       experiment.yaml references the protocol hash) AND the noise gate (AT-R03/R04, R-009) has passed. Enforce is
       then limited to that run and reverted at its end.
4. If the out-of-band transport was chosen: the nonce table, flood limit and duplicate-rid tests at the service level
   (AT-U14, AT-U15). Measure CPU at 10× receipts without a nonce (≤ +10 %).
5. Add the 10-minute fuzz to a nightly CI job (AT-U10). It runs only when I push; it is documented, not executed now.

Tests: unit per mode; canary distribution (p = 10 ⇒ 10 % ± 1 % over 100 000 IDs); invalid config rejected; audit
records written. Kind integration tools/it/test_picker_modes.sh: a mode switch takes effect within one config push
(measure the seconds); audit entries present.

Commands: make check; make it TEST=picker_modes.

Acceptance (tracker M7.2): the switch is observed within one push; audit records written; the enforce guard works;
evidence K8S.

Context sync: tracker M7.2, Appendix AT, PROJECT_FILE_INDEX, the brief §R4 CLI list, HANDOFF.

Commit locally: "picker/runner: modes, hot reload, audit, graybench mode (P-M7.2)". No push.

Next prompt: P-M7.3.
```

## P-M7.3 — State scopes, the evidence exchange between replicas, GC

```text
GRAYBENCH TASK P-M7.3 — State scopes perGateway/shared, the idempotent gRPC evidence exchange between picker replicas,
and gateway-state GC (tracker M7.3 and its amendment; ai-workflow P24; P1-12; P2-6; AT-U11, AT-U16; I12).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.2 is done.
Read first: 06 §5; architecture.md §8 and amendment A9; action plan P1-12, P2-6; brief §S5; sim/gb5/c3cg2.py (the Hub
"bus" evidence; xdelay).

Build:
1. Scopes:
   - perGateway (default): per-stream load state plus the shared evidence table;
   - shared (research arm only): one load view across all streams, matching c3cg2_sh in the reference.
   The choice is a config value; the shared scope is refused in product profile defaults (D-018).
2. Evidence exchange (only when replicas > 1):
   - a gRPC service between picker replicas (peer discovery via a headless Service);
   - every tick, send {replica_id, seq, cells[(pod_uid, epoch, class, ΔW, ΔM, n_fresh)]} of LOCAL contributions since
     the last message;
   - the receiver applies it at its own receive time (no cross-host timestamps), drops duplicate or older seq per peer,
     and drops entries whose epoch is older than the current one for that pod;
   - a peer silent for more than 2 s ⇒ local evidence only for that peer's share, with
     graybench_exchange_last_message_age_seconds{peer};
   - never blocks routing (I12).
   Record any deviation from the reference's instantaneous "bus" in REFERENCE_NOTES.md; the expected delay bias is
   ≤ 12 % weight at 0.5 s per P1-12.
3. GC: gateway load state is dropped 60 s after its last stream ends (AT-U16).

Tests:
- AT-U11 property (rapid): any interleaving, duplication, reordering or dropping of exchange messages gives totals equal
  to in-order delivery (within float tolerance), or drops — never double counts;
- AT-U16 unit;
- the scope behaviour against golden vectors for the shared scope, if vectors exist (otherwise generate a few from
  c3cg2_sh in sim/golden with a new seed block);
- kind tools/it/test_picker_scopes.sh: 2 Envoy replicas, 2 picker replicas, per-gateway state separation visible in
  /v1/state; exchange ages under 1 s; killing one replica's exchange ⇒ the age grows and routing continues.

Commands: make check; make golden; make it TEST=picker_scopes.

Acceptance (tracker M7.3): unit plus kind tests pass; AT-U11 and AT-U16 pass; evidence K8S.

Context sync: tracker M7.3, Appendix AT, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "picker: scopes, evidence exchange, GC (P-M7.3)". No push.

Next prompt: P-M7.4.
```

## P-M7.4 — Observability, state API, logs

```text
GRAYBENCH TASK P-M7.4 — Export exactly the metric catalog; decision trace; audit log; read-only /v1/state and
/v1/decisions with JSON Schemas; log hygiene (tracker M7.4; ai-workflow P25; R-021; AT-O01, AT-X02; P2-3).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.3 is done.
Read first: report §8 (the catalog — authoritative); code-standards.md §6 and its amendment; ui-context.md §7 and its
amendment; brief §S8.

Build:
1. Prometheus metrics: EXACTLY the catalog in brief §S8 / report §8, with units, labels and age gauges. A test
   enumerates the registry and fails on any metric not in the catalog, and on any catalog metric that is missing.
2. Decision trace (JSONL, a rotating file in the run-data dir): 1 % sample plus every fail-open plus every state change.
   Format:
     {picker_mono_ns, rid_hash, gateway, class, candidates[(pod, psi, state)], chosen, reason}
   rid_hash = HMAC-SHA-256 with a per-run key, truncated. Never a query string, header or client IP.
3. Audit log (JSONL, append-only): one line per transition, cap_release and mode change, with μ, V, lb, ub, nbad, nex,
   R_k, util_high, guard values, reason and config hash.
4. A read-only HTTP API on a separate port (not routed by any HTTPRoute; ClusterIP only):
   GET /v1/state → {generated_at, source, mode, scope, gateways[], cells[] (pod, class, W, mu, lb, ub, state, since_s,
     last_receipt_age_s), guards{}, probes{}, counters{}, class_table_hash, share_estimates[], exchange_ages[]};
   GET /v1/decisions?since=<cursor>
   JSON Schemas in console/api/schemas/{state,decisions}.schema.json, with a test validating real responses against
   them.
5. Logs: slog JSON, ≤ 100 lines/s per component (a rate limiter with a dropped-count field); fields component,
   experiment_id, run_id, rid_hash.

Tests:
- the catalog test (AT-O01, picker side);
- schema tests;
- the rate limiter;
- a log scan test (AT-X02) runs the picker under load in kind and greps every log and trace for query strings, auth or
  cookie headers, and IP-like client addresses (allowing only pod/endpoint IPs in decision fields, by design). It reports
  0 findings.

Commands: make check; make it TEST=picker_observability.

Acceptance (tracker M7.4): schemas committed; rate limits enforced; AT-O01 (picker side) and AT-X02 pass; evidence K8S.

Context sync: tracker M7.4, Appendix AT, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "picker: metric catalog, traces, audit, state API (P-M7.4)". No push.

Next prompt: P-M7.5.
```

## P-M7.5 — HA packaging and the product profile

```text
GRAYBENCH TASK P-M7.5 — Picker HA (2 replicas, PDB, spread, readiness), the Helm product profile, least privilege and
image provenance (C5; P0-5 packaging; AT-X01, AT-X05; uninstall).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.4 is done.
Read first: 00 §1 (C5); action plan P0-5, P2-7; code-standards.md §7, §10; report §5 (T11, T12, T17, T18); brief §S5,
§S7.

Build:
1. Helm profile "product" (deploy/helm/graybench):
   - picker Deployment, replicas 2, topologySpreadConstraints across nodes, PDB minAvailable 1 and maxUnavailable 0;
   - readiness = allow-list synced and class hash OK;
   - resources set; a distroless/static non-root image with read-only rootfs, pinned by digest; no egress except the
     API server and the peers (NetworkPolicy);
   - RBAC: get/list/watch on EndpointSlices and Services in the target namespace, read on HTTPRoutes (for the hash);
     nothing else;
   - EG objects (EnvoyExtensionPolicy, BackendTrafficPolicy Endpoint Override, ClientTrafficPolicy early removal) for
     the selected path, labelled managed-by=graybench.
   The product profile must NOT render svc, faultd, loadgen, depstub, Postgres, Toxiproxy or the runner. A helm template
   test asserts that.
2. Uninstall: helm uninstall removes only managed-by=graybench objects. A test proves no customer object is touched
   (create a decoy unlabelled object).
3. AT-X01: a kubectl auth can-i matrix script (tools/it/test_rbac_matrix.sh) — the picker can do only what is listed.
4. AT-X05: a script that lists every image in both profiles and fails on any image not pinned by digest, and on the
   contrib Envoy image appearing in the product profile.
5. AT-X03 in CI: govulncheck, pip-audit, npm audit (when web exists). High or critical findings must be fixed or
   documented with an exception in VERSIONS.md.

Commands: make check; helm lint; helm template (both profiles); make it TEST=rbac_matrix; make it TEST=uninstall_clean.

Acceptance: the product profile is correct and minimal; RBAC matrix PASS; all images pinned; uninstall clean; evidence
K8S.

Context sync: Appendix AT (X01, X03, X05), VERSIONS.md, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "deploy: picker HA, product profile, RBAC, provenance (P-M7.5)". No push.

Next prompt: P-M8.0.
```

---

# Phase M8 — Picker on the testbed (shadow → canary → enforce) and Gate G-P

## P-M8.0 — The M8 safety protocol and enforce prerequisites

```text
GRAYBENCH TASK P-M8.0 — Write and stamp the M8 safety protocol (AT-K01 thresholds and all M8 tests) BEFORE any enforce
run, and check the enforce prerequisites (R-009, R-012; action plan P0-5; brief §E7).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.5 is done.
Approval: STOP before stamping.
Read first: action plan P0-3, P0-5 and the M8 exit row; acceptance rows AT-K01…K06, R05…R09; the B0 report (AT-R03/R04);
brief §E7.

Do:
1. experiments/m8-safety/protocol.md. It contains:
   - every M8 test with procedure and pass criterion; for AT-K01, the proposed thresholds (0 GrayBench non-2xx;
     fail-open ≤ 2 % in the 60 s after the kill; affected-class np99 ≤ +10 % vs no kill; streams back ≤ 2 s; 10 paired
     runs);
   - seeds (a new registered block);
   - a rule that the thresholds are never weakened afterwards.
   Stamp it: SHA-256 in a D-row "M8 safety protocol stamped", BEFORE any enforce run.
2. Enforce prerequisites check (write the result into the protocol's status section):
   - AT-R03 and AT-R04 PASS at B0 (otherwise PREREG6 must have produced an adopted candidate — quote the decision;
     otherwise enforce is blocked);
   - AT-K01 and AT-K02 are still to run, in P-M8.5 — enforce runs in P-M8.2 wait for them.
   The "graybench mode enforce" guard (P-M7.2) reads this record.

Acceptance: the protocol is stamped and recorded; the prerequisites are clearly stated as met or blocked.

Context sync: SEED_REGISTRY, the decision log, HANDOFF.

Commit locally: "exp: M8 safety protocol stamped (P-M8.0)". No push.

Next prompt: P-M8.1.
```

## P-M8.1 — Shadow runs on all scenarios

```text
GRAYBENCH TASK P-M8.1 — The picker in shadow mode on all real scenarios (validation seeds only): agreement and
would-be false actions (tracker M8.1; ai-workflow P26).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M8.0 is done.
Approval: STOP with the experiment spec before running.
Read first: architecture.md §7.1 (the limits of shadow evaluation); brief §E1, §E4; the B0 results; the runner docs.

Do:
1. experiments/validation-shadow/experiment.yaml (kind validation; validation seeds from a new registered block; not
   confirmatory). Scenarios:
   - healthy;
   - the five class faults;
   - the negative controls (fleet-wide CPU, class-wide dependency, 3-of-5 majority);
   - restart;
   - gateway shares 55/25/15/5;
   - one-gateway.
   Arm: baseline routing plus the picker in shadow mode.
2. Run, collect and analyse (exploratory):
   - would-be exclusions vs the faultd ground truth: would-be time-to-steer, would-be false exclusions (episodes), and
     agreement with an oracle "faulted cell";
   - fail-open counts; decision latency.
   Note in the report that shadow decisions cannot be evaluated counterfactually for pods that were not chosen.

Acceptance (tracker M8.1): the agreement and false-action report is generated by script; evidence RFAULT (exploratory).

Context sync: tracker M8.1, SEED_REGISTRY, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "exp: shadow-mode validation report (P-M8.1)". No push.

Next prompt: P-M8.3, P-M8.4 and P-M8.5 (safety first), then P-M8.2.
```

## P-M8.2 — Canary 10 % → enforce (only after the enforce gate)

```text
GRAYBENCH TASK P-M8.2 — Canary 10 %, then enforce, on validation seeds, with the safety outcomes recorded (tracker M8.2;
ai-workflow P26; brief §E7).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite (all must be true; quote the records):
- AT-R03 and AT-R04 PASS (or an adopted PREREG6 candidate);
- AT-K01 and AT-K02 PASS (P-M8.5);
- the M8 safety protocol is stamped (P-M8.0).
Otherwise STOP: enforce is not allowed.
Approval: STOP before the first enforce run.

Do:
1. experiments/validation-enforce: canary 10 % then enforce, on all P-M8.1 scenarios, ≥ 10 runs per scenario
   (validation seeds; a new registered block). Arms:
   - LeastRequest (EG default);
   - the C3-CG2.1 picker per-gateway (2 replicas).
2. Collect the safety outcomes for every run:
   - non-2xx attributable to GrayBench (must be 0);
   - I3 at every tick (from the audit log);
   - probe load;
   - fail-open;
   - false exclusions in the controls.
   Also the exploratory effect vs LeastRequest on np99_aff, with intervals (input to G-P).

Acceptance (tracker M8.2): no safety violation in 10 runs per scenario; the report is generated by script; evidence
RFAULT (validation, not confirmatory).

Context sync: tracker M8.2, Appendix AT, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "exp: canary and enforce validation runs (P-M8.2)". No push.

Next prompt: P-M8.6, then P-GP.
```

## P-M8.3 — Probe path

```text
GRAYBENCH TASK P-M8.3 — Implement the probe path (Envoy request mirroring if available on the selected path, otherwise
direct synthetic probes from the picker to pod IPs) and measure the probe load (tracker M8.3; AT-R09; I7).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.5 is done.
Read first: architecture.md §6.5 (the probe text — v1 wording; probes are only for EXCLUDED/STAGE cells per 04/C3-CG2);
04 §4 maybe_probe; brief §C1 (budget); classes.yaml probe templates.

Do:
1. Check whether request mirroring to a CHOSEN pod is possible on the selected integration path (an EG HTTPRoute mirror
   filter targets a backend, not a pod; record what is and isn't possible, with doc links).
2. If it is not possible: the picker sends direct synthetic probes from the class probe template (idempotent classes
   only) to pod_ip:port, with a short deadline (the class SLO). The response is discarded; the latency is measured on
   the picker clock with a picker-side receipt-like observation (record the semantics: L only, no pod svc_us unless svc
   returns a receipt for probes). Probes carry a header that svc uses to exclude them from client metrics (an
   early-removed name, so clients cannot set it).
3. Fleet budget accounting is exactly the core's (slot-seconds); export graybench_probe_ratio.
4. Integration: under F-CPU on one pod with enforce (or canary, per the gate status), measure the probe load in every run
   (AT-R09: ≤ 1.5 % + 1 slot-second) and show the restoration through STAGE using probe evidence.

Acceptance (tracker M8.3): probe load ≤ 1.5 % of slot-seconds, measured; evidence RFAULT.

Context sync: tracker M8.3, Appendix AT (R09), brief §S5 (the probe path), HANDOFF.

Commit locally: "picker: probe path and budget measurement (P-M8.3)". No push.
```

## P-M8.4 — Rollback and uninstall

```text
GRAYBENCH TASK P-M8.4 — Rollback to baseline in ≤ 5 s and a clean uninstall, measured (tracker M8.4; AT-K05).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do:
1. tools/it/test_rollback.sh. With the picker in enforce (or canary) under load, run "graybench mode baseline" and
   measure the time until 100 % of requests are routed without the picker header. Method: the svc echo plus the decision
   log; or ext_proc call counts dropping to 0. Repeat 10×; report median and max. The target is ≤ 5 s (AT-K05).
2. tools/it/test_uninstall_clean.sh: helm uninstall after rollback; no managed-by=graybench objects remain; the decoy
   customer object is untouched; traffic stays 2xx throughout.

Acceptance (tracker M8.4): 100 % baseline routing ≤ 5 s; uninstall leaves no GrayBench objects; evidence K8S.

Context sync: tracker M8.4, Appendix AT (K05), HANDOFF.

Commit locally: "test: rollback and uninstall measurements (P-M8.4)". No push.
```

## P-M8.5 — Chaos, spoofing, HA, churn, cold start, negative controls, lying pods

```text
GRAYBENCH TASK P-M8.5 — Run the stamped M8 safety suite: AT-K01…K06 and AT-R05…R08, one commit per test group (tracker
M8.5; action plan P0-4, P0-5, P1-3, P2-2).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M8.0 (protocol stamped), P-M8.3 and P-M8.4 are done.
Read first: experiments/m8-safety/protocol.md (it is binding); the acceptance rows; brief §E7.

Do (each group: script → run → report section → commit).
- Enforce is allowed only inside these tests where the stamped protocol requires it, and only if the noise gate
  (AT-R03/R04) has passed or a PREREG6 candidate has been adopted (R-009).
- If the noise gate failed:
  • run the tests that do not need enforce (shadow/canary-free variants of K03, K04, K06, R05, R07);
  • mark the enforce-dependent ones (K01, K02, R06, R08) BLOCKED with the reason.
- Enforce exposure beyond the test windows is not allowed until P-M8.2's prerequisites pass.
1. AT-K01 HA kill: 2 picker replicas; kill one during a class fault; 10 paired runs (kill vs no-kill); the protocol
   thresholds.
2. AT-K02 rolling update of the svc Deployment during a class fault: I3 at every tick (audit), 0 non-2xx.
3. AT-K03 restart one Envoy pod during a class fault: 0 GrayBench non-2xx; exclusion state intact.
4. AT-K04 block the API server for the picker (NetworkPolicy, or scale the API proxy if needed — document the method):
   fail open within 30 s, recover on resync.
5. AT-K06 class-table mismatch (annotate a route with a different hash): the picker enters shadow mode.
6. AT-R05 cold restart: restart a healthy pod 20 times under load; it is FULL for all classes within 60 s in ≥ 95 %.
   If not, record it (a PREREG6 warm-up candidate may follow; nothing changes before data).
7. AT-R06: restore ≤ 30 s after the fault ends (target; report the distribution).
8. AT-R07 negative controls (class-wide dependency, fleet-wide CPU, 3-of-5 majority): 0 exclusions.
9. AT-R08 lying pod: (a) a "fast lies" svc test flag reports low svc_us ⇒ the plausibility bound restores the exclusion;
   (b) a "wait lies" flag ⇒ traffic still moves away (ψ) or the class is excluded. These test flags exist only in the
   testbed profile.

Acceptance (tracker M8.5): all invariants hold; every result is reported against the stamped protocol; failures are
reported as failures (never re-run until a pass without a recorded reason); evidence RFAULT/K8S.

Context sync: tracker M8.5, Appendix AT (K01–K06, R05–R08), the decision log (the enforce-gate status), HANDOFF.

Commit locally: one commit per group, "test: <group> (P-M8.5)". No push.
```

## P-M8.6 — Censoring on vs off

```text
GRAYBENCH TASK P-M8.6 — Measure the effect of censoring (timeouts as evidence) on vs off, paired, with intervals (tracker
M8.6). Only if C0 showed the response flags are available; otherwise record "not applicable: censoring disabled
(R-006)".

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do: paired validation runs (new seed block) on the fault scenarios where timeouts occur (for example F-DEP with a high
latency, F-POOL), arms picker-censor-on vs picker-censor-off; the effect on np99_aff and the time-to-steer, with a
Student-t CI (df = n − 1). Exploratory report.

Acceptance (tracker M8.6): the measured effect with a CI, or a documented non-applicability.

Context sync: tracker M8.6, SEED_REGISTRY, HANDOFF.
```

## P-GP — Gate G-P (month 12)

```text
GRAYBENCH TASK P-GP — Evaluate Gate G-P with the pre-declared rule and record the outcome (progress-tracker.md §4;
action plan milestone G-P).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first: progress-tracker.md §4 and amendments; brief §G1; the M8.2 and M8.5 reports; the B0 noise-gate results;
PREREG6 (if any).

Do:
1. Evaluate:
   (a) safety held in M8.2/M8.5 (quote every AT result);
   (b) validation (exploratory) shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest (state exactly how this
       is computed from the M8.2 data — the aggregate across fault scenarios as pre-declared; if the declaration is
       ambiguous, STOP and ask me before computing);
   (c) P0-3 (the noise gate) and P0-5 (HA) passed before any enforce run.
2. Record a D-row "Gate G-P outcome".
   - PASS → continue to M9/M10.
   - FAIL → stop C3-CG2 development; the study continues with the native and Prequal-style arms (rewrite the plan
     section in HANDOFF; ask me before changing documents).
3. Update CLAUDE.md §1, README and HANDOFF.

Acceptance: the outcome is recorded with evidence; no threshold reinterpreted.
```

---

# Phase M9–M11 — Comparator, pre-registration, confirmatory study

## P-M9 — Prequal-style comparator

```text
GRAYBENCH TASK P-M9 — internal/prequal (pure), svc GET /probe, and the picker strategy switch; parity with the
simulator's approximation. Labelled "approximation of Prequal (NSDI'24)" everywhere (tracker M9; ai-workflow P28).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M7.x are done.
Read first: architecture.md §11 (the Prequal bullet); sim/frozen/gripsim2/policies.py (class Prequal); tuned5.json
(q 0.5); brief §E3.

Do:
1. internal/prequal (pure): the hot-cold lexicographic rule over the probed requests-in-flight (RIF) and the
   RIF-conditioned latency, as in the reference. The tuned value q = 0.5 is the starting point (tuning happens in M10).
2. svc GET /probe → {inflight, recent_latency_ms} (testbed profile only).
3. Picker: a strategy switch (c3cg | prequal) in the config. An asynchronous probe pool for Prequal, with its own budget
   and metrics.
4. Golden vectors from the frozen Prequal reference (a new generator in sim/golden/prequal, new seeds) and parity tests.
5. Kind integration test prequal_basic.

Acceptance: parity plus integration; the label is present in code, config and reports; evidence UNIT/K8S.
```

## P-APP2 — Second application (optional; roadmap 15, months 13–14)

```text
GRAYBENCH TASK P-APP2 — OPTIONAL. Only if I decide at G-P to add a second service (for example Java/Spring Boot) with
the same four families and a receipt middleware (15 months 13–14). STOP first with a scope and effort estimate and a
decision draft; do nothing until I approve.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

If approved:
- a separate component folder decided in the D-row (for example apps/svc-java/, recorded as a layout amendment);
- the same classes.yaml and receipt v2 contract (a cross-language golden receipt test);
- its own B0-style realism check (a new prereg, new seeds);
- no change to the C3-CG2.1 core.
```

## P-M10.1 — Validation tuning (equal budget)

```text
GRAYBENCH TASK P-M10.1 — Tune every arm on validation seeds only, with an equal budget (≤ 3 settings each, the same
runs), and publish the tuning log (tracker M10.1; R-015).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Approval: STOP with the grid (arm → parameter → 3 values, first = tie-break preference) and the seeds before running.
Read first: sim/gb5/prereg5_config.py (the GRID and TIE_TOL pattern); 07 §5; R-015; brief §E3.

Do:
- arms: LeastRequest (no tuning); outlier (consecutive 5xx {5, 3, 10}); ORCA inflight and svc (for example
  blackoutPeriod {1 s, 3 s, 10 s}, or the parameter you justify); per-class Peak-EWMA (τ {10 s, 3 s, 30 s} → map to
  the real config field); C3-CG2.1 (no new tuning of frozen constants — the queue exponent stays 1; nothing to tune);
  Prequal-style (q {0.5, 0.34, 0.75});
- the selection rule: the best validation objective (mean log np99 over the PRIMARY-like scenarios), tie tolerance 1 %
  ⇒ the earlier-listed setting;
- experiments/validation-tuning (new registered validation seeds); report plus results/tuned_real.json.

Acceptance (tracker M10.1): the tuning log covers every arm with an equal budget; no confirmatory seeds used.
```

## P-M10.2 — PREREG-R and FREEZE-R

```text
GRAYBENCH TASK P-M10.2 — Write and stamp PREREG-R and FREEZE-R before any confirmatory run (tracker M10.2;
ai-workflow P29; R-016; D-020; brief §E8).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Approval: STOP after the draft prereg; stamp only after my "approve".
Read first:
- docs/final-package/15 (H-R1…H-R7), 07 §7–§9;
- sim/gb5/PREREG5.md (as the structural model);
- report §11;
- action plan P1-8, P1-9;
- the C0 report (messageTimeout);
- the B0 A/A data (sd_d);
- the M10.1 tuning results;
- brief §E2–§E4, §E8.

Do:
1. experiments/confirmatory/prereg.md:
   - hypotheses H-R2…H-R7 with exact statistics, families and Holm;
   - arms (§E3, tuned values from M10.1);
   - scenarios (§E4, including the D-020 losses and the negative controls);
   - seeds: n = max(10, n_power) capped at 30, with the calculation shown from the A/A sd_d (the power command:
     graybench power --aa <path>), and a new seed block;
   - the run order; the failure policy;
   - the messageTimeout fixed from the C0 data;
   - the analysis script path and hash;
   - the sealed-results rule;
   - the decision rules for G-B2, including the negative-result rule (brief §E8);
   - deviations policy.
2. After approval:
   - graybench freeze experiments/confirmatory → FREEZE.json (git commit, image digests, manifests, params, prereg and
     analysis hashes);
   - a D-row "PREREG-R stamped <hash>" BEFORE any run.

Acceptance (tracker M10.2): the prereg hash is recorded in the decision log before any confirmatory run.
```

## P-M11.1 — Confirmatory runs

```text
GRAYBENCH TASK P-M11.1 — Run the frozen confirmatory study. Results stay sealed until all runs finish (tracker M11.1;
ai-workflow P30).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Approval: STOP before starting.

Do:
- graybench run experiments/confirmatory. It refuses if FREEZE differs.
- While runs are incomplete, never compute or print outcome metrics. Monitoring shows only progress, failures and the
  health of the infrastructure (the runner enforces this for kind=confirmatory).
- Failed runs: keep them, with the reason; follow the prereg's failure policy exactly.
- Raw logs are archived with manifests; the archive location is recorded.

Acceptance (tracker M11.1): 0 unexplained failed runs; all raw logs archived with manifests.
```

## P-M11.2 — Analysis, simulator validity (H6), Gate G-B2

```text
GRAYBENCH TASK P-M11.2 — Unseal, analyse with the frozen script, compute simulator validity, write the report (every
number by script), and record G-B2 whatever the outcome (tracker M11.2, M11.3; G-B2; R-019).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Approval: STOP before recording the G-B2 decision.

Do:
1. graybench report experiments/confirmatory (frozen analysis), covering:
   - every hypothesis with statistics, intervals, Holm-adjusted p and verdicts;
   - worst-case regret with bootstrap intervals;
   - secondary metrics;
   - failed runs;
   - deviations.
2. H-R6 simulator validity: map each real scenario to its simulator analogue (07 §2 table), and compute the Spearman ρ
   of arm ranks per regime. ρ < 0.7 in ≥ 3 regimes ⇒ the simulator claims are withdrawn (state it).
3. G-B2:
   - decision (month 17) and analysis complete (month 18);
   - PASS → C3-CG2.1 becomes a product component (Stage 3 still needs the security review and the gates);
   - FAIL → a negative-result paper plus a static configuration recommendation.
   Also apply the negative-result rule of brief §E8. Record the D-row.

Acceptance (tracker M11.2/M11.3; G-B2): the report is complete; the outcome recorded; evidence RFAULT.
```

---

# Phase M12 — Console (read-only research instrument)

The frozen sequencing (ui-context §12): API contracts first, then the skeleton with tokens and states, then the
screens, then polish. The design language is decided first, in P-M12.0. The console never changes routing: commands
appear only as copyable CLI lines.

## P-M12.0 — Console design language (amendment UI-A1)

```text
GRAYBENCH TASK P-M12.0 — Propose, get approval for, and record the console design language "Instrument" (amendment
UI-A1): a precise, professional look that does not resemble generic AI dashboards. It borrows interaction patterns from
mature developer tools without copying any brand.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: the picker state API (P-M7.4) and the runner outputs (P-M2.1) exist.
Approval: changing ui-context.md §3 (fonts) and adding dependencies are decisions. STOP with the full proposal.

Read first:
- ui-context.md (all of it) and its amendment;
- code-standards.md §1, §11;
- brief §U1 (the frozen rules) and §U2 (the proposal);
- docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §8 (the metric catalog).

Do:
1. Write docs/design/CONSOLE_DESIGN_LANGUAGE.md (draft) containing:
   a) Principles. Keep every ui-context rule. The identity is "Instrument": a calm, exact, evidence-first lab instrument.
      List explicitly what is banned: gradients, glass, glow, emoji, sparkle/AI icons, purple themes, hero banners,
      rounded card grids, illustrations, animated numbers, chat widgets.
   b) Borrowed patterns, each mapped to a GrayBench screen. They are patterns only — no logos, brand colours or trade
      dress:
      - Postman-like: a collection tree of experiment → run-set → run in the left rail; a multi-tab workspace (≤ 8
        tabs); an Evidence ⇄ Verdict split; a bottom Event console drawer;
      - GitHub/Primer-like: breadcrumbs; a Checks-style Gate rail (G-A … G-B2); short copyable SHAs; evidence pills;
        neutral greys;
      - Linear-like: a read-only ⌘K command palette (navigate and copy CLI lines only); g-prefixed shortcuts; "?" help;
      - Grafana/Honeycomb-like: small multiples with a shared crosshair; a compare view.
   c) Tokens: the light/dark table of brief §U2, as CSS variables, with a contrast table produced by a script
      (WCAG 2.2 AA: text ≥ 4.5:1, large text and UI boundaries ≥ 3:1). The chart series colours stay EXACTLY as in
      ui-context §3.
   d) Typography: option A (IBM Plex Sans + IBM Plex Mono, self-hosted via @fontsource, OFL) — recommended; option B
      (the frozen Inter + JetBrains Mono). Sizes 13/14/16/20, weights 400/500/600, tabular figures.
   e) Layout:
      - left rail 248 px (collapsible to 56 px);
      - top bar 48 px (breadcrumbs, EG version chip, mode badge, freshness, ⌘K, theme);
      - tab strip 36 px;
      - main grid;
      - Inspector drawer 360 px;
      - Event console drawer 240 px;
      - breakpoints 1280 and 768.
      Include ASCII wireframes for all 7 screens.
   f) Components, each with anatomy, states (loading / empty / stale / partial / error / disconnected / sealed),
      keyboard behaviour and an accessibility note: AppShell, LeftRail tree, TopBar, TabStrip, InspectorDrawer,
      EventConsole, DataTable (TanStack; sticky header, sort, filter row, pagination > 50, monospace right-aligned
      numbers with units in the header, 28/36 px density toggle), ProvenanceChip, EvidencePill (Simulator = dashed,
      Real testbed = solid), FreshnessIndicator, StateView family, GateRail, CellMatrix (pod × class glyphs + text),
      FaultTimelineStrip, LinePlot / ForestPlot / HeatTable (Observable Plot wrappers with a table toggle), CopyCommand,
      CommandPalette, KeyValueList, Badge, Tooltip.
   g) Motion: 120 ms opacity on overlays only; prefers-reduced-motion respected; no layout shift on live updates.
   h) Wordmark: "GrayBench" in the mono font, weight 500, plus an original 2×2 grid glyph with one grey cell (SVG in
      docs/design/brand/). No third-party marks.
   i) Dependencies to approve, each with its exact version to pin at install time:
      react, react-dom, vite, typescript, @tanstack/react-table, @tanstack/react-query, @tanstack/react-router,
      @observablehq/plot, the Radix primitives (dialog, dropdown-menu, tabs, tooltip, popover, scroll-area), an icon set
      (@primer/octicons-react under MIT, never the GitHub mark; or Phosphor), @fontsource/ibm-plex-sans,
      @fontsource/ibm-plex-mono, openapi-typescript, openapi-fetch; dev: vitest, @testing-library/react, playwright,
      @axe-core/playwright, eslint, prettier.
      Justify each one against "minimal dependencies" (code-standards §1).
2. STOP. Present the proposal (summary + file). Ask me: font option A or B; the icon set; approve the dependencies.
3. After approval:
   - append "Amendment <date>-UI-A1 (console design language; append-only)" to ui-context.md, naming exactly which
     §3 items change (for example the fonts) and stating that everything else stays;
   - append a D-row;
   - mark the design doc FINAL;
   - record the dependency versions in VERSIONS.md at install time (P-M12.2).

Acceptance: the design doc is final and approved; the amendment is appended; the D-row is recorded; nothing is
implemented yet.

Context sync: PROJECT_FILE_INDEX, brief §U2 (status: approved / changed), HANDOFF.

Commit locally: "docs: console design language UI-A1 (P-M12.0)". No push.
```

## P-M12.1 — Console API (FastAPI, read-only) and the generated TS client

```text
GRAYBENCH TASK P-M12.1 — A read-only console API exactly per ui-context §7 (plus its amendment additions), with SSE,
sealed-results enforcement, OpenAPI and a generated TypeScript client (tracker M12.1; ai-workflow P31).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M12.0 is approved; P-M7.4 exists.
Read first:
- ui-context.md §5–§7, §11 and the amendment;
- console/api/schemas/*;
- runner/graybench_runner (the file layouts);
- brief §E9, §S8, §U1.

Build (Python, console/api; FastAPI pinned; mypy strict; no write endpoints; no secrets):
1. Data sources (read-only):
   - experiments/<id>/ files: experiment.yaml, prereg.md, FREEZE.json, raw/state.jsonl, results/*, summary.csv,
     manifest.json;
   - the run-data dir for live runs;
   - the picker /v1/state and /v1/decisions through a supervised kubectl port-forward with backoff, or a configured
     URL;
   - read-only kubectl get -o json (timeouts) for the testbed topology;
   - deploy/VERSIONS.md.
   Sources are cached with explicit TTLs. Every response carries generated_at (ISO 8601 UTC) and source.
2. Endpoints (versioned /v1; response models typed with pydantic; units in field names):
     GET /v1/testbed
     GET /v1/experiments
     GET /v1/experiments/{id}
     GET /v1/experiments/{id}/results     (sealed=true with k remaining while a confirmatory set is incomplete — enforced
                                           here; no effects in the body)
     GET /v1/runs/current
     GET /v1/runs/{run_id}/series?metric=p99&bin=1s
     GET /v1/runs/{run_id}/share?window=5s
     GET /v1/picker/state                 (proxied, plus the amendment fields: fail-open by reason, cell freshness,
                                           guard blocks, cap releases, share estimates with age, exchange ages,
                                           class-table hash)
     GET /v1/audit?type=&since=&run=
     GET /v1/testbed/noise                (the A/A noise-calibration panel data, labelled "measurement")
     SSE /v1/stream/run                   (events: bin, share, picker_transition, fault, run_state; heartbeat every 2 s;
                                           Last-Event-ID resume)
   Stale computation: a value is stale when its age > 2× its update period.
3. Live bins: extend loadgen with --live-bins. It appends one line per second to live_bins.jsonl:
   {t_s, class, n, p50_ms, p99_ms} plus a pod × class count line.
   Exact from that second's latencies; on the loadgen clock; reported as seconds since run start. The SSE stream tails
   this file plus the picker audit and the faultd log. Unit-test the bins.
4. OpenAPI: export console/api/openapi.json (committed). Generate the TS client into console/web/src/api/schema.d.ts
   with openapi-typescript (the script is committed; generation is reproducible; drift fails make check).
5. Contract tests (pytest):
   - fixtures captured from REAL runs (B0, C0, M8), stored under console/api/tests/fixtures/ with their source run IDs;
   - every endpoint matches its schema;
   - sealed logic: a confirmatory experiment with incomplete runs returns no effects;
   - no secrets or fault-admin details in any response (scan);
   - CORS restricted to the dev origin;
   - SSE heartbeat and resume.

Commands: make check (the API tests are now included); uvicorn console.api.app:app --port 8787 (a manual smoke run;
paste curl outputs for 3 endpoints).

Acceptance (tracker M12.1): contract tests pass; the OpenAPI is committed; the client is generated; read-only; evidence
UNIT.

Context sync: tracker M12.1, VERSIONS.md, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "console/api: read-only API, SSE, OpenAPI, TS client (P-M12.1)". No push.
```

## P-M12.2 — Web skeleton: tokens, shell, states, core components

```text
GRAYBENCH TASK P-M12.2 — console/web: Vite + React + TS strict; the approved design tokens (light/dark); typography; the
AppShell (left rail, top bar, tabs, Inspector, Event console); every state component; DataTable; ProvenanceChip;
EvidencePill; CommandPalette; a11y smoke (tracker M12.2; ai-workflow P32).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: P-M12.1 is done; UI-A1 is approved.
Read first: docs/design/CONSOLE_DESIGN_LANGUAGE.md (final); ui-context.md (with the amendments); code-standards.md
§11; brief §U.

Build:
1. The scaffold. Pin the exact versions and record them in VERSIONS.md. No packages beyond the approved list.
     console/web/{index.html, package.json, tsconfig.json (strict, noUncheckedIndexedAccess), vite.config.ts,
     eslint config (no any), prettier}
     src/app/{main.tsx, App.tsx, router.tsx, providers.tsx}
     src/design/{tokens.css, typography.css, base.css, fonts.ts}
     src/components/… (below)
     src/features/{overview, experiments, run-monitor, results, picker, testbed, audit}/
     src/api/{schema.d.ts (generated), client.ts, queries.ts}
     src/lib/{units.ts, time.ts, keyboard.ts, hash.ts}
     test/fixtures/ (copied from the console API fixtures; real runs only)
     e2e/ (Playwright + axe)
   npm scripts: dev, build, preview, test, e2e:smoke, lint, typecheck, format:check.
   Makefile check runs web format:check, lint, typecheck and test when console/web exists.
2. Tokens: CSS variables for light (default by prefers-color-scheme) and dark, with a manual toggle stored in
   localStorage (wrapped in try/catch). Values exactly from the design doc. A contrast test script checks every
   text/background pair.
3. The AppShell:
   - LeftRail: the 7 sections and an experiment tree, keyboard navigable (arrows, Enter, Home/End), collapsible;
   - TopBar: breadcrumbs, the EG version chip, the picker mode badge (baseline / shadow / canary N % / enforce, with
     icon and word), the freshness indicator, the ⌘K trigger, the theme toggle;
   - TabStrip: open, close, reorder; ≤ 8 tabs; [ and ] to switch;
   - InspectorDrawer: opened by selecting a row or chip; "." toggles; focus is trapped while open;
   - EventConsole drawer: "`" toggles; pause; filter; append-only; no auto-scroll while the user has scrolled up.
4. StateView family: Loading (skeleton rows of the same height, no shift); Empty (a sentence plus a CopyCommand with
   the CLI that creates data); Stale ("stale, 14 s old", an amber icon); Partial (missing columns shown as "—" with the
   reason in a tooltip); Error (message, request id, retry); Disconnected (a banner, backoff retry, the last data kept
   and marked stale); Sealed (lock icon, an SVG hatch, "k of N runs remaining").
5. DataTable (TanStack): sticky header; sortable; a filter row; pagination above 50 rows; density toggle 28/36 px;
   monospace right-aligned numbers with units in the header; row selection opens the Inspector; "Copy as CSV" (exactly
   what is shown).
6. ProvenanceChip (source · run · age; click → Inspector with path, SHA-256, generated_at); EvidencePill;
   FreshnessIndicator; CopyCommand; Badge; KeyValueList; Tooltip (Radix); CommandPalette (Radix dialog; fuzzy search
   over sections, experiments, runs, pods and classes; actions only navigate or copy; no mutation).
7. Keyboard map: g o / g e / g r / g p / g t / g a; "/" focuses the filter; "?" opens the shortcut sheet; Esc closes
   overlays.

Tests:
- vitest + Testing Library: every component in every state, rendered from fixtures, with role/name assertions;
- Playwright smoke: the shell loads; navigation by keyboard; the theme toggle; axe 0 serious or critical issues in both
  themes.

Commands: npm --prefix console/web ci; npm --prefix console/web test -- --run; npm --prefix console/web run e2e:smoke;
make check.

Acceptance (tracker M12.2): axe has 0 serious issues; every state renders; no mock data outside test fixtures; TS strict
with no any; evidence UNIT.

Context sync: tracker M12.2, VERSIONS.md, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: "console/web: shell, tokens, states, core components (P-M12.2)". No push.
```

## P-M12.3 — Experiments, Experiment detail and Results screens

```text
GRAYBENCH TASK P-M12.3 — The Experiments list, Experiment detail and Results screens, with exactly the ui-context §5.2
and §5.4 data contracts. One screen per commit (tracker M12.3; ai-workflow P33).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first: ui-context.md §5.2, §5.4, §6, §8; the design doc wireframes; the console API OpenAPI.

Build:
1. Experiments list. Columns: id, title, kind, prereg status (draft / frozen / running / complete), seeds,
   arms × scenarios, runs done / planned / failed, freeze hash (short, copyable). Filters kind and status; sort on
   every column; pagination 50; the tree in the left rail stays in sync.
2. Experiment detail:
   - the prereg rendered as read-only Markdown (a sanitising renderer) with its SHA-256;
   - the FREEZE manifest table (artefact, hash, version);
   - the plan grid scenario × arm: status shown by icon + text + count (never colour alone);
   - the deviations log;
   - a link to Results when complete;
   - the Gate rail entry if the experiment is a gate.
3. Results:
   - a scenario selector;
   - the paired-effect table: arm vs comparator, mean % change in np99_aff, 95 % interval, seeds better/total, verdict
     text ("better (interval below 0)" / "no detectable difference" / "worse" / "inconclusive");
   - a ForestPlot of the same rows (dot = estimate, bar = interval, a vertical 0 line, direct labels; table toggle);
   - the worst-case regret table with bootstrap intervals;
   - the secondary metrics table (good_aff, np99_unaff, time-to-steer, time-to-restore, false exclusions, added
     latency, failed runs);
   - an evidence pill and the seed range on every table;
   - Download CSV = exactly what is shown;
   - the sealed state when the API says sealed.
   Simulator and real results never share a table without a per-row pill.

Tests: every screen renders every state from real fixtures; no hard-coded numbers (a test greps the screen source for
numeric literals outside layout constants); axe clean; Playwright screenshots in both themes saved to
docs/design/screens/ (they are documentation, not tests).

Commands: npm --prefix console/web test -- --run; e2e; make check.

Acceptance (tracker M12.3): real data only; confirmatory results stay sealed until complete; screenshots attached;
evidence UNIT.

Context sync: tracker M12.3, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: one commit per screen, "console/web: <screen> (P-M12.3)". No push.
```

## P-M12.4 — Run monitor, Picker inspector, Testbed, Audit, Overview

```text
GRAYBENCH TASK P-M12.4 — Live Run monitor (SSE), Picker inspector, Testbed (with the noise-calibration panel), Audit
timeline, and Overview (with the Gate rail). One screen per commit (tracker M12.4; ai-workflow P33).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first: ui-context.md §5.1, §5.3, §5.5–§5.7, §6, §8, §9 and the amendment; the design doc; the OpenAPI.

Build:
1. Run monitor (the demo screen), top to bottom:
   - the FaultTimelineStrip (fault type, pod, start / ramp / end from the faultd log);
   - a per-class p99 LinePlot (1 s bins, one line per class with the policy colours, a thin grey SLO reference line per
     class, a crosshair tooltip with every class at that second, direct labels);
   - the share HeatTable pod × class (fraction over the last 5 s; fair share in the header; cells deviating by more than
     50 % get an icon);
   - the picker events list (time, gateway, pod, class, transition, reason code, μ / lb / ub).
   SSE appends without moving the scroll position; a "Paused" toggle; a stale banner after more than 3 s without
   events; reconnect with backoff; the finished-run summary. Live regions announce run-state changes politely (not every
   point).
2. Picker inspector:
   - mode, scope, gateway selector;
   - the CellMatrix (pod × class with the W, μ as log value and ×factor, lb, ub, state with time in state, last receipt
     age; "—" with "no evidence" when empty);
   - the guards panel (occupancy vs 0.7, accused vs ⌈R/2⌉, excluded vs ⌊R/2⌋);
   - the probe budget (the last 10 s);
   - recent transitions;
   - fail-open by reason; receipt rejects by reason; cap releases; share estimates per gateway with age; exchange age
     per peer; the class-table hash.
   States: picker not deployed (explain, link to Testbed) and disconnected.
3. Testbed:
   - the topology tables (gateways, routes with the current backend, pods with UID, node, ready, epoch, limits; arms
     installed);
   - the pinned versions from VERSIONS.md;
   - the noise-calibration panel: the A/A slow-noise sd per class and per pod, and the replayed false-accusation rate
     with its 95 % interval, labelled "measurement, not control".
4. Audit: an append-only timeline (freeze, arm apply/rollback, mode changes, faults, picker transitions, cap_release,
   run start/end/failure). Filters: type, time, run. Each row links to its source record. No edit or delete actions.
5. Overview:
   - the testbed health table;
   - the current run card (or an explicit Idle with the last-run time);
   - the last 5 runs (including failed ones);
   - the evidence summary;
   - the Gate rail: G-A, G-B0, G-C0, Enforce, G-P, PREREG-R, G-B2, each with status, date and its evidence link, taken
     from the decision log via the API. If the API lacks this field, extend P-M12.1's API first; never hard-code it.

Tests: every state from fixtures; the SSE behaviour with a mocked EventSource replaying a recorded real stream (no
layout shift: assert the bounding boxes are stable); axe; screenshots.

Acceptance (tracker M12.4): live updates without layout shift; every state implemented; real data only; evidence UNIT.

Context sync: tracker M12.4, PROJECT_FILE_INDEX, HANDOFF.

Commit locally: one commit per screen. No push.
```

## P-M12.5 — Polish: keyboard, responsive, performance, accessibility

```text
GRAYBENCH TASK P-M12.5 — Polish to the ui-context §9 budgets: keyboard paths, focus management on live updates,
responsive breakpoints, performance and accessibility (tracker M12.5; ai-workflow P34).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do:
1. Performance:
   - initial JS ≤ 300 KB gzipped (bundle report committed; lazy-load the feature routes);
   - a 1 000-row table renders in ≤ 100 ms (Playwright performance mark on real-sized fixtures);
   - SSE handling never blocks input for more than 50 ms (a long-task observer in e2e).
2. Responsive: ≥ 1280 px full layout; 768–1279 px the rail collapses to icons (labels on focus); < 768 px stacked
   read-only tables, with nothing broken.
3. Accessibility: WCAG 2.2 AA; focus visible everywhere; every action keyboard-reachable; status never by colour alone;
   every chart has a table equivalent; polite live regions; axe 0 serious or critical issues on every screen, in both
   themes.
4. Final screenshots of every screen and state in both themes → docs/design/screens/ (for the thesis and the demo).

Acceptance (tracker M12.5): the budgets are met with measurements pasted; axe clean. No visual redesign beyond the
approved language.

Context sync: tracker M12.5, HANDOFF.
```

---

# Phase M13–M14 — Robustness, packaging, paper, demo, thesis, security, release

## P-M13 — Robustness and scale

```text
GRAYBENCH TASK P-M13 — Robustness and scale studies, one sub-task per commit, each exploratory unless pre-registered
(tracker M13.1–M13.3).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Sub-tasks (STOP with each spec first; new registered seeds):
- M13.1: 4 gateways with unequal shares (55/25/15/5 and a shifting schedule); the perGateway and shared scopes (H-R7
  input if not already in the confirmatory study).
- M13.2: bypass traffic (a gateway without the picker carrying 30 %) and capacity changes (a CPU limit change; a scale
  down and up).
- M13.3: scale.
  (a) An offline picker harness with fake Envoy streams and synthetic receipts: CPU per 1 000 req/s, memory, and the
      p50/p99/p99.9 decision latency at R = 30, K = 20 (and R = 100 if feasible; report what you could run).
  (b) On kind: as many svc pods as the machine allows (record the limit honestly).
  Compare with the targets in AMENDMENT_final-package / report §7: p99.9 ≤ 5 ms, CPU ≤ 0.5 core per 1 000 req/s,
  ≤ 128 MB. These are proposed targets — report the measurements, never relabel them.
Reports are generated by script; limitations are recorded; no frozen confirmatory claim is changed.
```

## P-M14.1 — Packaging and fresh-clone reproduction

```text
GRAYBENCH TASK P-M14.1 — A fresh clone on a second machine reproduces the smoke experiment and one confirmatory cell
(tracker M14.1; ai-workflow P36).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do:
- README quick start: prerequisites with versions; make tools; .venv; make kind-up; make deploy-testbed; graybench run
  experiments/smoke; how to re-run one confirmatory cell from its FREEZE; make sim-test; how to open the console.
- make reproduce-smoke and make reproduce-cell CELL=<scenario/arm/seed>.
- I run it on the second machine (or P-OPS1 host) and paste the log. Attach the log under docs/reproduction/<date>/.
- Helm install/uninstall documented and tested for both profiles.

Acceptance: the second-machine log is attached; the commands work as documented.
```

## P-M14.2 — Paper

```text
GRAYBENCH TASK P-M14.2 — Paper draft: an empirical-study framing with honest novelty limits; every figure and table
generated by scripts from raw files (tracker M14.2; docs/final-package/14_IEEE_RESEARCH_AND_PUBLICATION_PLAN.md).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first: 14; 00 §3 (novelty: modest; claims allowed); project-overview.md §6 (non-claims) and its amendment; the
confirmatory report; the B0 and C0 reports.

Do:
- docs/paper/ (LaTeX or Markdown, per my choice; ask) with: sections; figure scripts in
  runner/graybench_runner/paperfigs.py (inputs = result files; outputs = docs/paper/figures/*); a claims table where
  every claim has its evidence level and source file; threats to validity; related work verified against primary
  sources (record every URL and access date; mark NOT VERIFIED where you could not open a source).
- Never write "novel", "first", "production-ready", "zero overhead" or "ML-based" (non-claims). Simulator numbers are
  always labelled SIM.

Acceptance: the draft compiles; every number traces to a file; internal review checklist completed.
```

## P-M14.3 — Demo

```text
GRAYBENCH TASK P-M14.3 — The IPD demo script (live class fault, steering, rollback, fail-open), rehearsed twice (tracker
M14.3).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do:
- docs/demo/DEMO_SCRIPT.md: timed steps, using the console Run monitor and the CLI:
  1. healthy baseline;
  2. F-POOL on one pod — list p99 rises on that pod only;
  3. the picker in enforce (only if the enforce gate passed; otherwise show shadow mode with would-be decisions and say
     so);
  4. steering visible in the share table;
  5. the fault ends → restore through STAGE;
  6. kill a picker replica → traffic continues (fail-open);
  7. graybench mode baseline → rollback ≤ 5 s.
- A fallback plan if the laptop is overloaded (recorded screen captures from real runs, labelled as recordings).
- Two rehearsal logs with timings.

Acceptance: rehearsed twice; every on-screen number is real.
```

## P-M14.4 — Thesis / IPD report

```text
GRAYBENCH TASK P-M14.4 — Produce the final IPD report from the repository: every number from scripts, every claim
labelled (tracker M14.4).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Notes:
- The draft report of 29 Nov 2026 (GRAYBENCH_COMPLETE_PROJECT_REPORT.docx) is a derived document written before any
  real result. Use it only as a structural starting point, after I place it in docs/history/.
- Every section is updated from the real reports.
- College placeholders (names, roll numbers, guide, HOD, principal) stay placeholders until I fill them.
- The AI-assistance disclosure follows the college rules.

Do: the format I choose (Word via the docx skill, or the Docs artifact if available); figures from paperfigs; a claims
audit table at the end.

Acceptance: every number traceable; no evidence level overstated.
```

## P-M14.5 — Security review and supply chain (before any Stage 3 use)

```text
GRAYBENCH TASK P-M14.5 — A written security review of threats T1–T19 with test results (AT-X07), plus a supply-chain
re-check (AT-X03, AT-X05). Required before any Stage 3 (customer) use (P1-13).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Do:
- docs/security/REVIEW_<date>.md: per threat — the control, the test, the result with its evidence link, the residual
  risk;
- the override_host posture (Envoy docs: trusted downstream and upstream only);
- a recommendation;
- sign-off lines for the supervisor and one external reviewer (left blank for them).
- Re-run govulncheck, pip-audit and npm audit; the image digest check.

Acceptance: the review is complete; sign-off is pending with the humans; no claim of "secure" beyond the tested scope.
```

## P-M14.6 — Release (Stage 2 benchmark platform) — only on my explicit instruction

```text
GRAYBENCH TASK P-M14.6 — Prepare a release of the open benchmark platform. Publishing anything (tags, images, packages,
GitHub releases) happens ONLY when I write "publish" in this session.

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Read first: docs/final-package/11_IP_AND_PATENT_SCREENING.md and 13; 00 §3 items 12 and 14.

Do (preparation only):
- the licence choice — ask me (the IP note in 11 recommends a registered agent's view on the share-aware compensation
  before public release, if patenting is ever wanted);
- CHANGELOG, semantic version;
- image build provenance (digests, optional SBOM);
- release notes listing the evidence levels.
STOP before any tag or push.
```

## P-OPS1 — Linux testbed host (optional; if the laptop does not meet C1)

```text
GRAYBENCH TASK P-OPS1 — Provision and document a Linux testbed host (≥ 8 vCPU, 16 GB RAM) for kind, if the development
laptop does not meet C1 (deploy/TESTBED.md).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Approval: any cloud resource costs money or credit. STOP with the options (a lab machine; a free credit; the provider,
size and cost estimate) and wait for my choice. Never create accounts or enter payment details.

Do (after my choice; I run the commands that need my credentials):
- an Ubuntu LTS host with Docker Engine pinned, the repo cloned, tools/install.sh (linux/amd64 pins), .venv,
  make kind-up, make it TEST=kind_up;
- a security baseline: SSH key only, no inbound ports except SSH from my IP, automatic updates;
- data sync: rsync of experiments/<id>/raw to my laptop or archive location (recorded in LOCAL_PATHS.md);
- deploy/TESTBED.md gains a second-host section with its C1 numbers.
```

## P-STAGE1 — Stage-1 Resilience Assessment toolkit (optional; after Gate B0)

```text
GRAYBENCH TASK P-STAGE1 — External fault toolkit and assessment runbook that need NO application change and NO picker
(strategy Stage 1; action plan P2-8; R-017; AT-P02).

STANDARD OPENING:
- Before anything else, inspect the whole repository state (brief §W1), read the files listed below in full, and search
  for anything that already does part of this task.
- Decide only from what you find. If the repo differs from this prompt, the repo's authoritative documents win: report
  the difference and ask.
- After the change, run the brief §W5 context sync across the whole repo.

Prerequisite: Gate B0 is done; the runner exists.
Read first: docs/refinement/GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md §4–§6; 13 §2; report §10, §12.

Do:
- deploy/stage1/: Toxiproxy for dependencies; a stress-ng container co-located with one pod (pinned digest); a DB
  connection-hog Job;
- a scoped namespace, maximum durations, a kill switch;
- a written-authorisation template (docs/stage1/AUTHORISATION_TEMPLATE.md);
- client-side measurement only;
- comparison of native configurations only;
- a dry run on our testbed without app changes (AT-P02), with a report generated by the runner.
- Never run against anything except our testbed without my explicit written instruction naming the target.

Acceptance: AT-P02 dry run passes on the testbed; the safety controls are demonstrated.
```

---

# Appendix A — CLAUDE.md v2 (installed by R5; fill the `<…>` from the repo)

```markdown
# CLAUDE.md — GrayBench permanent instructions (v2, <date>)

Read this file, then `docs/agent/GRAYBENCH_AGENT_BRIEF.md` §0 and §W, then the newest entry of `docs/agent/HANDOFF.md`.
Nothing from earlier chats, other accounts or personal memory counts: if it is not in this repository, it is UNKNOWN.
Task prompts: `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md` (start every session with S0, end with S1).

## 1. Project and current status
- **GrayBench** — Class-Aware Self-Healing Load Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway
  Distributed Services. Two-year IPD research project; month 1 = December 2026. Verdict **SELECT WITH CONDITIONS**
  (C1–C5, `docs/final-package/00_GRAYBENCH_FINAL_DECISION.md`). System under test **C3-CG2**, implemented as
  **C3-CG2.1** (R-004).
- Status (<date>): <one line, e.g. "Phase R complete; next P-M0.2">. Details: `progress-tracker.md` §2 and HANDOFF.
- Evidence so far: <e.g. SRC/UNIT/SIM only; nothing real yet>. Never state more.

## 2. Standing rules (set by the user; apply to all work)
1. Never `git push`, publish, open PRs or create releases unless the user says "push" (or "publish") in the current session.
2. Never invent results, status, numbers, references, dates, interviews or completed work.
3. Label every claim with its evidence level: `SRC`, `UNIT`, `SIM`, `SEP`, `PROXY`, `K8S`, `RFAULT`, `CUST`, `PROD`,
   or UNKNOWN / NOT VERIFIED / NOT RUN.
4. Never change a frozen value or a recorded decision without the user's explicit approval, recorded as a D-row
   (brief §A4). Conflict with a frozen item ⇒ stop and report.
5. Inspect before editing; one bounded task; no unrelated edits, renames or reformatting.
6. Run commands and paste real output; never weaken, skip or delete a failing test.
7. After every change, run the context sync (brief §W5); a task is unfinished until the context files match the repo.
8. GrayBench only — never WarmPath, the HAProxy/SHLB project, the CAPS-LB predecessor folder or other projects.
9. Read-only: `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench`, `docs/final-package`, `docs/refinement`,
   `docs/research`, `docs/history` (dated addenda only where a prompt says so). Never format or lint them.
10. Documents conflict ⇒ apply R-001 precedence (brief §A1), quote both, ask the user.

## 3. Where things are (complete map: `PROJECT_FILE_INDEX.md`)
| Need | Path |
|---|---|
| Decision, conditions | `docs/final-package/00_…`; decision logs: `docs/final-package/16_…`, `docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md`, continuation at the end of `progress-tracker.md` |
| Design | `architecture.md` (+ amendment), `docs/final-package/04_…`, `05_…`, `06_…`, `09_…`, `10_…` |
| Tasks, gates, tests | `progress-tracker.md` (§2 tasks, §4 kill rules, Appendix AT), `docs/refinement/GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` |
| Code rules | `code-standards.md` (+ amendments), `.github/instructions/*` |
| Prompt rules | `ai-workflow-rules.md` (+ amendment: read "C3-CG" as C3-CG2.1) |
| Console | `ui-context.md` (+ amendments), `docs/design/` |
| Frozen code/data | `sim/` (`PROVENANCE.json`, `make verify-frozen`) |
| Experiments | `experiments/<id>/`, `experiments/SEED_REGISTRY.md` |
| Versions | `deploy/VERSIONS.md`, `deploy/TESTBED.md` |
| Session log | `docs/agent/HANDOFF.md` |

## 4. Authority (R-001)
00 > decision records (D-001…D-020, R-001…R-022, D-021+) and dated amendment blocks > `architecture.md`,
`project-overview.md` as amended (C3-CG v1 text is history) > frozen specs and evidence > history. Supporting documents
(refinement report, action plan, matrix, risk register, strategy) explain and plan; they never override a decision.

## 5. Frozen and rejected (full lists: brief §F)
Frozen: problem identity and six components; C3-CG2/C3-CG2.1; PREREG5 results and hashes (22 + 23); FREEZE3; seed sets
(registry); tuned values; detection constants (z 1.645, ln 1.5, ln 1.4×3, 2 fresh ticks, τ 4 s, τ²_γ 0.36, W_min 3,
probe 1.5 %, guards ⌈R/2⌉/⌊R/2⌋); per-gateway default; fail-open; class from routes only; clock rule; C1–C5 and all gate
thresholds; evidence vocabulary; the AUDIT6 sets. Rejected: v1 mechanisms, leases/certificates, EnvoyPatchPolicy for P2,
route-only header stripping, z 2.326, 6 ticks, γ alone, shared picker by default, coordinators, ML, adaptive switching,
picker retries/hedging, Kafka/NATS, second database, service mesh, OTel stack, console routing controls, re-tuning on
confirmatory/audit data. Invariants I1–I12: brief §F4.

## 6. Working procedure (brief §W)
W1 inspect (git status/log, tree, `make verify-frozen`, read sources, search before creating) · W2 plan; stop for
approval on moves/deletes, authoritative docs, decisions, testbed runs that produce data, or §F conflicts · W3 smallest
complete change · W4 verify (`make check`, `make verify-frozen`, ITs) · W5 context sync · W6 report + local commit.

## 7. Mandatory verification for any requested edit (documents or code)
Before: (1) read the source sections in full; (2) identify the approved version (R-001, amendments, D-/R-);
(3) check dependent documents (`PROJECT_FILE_INDEX.md` relationships); (4) list the exact files to change;
(5) check conflicts with frozen decisions — if any, stop and report.
After: (1) re-read the change; (2) compare with the authoritative source; (3) verify every number and technical claim;
(4) check terminology (C3-CG2 vs C3-CG2.1; AT-*, RR-*, D-/R- IDs); (5) check links and cross-references;
(6) confirm no frozen material changed (`git diff --stat`, `make verify-frozen`); (7) inspect the full `git diff`;
(8) run the relevant checks; (9) report what passed, failed and was not verified. Never claim a check you did not run.
External facts (e.g. Envoy Gateway fields): official docs for the pinned version, with URL and access date, kept separate
from project decisions.

## 8. Documentation rules
Preserve history; superseded text stays and the superseding amendment names it. New decisions are appended (D-0NN),
never edited into old entries. Keep `PROJECT_FILE_INDEX.md`, `README.md`, the tracker and HANDOFF current. Local-only
paths live in the git-ignored `LOCAL_PATHS.md`.
```

# Appendix B — AGENTS.md (installed by R5; at most 10 lines)

```markdown
# AGENTS.md — GrayBench
Before any change, read: `CLAUDE.md`; `docs/agent/GRAYBENCH_AGENT_BRIEF.md` §0 and §W; the newest entry of `docs/agent/HANDOFF.md`; and, when your task touches them, the six source-of-truth files at the root (project-overview, architecture, code-standards, progress-tracker, ai-workflow-rules, ui-context).
Work on exactly one task prompt from `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md`. Inspect first and list the files you will change.
Never edit `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench` or `docs/{final-package,refinement,research,history}`.
Never invent results. Label evidence (SRC/UNIT/SIM/SEP/PROXY/K8S/RFAULT). Never push unless the user says so.
After every change, run the context sync in the brief §W5 (index, tracker, decisions, versions, seeds, HANDOFF).
```
