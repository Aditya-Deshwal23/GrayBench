# CLAUDE.md — GrayBench permanent session instructions

Created 2026-11-30 from the files in this folder only. Read this file, then `PROJECT_FILE_INDEX.md`, before any task.
Do not rely on earlier conversations, another account, or personal auto-memory: if it is not in this folder, treat it as UNKNOWN.

## Standing project rules (set by the user, 2026-11-30; apply to all work)

1. **Never push to a remote.** No `git push`, no publishing to GitHub or any other remote. Git and GitHub work happens only on
   the user's explicit instruction.

   **Superseded by the user on 2026-12-03 (push policy, user-authored):** after a task's acceptance criteria pass and its
   local commits exist, run exactly `git push origin main` without asking. Never force-push; never push when any check or
   `make verify-frozen` fails; never push secrets, `LOCAL_PATHS.md`, `.claude/settings.local.json`, `.venv/`, `.tools/`,
   `bin/` or testbed raw run data (frozen `sim/` evidence is not raw data). Open publication accepted (00 §12). Releases
   (P-M14.6) still need explicit instruction. Task prompts are pre-approved: do not stop for plan approval unless a check
   fails, a frozen item would change, or a document conflict needs a decision.
2. **Never invent results.**
3. **Label every result** as simulated (`SIM`), unit-tested (`UNIT`) or real-testbed. Real-testbed results use the frozen
   evidence levels of §7 (`SEP`, `PROXY`, `K8S`, `RFAULT`); the shorthand `REAL` in `docs/history/PLAN_2026-11-30.md` means one of these.
4. **Never change a frozen value without asking the user first** (§5).

## 1. Project identity

- **Project:** GrayBench. Formal title, as used in the draft report `GRAYBENCH_COMPLETE_PROJECT_REPORT.docx` (outside this
  folder, in `~/Downloads`; NOT VERIFIED against the missing `project-overview.md`): *"GrayBench: Class-Aware Self-Healing Load
  Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway Distributed Services"*. This folder is GrayBench
  only — never introduce WarmPath or any other project's material.
- **Research direction:** class-specific gray failures — one request class (endpoint family) slow on some backend pods of a
  multi-tenant SaaS API on Kubernetes behind multiple Envoy Gateway replicas — and whether class-aware, latency-evidence routing
  beats native load balancing. Two-year research project; commercialisation is secondary. Team: two students + supervisor
  (roles RL, EL, SV in the risk register).
- **Approved decision:** **SELECT WITH CONDITIONS** (`00_GRAYBENCH_FINAL_DECISION.md`, 29 Nov 2026), conditions C1–C5.
- **System under test:** **C3-CG2**, implemented as **C3-CG2.1** (= C3-CG2 + share-snapshot re-base on a pod epoch change,
  R-004). PREREG5 results remain results of C3-CG2.
- **Architecture (as amended):** a picker service behind Envoy Gateway ext_proc. Integration path P2 = EnvoyExtensionPolicy
  ext_proc + BackendTrafficPolicy Endpoint Override (LeastRequest fallback); P1 = Gateway API Inference Extension path;
  P3 = standalone Envoy, research only. Gate C0 selects P1 or P2 (tie-break P2). Per-gateway pickers with pooled evidence
  via an idempotent evidence exchange; two replicas for HA. Details: `docs/refinement/amendments/AMENDMENT_architecture.md` A1–A11.
- **Current status (29–30 Nov 2026):** research, simulation and refinement audit complete. **No product code exists**
  (refinement report §1) beyond the monorepo skeleton created 2026-11-30 (`README.md`, `Makefile`; every component prints
  "skeleton, not implemented"; pinned versions in `deploy/VERSIONS.md`). Nothing has run on Envoy, Envoy Gateway or Kubernetes. Gate A: 0 of 8 interviews. All
  performance numbers are `SIM` or `UNIT`. Whether the amendment blocks have been appended to the six source-of-truth files:
  UNKNOWN (those files are not in this folder). Next planned step per the action plan: Step 0, then M0.

## 2. Where things are (see `PROJECT_FILE_INDEX.md` for every file)

Since 2026-11-30 this folder holds all 53 files of the **29 Nov 2026 refinement package**
(`~/Downloads/GrayBench_Refinement_2026-11-29.zip`), byte-identical, plus the two organisational files and
`GRAYBENCH_RECOVERY_CHECKPOINT.md`: refinement documents and the seven amendment blocks at the root (the zip stores the
amendments in `amendments/`; they are kept at the root here by the user's decision), and the audit evidence in
`evidence/audit6/` and `evidence/gobench/` (AUDIT6 stamps: 9/9 stored hashes match).

The evidence scripts **cannot be rerun here**: they import `../frozen` and `../gb5` (`evidence/audit6/common6.py`), which
are missing. Missing from this folder, and not found in a 2026-11-30 search of `~/Desktop`, `~/Downloads`, `~/Documents`,
iCloud Drive and other home project folders (do not invent their contents; ask the user):
- the six source-of-truth files: `architecture.md`, `project-overview.md`, `code-standards.md`, `ai-workflow-rules.md`,
  `progress-tracker.md`, `ui-context.md`;
- the final decision package `00_…` to `16_…` (incl. `00_GRAYBENCH_FINAL_DECISION.md`), `DECISION_AND_EVIDENCE.md`,
  the FIXATIONS document;
- `gb5/` (PREREG5, FREEZE5 manifest, `c3cg2.py`, `simx.py`, `tuned5.json`, `results/conf.csv`) and `frozen/gripsim2/`.

**Note 2026-12-03 (R1): the files listed above are now in the repo**, except the FIXATIONS document (not in the bundle;
still missing). Imported byte-identically from `GRAYBENCH_SOURCES_BUNDLE` and hash-verified; every copy is recorded in
`sim/PROVENANCE.json` (147 entries) and checked by `make verify-frozen`. Locations: the six source-of-truth files at the
root (unamended until R2); `docs/final-package/` (00–16, README, `results/`); `sim/gb5/` (PREREG5, FREEZE5, `c3cg2.py`, …);
`sim/frozen/` (research `exp/`, incl. `gripsim2/`); `docs/research/` (`DECISION_AND_EVIDENCE.md`, …); agent brief and
prompt library in `docs/agent/`. The text above is kept as history; R5 rewrites this file.

**Note 2026-12-03 (R3, D-023…D-026): layout migration.** Refinement documents are in `docs/refinement/`, the amendment
blocks in `docs/refinement/amendments/`, the checkpoint and `PLAN_2026-11-30.md` in `docs/history/`, the evidence in
`sim/audit6/` and `sim/gobench/` (runnable in place: `make sim-test`). Code: `cmd/`, `internal/`, `runner/graybench_runner/`.
Full old → new map: `PROJECT_FILE_INDEX.md` §5. Python is 3.13.18 in `.venv` (D-024).

Related material outside this folder (not imported; see `PROJECT_FILE_INDEX.md` §2): the draft report `.docx` above, and
an earlier CAPS-LB/GRIP research package in a local folder outside the workspace (path in the git-ignored `LOCAL_PATHS.md`) whose relationship to GrayBench is UNRESOLVED. Do not
treat either as authoritative or import from it without the user's decision.

`docs/history/PLAN_2026-11-30.md` (2026-11-30; `PLAN.md` until R3) is the working plan to Gate B0 (months 1–3): components, ordered steps, the B0 values quoted with
sources, conflicts and open questions. It is a plan, not a decision record; where it marks a value UNKNOWN, it stays
UNKNOWN until the missing documents are supplied.

## 3. Authority (R-001 precedence; highest first)

1. `00_GRAYBENCH_FINAL_DECISION.md` (missing here).
2. Later decision records: D-001…D-020 (`16_…`, missing) and R-001…R-022 (`docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md`).
   Dated amendment blocks `docs/refinement/amendments/AMENDMENT_*.md` carry these decisions into the source files and bind from 29 Nov 2026.
3. `architecture.md` / `project-overview.md` (missing) — as amended; their C3-CG v1 text is **historical** where it conflicts.
4. Frozen specs and evidence (PREREG5, FREEZE5, AUDIT6 stamps, stored results).
5. History / everything else.

Refinement report, action plan, acceptance matrix, risk register and strategy are **supporting/derived** documents: they
explain and plan, but a decision is binding only via 00, a D-/R- entry, or an amendment block. If a supporting document
disagrees with a decision record, the decision record wins — report the disagreement, do not edit either.

## 4. Mandatory reading by task

| Task | Read first |
|---|---|
| Anything | this file, `PROJECT_FILE_INDEX.md`, `docs/refinement/README_REFINEMENT.md` |
| Algorithm / Go core | `docs/refinement/amendments/AMENDMENT_architecture.md`, `AMENDMENT_code-standards.md`, decision log R-004–R-008, report §3, action plan P0-4, P1-1, P1-4, P1-5 |
| Integration / Envoy Gateway | `docs/refinement/amendments/AMENDMENT_architecture.md` A4, A6–A8, report §9 (re-verify every row against the pinned EG version), P0-1, P0-2 |
| Tests and gates | `docs/refinement/GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` (pass criteria are fixed), action plan milestone exit criteria |
| Experiments / research | decision log (experiment-set records, deviations), report §3, §11, §14, P0-3, P1-9, P1-10; raw evidence in `sim/audit6/` (pre-registrations, stamps, `results/`) and `sim/gobench/` |
| Implementation prompts | `docs/refinement/amendments/AMENDMENT_ai-workflow-rules.md` (read "C3-CG" as C3-CG2.1) |
| Planning / status | `docs/history/PLAN_2026-11-30.md` (months 1–3, Gate B0), `docs/refinement/amendments/AMENDMENT_progress-tracker.md`, action plan sequence |
| Risks / security | `docs/refinement/GRAYBENCH_UPDATED_RISK_REGISTER.md`, report §5 (threats T1–T19) |
| Console / UI | `docs/refinement/amendments/AMENDMENT_ui-context.md`, report §8 metric catalog (R-021) |
| Product / customers | `docs/refinement/GRAYBENCH_PRODUCT_AND_DEPLOYMENT_STRATEGY.md` (§9 evidence per claim, §10 what not to promise) |

## 5. Frozen — do not change without an explicit new recorded decision from the user

From report §14 and the decision log:
1. Problem identity and the six-component boundary.
2. C3-CG2 as system under test (C3-CG2.1 is its implementation version).
3. PREREG5 results, raw files and hashes (PREREG5_STAMP 22 files, FREEZE5 23 files).
4. Frozen simulator FREEZE3; seed sets (A 50000–50015, B 60000–60015, dev 70000–70007, validation 71000–71011,
   confirmatory 72000–72029, stress 73000–73019, EST-1 74000+); audit sets 69100–69199, 75000–78124. New sets start at 80000.
5. Tuned parameters (`tuned5.json`): queue exponent 1; Peak-EWMA τ 30 s; Prequal q 0.5; class-C3 a 0.25.
6. Detection/recovery constants: z 1.645, ln 1.5, ln 1.4, 2 fresh ticks, τ 4 s, τ²_γ 0.36, wmin 3; probe budget 1.5 %;
   guards ⌈R/2⌉ and ⌊R/2⌋.
7. Per-gateway default (D-018); shared global picker = research arm only.
8. Rejected mechanisms (00 §2, FIXATION 4); no ML in the core.
9. Fail-open semantics; class from trusted route configuration only; timestamps from different clock domains never subtracted.
10. Conditions C1–C5 and all gate thresholds (B0, C0, G-P, G-B2); acceptance criteria in the test matrix.
11. Evidence-level vocabulary; the AUDIT6 pre-registrations, stamps and results — everything under `sim/audit6/` and `sim/gobench/` (`evidence/` until R3) is
    read-only (its hashes are recorded in `AUDIT6_STAMP.json` / `AUDIT6_ADD1_STAMP.json`).
12. All existing documents in this folder: append-only; never rewritten or deleted; renamed or moved only with the
    user's explicit approval.

**Rejected — never implement (R-011, R-020, action plan "Do NOT implement"):** C3-CG v1 mechanisms (`G_eff·inf`, VOI probes,
3-tick I6, golden vectors from `caps_policies.C3Caps`); EnvoyPatchPolicy P2; HTTPRoute header stripping as the anti-spoof
control; z = 2.326 globally; 6 fresh ticks; γ test alone; shared picker as default; Raft/etcd/Redis or any coordinator;
ML noise models; adaptive switching; picker-side retries or hedging; Kafka/NATS; a second database; a service mesh; an OTel
collector stack; console routing controls; re-tuning any PREREG5 parameter on confirmatory or audit data.

**Not adopted, PREREG6 candidates only:** probes under util_high (`cand_probe_hot`, R-010); γ attribution + pod-level rule +
calibrated floor (R-011); epoch-age warm-up threshold; d-choice above R = 300. Adoption needs a recorded decision.

**Technical invariants to preserve:** I1 only allow-listed endpoints; I2 client headers never influence decisions; I3
`excluded_k ≤ ⌊R_k/2⌋` using the *current* allow-listed Ready count (R-005); I6 two fresh ticks; `failOpen: true` with
explicit `messageTimeout` and `processingMode`; early header removal via `ClientTrafficPolicy
spec.headers.earlyRequestHeaders.remove`; censor only UT, UR/UC, UF; receipts never bound by `x-request-id`; noise-calibration
gate (R-009) and AT-R03/R04, AT-K01, AT-K02 before any enforce-mode run.

## 6. Working procedure

- Inspect before editing. Name the exact files affected before any change.
- One bounded task at a time. No unrelated modifications, no speculative features or requirements.
- Do not start implementation or refinement work unless the user explicitly asks for it.
- Propose directory restructuring first; move nothing without explicit approval.
- Verify every meaningful change and report the actual commands and results.

## 7. Accuracy rules

- Never invent implementation status, metrics, results, references, dates or completed work.
- Label every claim with its evidence level: `SRC`, `UNIT`, `SIM`, `SEP`, `PROXY`, `K8S`, `RFAULT`, `CUST`, `PROD`, or
  NOT VERIFIED. Distinguish designed / planned / implemented / simulated / unit-tested / real-infrastructure-tested.
  Simulation results are always labelled `SIM`.
- Write UNKNOWN or NOT VERIFIED for missing information; state assumptions explicitly.
- Never resolve conflicting sources by guessing: cite both, apply R-001 precedence with evidence, or ask the user.
- Do not mix numbers from different experiments (e.g. EST-2 vs EST-2b false-accusation rates differ by design).

## 8. Mandatory verification for any edit the user requests (documents or code)

**Before editing:**
1. Read the relevant source document(s) in full for the affected section.
2. Identify the approved version (R-001 precedence, amendments, D-/R- entries).
3. Check dependent documents (use `PROJECT_FILE_INDEX.md` relationships).
4. Record the exact files to be modified.
5. Identify conflicts with frozen decisions. **If the edit conflicts with a frozen decision, stop and report; do not edit.**

**After editing:**
1. Re-read the modified content.
2. Compare it against the authoritative source.
3. Verify every numerical value and technical claim.
4. Check terminology and naming (C3-CG2 vs C3-CG2.1, test IDs AT-*, risk IDs RR-*, decision IDs R-/D-).
5. Check internal links and cross-references (§ numbers, file names, test/gate IDs).
6. Confirm no frozen material changed unintentionally (`git status` / `git diff --stat`; for `sim/audit6/` and `sim/gobench/`, also compare
   against the refinement zip or the AUDIT6 stamps).
7. Inspect the complete diff (`git diff`).
8. Run relevant validation commands or document checks.
9. Report what passed, what failed and what was not verified.

Never say verification succeeded unless it was performed. When external technical information is needed (e.g. Envoy
Gateway fields), use the official documentation for the pinned version, record URL and access date, and keep external
findings separate from project decisions.

## 9. Documentation rules

- Preserve historical records; superseded text is kept and the superseding amendment names it.
- New decisions are appended (new R-/D- entry or dated amendment block), never edited into old entries.
- Keep `PROJECT_FILE_INDEX.md` current when files are added; record handoff notes in this folder if needed
  (e.g. a dated `HANDOFF_<date>.md`), never only in chat or auto-memory.
