# GrayBench — plan to Gate B0 (months 1–3)

Written 2026-11-30. Planning only: no code has been written, no run has been made, nothing has been pushed.

**Sources.** The workspace has **no `docs/` folder**. This plan is built from the documents present at the root and in
`evidence/` (inventory in `PROJECT_FILE_INDEX.md`). The documents that define most B0 details — `architecture.md`,
`progress-tracker.md`, `ui-context.md`, the final package `00_…`–`16_…` (incl. `07_EXPERIMENTAL_PROTOCOL.md`), and
`gb5/` / `frozen/` — are **missing** (`GRAYBENCH_RECOVERY_CHECKPOINT.md` §3, §9). Everything those documents would supply is
marked **UNKNOWN** below; nothing is filled in from memory or the simulator.

**Labels.** Every result cited is labelled `SIM` (simulated), `UNIT` (unit-tested) or `REAL` (real testbed). No `REAL`
result exists yet. Project rules for all work: never push to a remote; never invent results; label every result; never
change a frozen value without asking.

---

## 1. The six components

The documents confirm a "six-component boundary" (report §12, §14 item 1) but the component list itself is in the missing
`architecture.md`. The six below are the ones you named; each is also mentioned in the present documents.

| Component | Role (from present docs) | Language | Folder | Status | Needed for B0? |
|---|---|---|---|---|---|
| **svc** + feedback middleware | Test backend service with request classes; middleware emits receipts (receipt v2 `inf`, `acnt`); echoes serving pod in testbed only | Go — report §12 ("Go (picker, svc, faultd, loadgen)"); PostgreSQL used by svc — report §12 | UNKNOWN | Designed (design doc missing); **not built** (report §1) | Yes — middleware with receipt logging (action plan P0-3, "Depends on: M1.4 middleware") |
| **loadgen** | Generates the workload; latency measured at the client (strategy §4 Stage 1) | Go — report §12 | UNKNOWN | Designed; **not built** (report §1) | Yes |
| **picker** | C3-CG2 (implemented as C3-CG2.1) behind Envoy Gateway ext_proc | Go — report §12; Go core path `internal/core/state`, `internal/feedback` (action plan P0-4, P1-4) | `internal/…` partly named; rest UNKNOWN | Designed; **not built** (report §1). Only a benchmark re-implementation of the arithmetic exists (`evidence/gobench/`, `UNIT`) | **No** (R-017: B0 does not depend on the picker) |
| **faultd** | Injects faults into the testbed; token auth + NetworkPolicy; testbed only, never in the product chart (report §5 T11) | Go — report §12 | UNKNOWN | Designed; **not built** (report §1) | Yes |
| **runner** | Orchestrates scenarios, A/A runs, replay, power, statistics (`python -m runner.replay`, `runner.power`) | Python — report §12 ("Python (runner, stats, sim)"); PostgreSQL — report §12 | `runner/` (Python module, implied by `python -m runner.replay`, action plan P0-3) | Designed; **not built** (report §1) | Yes |
| **console** | Strictly read-only UI showing only catalog metrics with age/stale state (`AMENDMENT_ui-context.md`) | **UNKNOWN** — FastAPI and React are listed as existing stack (report §12) but not assigned to a component in the present docs | UNKNOWN | Designed; **not built** (report §1) | Not required by the B0 criterion; the A/A noise panel (§5.6) is optional display |

Other folders named in the docs: `deploy/` incl. `deploy/VERSIONS.md` (report §9), `sim/` (action plan M0), `runs/aa/`
(action plan P0-3 verify command). The overall repository layout is UNKNOWN.

---

## 2. Month 1–3 work to reach Gate B0, in order

Order follows the action plan's dependency sequence (`GRAYBENCH_P0_P1_P2_ACTION_PLAN.md`, "Dependency-aware
implementation sequence") and `AMENDMENT_progress-tracker.md` §2. The full M1/M2 task list is in the missing
`progress-tracker.md`; only the tasks named in present documents are listed. **⛔ = blocked by missing material.**

| # | Step | Source | Output | Blocked? |
|---|---|---|---|---|
| 0 | **Step 0 (week 1):** append the dated amendments to the six source files; tracker decision log lists R-001…R-022 | action plan P1-7, milestone table "Step 0" | Amended source files | ⛔ source files missing; also needs your explicit approval |
| 1 | **M0.2:** import `gb5/` and `audit6/` with the simulator unchanged; record SHA-256 (PREREG5_STAMP, FREEZE5, AUDIT6_STAMP); `sim/` hashes match FREEZE3/PREREG5/AUDIT6 | `AMENDMENT_ai-workflow-rules.md` P02; `AMENDMENT_progress-tracker.md` §2; action plan milestone "M0" | Frozen simulator available for the B0 replay | ⛔ `gb5/`, `frozen/` missing |
| 2 | **M0.3:** golden vectors from C3-CG2.1 incl. ≥ 3 epoch-change vectors; parity on all 540 stored `c3cg2_pg` rows | `AMENDMENT_ai-workflow-rules.md` P03; action plan milestone "M0" | Golden vectors (used at M6, **not by B0**) | ⛔ `gb5/` missing. Could be deferred past B0 — your decision (Q3) |
| 3 | **M1.1:** pin versions (Envoy Gateway, Envoy, Kubernetes/kind) in `deploy/VERSIONS.md`; re-verify every row of report §9 against the pinned EG version's docs and record each result | `AMENDMENT_ai-workflow-rules.md` P05; report §9 | Version pin + verification record | Version choice is yours (Q4) |
| 4 | **M1: testbed** — cluster with Envoy Gateway and the svc Deployment | action plan sequence "Step 2 M1-M2: testbed …" | Running testbed | Testbed spec (pods, gateways, routes) UNKNOWN (§3) |
| 5 | **M1.4: svc + feedback middleware**, with per-request receipt logging | action plan P0-3 "Depends on: M1.4 middleware"; sequence "middleware with receipt logging" | svc image | Receipt v2 spec (`06` §4) missing; class table UNKNOWN |
| 6 | **faultd** — the five B0 fault types | sequence "faultd" | faultd image | Only 3 of 5 fault types named (§3) |
| 7 | **loadgen** | sequence "loadgen" | loadgen image | Workload mix UNKNOWN |
| 8 | **runner** — scenario execution, run IDs, raw logs, statistics | sequence; `AMENDMENT_ai-workflow-rules.md` P12 | runner package | B0 protocol / seed count UNKNOWN |
| 9 | **M2.1: baseline** runs | action plan P0-3 "Depends on: … M2.1 baseline" | Per-class baseline p99 (`REAL`) | Definition of "baseline" UNKNOWN (Q6) |
| 10 | **M2.3: A/A runs** with receipt logging; slow-noise sd per class and per pod; offline replay through the frozen estimator (`python -m runner.replay --receipts runs/aa/*.jsonl --rule frozen`) | `AMENDMENT_progress-tracker.md` §2; action plan P0-3; `AMENDMENT_ai-workflow-rules.md` P12 | AT-R02, AT-R03, AT-R04 results (`REAL`) | Replay ⛔ needs the frozen estimator from `gb5/`/`frozen/` |
| 11 | **Fault-realism runs:** each of the 5 fault types, affected-class and other-class p99 vs baseline | matrix AT-R01 | AT-R01 result (`REAL`) | — |
| 12 | **Gate B0 evaluation (month 3):** report AT-R01…R04; evaluate gate P0-3 | matrix §8; action plan milestone "Gate B0" | B0 decision record | If B0 fails: re-scope to a fault-characterisation study (risk register RR-04) |

Not needed for B0: picker, console, Gate C0 work, Go core (R-017; action plan sequence puts them after B0).

---

## 3. Frozen values needed for B0

Quoted exactly; source = file and section. "Frozen" status per report §14 item 11 ("all gate thresholds (B0, …)").

### 3.1 B0 pass criterion

| Value | Quote | Source |
|---|---|---|
| Gate timing | "G-B0 (month 3)" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §8 |
| Gate rule | "≥ 3 of 5 fault types class-specific and A/A passes; **AT-R03 and AT-R04 reported** (they gate enforce mode, not B0)" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §8 |
| Fault realism (H1) | "≥ 3 of 5 fault types: affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §5, AT-R01 |
| Same, milestone form | "unchanged: ≥ 3 of 5 fault types give affected-class p99 ≥ 2× baseline with every other class ≤ 1.25×, and the A/A control passes (two identical arms do not differ); **added:** slow-noise sd and replayed false-accusation rate reported, gate P0-3 evaluated" | `GRAYBENCH_P0_P1_P2_ACTION_PLAN.md`, "Milestone exit criteria", Gate B0 row |
| Same, research form | "Keep: affected class p99 ≥ 2× baseline, every other class ≤ 1.25×, in ≥ 3 of 5 fault types" | `GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` §11, "Fault isolation" row |
| A/A control | "Two identical arms do not differ (95 % CI includes 0)" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §5, AT-R02 |
| Slow-noise level (reported at B0) | "sd of decayed means minus the i.i.d. prediction ≤ 0.10 log-units, per class and per pod" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §5, AT-R03 |
| Replayed false accusations (reported at B0) | "Frozen rule on logged A/A receipts ≤ 0.02 per healthy cell-hour" | `GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md` §5, AT-R04 |
| Consequence of the noise gate | "If it fails, no enforce-mode run until a PREREG6 candidate passes; if none passes by G-P (month 12), the existing G-P rule applies" | `GRAYBENCH_REFINEMENT_DECISION_LOG.md`, R-009 |
| If B0 fails | "Re-scope to a fault-characterisation study (existing)"; trigger "< 3 of 5 fault types pass H1" | `GRAYBENCH_UPDATED_RISK_REGISTER.md`, RR-04 |

### 3.2 Fault catalogue

| Value | Quote | Source |
|---|---|---|
| Number of fault types | "≥ 3 of 5 fault types" | matrix AT-R01 |
| F-DBPOOL | "DB-pool exhaustion on one pod … F-DBPOOL in B0 (AT-R01)" | report §6 (Area D table) |
| F-CPU | "CPU contention on one pod … F-CPU (AT-R01)" | report §6 |
| F-LOCK | "Lock contention (one class) … F-LOCK" | report §6 |
| Fault types 4 and 5 | **UNKNOWN** — not named in any present document | expected in `07_EXPERIMENTAL_PROTOCOL.md` / `architecture.md` (missing) |
| Fault parameters (intensity, duration, target pod, schedule) | **UNKNOWN** | missing documents |
| Negative controls (M8.5/M11, not B0) | "Class-wide dependency slowdown, fleet-wide CPU and a 3-of-5-pod majority fault → 0 exclusions" | matrix AT-R07 |

Not the B0 catalogue: the Stage-1 external faults ("Toxiproxy on dependencies, a `stress-ng` container co-located with one
pod for CPU, a DB connection-hog job for pool exhaustion, network delay on one pod" — strategy §4 Stage 1) are for customer
assessments. Whether B0 uses the same tools is UNKNOWN (Q5).

### 3.3 Request classes

| Value | Quote | Source |
|---|---|---|
| Testbed class list | **UNKNOWN** — the class table is defined in `architecture.md` §4 ("Class table generated once (architecture §4)", report §4), which is missing | — |
| Customer example (not the testbed) | "request classes with distinguishable resource behaviour (e.g. search on CPU, export on locks, reads on cache, writes on a DB pool)" | strategy §1 |
| Testbed size, illustrative | "a testbed with R = 5 and K = 4 (20 cells)" | report §3, A-1 — used in a rate calculation; not stated as the frozen spec |
| Class assignment | "class from trusted route configuration only" | report §14 item 10 |
| Idempotent flag | "Keep the class-table `idempotent` flag" | risk register RR-23 |

### 3.4 Routes

| Value | Quote | Source |
|---|---|---|
| Route per class | "per-class HTTPRoutes" | strategy §4 Stage 3 |
| Fallback LB | "Fallback LB = per-route LeastRequest" | report §9, configuration checklist |
| Route names, paths, hostnames | **UNKNOWN** | missing `architecture.md` |

### 3.5 SLOs

| Value | Quote | Source |
|---|---|---|
| Per-class SLOs | **UNKNOWN** — no SLO value appears in any present document. The audit code imports a constant `SLO` from `gripsim2.model` (`evidence/audit6/aud1.py`), i.e. a simulator value whose content is not available | — |

### 3.6 Conflicts and ambiguities (listed, not resolved)

| # | Topic | Statement A | Statement B |
|---|---|---|---|
| C1 | Is the noise gate part of B0? | "AT-R03 and AT-R04 reported (they gate enforce mode, not B0)" — matrix §8 | "Make the noise-calibration replay part of Gate B0 (month 3)" — report §16 item 3; "gate P0-3 evaluated" — action plan milestone table |
| C2 | Envoy Gateway version | "The architecture pins v1.9.x" — report §9 | "Envoy Gateway's current docs install **v1.10.0**" — report §9; resolution deferred to "M1.1" |
| C3 | Purpose of the A/A run | "Planned in B0 (MDE)" — report §11 | "Two identical arms do not differ (95 % CI includes 0)" — matrix AT-R02 (a pass/fail test) |
| C4 | "Deterministic" picker | Your description: "deterministic fail-open per-request endpoint picker" | Present docs never call it deterministic; they mention "the same RNG stream" (report §7), a "random nonce" (action plan P1-5) and d-choice sampling. Deterministic given a seed? UNKNOWN |

**Decisions recorded after this plan was written (2026-11-30, by the user):** C1 → matrix reading (the noise gate is
reported at B0 but is not part of the B0 pass/fail decision; `experiments/b0/PREREG-B0.md` §12). C2 → Envoy Gateway on
the 1.9 line, pinned v1.9.4 (`deploy/VERSIONS.md`). B0 baseline, seeds and run counts (questions 6–7) → approved as
proposed in `experiments/b0/PREREG-B0.md` §12.

---

## 4. Open questions for you

1. **Missing documents.** Can you supply the final package (`00`–`16`), the six source files and `gb5/` / `frozen/`? Without them the B0 class table, routes, SLOs, fault types 4–5, fault parameters and the B0 protocol stay UNKNOWN, and the AT-R04 replay cannot run.
2. **`docs/` folder.** You mentioned `docs/`; none exists. Did you mean the root documents, or is there a `docs/` folder elsewhere?
3. **Order of M0 vs B0.** M0.2 / M0.3 are blocked. Should M1–M2 testbed work start while M0 waits, with M0.3 (golden vectors, needed only at M6) deferred?
4. **Envoy Gateway version** for the M1.1 pin: v1.9.x (architecture) or the current release (C2)?
5. **Fault tooling.** Should faultd implement all five B0 faults, or may B0 use external tools (Toxiproxy, `stress-ng`, DB connection-hog) as in Stage 1?
6. **Definition of "baseline"** in "≥ 2× baseline": the same class on the same pod with no fault, a pre-fault window of the same run, or a separate baseline run?
7. **Seeds and runs for B0.** How many runs per fault type and for A/A? (R-016's `n = max(10, n_power)` applies to the real confirmatory study, not explicitly to B0.)
8. **C1:** is B0 passed when the noise gate fails but H1 and A/A pass (matrix reading), or must the noise gate also pass?
9. **Console language** (FastAPI + React?) and whether any console work belongs in months 1–3.
10. **Repository layout** and folder names for svc, loadgen, faultd, runner, console.
11. **Step 0** (appending amendments): proceed once the source files arrive, or keep the amendments as separate files?
12. **Project rules.** Should "never push to a remote" and your other rules above be added to `CLAUDE.md` so every session sees them?
