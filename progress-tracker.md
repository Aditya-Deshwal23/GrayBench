# GrayBench — Progress Tracker, Roadmap and Gates

> Source of truth #4 of 6. This file records **verified** status only. A task is `done` only when its acceptance criteria passed and the command output is pasted in the task report. Update rules are in §9.

## 1. Current verified status (28 Nov 2026)

| Item | Status | Evidence level | Where |
|---|---|---|---|
| Event-driven simulator (`gripsim2`), 34 unit tests incl. M/M/c vs Erlang-C, invariants, determinism, leakage scan | done | Unit-tested | research package `exp/` |
| GRIP-3 study: 6 640 runs, ~107.7 M simulated requests, pre-registered (B1 failed) | done | Simulator-tested | research package (earlier) |
| Decision experiment A: 22 arms × 9 scenarios × 16 seeds = 3 168 runs, 52.5 M requests, 0 failed runs | done | Simulator-tested | `exp/results3/` |
| Native-first operator experiment B (fresh seeds): 1 440 runs, 23.8 M requests; decision D4 (killed) | done | Simulator-tested | `exp/results4/` |
| Multi-gateway contamination audit: 200 runs | done | Simulator-tested | `filter_contamination.csv` |
| CAPS reference-controller defect reproduction: 10 of 12 reproduced, 1 not reproduced as stated, 1 not testable in that module | done | Unit-tested | `caps_defects.json` |
| GrayBench repository | **not started** | — | — |
| Anything on Envoy, Envoy Gateway, Kubernetes, real faults | **not started** | — | — |
| Customer interviews | **not started** (none held, none invented) | — | §6 |

## 2. Milestones and task list

Status values: `todo` · `in-progress` · `blocked` · `done`. Evidence levels as in `project-overview.md` §9.

| ID | Task | Depends on | Acceptance criteria | Status | Evidence | Date |
|---|---|---|---|---|---|---|
| **M0** | **Bootstrap** | | | | | |
| M0.1 | Repo skeleton, six docs at root, `AGENTS.md`, `.github/copilot-instructions.md`, path-scoped instructions, Makefile, CI with `make check` | — | `make check` green on empty packages; files match `code-standards.md` §2 | todo | | |
| M0.2 | Import `sim/` (gripsim2 + tests) from the research package | M0.1 | `pytest -q sim` passes; stored cell `cell2/c3caps/50003` reproduces np99_aff 0.595726 exactly | todo | | |
| M0.3 | Golden-vector generator for C3-CG (inputs, estimates, states, decisions) | M0.2 | ≥ 200 vectors covering FULL/EXCLUDED/STAGE transitions, fleet-wide and class-wide negatives | todo | | |
| **M1** | **Testbed foundation** | | | | | |
| M1.1 | kind cluster + Envoy Gateway v1.9.x pinned, 2 Envoy replicas; `deploy/VERSIONS.md` | M0.1 | `make kind-up` from clean machine < 10 min; versions + image digests recorded | todo | | |
| M1.2 | `deploy/classes.yaml` + schema + Go/Python loaders | M0.1 | invalid files rejected with clear errors (tests) | todo | | |
| M1.3 | `svc`: 4 endpoint families on cache, Postgres pool (8), CPU, dependency via Toxiproxy; admission semaphore C = 8 | M1.1, M1.2 | each family's healthy p99 within its SLO at 300 req/s; pod UID echoed in a response header | todo | | |
| M1.4 | Feedback middleware (`architecture.md` §5) | M1.3 | unit tests: boundaries, outcome codes, single-clock types; header removed when feature flag off | todo | | |
| M1.5 | `faultd`: F-CPU, F-POOL, F-LOCK, F-DEP, F-CACHE, F-MEM; token-protected admin port | M1.3 | each fault start/stop/ramp logged; unauthenticated call refused | todo | | |
| M1.6 | `loadgen`: open-loop Poisson, class mix, per-gateway shares, sizes, JSONL log, seed-deterministic | M1.2 | same seed ⇒ identical schedule (test); achieved rate within 2 % of target at 1 000 req/s | todo | | |
| **M2** | **Gate B0: fault realism (month 3)** | | | | | |
| M2.1 | Runner: spec, freeze, orchestrate, collect (baseline arm only) | M1.* | resumable runs; FREEZE refuses dirty tree | todo | | |
| M2.2 | Analysis port (paired log-ratio t-CI, bootstrap regret) with golden tests on stored simulator CSVs | M0.2 | reproduces `gate4_eval.json` values to 1e-9 from `test4_by_seed.csv` | todo | | |
| M2.3 | Fault-realism experiment (H1) + A/A test | M2.1, M2.2, M1.5 | prereg file frozen first; report H1 pass/fail per fault type | todo | | |
| **M3** | **Gate A: customer validity (months 1–3, parallel)** | | §6 protocol; ≥ 5 of 8 | todo | | |
| **M4** | **Native baselines (months 3–5)** | | | | | |
| M4.1 | Per-class HTTPRoutes + LeastRequest and BackendUtilization policies verified against the pinned EG API reference | M1.1 | `kubectl get` shows Accepted/Programmed; request share changes when a pod reports high utilisation | todo | | |
| M4.2 | ORCA per-request emitter in `svc` (format verified against pinned Envoy docs) | M1.4 | Envoy weights move (observed via admin stats) in a controlled test | todo | | |
| M4.3 | Per-class Peak-EWMA via contrib image + patch policy, or documented fallback to P3 | M4.1 | arm runs end-to-end or a decision-log entry explains P3 | todo | | |
| **M5** | **Gate C0: integration spike (month 5)** | | | | | |
| M5.1 | Picker stub (random allow-listed pick) through P1, else P2, else P3 | M1.*, M4.1 | endpoint echo match ≥ 99.9 % of 10 000 requests | todo | | |
| M5.2 | Feedback transport decision: in-band response header vs out-of-band stream | M5.1 | decision-log entry with measured evidence | todo | | |
| M5.3 | Fail-open, spoof and overhead measurement | M5.1 | kill picker → 0 added non-2xx; 0/1 000 forged dispatches; added p99 ≤ 2 ms at 1 000 req/s | todo | | |
| **M6** | **C3-CG core (months 6–8)** | | | | | |
| M6.1 | `internal/feedback` codec + validation (pure) | M0.1 | fuzz: never panics; every rejection reason covered | todo | | |
| M6.2 | `internal/c3cg` cells + inference | M0.3 | golden parity on inference vectors | todo | | |
| M6.3 | Attribution + state machine + invariants I3–I6 | M6.2 | golden parity; property tests for I3–I6 | todo | | |
| M6.4 | Probe budget + scoring + censoring | M6.3 | property test I7; parity on decisions | todo | | |
| M6.5 | Full golden parity suite in CI | M6.1–M6.4 | `make golden` green | todo | | |
| **M7** | **Picker service (months 8–10)** | | | | | |
| M7.1 | ext_proc server, allow-list from EndpointSlices, 5 ms budget, fail-safe wrapper | M6.5, M5.1 | I1, I2, I9 integration tests | todo | | |
| M7.2 | Modes baseline/shadow/canary/enforce; hash-based canary | M7.1 | mode switch observed within one push; audit record written | todo | | |
| M7.3 | State scopes perGateway/shared (gateway id from stream peer) | M7.1 | unit + kind test with 2 replicas | todo | | |
| M7.4 | Decision log, audit log, `/v1/state`, `/v1/decisions`, Prometheus metrics | M7.2 | schema tests; rate limits enforced | todo | | |
| **M8** | **Picker on the testbed (months 10–12)** | | | | | |
| M8.1 | Shadow runs on all scenarios | M7.*, M2.3 | agreement and false-action report | todo | | |
| M8.2 | Canary 10 % → enforce | M8.1 | no safety violation in 10 runs per scenario | todo | | |
| M8.3 | Probe path: mirroring or direct synthetic probes | M8.2 | probe load ≤ 1.5 % slot-seconds measured | todo | | |
| M8.4 | Rollback + uninstall | M8.2 | 100 % baseline routing ≤ 5 s; uninstall leaves no GrayBench objects | todo | | |
| M8.5 | Spoof/chaos suite (kill, slow, malformed feedback, unknown class, pod restart) | M8.2 | all invariants hold; report | todo | | |
| M8.6 | Censoring effect (timeouts as evidence) on vs off | M8.2 | measured effect with CI | todo | | |
| **Gate G-P (month 12)** | Safety holds in M8.2/M8.5 and validation (exploratory) shows ≥ 20 % affected-class p99/SLO reduction vs LeastRequest | | else stop C3-CG development; continue study with native + Prequal-style arms | todo | | |
| **M9** | **Prequal-style comparator (months 12–13)** | M7.* | strategy + `svc /probe`; parity with simulator approximation on vectors | todo | | |
| **M10** | **Pre-registration (months 13–14)** | | | | | |
| M10.1 | Validation tuning (validation seeds only) of all arms | M8, M9 | tuning log; equal tuning budget per arm | todo | | |
| M10.2 | Confirmatory prereg + FREEZE | M10.1 | prereg hash recorded before any confirmatory run | todo | | |
| **M11** | **Confirmatory real study (months 14–17)** | | | | | |
| M11.1 | Runs (≥ 10 paired seeds × all scenarios × all arms) | M10.2 | 0 unexplained failed runs; all raw logs archived | todo | | |
| M11.2 | Analysis + report (H2, H3, H4, H5) | M11.1 | every number generated by script | todo | | |
| M11.3 | Simulator validity (H6) | M11.2 | Spearman ρ per regime reported | todo | | |
| **Gate G-B2 (month 17)** | H2, H3, H5 pass → C3-CG becomes a product component; otherwise negative-result paper and static recommendation | | | todo | | |
| **M12** | **Console (API from month 10; web months 15–20)** | | | | | |
| M12.1 | Console API (read-only) + SSE | M7.4, M2.1 | contract tests | todo | | |
| M12.2 | Web skeleton, tokens, layout, states | M12.1 | a11y smoke passes | todo | | |
| M12.3 | Experiments + Results screens | M12.2 | real data only; hidden confirmatory results until complete | todo | | |
| M12.4 | Run monitor + Picker inspector | M12.2 | live updates without layout shift | todo | | |
| M12.5 | Polish: keyboard, responsive, performance | M12.3, M12.4 | Lighthouse-style budget met (see `ui-context.md` §9) | todo | | |
| **M13** | **Robustness and scale (months 17–20)** | | | | | |
| M13.1 | 4 gateways, unequal shares; perGateway vs shared scope | M11 | report | todo | | |
| M13.2 | Bypass traffic and capacity change | M11 | report | todo | | |
| M13.3 | Scale: R = 30 (synthetic pods), K = 20 classes; picker CPU per 1 000 req/s | M7 | report | todo | | |
| **M14** | **Packaging, paper, demo, thesis (months 20–24)** | | | | | |
| M14.1 | Fresh-clone reproduction of smoke + one confirmatory cell | all | documented commands work on a second machine | todo | | |
| M14.2 | Paper draft (empirical study framing; honest novelty limits) | M11 | internal review | todo | | |
| M14.3 | Demo script (live class fault, steering, rollback, fail-open) | M8, M12 | rehearsed twice | todo | | |
| M14.4 | Thesis / IPD report | all | — | todo | | |

## 3. 24-month roadmap

| Months | Phase | Gate at end |
|---|---|---|
| 1–3 | M0, M1, M2, M3 | **G-A** (customer), **G-B0** (fault realism + A/A) |
| 3–5 | M4, M5 | **G-C0** (integration, fail-open, spoof, overhead) |
| 6–10 | M6, M7 | golden parity green; picker service invariants |
| 10–12 | M8 | **G-P** (picker safety + exploratory benefit) |
| 12–14 | M9, M10 | prereg frozen |
| 14–17 | M11 | **G-B2** (confirmatory) |
| 15–20 | M12, M13 | console and robustness reports |
| 20–24 | M14 | paper, demo, thesis |

**Minimum viable version (month 12):** testbed + native baselines + C3-CG picker in shadow/canary/enforce with fail-open + one fault type end to end. **Research-complete (month 18):** confirmatory study analysed. **Optional extensions (never block the core):** admission-gate arm, shared-scope HA, bring-your-own-service mode, gRPC.

## 4. Kill and re-scope rules (pre-declared)

| Gate | Fails when | Then |
|---|---|---|
| G-A | < 5 of 8 interviewees recognise the problem | keep the study (benchmark research remains valid); drop product framing in all documents |
| G-B0 | < 3 of 5 fault types produce class-specific degradation, or A/A fails | re-scope to a fault-characterisation study ("when do class-specific gray failures arise on Kubernetes?") |
| G-C0 | no integration path routes to the picked endpoint with fail-open | run the study on P3 (standalone Envoy); remove deployability claims |
| G-P | safety violation or < 20 % exploratory benefit vs LeastRequest | stop C3-CG development; study continues with native and Prequal-style arms |
| G-B2 | H2 or H3 or H5 fails | negative-result paper + static configuration recommendation; C3-CG stays a research artefact |

## 5. Blocked items (need real infrastructure or people)

- Customer interviews (G-A) — needs recruiting.
- Everything on Envoy Gateway — needs a machine with Docker and ≥ 8 cores/16 GB (or a free cloud credit).
- Peak-EWMA arm — depends on contrib image path (M4.3).

## 6. Gate A interview protocol

Recruit 8 platform/SRE engineers whose companies run an HTTP API on Kubernetes behind Envoy-based ingress with ≥ 2 replicas. 30-minute call, consent to notes, no recording without consent. Questions: (1) Describe the last time one pod was slow but healthy. (2) Was it slow for all endpoints or some? Which? (3) How was it detected and how long did it take? (4) What did you do? (5) What load-balancing settings do you use per route? (6) Would you add a small response-header middleware to get faster mitigation? (7) What would make you trust an automatic steering component (shadow, canary, kill switch)? Record answers verbatim in `experiments/gate-a/notes/` (anonymised). Pass rule in §4.

## 7. Task report template (paste after every task)

```
Task: <ID> <title>
Files changed: <list>
Commands run and actual output (trimmed): <...>
Tests added: <list>
Acceptance criteria: <each: pass/fail with evidence>
Evidence level reached: <level>
Failures / limitations: <...>
Next task: <ID>
```

## 8. Decision log (append-only)

| ID | Date | Decision | Evidence | Reversible? |
|---|---|---|---|---|
| D-001 | 2026-11-28 | Final direction: GrayBench empirical study with C3-CG as system under test | `project-overview.md` §0; research package | yes, at G-B2 |
| D-002 | 2026-11-28 | No capacity certificates or leases | certificates over cap 144/144 runs; leases +25.9 % worse than gate | only with new evidence |
| D-003 | 2026-11-28 | No ML in the core | supervised models lost to deterministic estimators | only with new evidence |
| D-004 | 2026-11-28 | Per-request backend feedback is required; scrape-only mode not offered | scrape variants −3 % to −4 %, false exclusions | yes |
| D-005 | 2026-11-28 | Pre-registered H-E metric was mis-specified (notional 1.5× cap vs enforced 2.0× cap); invariant verified directly instead | `exp/results3` peak in-system analysis | n/a |

## 9. Update rules

1. Change status only with evidence; paste command output in the task report.
2. Never mark a gate passed from simulation evidence when the gate requires real evidence.
3. Append to the decision log; never rewrite history. Changing a frozen decision needs a new entry and updates to every affected source-of-truth file in the same change.
4. Record dates in ISO format; record tool and image versions when first used.

## 10. Changelog

- 2026-11-28 — v1.0 of the six-file handoff created from the research package (simulation evidence only).
