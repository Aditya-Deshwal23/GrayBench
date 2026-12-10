# CLAUDE.md — GrayBench permanent instructions (v2, 2026-12-03)

Read this file, then `docs/agent/GRAYBENCH_AGENT_BRIEF.md` §0 and §W, then the newest entry of `docs/agent/HANDOFF.md`.
Nothing from earlier chats, other accounts or personal memory counts: if it is not in this repository, it is UNKNOWN.
Task prompts: `docs/agent/GRAYBENCH_PROMPT_LIBRARY.md` (start every session with S0, end with S1).
v1 of this file (2026-11-30 with the 2026-12-03 notes) is in git history (`git show a37b4dd:CLAUDE.md`); where each v1
passage now lives: `docs/history/GRAYBENCH_RECOVERY_CHECKPOINT.md`, addendum "Phase R completed up to R5".

## 1. Project and current status
- **GrayBench** — Class-Aware Self-Healing Load Balancing Under Request-Class-Specific Gray Failures in Multi-Gateway
  Distributed Services. Two-year IPD research project (two students and a supervisor; roles RL, EL, SV); month 1 =
  December 2026. Verdict **SELECT WITH CONDITIONS** (C1–C5, `docs/final-package/00_GRAYBENCH_FINAL_DECISION.md`).
  System under test **C3-CG2**, implemented as **C3-CG2.1** (= C3-CG2 + share-snapshot re-base on a pod epoch change,
  R-004); PREREG5 results remain results of C3-CG2.
- Architecture (as amended, `architecture.md` Amendment A1–A11): a picker service behind Envoy Gateway ext_proc.
  P2 = EnvoyExtensionPolicy ext_proc + BackendTrafficPolicy Endpoint Override (LeastRequest fallback); P1 = Gateway API
  Inference Extension; P3 = standalone Envoy, research only. Gate C0 selects P1 or P2 (tie-break P2); on EG v1.9.4 it evaluates P2, P3 as fallback (D-033). Per-gateway
  pickers with pooled evidence via an idempotent evidence exchange; two replicas for HA.
- Status: Phase R complete (2026-12-03); M0.1–M0.3 done (2026-12-03); M1.1–M1.6 done (2026-12-05); P-M1.7 testbed
  stabilisation (workspace task, 2026-12-05) **not accepted**: CPU budget v2 + calibration v2 (D-039–D-041) gave 12/20
  healthy runs PASS at 80 req/s (20/20 needed); P-M2.1 runner core done with a functional-only smoke on the D-042
  development host (`K8S-dev`, not a measured result); M2.2 done; M2.3a done with a known limitation (AT-R03 v1, `SIM`);
  M3 in progress (Gate A: 0 of 8 interviews); M12.0–M12.2 done, M12.4 in part (console API and web, D-045, D-046);
  console paused after task C2 (D-047), then made the product interface by D-056 (2026-12-08;
  stage 1 done: demo-data fixtures `console/demo-data/v1`, three design directions in `docs/design/EXPLORATIONS.md`);
  frontend frozen after stage 1 by D-057 (2026-12-08): no direction picked, stages 2–3 wait until the user asks,
  research work goes on; C3 stage 2 done 2026-12-10 (D-067: Switchyard production console; it can start one
  allow-listed healthy functional check on the Mac; frozen again by D-068; first real console runs 2026-12-10, started
  by the user: 2 × PASS 6/6, cleaned up, `K8S-dev`, functional only);
  M5.1 done functionally on the D-042 development host (picker stub on P2,
  `PROXY` + `K8S-dev`: AT-I01 99.90 %, AT-I07, AT-I09; D-048, D-049); per-gateway key = Envoy pod IP (D-052);
  P-M1.7c (Mac qualification trial, 4-CPU profile M4, D-053) stopped before its series: R_q = 90 by the svc-only
  load rule, where Postgres saturates and the calibration re-check failed (TESTBED §12.3); P-OPS1a (2026-12-08,
  D-054, D-055; resolves index §3 row 31): a 4-core GitHub Codespace (AMD EPYC 7763, 2 cores × 2 SMT threads)
  **qualifies under profile M4 at R_q = 55 req/s** (busiest-pod rule; calibration on that host 7 000 / 240 000 / 257;
  series 20/20 PASS 6/6, c_w max/min 1.051; `K8S`, qualification, not B0; TESTBED §13); D-042 superseded for exactly
  that host type and profile, the Mac stays a development host; P-OPS1b (2026-12-08): campaign protocol D-058 (user
  decision, supervisor to confirm; TESTBED §13.8): host calibration overlays selected by `TESTBED_HOST` (m4 without it
  refused), deploy record, scripted session admission (`tools/it/host_admission.py`; `UNIT`, Mac negative test only,
  not yet run on a codespace; D-058 confirmed by the supervisor); AT-R03 v2 (D-059, 2026-12-08): estimator built (`UNIT`),
  final `SIM` validation FAIL on interval coverage (bias met, σ = 0 clean); D-060: at B0 the v2 point estimate is
  reported (interval approximate), a v2.1 interval is required before any AT-R03 gate; next P-M2.3b (B0 pilot and
  freeze, supervisor to confirm); no B0, A/A or pilot run exists. Details:
  `progress-tracker.md` §2 + Status log (D-029) and HANDOFF.
- Evidence so far: `SRC`, `UNIT` and `SIM`; `K8S` for the testbed infrastructure (kind + EG v1.9.4 + 2 Envoy
  replicas, M1.1), for loadgen at 1 000 req/s against the two Envoy pods (no backend, all 404; M1.6) and for svc behind
  Envoy Gateway on kind (4 classes, Toxiproxy sidecars, depstub, Postgres; healthy p99 within SLO at 80 req/s, D-036 — 300 req/s
  not feasible on the 8-CPU Docker VM; calibration v1 D-035, v2 D-040 with CPU budget v2 D-039; M1.3). Healthy runs at 80
  req/s pass only intermittently on the Mac (P-M1.7: 10/20 and 12/20; P-M1.7b: 6/10 without and 9/10 with the light
  sampler; svc CPU per request drifted 12.0 → 17–22 ms), so the Mac is a development host (D-042): its runs give
  functional evidence (`K8S-dev`), never measured claims. `PROXY` + `K8S-dev` (functional only): the picker **stub**
  (uniform random Ready endpoint, no C3-CG2.1 logic) ran behind Envoy Gateway ext_proc on P2 (arm `c3cg_pergw`: AT-I07
  24/24, AT-I09 0 violations, AT-I01 9 990 / 10 000 = 99.90 %; D-049–D-051); no latency or overhead number is claimed.
  The P-M2.1 smoke exercised healthy and F-CPU traffic on kind, functionally only (`K8S-dev`); receipt v2 logging was
  exercised on kind at 80 req/s for 60 s (`K8S`, M1.4). Code includes the P-M2.1 runner (specification, freeze,
  resumable orchestration, Kubernetes backend, collection/reporting, seed CLI; `UNIT`), the runner statistics and the
  AT-R03/AT-R04 replay tooling (`UNIT` + `SIM`, M2.2, M2.3a), the pure typed-clock/receipt `internal/feedback` package,
  svc (`internal/svc`, `cmd/svc`, Helm chart, `graybench routes render`; `UNIT` + `K8S`), the loadgen
  (`internal/loadgen`, `cmd/loadgen`, `UNIT` + `K8S`), the picker stub and `graybench arms` (`UNIT`), the
  class-table loaders (`internal/classes`, `graybench_runner.classes`, `UNIT`, D-034), the console API (GET endpoints
  plus the one D-067 start action; `UNIT` + `K8S-dev`) and the Switchyard web (`UNIT`; D-045–D-047, D-067), the B0
  analysis (unit tests on SYNTHETIC data) and the C3-CG2.1 golden-vector generator
  with 234 vectors (`sim/golden`, `SIM`). No C3-CG2.1 picker has run outside simulation; no B0, A/A, pilot or Gate C0
  run exists; Gate A: 0 of 8 interviews. Never state more.

## 2. Standing rules (set by the user; apply to all work)
1. **Superseded by the user on 2026-12-03 (push policy, user-authored):** after a task's acceptance criteria pass and its
   local commits exist, run exactly `git push origin main` without asking. Never force-push; never push when any check or
   `make verify-frozen` fails; never push secrets, `LOCAL_PATHS.md`, `.claude/settings.local.json`, `.venv/`, `.tools/`,
   `bin/` or testbed raw run data (frozen `sim/` evidence is not raw data). Open publication accepted (00 §12). Releases
   (P-M14.6) still need explicit instruction. Task prompts are pre-approved: do not stop for plan approval unless a check
   fails, a frozen item would change, or a document conflict needs a decision.
   Recorded as D-022 (`progress-tracker.md`, decision-log continuation); it supersedes the 2026-11-30 "never push" rule.
2. Never invent results, status, numbers, references, dates, interviews or completed work. Never mix numbers from
   different experiment sets (e.g. EST-2 vs EST-2b false-accusation rates differ by design); cite the set.
3. Label every claim with its evidence level: `SRC`, `UNIT`, `SIM`, `SEP`, `PROXY`, `K8S`, `RFAULT`, `CUST`, `PROD`,
   or UNKNOWN / NOT VERIFIED / NOT RUN. Simulation is always `SIM`. Distinguish designed / planned / implemented /
   simulated / unit-tested / real-infrastructure-tested (brief §F5).
4. Never change a frozen value or a recorded decision without the user's explicit approval, recorded as a D-row
   (brief §A4). Conflict with a frozen item ⇒ stop and report; do not edit.
5. Inspect before editing; one bounded task; no unrelated edits, renames or reformatting; no speculative features. Do
   not start implementation or refinement work the user (or the task prompt) did not ask for.
6. Run commands and paste real output; never weaken, skip or delete a failing test.
7. After every change, run the context sync (brief §W5); a task is unfinished until the context files match the repo.
8. GrayBench only — never WarmPath, the HAProxy/SHLB project, the CAPS-LB predecessor folder or other projects. The
   draft report `.docx` and the CAPS-LB/GRIP folder (paths in the git-ignored `LOCAL_PATHS.md`) are not authoritative;
   import nothing from them without the user's decision.
9. Read-only: `sim/frozen`, `sim/gb5`, `sim/audit6`, `sim/gobench`, `docs/final-package`, `docs/refinement`,
   `docs/research`, `docs/history` (dated addenda only where a prompt says so). Never format or lint them.
10. Documents conflict ⇒ apply R-001 precedence (brief §A1), quote both, ask the user. Never resolve by guessing.

## 3. Where things are (complete map: `PROJECT_FILE_INDEX.md`)
| Need | Path |
|---|---|
| Decision, conditions | `docs/final-package/00_GRAYBENCH_FINAL_DECISION.md` (+ `docs/refinement/amendments/AMENDMENT_final-package.md`) |
| Decision logs | `docs/final-package/16_…` (D-001…D-020), `docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md` (R-001…R-022), continuation at the end of `progress-tracker.md` (D-021…) |
| Design | `architecture.md` (+ amendment), `docs/final-package/{04,05,06,09,10}_…` |
| Tasks, gates, tests | `progress-tracker.md` (§2 tasks, §4 kill rules, Appendix AT, Status log at the end), `docs/refinement/GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` |
| Refinement (report, action plan, risks, strategy) | `docs/refinement/` (+ `amendments/`, the seven 2026-11-29 blocks) |
| Code rules | `code-standards.md` (+ amendments), `.github/instructions/` |
| Prompt rules | `ai-workflow-rules.md` (+ amendment: read "C3-CG" as C3-CG2.1) |
| Console | `ui-context.md` (+ amendment) |
| Frozen code/data | `sim/` (`sim/PROVENANCE.json`, `make verify-frozen`, `make sim-test`) |
| Experiments | `experiments/README.md`, `experiments/SEED_REGISTRY.md`, `experiments/b0-realism/` |
| Versions | `deploy/VERSIONS.md` |
| Testbed machine, C1, run-data path | `deploy/TESTBED.md` |
| Reading list per task | brief §0.3 |
| History | `docs/history/` (recovery checkpoint, `PLAN_2026-11-30.md`), `docs/research/` |
| Session log | `docs/agent/HANDOFF.md` |

## 4. Authority (R-001)
00 > decision records (D-001…D-020, R-001…R-022, D-021+) and dated amendment blocks > `architecture.md`,
`project-overview.md` as amended (C3-CG v1 text is history) > frozen specs and evidence > history. Supporting documents
(refinement report, action plan, matrix, risk register, strategy) explain and plan; they never override a decision. If a
supporting document disagrees with a decision record, the decision record wins — report it, do not edit either.
Domain-binding files (`code-standards.md`, `progress-tracker.md`, `ai-workflow-rules.md`, `ui-context.md`, final
package 01–15) yield to the levels above (brief §A1).

## 5. Frozen and rejected (full lists: brief §F)
Frozen: problem identity and six components; C3-CG2/C3-CG2.1; PREREG5 results and hashes (22 + 23); FREEZE3; seed sets
(A 50000–50015, B 60000–60015, dev 70000–70007, validation 71000–71011, confirmatory 72000–72029, stress 73000–73019,
EST-1 74000+, audit 69100–69199 and 75000–78124; new sets from `experiments/SEED_REGISTRY.md`); tuned values (queue
exponent 1, Peak-EWMA τ 30 s, Prequal q 0.5, class-C3 a 0.25; brief §F1); detection constants (z 1.645, ln 1.5,
restore ln 1.4 for 3 ticks, 2 fresh ticks, τ 4 s, τ²_γ 0.36, W_min 3, probe 1.5 %, guards ⌈R/2⌉/⌊R/2⌋); per-gateway
default (D-018); fail-open; class from routes only; clock rule; C1–C5 and all gate thresholds; acceptance criteria;
evidence vocabulary; the AUDIT6 sets and everything under `sim/`; all existing documents append-only (except Appendix AT
status, D-026; task status = new rows in the tracker Status log, D-029; the tracker prefix incl. §2 is frozen).
Rejected: C3-CG v1 mechanisms (`G_eff·inf`, VOI probes, 3-tick I6, golden vectors from `caps_policies.C3Caps`),
leases/certificates, EnvoyPatchPolicy for P2, route-only header stripping, z 2.326, 6 ticks, γ alone, shared picker by
default, coordinators (Raft/etcd/Redis), ML, adaptive switching, picker retries/hedging, Kafka/NATS, second database,
service mesh, OTel stack, console routing controls, re-tuning on confirmatory/audit data.
Not adopted (PREREG6 candidates only, brief §F3): probes under util_high, γ attribution + pod rule + floor, epoch-age
warm-up, d-choice above R = 300.
Invariants I1–I12 (brief §F4), notably: I3 uses the *current* allow-listed Ready count (R-005); I6 two fresh ticks;
`failOpen: true` with explicit `messageTimeout` and `processingMode`; early header removal via `ClientTrafficPolicy
spec.headers.earlyRequestHeaders.remove`; censor only UT, UR/UC, UF; receipts never bound by `x-request-id`; noise gate
(R-009) and AT-R03/R04, AT-K01, AT-K02 before any enforce-mode run.

## 6. Working procedure (brief §W)
W1 inspect (git status/log, tree, `make verify-frozen`, read sources, search before creating) · W2 plan; task prompts
are pre-approved (rule 1): stop only if a check fails, a frozen item would change or a document conflict needs a
decision — and for moves/deletes, authoritative-document edits, decisions or data-producing testbed runs that the
prompt does not itself request · W3 smallest complete change · W4 verify (`make check`, `make verify-frozen`, ITs) ·
W5 context sync · W6 report + local commit, then push per rule 1.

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
never edited into old entries. Keep `PROJECT_FILE_INDEX.md`, `README.md`, the tracker and HANDOFF current. Handoff
notes go in `docs/agent/HANDOFF.md`, never only in chat or auto-memory. Local-only paths live in the git-ignored
`LOCAL_PATHS.md`.
