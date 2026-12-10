# GrayBench — HANDOFF (session log; newest first; append only)

Format: brief §W6. Each entry: what was done (with evidence level), commits, open items, pending decisions, next prompt.

## 2026-12-10 (evening) — Demo preparation: deploy repair, picker ITs on the deployed profile, console Busy state; first real console runs recorded — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `431aeac` = origin/main, clean; `make verify-frozen` ALL OK. Mac (D-042 development host), Docker 4 CPUs.
User request (2026-12-10): `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5` failed every time with "UPGRADE
FAILED: another operation (install/upgrade/rollback) is in progress"; then, with a screenshot of the Testbed run page
showing a red "Refused" while a run was in progress: "test everything and fix everything and push it to main" (demo on
2026-12-11). D-068 (1) allows bug, correctness and safety fixes after the freeze; no visual redesign was made.

Diagnosis (`K8S-dev`, read from the cluster): helm revision 77 `pending-upgrade` with no helm process (a deploy
interrupted while helm waited); the new svc and picker pods waited on `secret "graybench-it-hmac" not found`. Cause:
`test_picker_echo` on 2026-12-08 deployed with `values-testbed.yaml` only (8-CPU budget v2) on the 4-CPU VM; its upgrade
(revision 75) and its cleanup upgrade (76) timed out; Helm 3 diffs the next upgrade against the last *deployed* revision
(74), so the HMAC volume added by 75 was never removed, and the IT then deleted the Secret.

Done:
- Repaired by hand first (backups in the session scratchpad): pending record v77 deleted, leftover `hmac`/`run-data`
  volumes removed; `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5` then succeeded (revision 77).
- **First real console testbed runs** (D-068 (3); started by the user; `K8S-dev`, functional, not a measurement):
  `console-20261210t131520z-b85b34` PASS 6/6, cleanup confirmed, 72.6 s; `console-20261210t131735z-b7d071` PASS 6/6,
  cleanup confirmed, 71.1 s. The red "Refused" in the screenshot was the one-run-at-a-time check during the second run.
- `tools/it/release_guard.py` (+ 18 unit tests): `lock`, `drift`, `deployed-values`. `tools/deploy-testbed.sh` gained a
  "release state" step before the upgrade: stale pending revision (no helm process) → its record deleted; helm process
  running → stop; volumes the rendered chart lacks → removed with their mounts; every repair printed. Reproduced on the
  cluster (`K8S-dev`): svc volume of a missing Secret + a `helm upgrade` killed while waiting (revision 78
  `pending-upgrade`) → the script removed both and deployed in 10.7 s. The helm-process pattern was checked against fake
  processes (matches `upgrade --install graybench` and `rollback graybench`, not `graybench-other`).
- `tools/it/picker_it_lib.sh`: `helm_testbed` uses the deploy record's values files (closes index §3 row 38).
  `make it TEST=picker_echo` once (`PROXY` + `K8S-dev`): upgrade, arm, rollback, restore all succeeded, nothing left;
  **AT-I01 FAIL 9 945 / 10 000 = 99.45 %** (criterion ≥ 99.9 % unchanged; 54 Envoy fail-open — 38 message timeouts, 16
  without a decision — + 1 budget overrun; 0 true misroutes). Picker at 100m under budget v3 (D-053) vs 250m when AT-I01
  passed (D-049, 8-CPU VM). Not re-run.
- Console web (D-068 (1) bug fix): while this console's own run is in progress the preflight shows **Busy: a run is in
  progress** (not a red Refused; any other failing check still reads Refused) and the run's detail comes before the
  preflight. vitest 52 (2 new); e2e regex accepts Busy.
- `console/DEMO_DAY.md` dated section; README and CLAUDE.md status; index rows; Status-log rows.

Checks: `make check` exit 0 (tools/it 102 passed incl. 18 new, console/api 118, web 52); `make console-e2e` 40 passed; `make sim-test` exit 0 (before the change; no sim code touched);
`make verify-frozen` ALL OK.

Open / blocked:
- **Picker sizing under profile M4** (user decision): AT-I01 fails on the Mac's M4 profile with the picker at 100m;
  options include a picker CPU for arm runs (budget v3 is D-053; a change needs a D-row) or keeping picker ITs on an
  8-CPU host. The demo does not use the picker in the path.
- The running console (started 18:30 by an earlier session, not restarted) serves the rebuilt web (checked); refresh the browser.
- Not done (usage limit): a redeploy from the new commit and a final console run; the deployed images are still `431aeac43d2f` (helm revision 80, restored by the IT; deploy record from the dirty-tree repro deploy, revision 78). Before the demo: `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5`, then one run from Testbed run.
  **Update 21:43 IST (same session, after the limit reset): done.** CI 48557952981 success on `be41aa0`; `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5` from the clean tree (images `be41aa0e286f`, helm revision 81, record not dirty; release-state step: nothing to repair); preflight 9/9 Ready; console run `console-20261210t161219z-da4e8d` (started by the agent through the console API, the user's request "test everything") PASS 6/6, cleanup confirmed, 72.1 s (`K8S-dev`, functional). During the run the only failing check was `idle` with `active_run` set (the Busy state).
- Research items unchanged: P-M2.3b admission (D-066), pilot, AT-R03 v2.1.

Next prompt: demo day (`console/DEMO_DAY.md`); afterwards the picker-sizing decision or P-M2.3b.

## 2026-12-10 — C3 stage 2: Switchyard production console and the console testbed run (D-067); frontend frozen (D-068) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `4ed6b83` = origin/main, clean; `make verify-frozen` ALL OK. Run on the Mac (D-042 development host).
User decisions (2026-12-10, this task): Switchyard; stage 2 reopened; the console's demo run = the unchanged
`svc_healthy` check at **50 req/s**, **seed 69011 reused**, **Mac only**; phased in one session (the work exceeds the
~400-line rule); **delete** the obsolete web files; **remove** the unused npm packages (IBM Plex, Observable Plot).

Commits (each: `make check` exit 0, `git push origin main`):
1. `5219315` D-067, ui-context Amendment 2026-12-10-UI-A3, seed-registry usage note (69011), Status-log row — CI 48538671090 success.
2. `cb8c121` console/api: `POST /v1/demo/runs` + preflight/runs/demo-data GETs (`console/api/demo.py`, `demodata.py`) — CI 48541343863 success.
3. `1beaa08` console/web rebuilt in Switchyard, `console/DEMO_DAY.md`, VERSIONS.md, screenshots — CI 48547125031 success (jobs web and check).
4. this commit: D-068 (frontend freeze), Status-log row, ui-context note, brief v1.34, `CLAUDE.md`/README status, HANDOFF.

Done (evidence `UNIT`; no testbed run, no redeploy, no kind-up by the agent):
- API: one state-changing operation (amends D-045 (8)): JSON only, `X-GrayBench-Action: start-testbed-run`, local
  origin (every cross-origin POST preflight refused, 400), body {profile, confirm} only; runs
  `tools/it/test_svc_healthy.sh` unchanged without a shell in its own session with a server-fixed environment (mode it,
  seed 69011, 50 req/s, 60 s, no warm-up, sampler on, output `.graybench-data/console-demo/<run id>/it/`); one run at a
  time (lock + `active.json`); preflight (macOS, AC power, tools, deploy record m4 + mac-m5 without overlay or
  overrides, images = deployed, cluster, 5 svc + depstub + Postgres + 2 Envoy Ready, no routing arm, no loadgen Job, no
  runner or console run) with plain reasons and fix commands; results from the script's own report; cleanup = the
  script's exit trap, checked by `kubectl get` after the whole session ends (leftovers reported with the delete commands;
  the API never runs a mutating kubectl command); 15-min hard stop by SIGTERM (trap runs; checked); re-attach after an
  API restart without signalling. console/api tests 118 passed (test_demo 33 on a synthetic tree with a fake probe and
  fake script; a negative check showed the session drain is needed).
- Web: Switchyard tokens (contrast 60 gated pairs, 0 failures), Atkinson Hyperlegible self-hosted (SHA-256 = SOURCES),
  dark first; pages Overview, Testbed (configured vs live), Testbed run, Traffic replay (recorded; never autoplays;
  opening 60.077 s / request 91830-3218 as documented), Results (Simulation / Recorded run / Testbed runs), Picker (stub +
  recorded routing check); Coming later: Fault lab, Experiments, Audit trail. vitest 50 passed; `make console-e2e` 40
  passed (9 pages, axe 0 serious/critical in both themes, any POST blocked and failing, 390 px no overflow);
  `make console-screens` 10; `make console` started (web 200, API 200 via proxy) and stopped by SIGINT;
  `make sim-test` exit 0; `make verify-frozen` ALL OK.
- Deleted (approved): old Overview panels (gate rail, record panels, smoke-run chart, testbed health), run-monitor /
  experiments / audit planned screens, TabStrip, Inspector, EventConsole, PlannedSection, EvidencePill, LineChart,
  Provenance, Glyph, SSE client, units.ts, their tests and 8 captured web fixtures. Index §3 row 35 closed.
- Real host state, read-only preflight (2026-12-10 ≈ 12:00 UTC): REFUSED — Mac on battery; workloads 0 of 7 svc pods
  Ready, Postgres not Ready (cluster answers; deploy record m4/mac-m5 from `f063f74`). The screenshots show this state.

Open / blocked:
- **First real console testbed run (user):** bring the testbed up per `console/DEMO_DAY.md` (charger, Docker,
  `make kind-up`, `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5`), then start it from Testbed run. No
  mode-`it` run at 50 req/s exists on this setup, so pass or fail is not known in advance; record the outcome (`K8S-dev`).
- `console/DEMO_DAY.md` steps 1–4 were not executed in this session (they change the testbed); step 5 was.
- Backlog 1.1 (port 5173 on the Mac), 2d (web `testbed` fixtures: 2026-12-06 capture from a dirty tree).
- Research items unchanged: P-M2.3b admission (D-066; next admission seed 92201), pilot, Revision 6, freeze; AT-R03 v2.1.

Next prompt: the user's choice — a first live console run, or P-M2.3b resumed.

## 2026-12-09 — History test (diagnostic; not B0, not pilot): verdict "the machine" — STOPPED — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `fa3f71a` (CI 48329451382 success). Decision rule recorded before any redeploy (`bdf5e3d`, user): pooled
list ≥ 31.2 ms ⇒ database history; ≤ 30.1 ms ⇒ the machine; between ⇒ unclear.
Done (`K8S`, diagnostic): facts before; five no-change redeploys (helm revisions 2–6, migrate re-ran five times on the
live database, same Postgres and svc pods); facts after (table and index unchanged: 7 408 heap pages all-visible,
551 index pages, 0 dead tuples; vacuum_count 1 → 6; WAL +114.3 MB vs P-OPS1a's ≈ +234.7 MB; EXPLAIN 14.4 → 14.1 ms);
five checks 92305–92309 at 55 req/s within the editor cap: **pooled list 29.17 ms (−16.7 %) ⇒ "the machine"** (29.22 ms
without 92306); tidy-database runs 29.00 ms; qualification 33.27 ms (91810). 92306 FAIL 2/6 by one read 504 (304 ms vs
the 300 ms route timeout). Full table: `deploy/TESTBED.md` §13.8 "History test — result". Archive SHA-256
`e726f7dc…08b045a5`.
Open / blocked:
- **User decision:** the list shift is attributed to this VM by the recorded rule (cause within the machine not
  identified; WAL volume and load interleaving of P-OPS1a not reproduced). D-058 (d) admission on this VM fails list by
  design; options are the user's (e.g. re-qualification of this VM per D-054 with a decision on per-VM calibration, or a
  different VM).
- Carried: intermittent `internal/svc` test; admission seed 92201 next; pilot, Revision 6, freeze not started.

Next prompt: user decision on the machine verdict.

## 2026-12-09 — Admission-refusal diagnostic (option 2; not B0, not pilot) — STOPPED (decision needed) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `e4d1c58` (pushed at the start of this step; CI 48324199175 success); same session, boot, VM and B0
deployment as the entry below.
Done (`K8S`, diagnostic): seeds 92300–92399 registered (`2fdb71a`, CI 48324433799 success); five calibration-mode checks
at 55 req/s (92300–92304), as the admission's, all PASS 6/6, within the editor cap, 0 noise-void. **List pooled 29.00 ms
= −17.1 %** (4 of 5 below −15 %; sd of run means 0.83 ms); search +2.1 %, export +4.8 %; c_w 6.79 ms (qualification
6.82 / series 6.88); Postgres CPU per request 7.18 ms (qualification 7.95 / series 7.77). Postgres facts: pristine table
(one seed, 0 dead tuples, all pages all-visible, one VACUUM ANALYZE by migrate, index scan all buffer hits). P-OPS1a's
Postgres had migrate run 6 times on the same live database before its calibration (WAL 335.5 MB vs 100.7 MB here).
Full table and reading: `deploy/TESTBED.md` §13.8 "Diagnostic, 2026-12-09". Data archive SHA-256 `9208bb63…25cf720d`.
Reading: stable, not noise; not svc-side CPU speed; in the Postgres path — fits the different database history, host
speed on the Postgres path not excluded (cause NOT VERIFIED).
Agent error recorded: `2fdb71a` (docs only) was pushed before a failing `make check` was read (intermittent
`internal/svc` `TestFeedbackCountersUnderConcurrentRequests`, Inf 17 > 16; 30/30 in isolation, full rerun exit 0, CI
success). Open item: that test is intermittent under the full parallel suite on 4 vCPU.

Open / blocked:
- **User decision:** how to treat the list shift. One controlled test would separate the two causes: reproduce
  P-OPS1a's database history on this VM (five migrate re-runs on the live database, i.e. five helm upgrades without
  other change) and repeat the five checks with new 92300-block seeds. That needs a redeploy (not allowed in this step).
- Still open from the entry below: admission (next seed 92201), pilot, Revision 6, freeze.

Next prompt: user decision on the list shift.

## 2026-12-09 — P-M2.3b resume: interruption handled, editor check within cap, admission REFUSED at calibration check — STOPPED (decision needed) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `243553c` = origin/main, clean; codespace restarted onto a new VM (EPYC 7763, 1 × 2 × 2, boot_id
`7013e086-…`); `make verify-frozen` ALL OK. Session 12:45–14:05 UTC (≈ 5.3 core-hours).
State after: **STOPPED in Phase 2 at the D-058 session admission** (`calibration_check`), before the pilot. Stop
records committed locally, **not pushed** (resume prompt: a stop during the watched interval ⇒ commit locally, end).

Commits: `d6816b3` Phase R interruption record (`make check` exit 0; pushed; CI 48315203774 success); this commit:
stop records (local only).

Done (evidence):
- Phase R (`SRC`): the interrupted session (2026-12-08, transcript `c4b422a2…`, boot `6fdf86e7-…`) pushed 4c742ff,
  d547999, 243553c (CI 48131319433, 48132801308, 48133311674: success) and **stopped at its editor check**: editor mean
  0.0614 cores > 0.05 (VS Code port-candidate scan), with an unanswered question. No deploy, admission or pilot ⇒ by the
  resume rule nothing counts and nothing is voided or moved. A second attempt today (12:36 UTC, `2a70d7fa…`) ran on an
  EPYC 9V74 VM and stopped at lscpu, changing nothing. TESTBED §13.8 interruption record; SEED_REGISTRY note.
- User decisions in this session (quoted in TESTBED §13.8): `remote.autoForwardPorts` false, then
  `remote.autoForwardPortsSource` "output", each followed by a window reload (machine settings `1883fac6…` → `b05b7ad1…`;
  the scan stopped only with the second key); cluster + deploy before the editor check; F-CPU for Revision 6 = 1 burner
  goroutine (⌈2 × 0.21⌉, min 1; GOMAXPROCS 1 during the fault; §13.4's factor verbatim; reasoning, not measurement);
  `docker builder prune -f` then `-af` (208.2 MB of stale build cache lost in the VM move).
- Kind nodes lost their Docker layers in the VM move ⇒ `make kind-down && make kind-up` (user). Images
  `d6816b35449f`; deploy m4 + cs-epyc7763 + b0 (`deploy-20261209t135117z.json`, clean, helm rev 1).
- Editor check (`K8S` host measurement): **within cap**, editor mean 0.0102 cores, max 5 s 0.020; agent mean 0.0180.
- Admission at 55 req/s, seed **92200** (`admission-20261209t135511z.json`): host_facts, deploy_record, images,
  kind_up (8/8), host_sampler PASS; **calibration_check FAIL: list 29.47 ms = −15.8 % vs 35 ms** (search 71.38 ms
  +2.0 %, export 273.24 ms +5.1 %; the run itself PASS 6/6; its editor window within cap). STOP per D-058 (d).
- Raw data: `.graybench-data/archive/p-m2.3b-resume-20261209.tar.gz`, 693 508 bytes, 37 entries, SHA-256
  `0b9d4caa95cf75c7cb3dceecb81317e031e9af816521307db68034ae9901fca2`; not yet on the laptop.

Not done (NOT RUN): pilot (90900–90908 unused), R_B0, target-pod draw (90909), experiment.yaml, B0-CONFIG fill,
analyze_b0 order-effect report, prereg Revision 6, dry-run / plan.tsv, FREEZE.json, PREREG-B0-frozen D-row; index,
brief and `CLAUDE.md` status lines unchanged (still true: no pilot, B0 or A/A run exists).

Open / blocked:
- **Pending user decision — admission refused on this VM (list −15.8 %, limit ±15 %).** D-058 (d) forbids
  recalibrating inside a campaign. Options: (a) a new session (new boot, ideally a new VM) and a fresh admission with
  the next seed 92201 — cheap, but if this VM type is systematically faster it fails again, and repeated tries until a
  pass would be selection on noise; (b) a bounded diagnostic first: a few calibration-mode runs at 55 req/s on this VM
  with newly registered seeds (diagnostic only, no recalibration) to see whether list sits systematically below −15 %;
  then (c) if it does, a re-qualification of this VM per D-054 (new calibration, R_q, and a D-row on how per-VM
  calibration differences of one host type are handled). Recommendation: (b), then (a) or (c) by its result.
- Push of this stop-record commit: waits for the user (rule 1: push after acceptance).
- Carried: AT-R03 v2.1 (index §3 row 37); A/A sizing for AT-R04; F-CPU wording above goes into Revision 6.

Next prompt: user decision on the admission refusal (above); then P-M2.3b resumed from Phase 2 (admission seed 92201).

## 2026-12-08 — D-060: AT-R03 at B0 after the v2 FAIL (option (a), scoped to B0) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `be82ca8` (local, unpushed stop records of AT-R03 v2), clean tree, `make verify-frozen` ALL OK.
User decision 2026-12-08: option (a) scoped to B0.

Done (`SRC`): **D-060** recorded. (1) The D-059 final validation outcome: FAIL on the interval criterion (coverage
0.842–0.935, below 0.90 in 16 of 24 σ > 0 conditions), PASS on bias (median within ±3.8 %) and σ = 0. (2) For B0
only (AT-R03 does not gate B0; prereg §3, C1): the v2 point estimate is reported per class and per pod against 0.10,
the interval is labelled "approximate (undercovers in SIM: 0.84–0.94)", and cells with too few runs are "not assessed
(too few runs)", not misses. v1 is not used for B0. (3) Before AT-R03 gates enforce mode: a v2.1 with a skew-aware
interval, pre-declared in its own D-row, developed on 91934–91989 and validated once on 92100–92199 (registered before
first use) at the A/A design then in force. Unchanged: R-009, 0.10 / 0.02, D-059's estimator, the validation results
and the stop records (entry below).
Context sync: Status-log row; Appendix AT AT-R03 status phrase "user decision pending …" replaced by the D-060 rule
(in-place status per D-026; evidence unchanged); index §3 row 37 (open); brief v1.33 + §E9 dated note; `CLAUDE.md`
and README status lines.

Commits: `be82ca8` (stop records, now pushed) and this commit; `make check` exit 0; pushed with
`git push origin main`; CI in the final report.

Open / blocked:
- **AT-R03 v2.1** (index §3 row 37): skew-aware interval before any AT-R03 gate; not started.
- PREREG-B0 Revision 6 must write the D-060 reporting rule; R_B0 (index §3 row 32; search is usable in 24 % of runs at
  55 req/s, 88 % at 60, 99.9 % at 65; export never); A/A sizing for AT-R04; pod-UID match (P-M2.3a (a)).

Next prompt: P-M2.3b (B0 pilot and freeze), supervisor to confirm.

## 2026-12-08 — AT-R03 v2 (D-059): estimator built, final SIM validation FAIL on coverage — STOPPED (decision needed) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `c7470f1` = origin/main, clean, `make verify-frozen` ALL OK. Mac only, `SIM` / `UNIT`; no cluster, no
codespace, no measured run.
State after: AT-R03 v2 implemented beside v1; **final validation FAIL by D-059's rule** → task stopped at Phase 3 as
D-059 requires (no tuning on 92000–92099). Records committed locally, **not pushed** (CLAUDE.md rule 1: push after
acceptance; precedent P-M2.3a stop).

Commits (each: `make check` exit 0; Phases 0–2 pushed with `git push origin main` and watched with `gh run watch`):
1. `c26bce2` D-059, seed blocks 91900–91999 / 92000–92099, index §3 row 36 closed, Status-log row (Phase 0) — CI
   48077522707 success.
2. `b8149d1` `noise_v2.py`, `noise_v2_selftest.py`, B0-shaped streams in `replay_synth`, `slow_noise_v2.csv`,
   `--selftest-v2`, tests (Phase 1) — CI 48078919103 success.
3. `b10c0d1` development run record (Phase 2) — CI 48080696624 success. Correction: its message says the development run
   missed 0.90 in "11 of 24" σ > 0 conditions; the count is **12 of 24** (2 at N 20, 10 at N 10).
4. this commit: final validation output and records (Phases 3–4), local only.

Done (evidence):
- Phase 0 (`SRC`): index §3 row 36 closed (supervisor confirms D-058 as written, user report). **D-059** written before
  any v2 code. Two user answers in this task, both recorded in D-059: (1) Change 2 is **not** the nugget estimator. Each
  request's own deviation, slow part included, enters the decayed mean with weight w_i², so
  Var(m) = σ²θ/(θ+τ)(1 − Q) + (s² + σ²)Q. The i.i.d. part is therefore the pooled total per-request variance × Q̄, and
  the excess is divided by (1 − Q̄); the nugget would over-estimate by σ²Qτ/θ. (2) σ = 0 rule: ≥ 90 % of
  intervals include 0, median ≤ 0.02, and no cell, class or pod estimate ≥ 0.10 (quoted in D-059).
- Phase 1 (`UNIT`): `runner/graybench_runner/noise_v2.py` per D-059 (pooled ANOVA centring, Ŝ²·Q̄ with 1/(1 − Q̄),
  delete-one-run jackknife t-interval, per-cell status: insufficient density / too few ticks / fewer than 2 runs / no
  interval with 2 runs); `graybench replay` writes `slow_noise_v2.csv` beside v1 (all runs = one deployment); v1
  unchanged (`replay_with_noise` now wraps `replay_with_collector`). 13 new tests (`test_noise_v2.py`); runner 222
  passed.
- Phase 2 (`SIM`, 91900–91933, full layout, 20 replicates): no bug found, no code change. Diagnostic (development
  seeds only): mean excess / truth² 0.94–1.06 per class; pooled rows 0.96–0.98 at θ 2 s and 0.98–1.03 at θ 60 s; misses are
  almost all on the low side (interval below the truth: skew of a symmetric jackknife-t on the variance scale); search
  cells assessed from ≈ 5 (N 20) or ≈ 3 (N 10) usable runs, many with 2 runs and no interval (counted as not covering).
- Phase 3 (`SIM`, **final, 92000–92033, run once on clean `b10c0d1`**, 301 s, 6 workers;
  `experiments/at-r03-v2/results/validation-final.{txt,json}`, SHA-256 txt `b078ae2d…5eba2`, json `002dc284…10ca9`):

  | N | σ > 0 conditions passing | coverage (all rows) | median bias | σ = 0 (4 θ) | v1 median bias |
  |---|---|---|---|---|---|
  | 20 | 8 / 12 (fail: θ 2 s σ 0.30; θ 30 s σ 0.10; θ 60 s σ 0.15, 0.30) | 0.882–0.935 | −3.1 … −0.6 % | 4/4 PASS (includes 0: 0.969–0.977; median ≤ 0.0022; max 0.043) | −32 … −7 % |
  | 10 | 0 / 12 | 0.842–0.896 | −3.8 … −0.3 % | 4/4 PASS (0.904–0.941; median ≤ 0.0039; max 0.059) | −32 … −7 % |

  Per-class cell coverage, σ > 0: read 0.87–0.97 (N 20) / 0.86–0.97 (N 10); list 0.90–0.97 / 0.88–0.96; search
  0.76–0.89 / 0.51–0.67; export never assessed. The bias criterion (≤ 5 %) is met everywhere; the coverage criterion
  (≥ 90 %) fails in 16 of 24 σ > 0 conditions. **Verdict: FAIL (D-059).**
- Density (B0 rate input; per-run rule mean W ≥ 10; expected W = rate/5 × mix × τ):

  | rate | read | list | search | export |
  |---|---|---|---|---|
  | 55 req/s | W 16.7, usable 100 % | W 16.7, 100 % | W 9.68, usable 24.4 % of runs (cell assessed in 388/400 deployments, ≈ 5 of 20 runs) | W 0.88, never |
  | 60 req/s | W 18.2, 100 % | W 18.2, 100 % | W 10.5, usable 88.1 % | W 0.96, never |
  | 65 req/s | W 19.7, 100 % | W 19.7, 100 % | W 11.4, usable 99.9 % | W 1.04, never |

Open / blocked:
- **Pending user decision — AT-R03 after the v2 FAIL.** Which of these? (a) Use v2's point estimate for the R-009 gate
  (bias ≤ 3.8 % in `SIM`) and report its interval as approximate (coverage 0.84–0.94), recorded as a D-row, with no
  re-validation. (b) Pre-declare a v2.1 in a new D-row and validate it once on a new block, 92100–92199, after
  development on the spare 91934–91989. v2.1 would use a skew-aware interval (for example a scaled-χ² or log-scale
  jackknife interval with a rule for estimates ≤ 0) and/or count cells without an interval separately instead of as
  misses. (c) Settle R_B0 first (index §3 row 32): at 60 req/s search is usable in 88 % of runs, at 55 in 24 %.
  Recommendation: (c), then (b) for N 20 only (the B0 A/A plan).
- HANDOFF 2026-12-06 open items updated: **(c)** not-assessed cells are now handled per run (density, ticks, residuals),
  per deployment (≥ 2 runs, interval ≥ 3) and per group (cells with ≥ 3 runs); at B0's mix export is never assessed
  at 55–65 req/s and search is borderline at 55; the B0 verdict rule for not-assessed cells stays open for PREREG-B0
  Revision 6. **(d)** superseded: at the B0 run length v1 is biased −7 … −32 % (unfit for B0); v2's bias is within
  3.8 %; its interval coverage is the open question above.
- Still open: index §3 row 32 (R_B0); A/A sizing for AT-R04 (HANDOFF 2026-12-06); P-M2.3a (a) pod-UID match (v2
  assumes one deployment; `graybench replay` cannot check pod UIDs, receipts carry pod names only).
- Push of this records commit: waits for the user (rule 1).

Next prompt: user decision on AT-R03 (above); then the B0 pilot and freeze (P-M2.3b, supervisor to confirm).

## 2026-12-08 — P-OPS1b: frontend freeze (D-057) and the codespace campaign protocol (D-058) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `3390c7a` = origin/main, clean, `make verify-frozen` ALL OK. Run on the Mac (D-042); no codespace used,
no measured run.
State after: D-057 and D-058 recorded; protocol tooling in place (`UNIT`); TESTBED §13.8 written.

Commits (each: `make check` exit 0, `git push origin main`, `gh run watch` success):
1. `fd89368` D-057, D-058, Status-log row, P-OPS1a archive record in TESTBED §13 (Phase 0) — CI 48055857974.
2. `2fddaee` host calibration overlays, `TESTBED_HOST`, deploy record, session admission, IO/memory PSI, `kind_up`
   `svc_pods` (Phase 1) — CI 48057393426.
3. this commit: records (Phase 2).

Done (evidence):
- Phase 0 (`SRC`): D-057 (user, verbatim quote; supersedes D-056 (6) only as far as it held research behind console
  stages 2–3); D-058 (a)–(h) (user; D-055 had left these rules to the supervisor: index §3 row 36). Archive
  `.graybench-data/archive/p-ops1a.tar.gz` re-checked: 24 617 731 bytes, 505 entries, SHA-256 `3b8675f4…c50609` =
  demo-data manifest; recorded in TESTBED §13 (note after §13.7); index §3 row 34 closed, row 35 note (stays open).
- Phase 1 (`UNIT`): `values-testbed-m4.yaml` = budget v3 only; `values-host-mac-m5.yaml` (31 000 / 440 000 / 257),
  `values-host-cs-epyc7763.yaml` (7 000 / 240 000 / 257); m4 without `TESTBED_HOST` refused (exit 2), host without m4
  refused, unknown host refused. Rendering proof via `TESTBED_RENDER=1 tools/deploy-testbed.sh`: m4 + mac-m5 =
  previous m4 (`60fb8de7…d18f`), m4 + cs-epyc7763 = previous m4 + `TESTBED_CALIBRATION="7000 240000 257"`
  (`a78c30ee…95bb`), budget v2 unchanged; `make lint` renders both hosts and checks the refusal. Deploy record
  (`tools/it/deploy_record.py`, `.graybench-data/deploy-records/`). `tools/it/host_admission.py`: six stages, STOP at
  the first failure, JSON result; 30 refusal reasons, one fixture each. Host sampler logs IO and memory PSI;
  `qualification_report.py series` reports them. `kind_up` check `svc_pods` (5/5 Ready; 8 checks). tools/it tests 62
  passed, 1 skipped (Linux-only).
- Mac negative test: admission **refused at `host_facts`, first reason `cpu_model: 'Apple M5'`**; stages 2–6 NOT RUN.
- **Skipped:** Docker Desktop was not running, so the kind cluster was down: no redeploy with
  `TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5`, no `make it TEST=kind_up`. The new `svc_pods` check, the deploy record and
  admission stages 2–6 have no `K8S-dev` evidence yet.
- Phase 2: TESTBED §13.8, index rows (files; §3 row 36), `LOCAL_PATHS.md` archive entry (local only), brief v1.31,
  `CLAUDE.md` status line, README, Status log.

Open / blocked:
- **Supervisor to confirm D-058** (index §3 row 36).
- First codespace use of the protocol: the first campaign session's admission (stages 2–6 exercised there first).
- `kind_up` now fails right after `make kind-up` until `make deploy-testbed` (by design; TESTBED §13.8).
- On the codespace, the cluster from P-OPS1a (if it still exists) was deployed with `TESTBED_CALIBRATION` and has no
  deploy record: redeploy with `TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763` before an admission.
- Index §3 row 32 (R_B0) open for P-M2.3b; row 35 open (frontend frozen, D-057).

Next prompt: AT-R03 v2 (supervisor to confirm).

## 2026-12-08 — C3 stage 1: console re-scope (D-056, UI-A2), real demo data, three design directions — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `d0377eb` = origin/main, clean, `make verify-frozen` ALL OK. User decision 2026-12-08: research work
(P-OPS1b, B0 preparation) is paused until the console stages are done.
State after: **console stage 1 done**; stage 2 waits for the user to pick one direction. The production console
(`console/api`, `console/web`) is unchanged.

Commits (each: `make check` exit 0, `git push origin main`, `gh run watch` success):
1. `1bf3b18` D-056 + Amendment 2026-12-08-UI-A2 + Status-log row (Phase 0) — CI 48034280593.
2. `acdde5f` `tools/console/demo_data.py`, contract `console/demo-data/CONTRACT.md`, unit tests (Phase 1) — CI 48037087290.
3. `7621ddb` manifest reads the tree state before writing (Phase 1 fix) — CI 48038979871.
4. `0512430` scenario wording checked against the frozen engine (capdrop2, inter4u) — CI 48041177473.
5. `acc8356` fixtures `console/demo-data/v1` from a clean tree + fixture tests — CI 48042779473.
6. `bfc1c87` three design directions, screenshots, index, EXPLORATIONS.md, tests (Phase 2) — CI 48044370729.
7. this commit: records (Phase 3).

Done (evidence):
- Phase 0 (`SRC`): D-056; ui-context Amendment UI-A2 (purpose, plain labels, "Coming later" state, real-data meaning,
  research-integrity rule; supersedes D-047 and the D-045 (2) placeholder content for the console; D-046 stays).
- Phase 1 (`UNIT` over recorded `K8S` / `PROXY` + `K8S-dev` / `SIM` data; no new run): archive
  `.graybench-data/archive/p-ops1a.tar.gz` present, 24 617 731 bytes, 505 entries, SHA-256 `3b8675f4…c50609` = the
  HANDOFF record (TESTBED §13 holds no hash: index §3 row 34). Selected run by the stated rule (c_w sorted, lower median,
  10th of 20): `it-svc-healthy-20261208t072308z`, seed 91830, c_w 6.884 ms, PASS 6/6; 13 029 requests; per-second
  p50/p99 recomputed (nearest rank) and equal to the IT timeline in all 876 non-empty class-seconds; CPU per pod per
  second from the timeline; 530 KB (≤ 2 MB). Routing proof from the local P-M5.1 reports (run ids of TESTBED §11.2).
  Simulation from the frozen `sim/gb5/results` CSVs (SHA-256 = `sim/PROVENANCE.json`): 18 PRIMARY scenarios, c3cg2_pg vs
  lor, rr, envoy_od, orca_cls, peakpc; worst-case regret table T-B. No simulator output was produced (no time-series view
  in stage 1). Manifest: script commit `0512430`, tree clean. Tests: tools/console 13 passed locally (2 reproduction tests
  skip in CI).
- Phase 2 (`UNIT`): `docs/design/explorations/2026-12-08/` — Switchyard (dark-first, track map), Ledger (light
  notebook, figures + margin), Plotter (bold instrument, patch bay + strip-chart recorder); each: Traffic replay + Fault
  lab (Coming later), light/dark, keyboard, OFL fonts self-hosted with SHA-256; contrast.py 60 gated pairs, 0 failures
  each; 15 screenshots; `index.html`; 4.0 MB; `tools/design/tests/test_explorations.py` 21 passed; no new npm dependency.

Open / blocked:
- **User:** pick one direction (Switchyard, Ledger or Plotter; or a named mix) → stage 2 records the choice (a D-row
  superseding D-046's design language) and rebuilds the production console in it.
- Index §3 row 35: the production console still shows codes, gates, milestone chains and the F-CPU smoke-run series,
  which UI-A2 excludes — to be removed in stage 2 (not changed now: non-goal).
- Index §3 row 34: archive hash not in TESTBED §13 (only HANDOFF and now the demo-data manifest).
- Fonts of the directions are exploration assets; the picked direction's fonts go into `deploy/VERSIONS.md` in stage 2.
- Research items stay as in the P-OPS1a entry (supervisor confirmations, index §3 row 32), paused by the user.

Next prompt: C3 stage 2 after the user picks a direction.

## 2026-12-08 — P-OPS1a codespace qualification under profile M4 (D-054, D-055) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `16f0b99` = origin/main, clean. Host: GitHub Codespace `redesigned-giggle-wr5g67qgpgqp2vvqg`, 4-core
(AMD EPYC 7763, 2 cores × 2 SMT threads), 16 GB, kernel 6.8.0-1070-azure, cgroup v2, Docker 29.9.2-2 (DinD), boot_id
`8bc5d044-9fa4-4bb1-b067-3cde86cf5254`; free quota only (user).
State after: **P-OPS1a done — D-054 verdict PASS** (D-055). The kind cluster on the codespace runs profile M4 with
`TESTBED_CALIBRATION="7000 240000 257"`, images `1653dbb39bc6`.

Commits (each: `make check` exit 0, `git push origin main`, `gh run watch`):
1. `f8ffab6` picker tests independent of wall-clock budget overruns (index §3 row 33; entry below) — CI 47993058861 success.
2. `acc3d65` D-054 pre-declared; codespace setup; Linux host support (Phase 0–1) — CI 47994350485 success.
3. `1653dbb` kind_up GNU stat first (Phase 2 fix) — CI 47996655826 success.
4. this commit: records (Phase 5).

Done (evidence):
- Phase 0: `tools/codespace-setup.sh` (Go 1.27.3 and Python 3.13.18 from official archives, SHA-256 pinned in
  `deploy/VERSIONS.md`; `.venv` as CI; `make tools`), idempotent (second run 0.8 s); `make check` exit 0; verify-frozen
  ALL OK (`UNIT`).
- Phase 1 (`SRC` + `UNIT`): D-054 and TESTBED §13.1–§13.3 before any run; index §3 row 31 resolved, row 32 (R_B0 load
  rule) open; seeds 91800–91899; `tools/it/host_sampler.py`; `qualification_report.py rq` + host-sampler `series` +
  one-sitting check; Linux quiet-machine record; `TESTBED_CALIBRATION` (calibration constants only); 28 tools/it tests.
- Phase 2 (`K8S-dev`): kind-up 160 s, `kind_up` PASS 7/7 (fix 1: GNU stat first), 5/5 svc pods; smoke 91800 job + rate
  PASS. `/workspaces` default ACL lets UID 65532 write the run-data folder (no fix needed).
- Phase 3 (`K8S`, qualification): calibration from 31 000 / 440 000 / 257 in 5 runs → **7 000 / 240 000 / 257**
  (91805: −7.5 / −0.4 / +3.4 %). R_q (busiest pod = Postgres, 0.4203 of 950m) r50 59.64 → **R_q = 55**, no re-check.
  Ceiling 91810 (55) PASS 6/6; 91811 (65) PASS 6/6, report only.
- Phase 4: one detached series 91820–91839, 06:19:46–08:24:34 UTC: **20/20 PASS 6/6; c_w max/min 7.021 / 6.682 =
  1.051; one sitting held** (same boot_id and CPU model at both ends). Steal 0 % throughout; CPU PSI some 0.28–0.54;
  sd ln p99 0.063–0.081; first vs last 10: c_w 6.90 vs 6.86 ms.
- Phase 5: TESTBED §13.4–§13.7, D-055, Status log, index rows 31–33, PROJECT_FILE_INDEX, brief v1.29, `CLAUDE.md` status
  line. Raw data: `.graybench-data/archive/p-ops1a.tar.gz`, 24 617 731 bytes, SHA-256 `3b8675f4…c50609`, 505 entries
  (28 runs + host sampler log); git-ignored, not pushed.

Open / blocked:
- **Supervisor to confirm** what later campaigns on this host type must record and re-check (D-054/D-055): CPU model and
  SMT topology, steal, the calibration re-check on each new codespace (constants differ from the Mac's: 7 000 / 240 000
  vs 31 000 / 440 000), the 240-minute idle timeout, and whether the codespace constants get their own values overlay.
- Index §3 row 32 (R_B0 load rule) stays open for P-M2.3b; no prereg or B0 value changed.
- The codespace cluster is left up on profile M4 + `TESTBED_CALIBRATION`; a plain redeploy without that variable
  reverts the constants to calibration v3.
- `make check` on this host: the `internal/picker` timing flake is fixed (row 33); watch for other wall-clock tests.

Next prompt: supervisor to confirm the campaign conditions (D-055), then P-M4.1 (supervisor to confirm).

## 2026-12-08 — P-OPS1a (in progress): picker unit-test timing fix before Phase 1 — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Context: P-OPS1a runs inside a 4-core GitHub Codespace (`deploy/TESTBED.md` §13). Phase 0 `make check` passed once;
the Phase 1 `make check` then failed in `internal/picker` `TestPropertyChoiceInCurrentAllowList` although no Go code had
changed.
Cause (`UNIT`): with every Go package testing in parallel under `-race` on 4 vCPU, the picker stub's 5 ms
`DefaultBudget` overran in `withBudget`; the picker failed open (no header, allowed by I9) and the I1 property test
counted the empty header as a violation. Isolated 3/3 pass; full `go test ./... -race` failed in 2 of 3 runs; GitHub CI
had passed on every commit.
Fix (user decision 2026-12-08; test-only, `internal/picker/server_test.go`, `internal/picker/testbed_on_test.go`, own
commit): `newHarness` takes a budget; tests that need the decision step to finish use `testBudget` = 2 s (I1 checked on
every draw; an empty header with a non-empty allow-list stays a failure); only the budget case keeps `DefaultBudget`,
now against a 2 s injected stall with the reply required within 1 s (mutation: a 3 s budget makes it fail);
`TestTestbedDelayIsOutsideTheBudget` uses a 500 ms budget against a 1.5 s delay. `DefaultBudget`, production code,
I1/I9 unchanged.
Evidence: `go test ./... -race -count=1` three times in a row, all ok (05:12–05:13 UTC); testbed-tag picker tests ok;
`make check` exit 0 on the tree that also holds the uncommitted Phase 1 changes. Index §3 row 33.
Next: P-OPS1a Phase 1 commit (D-054, Linux host support), then Phase 2.

## 2026-12-08 — P-M1.7c Mac qualification under profile M4 (D-053), D-052 and the loadgen t_send fix — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `6a524d9` = origin/main, clean tree, `make verify-frozen` ALL OK; Docker NCPU 4 (user change), MemTotal
10 419 503 104 bytes; AC power, Low Power Mode off, lid open. Opening check failed once: `.graybench-data/host/powermetrics.txt`
held only its header and no powermetrics process ran → reported and stopped; the user restarted it (`-b 1`), after which
it grew every 5 s with thermal pressure and E-/S-cluster lines. `kind_up` PASS 7/7, but under budget v2 only 4 of 5 svc
pods ran on the 4-CPU VM (Pending + `OutOfcpu`).
State after: **P-M1.7c stopped (decision needed)** at the calibration re-check, before the ceiling check and the series.
The cluster runs profile M4 (budget v3 + calibration v3, images `47d601fafa3a`); `kind_up` PASS 7/7, svc 5/5 Ready.

Commits (each: `make check` exit 0, `git push origin main`, `gh run watch`):
1. `f4a12ff` docs: D-052 per-gateway key, D-053 M4 trial pre-declared (Phase 0) — CI 47892405459 success.
2. `47d601f` loadgen: read t_send before arming the request deadline (Phase 1) — CI 47893190190 success.
3. `fdd5dd5` deploy: profile M4 overlay, budget v3, calibration v3; R_q re-check STOP (Phase 2) — CI in the final report.
4. this commit: records (Status log, `CLAUDE.md` status line, HANDOFF).

Done (evidence):
- D-052 (user decision 2026-12-07): per-gateway key = Envoy pod IP, one EnvoyExtensionPolicy per class route; brief §S5
  note (v1.27); index §3 row 30 resolved. `architecture.md` §8 text unchanged (the D-row is the record).
- D-053 recorded before any M4 run, with the powermetrics command, Docker Desktop 4.82.0 (233772), VMM Apple
  Virtualization framework (user's screenshot); operational definitions in `deploy/TESTBED.md` §12.0 (same commit):
  budget v3 split rule, provisional run, calibration stop rule, R_q formula and re-check, ceiling, series, rule (a) =
  PASS 6/6, rule (b) = window svc CPU per request from sampler v2 pod cgroups ÷ `measured_window.sent`, report-only items.
  Seeds 91700–91799 registered before first use. `CLAUDE.md` §1 "Evidence so far" bullet updated (user permission).
- Loadgen (`UNIT`): t_send read before `context.WithTimeout`; `TestTimeoutLatencyNotBelowTimeout` fails with the old
  order (700 363 µs for an 800 000 µs timeout) and passes now; existing bounds unchanged; no data-format change
  (TESTBED §7 note).
- Profile M4 (`K8S-dev`, qualification, not B0; TESTBED §12): overlay `values-testbed-m4.yaml` via `make deploy-testbed
  TESTBED_PROFILE=m4` (budget v2 stays the default; `make lint` renders the overlay). Provisional run 91700 (50 req/s):
  u_svc 0.6231, u_pg 0.5212 cores → budget v3 svc 210m, Postgres 950m, picker 100m (other rows as v2; 3.6 + 0.4).
  Calibration v3 (runs 91701–91703): list 31 000, search 440 000, depstub 257 ms; 91703 means +1.1 / +8.3 / +2.3 %,
  6.983 ms svc CPU per request → r50 93.08 → **R_q = 90**. Re-check at 90 req/s (91704): list +415.2 %, search +48.7 %,
  171 non-2xx; Postgres container 0.867 of 0.95 CPU, throttled in 452 of 599 periods; svc containers at 59 % of quota;
  VM busy ≤ 1.97 of 4 → **STOP** (§12.0). Ceiling check (91710/91711) and series (91720–91739) NOT RUN.
- Report-only: 440 powermetrics samples (23:51–00:28 IST), all thermal pressure "Nominal"; E-cluster residency
  46.5–50.8 %, S-cluster 64.0–81.0 % in the budget v3 runs. B0 parameters whose meaning changes under M4: TESTBED §12.4
  (F-CPU 1 burner = 4.76 × a 210m limit vs 2 = 2.99 × under v2; the load rule; export p99 sample size; latency
  composition). No B0 value changed.
- Tooling (`UNIT`): `tools/it/qualification_report.py` (`use`, `series`) + 8 tests; `stability_series.sh`
  `STABILITY_COOLDOWN_S` (default 0). Context sync: tracker (D-052, D-053, Status log), SEED_REGISTRY, TESTBED §7 note and
  §12, brief v1.27/v1.28, PROJECT_FILE_INDEX (rows, §3 rows 30/31), `CLAUDE.md` §1, this entry.

Open / blocked:
- **Decision needed (index §3 row 31):** D-053's R_q reads B0's load rule as svc pods only; under budget v3 that gives
  90 req/s, where Postgres saturates. D-053 defines no outcome for a STOP before the series, and another attempt needs
  a new pre-declared series. Options: (1) close this attempt as not qualified → D-053's FAIL branch (D-042 stands; same
  profile on a 4-core codespace); (2) a new pre-declared M4 series with R_q from the most loaded quota-bound role (at 50
  req/s Postgres 49 %, svc 26 % → R_q = 50, budget v3 and calibration v3 unchanged); (3) re-split budget v3 toward
  Postgres and recalibrate. Agent recommendation: (2) — it keeps every recorded M4 value, tests exactly the D-042 drift
  question with rule (b), and matches the prereg's unqualified "pod CPU ≈ 0.5"; it needs a new D-row first.
- The user's powermetrics window is still running (`caffeinate -ims sudo powermetrics …`); stop it with Ctrl-C when no
  M4 run is planned.
- The cluster is left on profile M4; an 8-CPU host redeploys with plain `make deploy-testbed`.
- Seeds 91704 used for the re-check; 91705–91799 unused.

Next prompt: the user's decision on index §3 row 31 (then a new pre-declared M4 series, or the codespace
qualification); P-M4.1 stays next in the plan (supervisor to confirm).

## 2026-12-07 — P-M5.1 integration spike (picker stub on P2) with the post-C2 sequencing records — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `de9dc74` = origin/main, clean tree, `make verify-frozen` ALL OK, `make it TEST=kind_up` PASS 7/7, svc 5/5
Ready (no redeploy needed).
State after: **M5.1 done functionally on the D-042 development host** (`PROXY` + `K8S-dev`, not a measured result);
M12 paused (D-047). Nothing under `sim/` or the read-only docs trees changed.

Commits (each: `make check` exit 0, `git push origin main`, `gh run watch`):
1. `9c99364` docs: D-047 console paused, D-048 spike before M4.1, console backlog (Phase 0) — CI 47818518923 success.
2. `7e9b9e7` picker: ext_proc stub, allow-list, fail-safe wrapper, pins (Phase 1) — CI 47822024887 success.
3. `b5783bb` deploy: picker chart, P2 arm c3cg_pergw, graybench arms CLI (Phase 2) — CI 47826159987: attempt 1 failed in
   `internal/loadgen` `TestErrorClasses/timeout` (795 131 µs < 800 000 µs lower bound; package untouched by this task);
   attempt 2 success. Test not changed.
4. `b695c35` it: config_dump, header_order, picker_echo (Phase 3) — CI 47829342169 success.
5. this commit: records (Phase 4) — CI in the final report.

Done (evidence):
- Records: D-047 (user's words verbatim), D-048, D-049 (outcome: P2 on EG v1.9.4), D-050 (finding: one ext_proc stream
  per request, one connection per class policy per Envoy replica → the peer IP, not ip:port, identifies a gateway),
  D-051 (finding: `Accepted` precedes the Envoy config by 0–32 s; arm switching must wait for the config dump).
  `docs/design/CONSOLE_BACKLOG.md` (C2 limitations + review findings a–e; a, c, d checked in the repo).
- Pins (`deploy/VERSIONS.md` "M5.1"): go-control-plane/envoy v1.39.0 (ext_proc API trees byte-identical to Envoy
  v1.39.6; mirror commit c7c7b0d), grpc v1.84.0 (v1.85.0 would raise the envoy module by MVS), client-go/api/apimachinery
  v0.36.7, client_golang v1.25.0; golang.org/x/text moved v0.41.0 → v0.44.0 (indirect).
- Picker stub (`UNIT`): `internal/picker`, `cmd/picker`; tests (-race, both build variants): every fail-open reason over
  bufconn incl. recovered panic and budget overrun, rapid property I1 under churn, forged headers I2, fake-clientset
  watcher, catalog-only metrics, default binary without the testbed flags.
- svc `--debug-header-log` (testbed, off by default): header names + HMAC values.
- Chart: picker in graybench-system (Role get/list/watch EndpointSlices + Services in graybench only; 250m/128Mi from
  the D-039 reserve; ReferenceGrant — needed, cluster-verified); the chart renders no routing objects (`make lint`).
- `graybench arms list|render|apply|rollback`, arm `c3cg_pergw` (golden render; `deploy/arms/c3cg_pergw/README.md`).
- ITs (`K8S-dev`, `deploy/TESTBED.md` §11.2): AT-I07 PASS 24/24 both replicas; AT-I09 PASS (0 forged names in 199
  ext_proc messages; upstream override = picker's own in 196/200, fail-open 4, 0 violations); **AT-I01 PASS at the
  threshold, 9 990 / 10 000 = 99.90 %**, 0 true misroutes, 10 mismatches all Envoy fail-open at the 10 ms messageTimeout
  (8 late picker reply, 2 no decision; `message_timeouts` 4 + 6). After the ITs: baseline verified, `kind_up` PASS 7/7.
- P1: not a candidate (D-033); 0 of 21 CRDs match infer/pool on the live cluster; no `c3cg_p1` arm. P3 not started.
- Context sync: tracker (Status log M12/M5.1, Appendix AT I01/I07/I09, D-047–D-051), `CLAUDE.md` §1 status line,
  README (folder rows, dated status), PROJECT_FILE_INDEX (rows + §3 row 30), VERSIONS, TESTBED §11, EG doc check §4
  (F1–F12), SEED_REGISTRY 91600–91699, brief §S5/§S6 (v1.26).

Open / blocked:
- **Decision needed before M7.1 (index §3 row 30, D-050):** the per-gateway key — peer IP, or one EnvoyExtensionPolicy
  targeting all class routes (one ext_proc cluster) — instead of the peer address in architecture §8 / brief §S5.
- AT-I01 margin is zero on this host (10 Envoy-side timeouts in 10 403 at 10 ms); cause not separated (picker, gRPC
  path or host stalls, D-042). Gate C0 (AT-I03/AT-I08) on a measurement host decides; messageTimeout unchanged.
- `CLAUDE.md` §1 "Evidence so far" bullet still says "No picker has run on Envoy, Envoy Gateway or Kubernetes" — out of
  date; not edited (only the status line was authorised). Needs the user's OK.
- Flaky `internal/loadgen` `TestErrorClasses/timeout` lower bound on CI runners (once in CI 47826159987; also a local
  pre-push failure before the Phase 3 push, which passed on retry — cause not recorded). Not changed.
- Seed 91600 was used by a development deploy minutes before its registry row was committed (usage note in the
  registry; nothing recorded).

Next prompt: **P-M4.1** (native arms into the same `graybench arms` registry; supervisor to confirm). Notes: arm
switching must wait for config-dump convergence (D-051; `tools/it/picker_it_lib.sh` `wait_converged`); run ITs with
`make it TEST=config_dump|header_order|picker_echo`; the picker image needs `make images` (testbed tag).

## 2026-12-06 — Task C2: API corrections (C1 review), console web foundation (P-M12.2), Overview and Picker screens (P-M12.4 parts) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `25d50ac` (C1), clean tree, `make verify-frozen` ALL OK, CI green; no `console/web`; Node.js not pinned.
State after: `console/web` built (shell, every state, core components, Overview, Picker planned until M7.4); Status log
**M12.2 done (`UNIT`)**, **M12.4 in progress** (Overview and Picker done; Run monitor, Testbed → C3; Audit → C4).
Nothing under `sim/` or the read-only docs trees changed (`git status --porcelain sim/ docs/final-package docs/refinement
docs/research docs/history` empty). No D-row added (nothing decided; the dependencies are D-046's).

Supervisor answers to C1's questions (recorded here as asked):
- `opentelemetry-api` via fastapi 0.165.2: agreed, not the rejected collector stack (fastapi 0.165.2 requires
  `opentelemetry-api>=1.44.0` as a core dependency, verified on PyPI). Fence added:
  `console/api/tests/test_dependency_fence.py` (no OTel SDK, exporter, instrumentation or distro installed or
  importable; the API is there only because fastapi requires it); note in `deploy/VERSIONS.md`.
- `CLAUDE.md` §1 status line: updated at the user's request (pasting task C2), that line only (Phase 1).

Commits (each: `make check` exit 0 first, then `git push origin main`, then `gh run watch`):
1. `b2c7d9b` console/api: H8/H9, seven gates with verbatim records, GET / index, OTel fence (Phase 1) — CI 47635361190 success.
2. `823bd22` console/web: Node.js 26.14.0 LTS, scaffold, generated client, tokens; API additions (Phase 2) — CI 47658850548 success.
3. `3a0484f` console/web: AppShell, StateView family, core components, real-response fixtures (Phase 3) — CI 47659379630.
4. `9fb2527` console/web: Overview and Picker inspector screens on real data (Phase 4) — CI in the final report.
5. this commit: e2e (Playwright + axe), screenshots, records (Phase 5) — CI in the final report.

API (Phase 1 and API-first additions; OpenAPI now 16 GET paths, regenerated; contract tests updated):
- sim-gb5 results: every `H<n> (kind):` line of PREREG5 §6 (H1–H9) with label, kind and line refs; H8 effect rows (18)
  and H9 effect rows (6 ablations × 18) with the same fields as H1–H7 plus `hypothesis_kind`/`hypothesis_source`;
  `retention[]` (H9 as stored: sig worse/better without, retained with evidence, worst-case regret); stored counts
  (H7 wins 8 / losses 0; H8 sh_better 4 / sh_worse 0). A missing stored block would carry a `reason`, never be dropped.
- `/v1/overview` gates: G-A, G-B0, G-C0, Enforce, G-P, PREREG-R, G-B2 (brief §G1 order), each with `timing`,
  `pass_rule`, `consequence` quoted verbatim (needle found on the cited line; `null` + note if a record changes) with
  the authority level, and a short `reason`. Sources: tracker §2 rows and §4 (five gates); Enforce R-009, R-012 and the
  acceptance matrix §8 row (supporting; AT-K02 is named only there and in the tracker amendment), with the AT-R03,
  AT-R04, AT-K01, AT-K02 Appendix AT rows; PREREG-R 00 §5, final package 02 §3, tracker M10/M10.2, action plan.
  Status from records only: G-A in progress (0 of 8); G-B0, G-C0, G-B2 blocked (quoted D-042 sentence); Enforce, G-P,
  PREREG-R pending.
- `GET /` JSON index (name, HEAD, links to /docs, /openapi.json, /v1/overview, web console URLs).
- Added for the web (library rule "extend the API first"): `GET /v1/milestones/{task_id}/chain` (planned sections);
  SSE resume `?last_event_id=` (EventSource sets no headers; the header wins); `git_commit`/`dirty` on run attempts
  (Overview "last 5 runs with the dirty-tree flag").
- Docs: `experiments/README.md` quantile-scope addendum; design doc §10 dated addendum (doc stays FINAL); VERSIONS fence.

Web (`console/web`; versions in `deploy/VERSIONS.md`): Node.js 26.14.0 (npm 11.21.3) via `tools/install.sh` (SHA-256 from
SHASUMS256.txt); React 19.3.1, Vite 8.4.1, TypeScript 5.9.3, TanStack Query 5.108.5 / Router 1.171.0 (code-based routes)
/ Table 9.3.1, Observable Plot 0.6.19 (lazy), Radix, Octicons 19.43.0, IBM Plex 5.3.0, openapi-typescript 7.13.0 /
openapi-fetch 0.17.0, vitest 5.1.2, Playwright 1.65.2, axe 4.14.1, ESLint 9.39.5, Prettier 3.10.2. Make targets:
`make console` (build, then API + preview on http://127.0.0.1:4173/; Ctrl+C stops both), `make console-web` (dev,
5173), `make console-e2e`, `make console-screens`; `make check` runs `web-check`.

Tests: `make check` exit 0 — console/api **83** (runner 199, tools/it 7, tools/design 5, B0 22, Gate A 19); web unit
**55** (vitest: every StateView state, DataTable, pills, freshness, provenance/inspector, palette, shell keyboard map,
Overview/Picker/planned sections from real fixtures, SSE mechanics on a SYNTHETIC EventSource, drift of tokens and
client, numeric-literal ban in `src/features`); e2e **8** (`make console-e2e`: shell, keyboard paths, theme toggle,
axe on Overview and Picker × light/dark = **0 serious or critical**, no layout shift while live SSE events arrive) — also
8/8 against an API over a copy of the tree without raw run data, git or kubectl (the CI-like state). Bundle: initial JS
**168.4 KB gzipped** (budget 300 KB), Observable Plot in its own lazy chunk (127.7 KB gz). Screenshots:
`docs/design/screens/{overview,picker}-{light,dark}.png` (1440 × 900, real data from this Mac).

Decisions taken inside the task (reported, no D-row needed): TypeScript 5.9.3 instead of 7.0.2 (typescript-eslint and
openapi-typescript peer ranges); ESLint 9.39.5 instead of 10 (eslint-plugin-jsx-a11y supports ≤ 9; npm marks 9.x
"no longer supported"); `@types/react`/`@types/react-dom` and `@testing-library/dom` added (type definitions and the
required peer of a listed package); `@playwright/test` is the Playwright package; three DOM test matchers written
in-house instead of jest-dom; `go.mod` `ignore ./console/web/node_modules` (an npm package ships Go sources that
`go test ./...` would otherwise compile). The user's note "(with live graphs)": the Overview "Current run" panel draws the
last run's per-class p99 per 1 s bin (real `K8S-dev` data, small multiples with SLO lines and a table view) and
refreshes on every SSE `run_state`; live per-second bins stay planned (M12.5, D-045 (5)) — nothing is simulated.

Known limitations:
- On this Mac, 127.0.0.1:5173 is held by another (non-GrayBench) Vite project; `make console-web` stops with a clear
  message — use `WEB_PORT=5175 make console-web` or `make console` (4173).
- Tabs: the close glyph is mouse-only (a tablist may own only tabs); keyboard users press Delete on the tab (Ctrl+W /
  Cmd+W is usually taken by the browser).
- Experiment tree items open the Experiments section (planned until C3); detail tabs arrive with C3.
- Picker panels map catalog metrics by name in console code (`PickerScreen.tsx`); the metric texts are the API's.
- `CLAUDE.md` §1 still says "next task C2 = P-M12.2" (changed only on the user's request).
- Fixtures were captured from a dirty working tree (`SOURCE.json` `dirty: true`, capture commit `b2c7d9b`).

Open / observation: index §3 row 29 — PREREG-R timing: final package 02 §3 "month 15" vs tracker §2 M10 "months 13–14";
the gate rail quotes both; nothing resolved.

Next: task C3 — Experiments, Experiment detail, Results, Run monitor and Testbed screens (P-M12.3, P-M12.4 parts 1 and
3) on the same API and components.

## 2026-12-06 — Task C1: console moved ahead (D-045), design language FINAL (D-046), read-only console API (P-M12.0, P-M12.1 adapted) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `c62fbcc` (P-M3 records), clean tree, `make verify-frozen` ALL OK, newest D-row D-044, CI green. State
after: newest D-rows **D-045** (console built now; `planned` state) and **D-046** (design language "Instrument"; fonts
IBM Plex, Octicons; web and console-extra dependencies); Status log M12 re-sequenced, **M12.0 done**, **M12.1 done
(adapted by D-045)**. Nothing under `sim/` or the read-only docs trees changed (`git status --porcelain sim/` empty).

Opening checks (2026-12-06): HEAD = origin/main = `c62fbcc`; `make verify-frozen` ALL OK. Raw data of the two ok smoke
runs: `smoke-healthy-baseline-91200-647d4149-a4` and `smoke-f_cpu-baseline-91200-bd69f216-a5` each 9/9 files present
and equal to `experiments/smoke/raw/manifest.json` (bytes + SHA-256). Testbed: Docker up (NCPU 8); kind `graybench`
up (3 nodes Ready; Gateway Programmed; 4 HTTPRoutes; 5 svc pods 2/2) — nothing restarted or redeployed by this task.

Commits (each pushed with `git push origin main`; CI on ubuntu-24.04):
1. `bb97b15` docs: D-045, D-046, `ui-context.md` Amendment 2026-12-06-UI-A1, Status log M12 — CI 47607883728 success.
2. `0257a2a` docs/design FINAL (`CONSOLE_DESIGN_LANGUAGE.md` incl. §10 "Real now vs planned", `tokens.json`,
   `brand/`), `tools/design/contrast.py` + `make design-check` (in `make check`; 60 gated WCAG 2.2 pairs, 0 failures),
   brief v1.23, Status log M12.0 — CI 47608570862 success.
3. `1e099eb` console/api foundation + record endpoints; console extra pinned (fastapi 0.165.2, uvicorn 0.55.0,
   pydantic 2.14.4, httpx 0.29.0) in `pyproject.toml`, Makefile hint and CI — CI 47610550384 success.
4. `095f863` runs series/share/current, testbed, SSE, fixtures from real sources — CI 47611416722 success (console
   tests in CI: 43 passed, 4 skipped without raw data).
5. this commit: OpenAPI export + drift test, contract/security tests, `make console-api` / `console-openapi`,
   `deploy/VERSIONS.md`, README, index, brief v1.24, Status log M12.1, this entry (CI run in the task's final reply).

Endpoints (all GET, `/v1`, 127.0.0.1:8787; every response has `generated_at` + `sources[]`):
| Endpoint | Now | Evidence |
|---|---|---|
| `/overview` | real: git state, milestones (newest Status-log row else §2), gates G-A…G-B2 (§4 text; G-B0/G-C0/G-B2 blocked by D-042, G-A in progress, G-P pending), Gate A 0 of 8 (`tally.py`), hosts, latest runs | SRC (+K8S-dev runs) |
| `/experiments`, `/{id}`, `/{id}/results` | real: smoke, b0-realism (DRAFT; results **sealed**, k unknown + reason), sim-gb5/gate4/gate3 (H1–H7, regret with CI, R2/decision flags, secondary CSVs; freeze tables re-checked 23/23, 15/15, 17/17, B0 draft 10/10); C0, M8, M10, M11 **planned** | K8S-dev / SRC / SIM |
| `/acceptance`, `/seeds`, `/audit` | real, verbatim (audit: D/R rows incl. D-006…D-011 from doc 16 §1, Status log, run attempts, fault acks, freezes; picker event types **planned**) | SRC (+K8S-dev) |
| `/runs/{id}/series`, `/share`, `/runs/current` | real on this Mac (raw data local, SHA-checked); **unavailable + reason** on a fresh clone | K8S-dev |
| `/testbed` | live: real (kubectl get only; TTL 5 s); static versions, TESTBED.md sections, hosts, classes; arms **planned** (M4.1) | K8S-dev / SRC |
| `/testbed/noise` | **not measured** (D-042; AT-R03 v2 first) with AT-R03/AT-R04 rows and M2.3a rows (SIM validation) | SIM records |
| `/picker/state` | **planned** (M7.4; chain M7.2 → M7.1 → …) with the report §8 catalog (18 metrics) | SRC |
| `SSE /stream/run` | real mechanism: run_state, fault, heartbeat 2 s, ids + resume; bin/share/picker_transition **planned** (M12.5) | K8S-dev |

Manual smoke on this Mac (`make console-api`, 2026-12-06 ~08:54 UTC; trimmed):
```
/v1/overview: repo main 095f863 dirty=True origin 095f863; G-A in_progress; G-B0/G-C0/G-B2 blocked [D-042]; G-P pending;
  gate_a 0 of 8 PENDING; hosts development (D-042) declared, measurement not declared; 31 sources
/v1/experiments: b0-realism realism draft Record 0/None sealed; smoke smoke complete "Real testbed · dev host" 2/2
  failed attempts 7; sim-gb5 9720/9720 failed 0; sim-gate4 1440/1440; sim-gate3 3168/3168; planned gate-c0 (M5.3),
  m8-picker-testbed (M8.1), m10-prereg (M10.2), m11-confirmatory (M11.2)
/v1/experiments/sim-gb5/results: sealed False, Simulator, seeds 72000–72029; H1–H6 passed, H7 reported
  (sim/gb5/PREREG5.md:73…82); worst-case regret c3cg2_pg 1.096 [1.065, 1.202] (shift4); 55 effect rows, e.g. H1
  cell4u c3cg2_pg vs c3cg_v1 −48.56 % [−53.14, −43.53], 30/30, "better (interval below 0)"; D1–D3 true, K1/K2 false
/v1/runs/smoke-f_cpu-baseline-91200-bd69f216-a5/series?metric=p99&bin=1s | json.tool | head -30: generated_at
  (api_host_wall), sources: experiments/smoke/experiment.yaml (sha256 dc2befd0…, SRC), raw/state.jsonl (5b95022b…,
  K8S-dev, "runner attempt log (append-only)"), …
/v1/testbed: live available, Real testbed · dev host, 3 nodes Ready v1.36.4; Gateway Accepted/Programmed @gen1; 4 routes
  mapped to export/list/read/search, Accepted+ResolvedRefs; 11 pods, svc 2/2 ×5; EG pinned v1.9.4, live controller
  docker.io/envoyproxy/gateway:v1.9.4; classes read 100, list 250, search 400, export 1500 ms (hash 232d03704636…)
/v1/picker/state: planned; building M7.4 todo; chain M7.2 todo, M7.1 todo, M6.5 todo, M5.1 todo, … M0.2 done;
  catalog 18 metrics; record progress-tracker.md:261 (D-045)
/v1/stream/run (curl -N, 5 s): retry 2000; run_state snapshot (no id); heartbeat at :28.5, :30.5, :32.5
```
Server stopped with SIGTERM ("Finished server process"); port 8787 closed afterwards.

Tests: `make check` exit 0 — console/api **75** (incl. whole-run p50/p99 = `summary.json` exactly for both ok smoke
runs and fixture reproduction from raw data; both skip with a reason in CI), runner 199, tools/it 7, tools/design 5, B0 22,
Gate A 19; 234 golden vectors; ruff and mypy --strict clean (61 files); verify-frozen ALL OK; design-check OK.

Known limitations and notes:
- `summary.json` p50/p99 cover **every** record of `requests.jsonl.gz` (warm-up included; `collect.py`), not the
  measured window: the consistency test compares that scope ("run") exactly; the API also serves "measured_window"
  totals (loadgen measured window [10, 70) s), which differ slightly. The prompt said "whole-measured-window".
- Raw run data is git-ignored: on a fresh clone the run, attempt and fault panels answer "unavailable" with the reason;
  the committed fixtures (`console/api/tests/fixtures/`, each with `SOURCE.json`) carry the contract.
- The smoke runs were made from a dirty tree (run.json `dirty=true`); their `experiment.yaml` equals the committed file
  at `fa09e91` (reported as "equal" with the dirty flag).
- Gate status is derived in code (`console/api/milestones.py` GATE_SPECS, with citations); "decided" needs an outcome
  D-row (none exist). Measurement host = none declared unless a D-row after D-042 mentions one.
- fastapi 0.165.2 pulls `opentelemetry-api` (API only; recorded in D-046 and VERSIONS.md). Starlette 1.10 announces a
  test-client move to `httpx2`; httpx stays the approved pin (notice silenced in tests). `/docs` (Swagger UI) loads its
  assets from a CDN when opened in a browser — local use only.
- `CLAUDE.md` §1 still says "next prompt P-M2.2" (stale since P-M2.2; CLAUDE.md is edited only on the user's request).

Next: task C2 — console web (P-M12.2–P-M12.4: scaffold with the D-046 pins and Node.js LTS, TypeScript client generated
from `console/api/openapi.json`, then the screens exactly per `docs/design/CONSOLE_DESIGN_LANGUAGE.md` §10).

## 2026-12-06 — P-M3 Phase 0 (P-M2.3a follow-ups) and the Gate A interview kit — Claude Code / Opus 5.5 (`claude-opus-5-5`)

State before: `91704a9`, clean tree, `make verify-frozen` ALL OK. Newest D-row before and after this task: **D-044**
(no D-row added: see the correction line below).

**Correction (P-M3 Phase 0a; corrects the 2026-12-06 P-M2.3a completion entry below, which stays as written).**
Service-time floor consistency: architecture §6.2 applies to calibration and residuals alike. Calibration now fits
log(max(svc_us/1000, 0.5)), the frozen rule's residual transform; the P-M2.3a change that removed the floor from
calibration (user instruction at the time, withdrawn by the user on 2026-12-06 as an error) made calibration and
residuals use different transforms, which biases read-class residuals on real data where read times are often below
0.5 ms. No D-row states that calibration has no floor (D-044 does not mention it), so this line records the correction;
the brief v1.21 / `experiments/README.md` sentences were superseded by dated amendments (brief v1.22).

Phase 0a (`6f6bfde`, `UNIT` + `SIM`):
- `calibrate.FROZEN_FLOOR_MS = 0.5` and `calibrate.log_service_ms` (svc_us ≤ 0 → 1 µs, then the floor) are the single
  definition; `replay.residual` and `replay.svc_counts` use them; `fit_runs` and the selftest's calibration use them.
- Frozen `cal.pkl` still reproduced within 1e-9 **without** a `floor_ms=None` option: the frozen `model.calibrate()`
  sample (seed 11, n 6000 per class) never goes below 0.5 ms (minimum 4.95 ms), so floored = unfloored there; the test
  now feeds the floored transform and asserts every sample ≥ 0.5 ms.
- New test (synthetic, seed 91003; read base 0.7 ms → 21.7 % of read below 0.5 ms, and 0.55 ms → 41.5 %): after
  fitting on the shared transform, replay residual means on the calibration's kept points are ≤ 0.01 per class
  (observed |mean| ≤ 5e-4); over all points ≤ 0.01 at 21.7 % (read 0.0061). An unfloored fit biases read by +0.052
  (21.7 %) and +0.127 (41.5 %) on the kept points. Observation, not changed (frozen procedure): at 41.5 % below the
  floor, the all-points read mean is +0.050, because the frozen 3-MAD trim removes only upper-tail points when the
  lower tail is censored at the floor (so the test checks all points only at 21.7 %).

Selftest re-run once (`SIM`, `graybench replay --selftest --workers 4`, on the Phase 0a code; **646 s**: 20 / 451 /
175 s, slower than P-M2.3a's 383 s because `make check` ran concurrently; exit 1 only because (i) still fails, the
known limitation below):
- (ii) EST-2 reproduction — **PASS, unchanged**: identical per-run counts in 38/38 runs for each of the 11 conditions
  (418/418); C0 0 [0, 0.0097]; C2c 4.5658 [4.3535, 4.7858] (1735); C3 26.5895 [26.0735, 27.1131] (10104); C6 0.0289
  [0.0145, 0.0518]; C7 0.0105 [0.0029, 0.0270]; all others 0.
- (iii) fitted calibration — **unchanged and inside the EST-2 intervals**: max |Δa| 0.0149, |Δb| 0.0155, s² ratio
  0.956–1.026, |Δα⁰| 0.0137; C0 0 [0, 0.0097]; C2c 4.5053 [4.2944, 4.7238] (9/38 runs identical); C3 26.4474 [25.9328,
  26.9696] (4/38). Unchanged because the synthetic service times never go below 0.5 ms.
- (i) D-044 noise recovery — unchanged: σ = 0 clean (36/36 per θ); median bias −3.2 / −2.8 / −3.1 / −3.1 / −3.3 /
  −2.5 %; coverage 151/216 = 0.699 < 0.90 → FAIL (known limitation, Phase 0b).

Phase 0b — AT-R03 v1 limitation recorded (Status log row "M2.3a | done (known limitation)"; Appendix AT AT-R03 status).

Phase 1 — Gate A kit (`experiments/gate-a/`; `f07c169`, `914592b`, `379dba7`, `7c04bd4`): README (purpose, pass rule,
timeline months 1–3, consequence, coding definitions), recruiting (persona, channels, e-mail and LinkedIn templates:
student research, nothing to sell), consent, guide (the 7 tracker §6 questions verbatim, neutral probes, 30-minute
timing, what not to ask), `notes/TEMPLATE.md`, `recruiting_tracker_TEMPLATE.md` (IDs only), `tally.py` (strict;
`python experiments/gate-a/tally.py experiments/gate-a/notes` or `cd experiments/gate-a && python -m tally notes`),
19 tests on `tests/fixtures_SYNTHETIC/` (fake notes, refused without `--allow-synthetic`), `.gitignore`
`experiments/gate-a/private/`. Wired into `make test` and mypy --strict. Added beyond the library's four coding fields,
because the pass rule needs them: `subset_of_pods` and `last_12_months` (yes/no/unclear), plus `screen_*` persona
fields; double coding (`coder_1`, `coder_2`, `agreed`). Kit recommendation not from tracker §6 (marked in
`recruiting.md`): at most two interviewees per company; nobody who worked with the team on GrayBench. The supervisor
should confirm whether the university's research-ethics process applies before the first contact (`consent.md`).
**0 of 8 interviews held; no participant, quote or answer exists.**

Process rule (Gate A): the human team (RL, EL, SV) recruits and runs every interview and writes or pastes the notes; an
agent only anonymises and codes notes it is given, quoting only what it was given; disagreements are listed by
`tally.py` and resolved by discussion, never silently. M3 is done only when 8 notes are coded; then a D-row "Gate A
outcome" with the consequence (tracker §4 G-A).

Verification: `make check` exit 0 before every commit (final: 199 runner, 7 tools/IT, 22 B0, 19 Gate A tests; 234
golden vectors; ruff, mypy --strict clean); `make verify-frozen` ALL OK; `git status --porcelain sim/` empty.

Commits (P-M3): `6f6bfde`, `f07c169`, `914592b`, `379dba7`, `7c04bd4`, and the docs commit containing this entry;
pushed with `git push origin main` (CI in the final report).

Open issues (carried forward):
- **AT-R03 v2 — required before the PREREG-B0 freeze (P-M2.3b).** v1 (D-044) is biased low ≈ −3 % in `SIM` and its
  pooled intervals (≈ ±1 %) cover only 0.70 < 0.90. Likely causes (NOT VERIFIED): each run's decayed means are centred
  on that run's own mean (short, autocorrelated series; with B0's 180 s A/A runs, slow noise whose θ is comparable to
  the run length would be largely hidden), and ŝ² contains the slow-noise variance itself. Planned fix: centre on the
  pooled per-cell mean across the A/A runs of one deployment (same pods); estimate the i.i.d. variance with a short-lag
  (nugget) estimator; validate with θ ∈ {2, 5, 30, 60} s at the B0 run length; acceptance |median bias| ≤ 5 % and
  per-cell coverage ≥ 90 %. Not implemented (this task).
- **A/A sizing for AT-R04.** The current B0-CONFIG A/A plan gives 20 healthy cell-hours (10 seeds × 2 arms × 180 s ×
  5 pods × 4 classes); an upper-bound AT-R04 rule at 0.02 needs ≥ 185 with zero accusations (Garwood 3.689 / 0.02).
  PREREG-B0 Revision 6 must resize the A/A design or choose the point-estimate rule explicitly.
- Carried from P-M2.3a: (a) calibration and A/A runs on the same pods (pod-UID match) or refit per deployment; (c)
  AT-R03 treatment of not-assessed sparse cells; P-M2.2 items (a)–(d).
- New observation: the frozen 3-MAD trim on heavily floor-censored classes leaves a positive all-points residual mean
  (+0.050 at 41.5 % below 0.5 ms, `UNIT` synthetic); relevant to the read class on real data; report in PREREG-B0.

Next: the console phase per the user's 2026-12-05 plan; the first console task writes a D-row moving M12 ahead.
P-M2.3b/c wait for a measurement host (D-042). Gate A interviews: human work, any time in months 1–3.

## 2026-12-06 — P-M2.3a completion after the AT-R03 decision (D-044) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Appended after the stopped entry below (which stays as written). User decision 2026-12-06: AT-R03 = (B), refined,
recorded as **D-044** (per-cell `sqrt(max(0, mean_t[(m_t − m̄)²] − mean_t[ŝ²·Σw²/W²]))`, ŝ² the run's own unbiased
per-request residual variance, ticks with W ≥ 3; density rule: mean W < 10 → "not assessed (insufficient density)").
R-009 and the 0.10 / 0.02 thresholds unchanged. Status: tooling done (`UNIT` + `SIM`); NOT RUN on real data.

Changes (`446e54d`): `noise.py` per D-044 (event + tick hooks; per-cell rows in `slow_noise.csv` with an `assessed`
column); calibration fits log(svc_us/1000) **without** the 0.5 ms floor (frozen `calibrate()` has none; svc_us ≤ 0 →
1 µs, counted per class in `summary.json` for calibration and replay runs). Deviation from the instruction, reported:
the **replay residual keeps the 0.5 ms floor**, because it is specified for the frozen rule (architecture.md §6.2
`r = log(max(svc_us/1000, 0.5)) − …`, brief §C2 step 6, `sim/gb5/c3cg2.py` `on_finish` `math.log(max(S_rep, 0.5))`);
removing it would change the frozen rule's input (CLAUDE.md rule 4). `summary.json` now counts per class the receipts
below that floor (`svc_below_frozen_0_5ms_floor_by_class`) so the read-class effect is visible. Decide if the replay
should differ from the frozen rule here.

Selftest re-run (`SIM`, `graybench replay --selftest --workers 4`, **383 s**: 19 / 266 / 98 s; exit 1 because (i)
fails):
- (i) D-044 noise recovery (R 5, 40 receipts/s per pod, 600 s, 10 runs per pair, seeds 91500–91579, bootstrap 91599;
  export cells, mean W ≈ 3, are not assessed: 25 of 30 cells assessed): σ = 0 → every assessed interval includes 0
  (36/36 per θ) **yes**; median relative bias over assessed cells −3.2 % / −2.8 % / −3.1 % / −3.1 % / −3.3 % / −2.5 %
  (σ 0.10, 0.15, 0.30 × θ 2, 5 s) **within ±10 %**; coverage of assessed intervals (all, class, pod, cell rows) for
  σ > 0 **151/216 = 0.699 < 0.90 → (i) FAIL**. Every pooled estimate lies below the truth (66/66); cell intervals
  cover 124/150, class 15/30, pod 12/30, all 0/6 — a uniform ≈ −3 % bias against narrow pooled intervals (≈ ±1 %).
  Not tuned (user instruction). Likely sources, NOT VERIFIED: variance around each run's own mean on an autocorrelated
  series, and ŝ² containing the OU variance itself.

  | σ, θ | truth | all | read_hot | list | search | write | complex |
  |---|---|---|---|---|---|---|---|
  | 0.10, 2 s | 0.0577 | 0.0556 | 0.0566 | 0.0554 | 0.0558 | 0.0547 | 0.0557 |
  | 0.10, 5 s | 0.0745 | 0.0725 | 0.0738 | 0.0706 | 0.0734 | 0.0726 | 0.0719 |
  | 0.15, 2 s | 0.0866 | 0.0847 | 0.0857 | 0.0849 | 0.0841 | 0.0850 | 0.0835 |
  | 0.15, 5 s | 0.1118 | 0.1081 | 0.1107 | 0.1097 | 0.1066 | 0.1062 | 0.1071 |
  | 0.30, 2 s | 0.1732 | 0.1681 | 0.1684 | 0.1678 | 0.1689 | 0.1683 | 0.1669 |
  | 0.30, 5 s | 0.2236 | 0.2179 | 0.2183 | 0.2184 | 0.2176 | 0.2194 | 0.2159 |

  (σ = 0: all estimates 0–0.0032; export "not assessed" in every row.)
- (ii) EST-2 reproduction — **PASS**, unchanged after the floor change: identical per-run counts in 418/418 runs;
  C0 0 [0, 0.0097]; C2c 4.5658 [4.3535, 4.7858]; C3 26.5895 [26.0735, 27.1131]; all 11 conditions inside.
- (iii) fitted calibration (report only): C0 0; C2c 4.5053 [4.2944, 4.7238]; C3 26.4474 [25.9328, 26.9696].
- `calibrate.fit` still reproduces `cal.pkl` within 1e-9 (`test_reproduces_the_frozen_calibration`).

Verification: `make check` exit 0 (197 runner, 7 tools/IT, 22 B0 tests; 234 golden vectors; mypy, ruff clean);
`make verify-frozen` ALL OK; `git status --porcelain sim/` empty; no file under `sim/` written this session.

Open issues for P-M2.3b (PREREG-B0 Revision 6):
- (a) Calibration and A/A runs must use the same pods (pod-UID match, no restart in between), or α⁰_b must be refit
  per deployment (replay refuses unknown pods).
- (b) AT-R04 verdict rule, point estimate vs upper 95 % bound. An upper-bound rule at 0.02 needs ≥ 185 healthy
  cell-hours with zero accusations (Garwood 3.689 / 0.02 = 184.4). The current B0-CONFIG A/A plan provides **20**
  (10 seeds × 2 arms × 180 s × 5 pods × 4 classes); with 0 accusations its upper bound is 0.184 per cell-hour. The
  prereg must choose.
- (c) How AT-R03 treats not-assessed sparse cells (export at 2 % of R_B0 is far below 2.5 receipts/s per cell).
- (d) AT-R03 (i) coverage shortfall above: decide whether the ≈ −3 % pooled bias is acceptable for a 0.10 gate or
  needs a follow-up (not tuned here).
- Carried: P-M2.2 items (a)–(d); the replay residual's frozen 0.5 ms floor vs real read times (count reported).

Commits of P-M2.3a: `56c94ad`, `46c9cf5`, `1b69f7b`, `6ef9582`, `b6bb624`, `64bc231`, `6389ce5`, `08c6ee2`,
`a3f3940`, `446e54d`, and the docs commit containing this entry; all pushed with `git push origin main` (CI in the
final report).

Next prompt: P-M3 kit, then the console phase per the user's 2026-12-05 plan; P-M2.3b/c wait for a measurement host
(D-042).

## 2026-12-06 — P-M2.3a replay harness and slow-noise estimator — STOPPED at Phase 6 (i) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Status: tooling built and committed (`UNIT` + `SIM`); **stopped by the task's stop rule**: Phase 6 (i) noise recovery
failed and the cause is the pinned definition of the AT-R03 quantity, which needs a user decision. NOT RUN on real data.
Nothing pushed (CLAUDE.md rule 1: push only after acceptance passes). No frozen file changed; `make verify-frozen` ALL OK
before every commit; `git status --porcelain sim/` empty and no file under `sim/` newer than the session start.

Commits (local, on `main`, not pushed): `56c94ad` docs: P-M2.2 record completion; `46c9cf5` replay adapter + seed block
91500–91599 registered; `1b69f7b` receipt ↔ loadgen join; `6ef9582` calibration; `b6bb624` `graybench replay`;
`64bc231` AT-R03 slow-noise estimator; `6389ce5` est2-equivalent synthetic streams; `08c6ee2` `--selftest`; plus the
docs commit containing this entry. Each passed `make check` (final: 195 runner, 7 tools/IT, 22 B0 tests; 234 golden
vectors; mypy, ruff clean).

Done (evidence):
- Phase 0: P-M2.2 record completion (entry below), `failed_baseline_check` and dirty-tree rule in
  `experiments/README.md` and brief §E9 (v1.19), `.gitignore` smoke analysis dir.
- Adapter parity (`SIM`): identical raw/guarded/offset accusation counts to `est2.run_healthy` on 5 EST-2 slices
  (seeds 75000, 75120, 75160, 75180, 75240); constants read from `c3cg2.py` G3/V1, `prereg5_config.COMMON_V2`, frozen
  `TablePolicy` wmin, equal to est2's.
- Calibration (`UNIT`): frozen `model.calibrate()` procedure (B0 prereg §13.7 names it, so α⁰_b is not ambiguous:
  mean of kept residuals per pod over all classes); reproduces the stored `cal.pkl` from the frozen calibration sample
  within 1e-9; recovery and outlier-trimming tests pass; non-calibration runs refused.
- Join/replay (`UNIT`): unmatched requests/receipts counted, duplicate lids rejected, loadgen-clock ordering, outputs
  byte-identical on re-run; generator equal to `est2.receipts` for all 11 conditions.
- Selftest (`SIM`, `graybench replay --selftest --workers 4`): runtime **560 s** (18 s / 384 s / 158 s), exit 1.

(ii) EST-2 reproduction — **PASS**, every condition, through the real schemas and join (rate per healthy cell-hour,
frozen rule; stored EST-2 value and interval identical): C0 0 [0, 0.0097]; C1 0; C2a 0; C2b 0; **C2c 4.5658
[4.3535, 4.7858]** (1735 events); **C3 26.5895 [26.0735, 27.1131]** (10104); C4a/C4b 0 (C4b offset cell 1 event);
C5 0; C6 0.0289 [0.0145, 0.0518]; C7 0.0105 [0.0029, 0.0270]. Per-run counts identical to stored `est2_healthy.csv` in
418/418 runs.

(iii) Fitted calibration (report only; 5 synthetic calibration streams, R 30, seeds 91580–91584): fitted vs frozen max
|Δa| 0.0149, |Δb| 0.0155, s² ratio 0.956–1.026, |Δα⁰| 0.0137. C0 0 [0, 0.0097]; C2c 4.5053 [4.2944, 4.7238];
C3 26.4474 [25.9328, 26.9696]: all inside the EST-2 intervals; per-run counts differ (9/38, 4/38 identical) because
residuals shift by the small calibration differences.

(i) Noise recovery — **FAIL** (71 of 96 intervals miss; R 5, 40 receipts/s per pod, 600 s, 10 runs per row, seeds
91500–91579, bootstrap 91599). Estimate per class (truth = σ·√(θ/(θ+τ)), τ 4 s):

| σ, θ | truth | read_hot | list | search | write | complex | export | pods |
|---|---|---|---|---|---|---|---|---|
| 0, 2 s / 5 s | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 (covered) |
| 0.10, 2 s | 0.0577 | 0.0476 | 0.0289 | 0 | 0 | 0 | 0 | 0 |
| 0.10, 5 s | 0.0745 | 0.0672 | 0.0524 | 0.0270 | 0.0354 | 0 | 0 | 0 |
| 0.15, 2 s | 0.0866 | 0.0807 | 0.0717 | 0.0522 | 0.0592 | 0 | 0 | 0 |
| 0.15, 5 s | 0.1118 | 0.1070 | 0.1000 | 0.0836 | 0.0869 | 0.0569 | 0 | 0.050–0.062 |
| 0.30, 2 s | 0.1732 | 0.1676 | 0.1642 | 0.1611 | 0.1617 | 0.1474 | 0.0736 | 0.146–0.153 |
| 0.30, 5 s | 0.2236 | 0.2177 ✓ | 0.2158 | 0.2115 | 0.2143 | 0.2012 | 0.1443 | 0.198–0.206 |

Investigation (3 checks; scratch diagnostic, no product change): seeds — the generator equals est2's for every
condition; ordering/join — (ii) identical per-run counts 418/418; calibration mapping — frozen `cal.pkl` reproduced.
At σ = 0 the empirical variance of the decayed means equals the exact i.i.d. variance of an exponentially weighted mean,
var(r)·Σw²/W² (read 0.00061 vs 0.00062, export 0.01731 vs 0.01795), so the code is correct. The pinned i.i.d.
prediction mean(s²_k/W) is 2.7–3.1× too large: ≈ 2× because Σw²/W ≈ 1/2 for decayed weights, ≈ 1.3–1.4× because
s²_k = (1.25·MAD)² exceeds the actual residual variance. With the exact prediction, σ 0.10 / θ 2 s gives 0.047–0.057
(var(r)-based) instead of 0–0.048. Consequence: as pinned, AT-R03 is biased low (anti-conservative) in sparse cells;
e.g. at σ 0.30 / θ 2 s (EST-2 C2c, 4.57 false accusations per cell-hour) export reads 0.074 < 0.10.

**Pending user decision (AT-R03 quantity):** (A) keep mean(s²_k/W) as pinned ("variance beyond what the frozen
estimator budgets"; AT-R04 still catches the accusations) and accept/redefine (i)'s target; or (B) use the exact
i.i.d. variance of the decayed mean, s²·Σw²/W², with s² from calibration or estimated from the run, which recovers
σ·√(θ/(θ+τ)) (the quantity the 0.10 threshold was derived on, report §3 A-2). Either way probably a D-row, since it
fixes how the AT-R03 gate is measured. Recommendation: (B).

Open (carried): the P-M2.2 open issues (a)–(d) above; replay needs the A/A pods to be the calibration pods (pod UIDs;
a restarted pod is refused); svc_us below 0.5 ms floors at 0.5 ms in both fit and residual (read class ≈ 1.4 ms on
the testbed); the AT-R04 verdict rule (point vs upper bound against 0.02) is not stated anywhere — summary.json reports
both, no verdict.

Context sync: tracker Status log row (M2.3a stopped), Appendix AT AT-R03/AT-R04 evidence, `PROJECT_FILE_INDEX.md`,
`experiments/README.md`, `SEED_REGISTRY.md` usage note, brief v1.20.

Next: user decision on the AT-R03 quantity (A or B), then finish P-M2.3a ((i) re-run, Phase 7 done-row, push + CI).
After that: P-M3 kit, then the console phase per the user's 2026-12-05 plan; P-M2.3b/c wait for a measurement host
(D-042).

## 2026-12-05 — P-M2.2 record completion (appended correction) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Appended in P-M2.3a Phase 0. The P-M2.2 entry below lists only `510fa51`; it stays as written. All P-M2.2 commits, in
order (all on `main`):
- `cc3b727` Stabilize concurrent receipt counter test (P-M2.2)
- `ce6197e` Scope dirty-tree checks to experiment outputs (P-M2.2)
- `a8b78b4` Classify baseline check failures accurately (P-M2.2)
- `1073951` Validate fault windows against run duration (P-M2.2)
- `217c43e` Sanitize and record smoke report evidence (P-M2.2)
- `e20d714` Pin runner statistics runtime dependencies (P-M2.2)
- `510fa51` runner: pure statistics and metrics with golden reproduction (P-M2.2)
- `d247444` docs: P-M2.2 record (P-M2.2)

Correction to the P-M2.1 smoke record: its 7 `rejected_baseline` attempts (healthy a1–a3, f_cpu a1–a4) were mostly
runner defects, not testbed states: the completed migrate-Job pod treated as not Ready, the HTTPRoute `Programmed`
rule (EG v1.9.4 reports `Accepted`/`ResolvedRefs` on routes), a template placeholder in a YAML comment, and an
underscore in the Kubernetes Job name. They were misclassified as `rejected_baseline` (since `a8b78b4`, a check that
fails to run is `failed_baseline_check`) and are **not** evidence about host health (`K8S-dev`, D-042).

Open issues carried forward:
- (a) Exact fault onset on the loadgen clock is not observable live; B0 needs guard bands (`lead_s`/`lag_s` fixed in
  prereg Revision 6 at P-M2.3b).
- (b) A loadgen start barrier may be needed for G-B2 time-to-steer (Go change + decision when taken up).
- (c) Faults within one scenario run sequentially only (validated by `1073951`).
- (d) R-016 z-formula 25 seeds vs t-refined 29 at sd 0.30 (effect −20 %, 12 comparisons): decide at PREREG-R.

## 2026-12-05 — P-M2.2 analysis and statistics port — GitHub Copilot agent mode / model name not exposed

Status: done (`UNIT`). Added pure runner statistics and per-run metrics in
`runner/graybench_runner/stats.py` and `runner/graybench_runner/analysis.py`, with frozen Gate 4/5 golden tests
and focused analysis/statistics tests.

Verification:
- `make check`: 156 runner tests passed, 7 tools/IT tests passed, 22 B0 tests passed, 234 golden vectors matched,
  Go race tests passed, mypy clean, ruff/golangci-lint/Helm checks passed.
- Focused golden run: Gate 4 matched all numeric fields within `1e-9`; Gate 5 c3cg2_pg WCR
  `1.096347134438934`, interval `[1.065309150876652, 1.201890556245271]`; Peak-EWMA
  `2.451187676497112`; LeastRequest `3.927637460778915`; t-interval coverage `936/1000 = 93.6%`.
- Pylance diagnostics: no findings in the P-M2.2 Python files.
- `make verify-frozen`: `ALL OK`.

Clarifications:
- Added latency now implements architecture §9 as shadow-arm percentile minus baseline-arm percentile; a focused test
  distinguishes this from percentile-of-paired-differences.
- R-016 remains binding for confirmatory seed counts. Implemented `confirmatory_seed_count()` as the z-based
  10–30 seed rule and separately named `seeds_needed_t_refined()` as the GB5 simulator-reference helper. At
  `sd=0.30`, `effect=-20%`, 12 comparisons, R-016 gives 25 while t-refinement gives 29.
- No frozen value or decision changed.

Open: PREREG-R (P-M10) must decide whether to retain R-016's z formula or adopt the t-refined 29-seed value for
that case; this does not change R-016 now.

Commit: `510fa51` (`runner: pure statistics and metrics with golden reproduction (P-M2.2)`).

Context sync: `PROJECT_FILE_INDEX.md` has P-M2.2 module/test rows; progress status is appended in the Status log.

Next prompt: P-M2.3a.

## 2026-12-05 — P-M2.1 runner core and smoke — GitHub Copilot agent mode / gpt-6-luna

Status: done (`UNIT` + `K8S-dev`, functional only; D-042; not a measured result). M1.7 baseline stability remains not
accepted. No picker ran.

P4a–P5: deterministic run planning, append-only resume state, fake-tested lifecycle/cleanup; Kubernetes backend with
baseline checks, idle/run switching, loadgen Job, fault timing and cleanup, rollback and own-run collection; per-run
summary, deterministic gzip, B0 request CSV conversion, hashes, report and CLI. Baseline requires Ready nonterminal
GrayBench pods, current-generation Gateway `Accepted`/`Programmed`, matching Envoy Gateway HTTPRoute parent with
`Accepted`/`ResolvedRefs`, Postgres `items=200000`, zero active faults on each svc pod, and a 10 s / 20 req/s Envoy
probe with zero non-2xx. Actual Gateway/HTTPRoute conditions and generations are recorded.

P6 smoke: `graybench seeds check` lists block `91200–91299`. Dry-run output:
`healthy/baseline/91200`, `f_cpu/baseline/91200`. State rows (scenario/attempt/status): healthy a1/a2/a3
`rejected_baseline`, healthy a4 `ok`; f_cpu a1/a2/a3/a4 `rejected_baseline`, f_cpu a5 `ok`. Rejections exposed and
fixed: completed migration pod readiness, EG HTTPRoute condition semantics, a placeholder token in a YAML comment,
and an underscore in the Kubernetes Job name. Postgres was checked at 200,000 before real-run commands; the baseline
checks it before each attempt.

Successful runs: `smoke-healthy-baseline-91200-647d4149-a4` (5,597 records) and
`smoke-f_cpu-baseline-91200-bd69f216-a5` (5,649 records); each had 0 non-2xx, 0 client-overload drops, zero active
faults after rollback, and all svc pods verified on its idle ID. Each collected 9 files; all 9/9 file byte counts and
SHA-256 hashes per run were independently verified against `manifest.json`. `graybench run` resume proof:
`state_rows_before=9 state_rows_after=9`. `graybench report` generated `experiments/smoke/results/report.md`; it labels
the host `development host (D-042) — not a measured result`. The report's per-run values are descriptive smoke output,
not B0 or performance evidence. Raw outputs (including `manifest.json`) and generated analysis JSON remain local and
uncommitted.

P6 CLI output was produced with the documented module form because the `graybench` executable is not on this shell's
PATH: `PYTHONPATH=runner .venv/bin/python -m graybench_runner`. It listed `91200–91299`, emitted the two dry-run
plan lines above, reported `experiments/smoke/results/report.md`, and resumed without changing the nine state rows.

Deviations/design clarifications:
- Every svc pod uses a unique `idle-<run_id>` before baseline probes; only after baseline passes does it switch to the
  run ID. Rollback switches back to the idle ID and verifies it via `GET /v1/run` on every pod. Idle-ID files are never
  collected; collection is restricted to that run's own ID.
- Fault timing anchors to `t0_obs`, the runner-monotonic observation of loadgen `schedule ready`. Optional
  nonnegative `lead_s`/`lag_s` default to zero. Start/stop error is scheduled runner-monotonic time versus the
  corresponding faultd 2xx acknowledgement, with a 250 ms threshold. Pod timestamps are opaque evidence only.
- EG v1.9.4 Gateway conditions require current-generation `Accepted`/`Programmed`; HTTPRoutes require a matching
  Envoy Gateway parent with current-generation `Accepted`/`ResolvedRefs`, not a `Programmed` route condition.

Commits (ordered; all pushed to `main`):
- Earlier six: `fe74288`, `74d0c17`, `e5e2ae2`, `2310883`, `4b2fb23`, `7c2a9e7`. Individual CI runs
  `47494913900`, `47495520505`, `47496101596`, `47496655418`, `47497204637`, `47497837390`: all success.
- P4a: `0cdaaf9`, `dad54eb`; CI on the batch head `dad54eb`, run `47519080004`: success.
- Runner/experiment batch: `f983a26`, `f7016d1`, `47ef0ec`, `075b13b`, `d5e1d1b`, `e182d5b`, `22c0b15`,
  `03fbf3d`, `012b3be`, `af23295`, `cf9c698`, `f673c93`, `e70e953`, `ce827b9`, `79245ba`; CI on batch head
  `79245ba`, run `47524233876`: success.
- Follow-ups: `edb7a7c` (run `47534858198`), `4958489` (run `47535483109`), `fa09e91` (run `47536174324`):
  all CI success. Intermediate commits above were covered by the cited batch-head builds; no separate CI run is claimed.
- P7 context record commit message: `docs: P-M2.1 record (P-M2.1)`; this entry is part of that commit.

Verification: `make check` passed (ruff format: 53 files; golangci-lint: 0 issues; ruff clean; mypy 21 source files;
Go tests passed; runner tests 129 passed; tools/IT tests 7 passed; B0 tests 22 passed; 234 golden vectors matched).
`make verify-frozen`: `ALL OK`. The pre-push hook repeats `make check`. `TestFeedbackCountersUnderConcurrentRequests`
did not fail during the final verification; its earlier pre-push/CI flake is an open, separate task.

Open:
- Exact fault onset on the loadgen clock is not observable live. B0 faults span the measurement window, so B0 needs
  guard bands; fix `lead_s`/`lag_s` values in B0 prereg Revision 6 at P-M2.3b.
- G-B2 time-to-steer (07 metrics) needs fault onset on the analysis clock. Candidate for a later task: a loadgen start
  barrier where the runner sends `go` and T0 is bounded by the request round trip on the runner clock; this requires a
  Go change and a decision then.
- `TestFeedbackCountersUnderConcurrentRequests` failed once in pre-push and once in CI, then passed on rerun. Fix in
  a separate small task; it was not changed here.

Next prompt: P-M2.2.

## 2026-12-05 — P-M1.7b observer-effect test — RULE B (STOP) — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Done (all `K8S` unless stated; testbed stability (not B0, not A/A); healthy runs only; details and every table in
`deploy/TESTBED.md` §10):
- Part 1 (d87e637; CI https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47485252219 success): one shared
  loadgen record key list `tools/it/loadgen_record_keys.json` (incl. `feedback_header`) for `loadgen_rate` and the
  `receipts_log` report, pinned to `loadgen.RecordFields` by a Go test (`UNIT`); `make it TEST=loadgen_rate` **PASS 5/5**
  (996.00 req/s, 59 761 records, 0 with other keys). Append-only repairs: the P-M1.5 HANDOFF lines and the TESTBED §8.8
  NetworkPolicy paragraph restored byte-identical from 6853c50 (0 deleted lines vs 6853c50) + dated correction notes.
- Part 2 (23ceec9; CI https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47486753720 success): stall sampler v2
  (one long-lived reader per node incl. container cgroups; one psql `\watch`; host load in-process). Cost on the idle
  VM: +0.011 cores (v1 +0.116); 0 host processes spawned during a run. Timeline reads v2 and v1; parser unit tests
  (`tools/it/tests`, 7 passed, `UNIT`). Seed block 91400–91499 registered before first use.
- Part 3: 20 runs, seeds 91400–91419, OFF/LIGHT interleaved, items = 200 000 before each, guard trips 0:
  **OFF 6/10 PASS (181 non-2xx), LIGHT 9/10 PASS (0 non-2xx)** → rule B "instability exists without instrumentation":
  STOP. No acceptance runs, no D-row, no Status log row, nothing tuned, no resource or calibration change.
- Attribution (LIGHT, observations): 23/23 episodes with a svc **container** throttling burst; never-throttled pods
  ≤ 4.1 % CPU pressure; primary rule QUOTA 20/23. svc CPU per request drifted 12.0 → 17–22 ms over the series in both
  arms (same swing in the stored Phase 4 data, 12.0–22.6 ms); failing runs all in the second half. Cause NOT VERIFIED
  (hypothesis: host CPU speed / P- vs E-core scheduling of the VM's vCPUs). Contamination on this Mac: 40 % of OFF runs,
  25 % of all runs failed; 0.189 % of requests non-2xx; 4.5–6.5 % of seconds in stall episodes.
- Close: `make check` exit 0, `make verify-frozen` ALL OK, `make it TEST=kind_up` PASS 7/7. Cluster left running.
- Incident (raw data, git-ignored): a timeline test overwrote `timeline.json` of the stored Phase 4 run
  `it-svc-healthy-20261205t041131z`; regenerated with the committed v1 code from the same inputs.

No frozen value, SLO, D-027 value, class table, svc_healthy pass criterion, budget v2 or calibration v2 changed.
Open: the healthy 80 req/s baseline is unstable without instrumentation; the per-request CPU drift is unexplained.
Pending user decision: P-OPS1 (Linux host, fixed CPU frequency) recommended; alternatives as in the P-M1.7 entry below.
Next prompt: user decision on P-OPS1; P-M2.1 only after a stable baseline is accepted.

## 2026-12-05 — P-M1.7 testbed stabilisation (workspace task) — NOT ACCEPTED — Claude Code / Opus 5.5 (`claude-opus-5-5`)

Done (all `K8S`, testbed stability (not B0, not A/A); healthy runs only, no fault injected in the series; details and
every table in `deploy/TESTBED.md` §9):
- Phase 1: report-only stall instrumentation (`tools/it/stall_sampler.py`, `stall_timeline.py`, `stall_series_report.py`,
  `stability_series.sh`); every svc IT run writes `timeline.json` and prints per-1 s bins; quiet-machine guard in
  `test_svc_healthy.sh` (caffeinate; "FAIL not on charger" without AC power — fired twice while the Mac was unplugged;
  macOS load recorded). Sampler cost ≈ 0.10 CPU idle; one same-seed pair (91391) p99 +0.2 % to +9.5 %. Seed block
  91300–91399 registered. Controlled check: CFS throttling alone raises VM-wide CPU PSI on this kernel (0.7 → 15.4 %).
- Phase 2 (seeds 91300–91319, v1 settings): 10/20 PASS, 994 non-2xx, 75 stall episodes. Primary rule (user decision
  2026-12-05): QUOTA 47/75 (63 % < 70 %), HOST/VM 28/75, POSTGRES 29/75 → MIXED/UNKNOWN, QUOTA largest. Rule as
  originally written: QUOTA 16, HOST/VM 13, POSTGRES 29 → MIXED/UNKNOWN, POSTGRES largest. The VM never exceeded 4.8 of
  8 busy cores; worst episodes show 4–52 % CPU pressure in never-throttled pods; macOS load elevated in 7/10 failing runs.
- Phase 3: CPU budget v2 (D-039: Envoy 250m, loadgen 250m for svc ITs, svc 670m, Postgres 2 650m), calibration v2
  (D-040: list 35 000, search 850 000, depstub 257; +10.0 / −2.7 / +4.3 %), ceiling v2 (D-041: 80 pass / 90 fail).
- Phase 4 (seeds 91350–91369, clean commit 6e1df8b): **12/20 PASS, 211 non-2xx** → not accepted (20/20 and 0 needed);
  stopped per the prompt (no second Phase 3 iteration). Postgres throttled time 156.9 → 37.4 s; svc 240.8 → 241.3 s.
- Close: `kind_up` PASS 7/7 (after deleting a stale Completed loadgen Job of 2026-12-04 whose old image failed
  `image_digests`), `receipts_log` PASS, `faults_smoke` PASS (mechanics), `make check` exit 0, `make verify-frozen` ALL
  OK. Extra check `loadgen_rate`: rate 996.02 req/s with Envoy at 250m, dropped 0, but **FAIL `records`** — pre-existing
  since P-M1.4 (0a6428f added the `feedback_header` key; the IT's fixed key list was not updated); not fixed here.
- Append-only repairs (user decision 2026-12-05): brief v1.14 line restored; tracker M1.5 Status log row restored
  byte-identical (from 6853c50) and a correction row appended; `deploy/TESTBED.md` §8.9 "2026-12-05 baseline stability,
  policy on/off" recorded late; `.github/copilot-instructions.md` append-only rule. Not repaired (outside the list):
  75e392d also replaced two lines of the P-M1.5 HANDOFF entry and the §8.8 NetworkPolicy paragraph in place.

No frozen value, SLO, B0 value (D-027), class table or svc_healthy pass criterion changed. No Status log row for M1.7
(only on acceptance).
Commits: 5ab0501 "tools/it: stall instrumentation and quiet-machine guard (P-M1.7)", 6e1df8b "deploy: CPU budget v2
and testbed calibration v2 (P-M1.7)", then "docs: P-M1.7 stabilisation record, D-039–D-041, append-only repairs (P-M1.7)".

Open:
- Stall sampler cost ≈ 0.10 CPU idle and up to ~9.5 % p99 in one pair; decide at P-M2.3a (with data) whether B0 runs use
  it, a lighter interval, or none.
- Healthy 80 req/s baseline still unstable (8/20 runs fail; 0.221 % of 95 489 requests non-2xx; stall seconds 7.1 % of
  1 200 s; every run had ≥ 1 stall episode). Budget v2 + calibration v2 stay deployed and committed until decided.
- Sampler reads pod cgroups only; container-level throttling (svc container inside its pod) is not in the timelines.
- `loadgen_rate` records check (above).

Pending user decision (options): (a) Docker VM CPU setting (e.g. fewer vCPUs; the Mac has 4 performance + 6 efficiency
cores for 8 vCPUs); (b) Linux host (P-OPS1); (c) accept and rely on B0's A/A + paired design — expected contamination
from Phase 4: ≈ 40 % of 60 s runs with an SLO/non-2xx failure, ≈ 7 % of seconds in stall episodes; (d) lower the IT/B0
rate (ceiling v2 is 80 pass / 90 fail; D-036 change); (e) revert calibration v2 to v1 constants under budget v2
(91320: p99 54.6 / 94.2 ms for list/search, but means −25 % / −45 % vs D-027 targets, outside ±15 %); (f) revert budget v2.
Next prompt: user decision on the options above; P-M2.1 only after a stable baseline is accepted.
CI for 8bf62df (commits 5ab0501, 6e1df8b, 8bf62df): https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47480698611 (success: make check, make sim-test).

## 2026-12-05 — P-M2.1 preparation baseline stability stop — GitHub Copilot agent mode / Copilot SDK (model name not exposed)

The P-M2.1 prep baseline stability check ran 10 unchanged `svc_healthy` runs, alternating policy P/N, seeds
91140–91149, with 200,000 items before every run. Runs 91140–91148 passed; run 91149 under N failed SLO/non-2xx/pod_echo
(read/list/search p99 146.98/506.42/1050.57 ms; 110 HTTP 504 responses). This triggers the mandatory stop rule:
baseline unstable. P-M2.1 runner implementation, smoke experiment and real runner smoke did not start. The chart
deny-faultd-admin policy was restored after the alternating sequence. Evidence: `K8S`, stability-only, not B0 or A/A.

Open: baseline instability must be investigated or the user must decide scope changes before P-M2.1 runner work.
No frozen value or decision changed.
Next prompt: P-M2.1 remains blocked until the baseline stability stop is resolved.

## 2026-12-05 — P-M2.1 NetworkPolicy evidence correction — GitHub Copilot agent mode / Copilot SDK (model name not exposed)

Corrected `tools/it/test_faultd_networkpolicy.sh` to run a pinned Postgres alpine client pod and connect directly to
the depstub pod IP on TCP 9091; no port-forward is used for reachability. Evidence: `K8S`. Without a policy the probe
was reachable; a deny-all-ingress policy made it unreachable; deleting the policy restored reachability. Output:
`NetworkPolicy enforcement = enforced`. Against 5 deployed svc pods under the chart policy, pod-IP 8080/healthz was
reachable on all pods and pod-IP 9091 was unreachable because the admin listener binds only to 127.0.0.1. This supersedes
the earlier P-M1.5 `not-enforced` port-forward record. The earlier evidence is also corrected: the first deny-all policy
draft blocking all svc ports caused 503/504 on Envoy→svc traffic, but that result did not establish CNI enforcement.

Open: baseline stability P/N 10-run measurement for P-M2.1 prep is next. No frozen value or decision changed.
Next prompt: complete P-M2.1 preparation, then P-M2.1.

## 2026-12-05 — P-M1.5 faultd — GitHub Copilot agent mode / Copilot SDK (model name not exposed)

Implemented the six testbed faults inside `internal/faultd`, a loopback-only authenticated admin API on 127.0.0.1:9091,
a mounted `faultd-token` Secret, run and receipt log switching, Toxiproxy upstream latency toxic control, and Helm
testbed NetworkPolicy/runner typed client. Evidence: `UNIT` + `K8S` smoke (not B0). `go test ./... -race -count=1`,
`make check`, `make deploy-testbed`, `faults_smoke`, `receipts_log`, `svc_healthy`, `kind_up`, and `make verify-frozen`
passed after migration/table restoration. NetworkPolicy enforcement was `not-enforced` on this kind CNI; AT-X04 is
partial, with localhost binding plus bearer token as controls.
Implementation commit: `feef4e3`. CI: https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47408875671

A/B diagnosis: baseline b1e8337 passed the unchanged seed-69011 healthy IT twice (6/6; list p99 94.23 ms and 94.34 ms,
0 non-2xx). Current P-M1.5 passed after rerunning the migration (6/6; list p99 128.11 ms/151.06 ms, 0 non-2xx).
Smoke final: all six faults plus no-fault; seeds 91130–91136, 80 req/s × 60 s. Receipt final: 4,884/4,884 joins,
0 dropped records. Kind: PASS 7/7. Toxiproxy toxics and Postgres idle-in-transaction sessions ended clean.

Open: `internal/svc/middleware.go` header-mode response buffering adds latency — measure at C0 (AT-I08), consider
writing the header before the body. P-M1.5 no-fault rows and fault smoke are mechanics smoke, not B0 data.

Decisions: none changed. Toxiproxy F-DEP uses `stream=upstream`, 771 ms latency and 0 jitter per D-027; URL/digest
and access date are in `deploy/VERSIONS.md`.

Next prompt: P-M2.1 (runner spec/freeze/orchestrate/collect).

Correction (2026-12-05, appended in P-M1.7b; commit 75e392d had replaced the two lines "passed after migration/table
restoration. NetworkPolicy enforcement … as controls." above in place; they are restored byte-identical from 6853c50):
the original P-M1.5 entry called NetworkPolicy `not-enforced` from an invalid port-forward probe; that claim is
superseded by the 2026-12-05 direct in-pod test (entry "P-M2.1 NetworkPolicy evidence correction"). AT-X04 is
corrected to enforced.

## 2026-12-04 — P-M1.4 receipt middleware and logging — GitHub Copilot agent mode / Auto (model selected dynamically)

Implemented typed clock domains and `PlausibleService`, pure receipt v2 codec, AT-U09 AST guard (non-test `cmd/**` and
`internal/**`, including a forbidden-conversion fixture), `internal/svc` middleware and bounded asynchronous JSONL
writer, `off|header|log|both` modes, testbed-only hostPath configuration, and the loadgen response-header observation.
Recorded D-038 before implementation. Evidence: `UNIT` + `K8S`. Targeted Go race tests and `make check` passed;
`make verify-frozen` ALL OK. Receipt IT `it-receipts-20261204t142414z` (seed 91120, 80 req/s × 60 s): all 4,884 2xx
joined, 0 duration exceptions, 0 client feedback headers, 0 dropped records. Restored feedback off; healthy IT
`it-svc-healthy-20261204t142546z` PASS 6/6; `kind_up` PASS 7/7. Metrics: `deploy/TESTBED.md` §8.7.

First `make deploy-testbed` attempt failed because unquoted Helm `off` rendered as boolean false; quoted chart defaults and
`--set-string` fixed it. First receipt IT attempt received 404 from its status endpoint; the runner now chooses an
ephemeral local port and validates the endpoint response before proceeding. No picker or fault was exercised; no product
or performance claim is made. Commit `0a6428f` (`svc/feedback: typed clocks, receipt v2, middleware boundaries, receipt
log (P-M1.4)`) passed CI, including `make check` and `make sim-test`: https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47354390042.
Next prompt: P-M1.5.

## 2026-12-04 — Copilot onboarding and P-M1.4 preparation — GitHub Copilot agent mode / Auto mode (model selected dynamically)

Part A: appended workspace rules to `.github/copilot-instructions.md` without changing its existing block; added
`.github/instructions/workflow.instructions.md`; recorded D-037; synced `PROJECT_FILE_INDEX.md`. Evidence: `SRC`.
Part A commit and CI: pending at the time of this entry.

D-038 scope clarification from the user's 2026-12-04 decision is to be recorded before implementation: runtime clock
domain enforcement applies to Go under `cmd/` and `internal/`; offline reports may compare durations as plausibility
checks, but timestamps are never subtracted across clock domains.

Next: P-M1.4. No implementation evidence or status change yet.

## 2026-12-04 — P-M1.3 (push and CI evidence) — Claude Code / Opus 5.5

Pushed 3aa9b71 and ac7f690 (`39efb96..ac7f690`); pre-push `make check` passed (verify-frozen ALL OK). CI
https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47213743214 — success on ac7f690 (ubuntu-24.04, linux/amd64:
`make check` incl. helm lint (1 chart linted, 0 failed), `ok graybench/internal/svc`, `ok graybench/cmd/svc`,
`ok graybench/internal/feedback`, pytest 64 + 22 passed, golden match, verify-frozen ALL OK; `make sim-test`). CI runs no
kind job (D-031); the `K8S` evidence is the local clean-tree IT in the entry below. Cluster `graybench` left up with the
testbed profile deployed (Helm revision 14).

Next prompt: P-M1.4.

## 2026-12-04 — P-M1.3 — Claude Code / Opus 5.5

Done (evidence: `UNIT` + `K8S`; tracker M1.3 → done in the Status log, citing D-036):
- svc (`internal/svc`, `cmd/svc`): read = LRU (capacity from classes.yaml, on/off switch + flush for F-CACHE) with a
  primary-key SELECT on a miss; list = `SELECT md5(payload) FROM items ORDER BY id LIMIT n` through a pgx/v5 pool
  (MaxConns = MinConns = 8); search = chained SHA-256 loop; export = `GET dep-url/dep?bytes=N` through the pod's Toxiproxy
  link (keep-alives off, so net/http never re-sends: no retries), `exportMu` only around the copy step; admission semaphore
  C = 8 in front of every class; `x-graybench-pod` echo only with `--echo-pod=true`; `/healthz`, `/readyz` (DB ping +
  Toxiproxy proxy `dep` present); depstub role (timer wait base delay × N / 16 384 B). Flags validated; unknown flags and
  flags of the other role are errors; `POD_UID` required; `--admin-listen` reserved (not opened); `--feedback` only `off`.
- Helm chart `deploy/helm/graybench` (profile testbed; product refuses to render until P-M7.5): svc × 5 (spread 3 + 2,
  non-root, read-only rootfs, requests = limits) with a Toxiproxy **native sidecar** (pinned digest; API 127.0.0.1:8474),
  depstub, Postgres (moved from `deploy/testbed/20-postgres.yaml`), migration Job (hook; 200 000 rows × 256 B,
  deterministic, convergent), Services; all objects labelled part-of / managed-by graybench. `deploy/testbed/30-toxiproxy.yaml`
  removed (W9). Secret `postgres-auth` now holds `password` + `dsn` (generated in-cluster; nothing in the repo).
- `graybench routes render` (`runner/graybench_runner/routes.py`): 4 HTTPRoutes (Exact path + method, `timeouts.request`
  = route_timeout_ms, backendRef svc:8080, class-hash annotation) + ClientTrafficPolicy `earlyRequestHeaders.remove`
  (x-gateway-destination-endpoint, x-graybench-class, x-graybench-feedback, x-graybench-pod); canonical list
  `internal/feedback/headers.go`, Python mirror + xlang test; golden YAML test; fields G1–G8 checked in
  `deploy/EG_V1_9_4_DOC_CHECK.md` §3 (EG v1.9 docs + installed CRDs; header removal behaviour NOT TESTED).
- `make deploy-testbed` (images + helm + routes), `make lint` adds helm lint/template; `make it TEST=svc_healthy`
  (`tools/it/test_svc_healthy.sh` + `svc_healthy_report.py`: per-class table, CPU and CFS throttling per pod, predicted svc
  CPU at 300 req/s); `make it TEST=kind_up` now checks own images (`graybench/<name>`) by `bin/image/<name>.ref`.
- Calibration v1 (D-035): list 31 000 rows, search 640 000 rounds, depstub 257 ms; seeds 91100–91199 registered, 91100–91114
  used (15 healthy runs, `deploy/TESTBED.md` §8.4); final 91112 at 80 req/s: list −12.0 %, search −11.0 %, export −3.9 %;
  read not calibrated (1.65 ms vs 12; user). Constants in `values-testbed.yaml` + TESTBED.md, not classes.yaml (hash
  `232d0370…` unchanged).
- IT rate deviation (D-036): 300 req/s / the ≤ 50 % rule (≈ 107–117 req/s) not SLO-feasible on the 8-CPU VM; measured
  ceiling 90 req/s pass (91113), 100 req/s fail (91114; Postgres throttled 167/925 periods); IT at 80 req/s.
- **Clean-tree evidence** (3aa9b71, images `…:3aa9b71d48c2`): `make it TEST=svc_healthy` "PASS 6/6" — 80 req/s × 60 s,
  p99 read 51.40 / list 101.27 / search 244.62 / export 479.02 ms, 0 non-2xx of 4 772, 100 % `x-graybench-pod` (5/5 pods),
  svc CPU 33.8 %, predicted at 300 req/s 135.9 %; `make it TEST=kind_up` "PASS 7/7"; `make check` exit 0; verify-frozen ALL OK.

Commit(s): 3aa9b71 "svc: four classes on real resources, depstub, toxiproxy sidecar, helm testbed profile, routes
(P-M1.3)"; "docs: P-M1.3 clean-tree IT evidence (P-M1.3)"; CI URL in the "docs: P-M1.3 CI evidence" commit.

Open:
- **B0 load risk** — the B0 rule (baseline pod CPU ≈ 0.5) may fall in the unstable zone; P-M2.3b pilot must measure
  stability at the candidate R_B0 and, before the B0 freeze, the user decides via a D-row among: Docker 10 CPUs, P-OPS1
  Linux host, or a recorded lower load rule. No B0 value changed (user, 2026-12-04; `PROJECT_FILE_INDEX.md` §3 row 28).
  Observation for that decision: the VM used ≈ 1.6–2.2 of 8 CPUs in the failing and passing runs; the failures come from
  per-pod CFS quotas (requests = limits), not VM exhaustion (`deploy/TESTBED.md` §8.5).
- Healthy means are client-side latencies (loadgen through Envoy); svc-side service time comes with the receipts (P-M1.4).
  list and search sit near −11/−12 % at 80 req/s (inside ±15 %); the means rise with load (§8.4).
- Seeds: IT 69011 from the unit-test block 69000–69099 (as the loadgen IT's 69010); no registry row added.
- `svc.gomaxprocs` value exists (default = Go's 2 under the 400m limit); GOMAXPROCS 1 was tried once (91108) and not kept.
- Library P-M1.3 deviations, all per the user: constants not in classes.yaml (D-035); read uncalibrated (D-035); IT rate 80
  (D-036); push per D-022 instead of "No push".

Next prompt: P-M1.4.

## 2026-12-04 — P-M1.6 (push and CI evidence) — Claude Code / Opus 5.5

Pushed a900c1f and 81f8f7c (`ed6ba38..81f8f7c`); pre-push `make verify-frozen` ALL OK. CI
https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47197536304 — success on 81f8f7c (ubuntu-24.04, linux/amd64:
`make check` incl. `ok graybench/internal/loadgen` (golden schedule hash, rate and open-loop tests) and
`ok graybench/cmd/loadgen`, golden match, verify-frozen ALL OK; `make sim-test`). CI runs no kind job (D-031); the
`K8S` evidence is the local clean-tree IT in the entry below. Cluster `graybench` left up.

Next prompt: P-M1.3.

## 2026-12-04 — P-M1.6 — Claude Code / Opus 5.5

Done (evidence: `UNIT` + `K8S`; tracker M1.6 → done in the Status log):
- `internal/loadgen` + `cmd/loadgen`: run spec (unknown keys rejected, shares sum to 1); schedule = pure function of
  (seed, scenario, spec, `deploy/classes.yaml` via `internal/classes`), one ChaCha8 stream per dimension seeded by
  SHA-256(seed ‖ scenario ‖ 0x00 ‖ name); Poisson arrivals via the inverse cumulative rate; exact inverse-CDF Zipf
  (D-027 s = 1.0; user change 1); own HTTP/1.1 keep-alive client because net/http's Transport re-sends idempotent
  requests on reused connections (no retries, every call has a deadline; user change 5); `requests.jsonl.gz` (§E9) and
  `loadgen_summary.json` with `t0_us` (user change 2) and `send_lag_p50_us` / `send_lag_p99_us` / `send_lag_max_us`
  (user decision 2026-12-04). Brief v1.10 §E9 documents the run spec and the summary.
- Tests (`go test ./internal/loadgen/... ./cmd/loadgen/... -race` PASS): golden schedule hash `76cffe47…` identical on
  darwin/arm64, linux/arm64, linux/amd64 (static test binaries in the distroless image); rapid properties (rapid v1.3.0,
  user change 3): determinism, CRN for shares, mix and a later phase's rate; shares and mix within 1 pp over 100 000
  draws; Zipf χ² z −0.488 (df 9 999) and Python reference equal (`runner/tests/test_loadgen_zipf_xlang.py`); 1 000 req/s
  for 10 s in process: 1 005.0 req/s; 500 ms server: rate unchanged, 116 in flight; overload, request shape, no retry on
  a reused connection, error classes, JSONL round trip.
- `TestOpenLoopSlowServer` lag bound raised 20 ms → 100 ms (user decision 2026-12-04, option 1): under `make test`
  (parallel packages, -race) p99 was 40.5 ms once; the rate, sent-count and in-flight assertions are unchanged.
- Image: distroless/static-debian13 nonroot by index digest (VERSIONS.md "M1.6"); `make images` (tag = git describe,
  `bin/image/loadgen.ref`); Job template `deploy/testbed/templates/loadgen-job.yaml`, requests = limits 1 CPU / 1Gi
  (TESTBED.md §7; user change 4).
- **Clean-tree IT** (image `graybench/loadgen:a900c1f96904`): "IT loadgen_rate: PASS 5/5 checks"; Envoy pod IPs
  discovered (2 targets, 0.5/0.5, port 10080); **996.00 req/s over 60 s (−0.400 %, the seed's Poisson count 59 761),
  dropped 0, send lag p99 1 327 µs** (p50 581, max 16 052); 498.45 / 497.57 req/s per gateway; all 404 (no route).
  Two earlier development runs on the dirty tree are in TESTBED.md §7 (one had lag p99 23.4 ms, cause NOT VERIFIED).
- `make check` exit 0 (Go tests incl. loadgen, 57 + 22 pytest, golden match, verify-frozen ALL OK).

Commit(s): a900c1f "loadgen: open-loop CRN generator, JSONL, image, IT (P-M1.6)"; "docs: P-M1.6 clean-tree IT evidence
(P-M1.6)"; CI URL in the "docs: P-M1.6 CI evidence" commit.

Open:
- Send lag is reported only: the run-validity threshold (and whether a run with a long lag tail is valid) is to be set
  later from pilot data (user decision 2026-12-04; P-M2.3b pilot).
- Library P-M1.6 deviations, all per the user: no `timeout_ms_by_class` in the spec (classes.yaml is the only timeout
  source; timeout = route_timeout_ms + 500 ms); push per D-022 instead of "No push".
- Seeds: unit tests use 69000–69003 and the IT 69010, from the unit-test block 69000–69099 (no registry row added).
- loadgen keeps every record in memory until the end; 1Gi fits about 60 000-request runs with large margin, longer runs
  must re-check memory. `make images` builds loadgen only (svc, picker are skeletons).
- From P-M1.2, still open: P-M1.3 inputs (depstub base delay, CPU work units, svc pod limits).

Next prompt: P-M1.3.

## 2026-12-03 22:55 IST — P-M1.2 — Claude Code / Opus 5.5

Done (evidence: `UNIT`; tracker M1.2 → done in the Status log):
- D-033 "P1 unavailable on EG v1.9.4" (separate commit, first): Gate C0 evaluates P2, P3 as fallback; P1 only after a
  recorded EG upgrade decision; index §3 row 27 resolved; brief §S6 v1.8, `CLAUDE.md` §1. Numbering: the user named this
  row D-033, so the class-table row took the next free number, D-034 (committed after D-033 to keep the log in order).
- D-034 "Class table v1": `deploy/classes.yaml` (values only from architecture §4 + D-027; probe templates `size=1`,
  read `size=1&key=0`) and `deploy/classes.schema.json` (2020-12, `additionalProperties: false` everywhere). Go
  `internal/classes` (Load/Parse, Classify, Hash, SchemaVersion; restricted YAML via go.yaml.in/yaml/v3 v3.0.6 nodes;
  hand-written rules mirroring the schema, checked by `TestSchemaMirror`) and Python `graybench_runner.classes`
  (+ `jcs.py`, `strict_yaml.py`; jsonschema + extra rules; PyYAML events, not its YAML 1.1 resolver). Hash = SHA-256 of
  RFC 8785 JCS: `232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63`. Fixtures in
  `internal/classes/testdata/` (valid = deploy table in another layout, same hash; 11 invalid; 50 pairs; 58 JCS cases
  with Node.js-computed expectations: integers vs floats, `1e-05` → `0.00001`, `1e21` → `1e+21`, RFC 8785 Appendix B
  numbers, UTF-16 key order, control characters, non-BMP).
- Results: Go 54 PASS with `-race`; Python 54 passed; cross-language test passed (pairs, 13 table hashes/rejections, 58
  JCS outputs); fuzz `FuzzParse` 20 s, `FuzzFormatNumber` 10 s: no failure; `make check` exit 0; `make verify-frozen`
  ALL OK. Dependencies: VERSIONS.md "M1.2" section (PyYAML 6.0.4, jsonschema 4.26.0 now runtime; go.sum created).
- `deploy/TESTBED.md` §6: `docker info` now NCPU 8, MemTotal 10418937856 (9.703 GiB); kind node nproc 8 (index §3 row
  26 updated; cause NOT VERIFIED). Brief §S3 v1.9; index rows; README/CLAUDE.md status.

Commit(s): "docs: D-033 P1 unavailable on EG v1.9.4" (8097ba4); "core: class table, schema, Go/Python loaders (P-M1.2)".

P-M1.3 inputs (no recorded value; NOT in classes.yaml, need a decision before use): depstub base delay (also fixes the
F-DEP intensity, D-027 "3 × depstub base delay"); CPU work units of `search` (per size unit); `svc` pod CPU/memory limits
(D-027 "still open"). Other per-resource service-time parameters (cache-miss DB cost, list query cost) are not recorded
either; D-027's mean-service targets 12 / 35 / 70 / 260 ms are calibration targets, not parameters.

Open:
- Library P-M1.2 deviations, all per the user's prompt: "D-026" = D-027 here; hash per RFC 8785 rather than the
  library's "shortest round-trip" wording; push per D-022 instead of "No push"; extra fixtures (probe, dup key, params,
  method case, anchor). Property tests use hypothesis (Python) and Go fuzz targets; `pgregory.net/rapid` (brief §R3)
  was not added — no approval for a second Go dependency.
- Not done here: HTTPRoute generation and hash annotations (P-M1.3), picker config and AT-K06 (M7/M8).
- CI run for this push: URL recorded in the session report, not in this entry (written before the push).

Decisions pending: P-M1.3 inputs above.

Next prompt: P-M1.6.

## 2026-12-03 22:12 IST — P-M1.1 (push and CI evidence) — Claude Code / Opus 5.5

Pushed 5b7c82d ("deploy: 2 Envoy replicas, run-data mount, EG v1.9.4 doc check, kind_up IT (P-M1.1)"); pre-push
`make check` passed (golden match, verify-frozen ALL OK). CI https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47153073053
— success on 5b7c82d (ubuntu-24.04: pinned tools, `make check`, `make sim-test`). CI runs no kind job (D-031); the
`K8S` evidence for M1.1 is the local IT recorded in the entry below. Cluster `graybench` left up.

Open: unchanged from the entry below (index §3 rows 26, 27).

Next prompt: P-M1.2.

## 2026-12-03 22:07 IST — P-M1.1 — Claude Code / Opus 5.5

Done (evidence: `K8S` for the testbed infrastructure only — kind v0.33.0 + EG v1.9.4 + 2 Envoy replicas, no GrayBench
component ran; doc check `SRC`; tracker M1.1 → done in the Status log):
- `deploy/TESTBED.md`: machine Mac17,3 / Apple M5, `hw.ncpu` 10 (4 Super + 6 Efficiency), `hw.memsize` 17179869184,
  macOS 27.0.1; Docker Desktop 4.82.0 / Engine 29.6.1; `docker info` NCPU 10, MemTotal 12528381952 (11.668 GiB); kind
  node view nproc 10, MemTotal 12234748 kB. **C1 machine met** (D-032 "C1 interpretation", user decision); Docker VM =
  effective testbed resources. Settings, run-data path, timings, re-observed digests.
- EnvoyProxy `graybench-proxy`: 2 replicas; envoy requests = limits 1 CPU / 512Mi; shutdown-manager 100m / 128Mi via the
  documented StrategicMerge patch (EG gives it requests 10m/32Mi and no limits → Burstable; it used ≈ 57 MB) → QoS
  Guaranteed; `concurrency: 1` (Envoy runs `--concurrency 1`); spread hostname / maxSkew 1 / DoNotSchedule /
  `nodeTaintsPolicy: Honor` / `matchLabelKeys: [pod-template-hash]`. Fields checked in the v1.9 API reference and with
  `kubectl explain` + `apply --dry-run=server --validate=strict` (a misspelled field was rejected).
- Run data: `deploy/kind/cluster.yaml` is now a template (placeholder, rendered by `tools/kind-up.sh` into a `mktemp`
  file); `.graybench-data/` (git-ignored) → `/graybench-data` on both workers. kind-up refuses a cluster without the
  mount (shown on the 2026-11-30 cluster) and now waits for the Envoy rollout. Root and UID 65532 can write; on the host
  every file is owned by 501:20 (Docker Desktop maps ownership). No fix needed.
- `tools/it/test_kind_up.sh` (`make it TEST=kind_up`): 7 checks, "IT kind_up: PASS 7/7 checks" after each clean bring-up.
- Timings: old cluster deleted (2 s); cycle 1 clean `make kind-up` **106 s**, re-run **3 s** with nothing changed (helm
  skipped, revision 1; every apply "unchanged"); cycle 2 clean **108 s**. Node image cached; other images pulled fresh.
  One development cluster (83 s, before two script fixes) was built and deleted in between — not counted.
- `deploy/EG_V1_9_4_DOC_CHECK.md`: 15 §9 rows + 5 P2 checklist items, versioned v1.9 EG docs and Envoy v1.39.6 docs,
  accessed 2026-12-03, 40 cited sentences re-checked verbatim against the fetched pages. **No row DIFFERENT** (so no
  step-8 D-rows). NOT DOCUMENTED: `lateResponseHeaders` order vs ext_proc; EG exposure of `selected_host_key`; GIE rows
  (EG v1.9 names no GIE version → UNKNOWN); EG InferencePool support (none documented, no CRD).
- D-031 (CI kind `it` job not added; revisit P-M5.1 / Gate C0), D-032 (C1 interpretation). VERSIONS.md "M1.1 (P-M1.1)"
  section (API reference + kind docs URLs, digests re-observed, CI decision). Brief v1.7 (§S2, §A3 note). Index rows +
  §3 rows 8, 17 updated, 25–27 added. `make check` exit 0; `make verify-frozen` ALL OK. Cluster left up.

Commit(s): "deploy: 2 Envoy replicas, run-data mount, EG v1.9.4 doc check, kind_up IT (P-M1.1)".

Open:
- Index §3 row 26: Docker Desktop reported NCPU 10 although the user set 8 CPUs (cause NOT VERIFIED; reading the Docker
  Desktop settings file was refused in this session). Not blocking under D-032.
- Index §3 row 27: P1 has no documented InferencePool support on EG v1.9.4 and no CRD — C0 plan impact: pending user
  decision; no plan changed.
- The IT has no automated negative test for a digest mismatch (a development run showed the FAIL line with both values).
  Shell scripts are not linted (shellcheck not installed).

Decisions pending: index §3 row 27 (P1 on v1.9.4).

Next prompt: P-M1.2.

## 2026-12-03 21:00 IST — P-M0.3 (push and CI evidence) — Claude Code / Opus 5.5

Pushed 9c2bcad (pre-push `make check` passed). Evidence:
- ci https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47137643731 — success. linux/amd64 `make golden`:
  234 vectors + INDEX.json match (structure, states, decisions, reasons, draws exact); 2 467 143 floats, 21 828 differ in
  the last places, max |d|/max(1,|x|) 1.2e-13 ≤ 1e-12. `make sim-test` incl. `sim/golden/tests` 22 passed.
- sim-parity https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47137643444 — success (triggered by the push;
  sim/** changed). 540-row C3CG2_1 vs `conf.csv` on linux/amd64: 540/540 within 1e-12 rel, 540/540 bit-identical
  (wall 125.5 s, 4 cores). Index §3 row 23 updated: the darwin 41-ULP row is a platform difference.

Open: none for P-M0.3. Index §3 row 24 (guard/cap never binding in the reference) is carried to P-M6.3 (AT-U03).

Next prompt: P-M1.1.

## 2026-12-03 19:30 IST — P-M0.3 — Claude Code / Opus 5.5

Done (evidence: `SIM`/`UNIT`; tracker M0.3 → done in the Status log): `sim/golden/` recorder.py (super()-only recording
subclasses of `C3CG2_1`; settrace reads reference locals; `RecRandom` logs every draw with its purpose), generate.py
(16 cases from SC5, seeds 91000–91069, equal windows ≤ 800 events, deterministic `.json.gz` mtime 0), compare.py
(`make golden`: structure/states/decisions/reasons/draws exact, floats 1e-12 rel), DESIGN.md, SCHEMA.md,
schema_v1.json, tests/test_generate.py; 234 vectors, 18.7 MB on disk (61.9 MB plain), 158 331 events.
Seed block 91000–91099 registered — after exploratory scratch runs in this session had already used seeds of it to
size the cases (no output kept). Detection/recovery properties are case-level (not every seed detects within a short
run; INDEX.json lists transitions per seed). Findings: shared-failure guard never binds; cap reached, never binding
(index §3 row 24; DESIGN.md §4). CI: new `.github/workflows/sim-parity.yml`; `make check` runs `make golden`.

Open (session ended at the usage limit): NOT pushed; linux CI main run and the sim-parity run NOT RUN yet — push,
`gh run watch --exit-status`, then record the 540-row linux result in index §3 row 23 and here. If linux `make golden`
reports drift in a decision/state/draw: stop and report.

Next prompt: finish P-M0.3 push + CI evidence, then P-M1.1.

## 2026-12-03 17:20 IST — P-M0.2 — Claude Code / Opus 5.5

R6b CI (recorded here as asked): https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47095245256 — success on cd6dcbe.

Done (evidence: `UNIT`/`SIM`; tracker M0.2 → done in the Status log, D-029):
- `sim/README.md` (subfolders, frozen rules, D-024 environment, how to run each suite, evidence level, parity result).
- Frozen suites in `.venv` (`make sim-test`): sim/frozen 34 OK; sim/gb5 11 passed; sim/audit6 9 passed + 1 xfailed (A-3).
- `sim/golden/tests/test_repro_cell.py`: cell2 / c3caps / 50003 via frozen `run3.run_one` + `frozen3.json` params →
  np99_aff 0.5957257054950169 (0.595726 to 6 d.p.); 1 passed; added to `make sim-test`.
- `tools/sim/parity_c3cg2_1.py` + `make sim-parity` (`--jobs 8`; 10 logical cores; wall 27.7 s):
  540/540 within 1e-12 relative; 539/540 bit-identical. `classw2`/72004: 1.5126874004044293 vs stored
  1.5126874004044384 (41 ULP). Read-only diagnosis: frozen `gb5/c3cg2.C3CG2` with the same PG options gives
  1.5126874004044293 too (deterministic on rerun), so C3-CG2.1 = C3-CG2 on that row; the gap is this platform vs the run
  that wrote `conf.csv` (cause NOT VERIFIED). Not a stop: the library's criterion is 1e-12 relative; nothing adjusted.
  The first run reported 410/540 bit-identical only because pandas' default CSV float parser is not round-trip exact;
  the script now parses with `float_precision="round_trip"` and lists ULPs per row.
- AT-S01, AT-S02 re-verified in repo 2026-12-03 (Appendix AT, in place, D-026). Brief §C4 v1.5; index §3 row 23.
- No file under sim/frozen, sim/gb5, sim/audit6, sim/gobench changed (git status; `make verify-frozen` ALL OK).
- Library P02 (ai-workflow-rules) names `sim/tests/test_repro_cell.py` and `pytest -q sim`; the library P-M0.2 prompt
  places it in `sim/golden/tests/` (frozen trees not editable, D-023) — followed the library.

Commit(s): "sim: frozen suites, repro cell, 540-row C3-CG2.1 parity (P-M0.2)".

Open: index §3 row 23 (bit-identity claim from 2026-11-30 vs 539/540 here; could be checked on linux/amd64 in CI if
wanted — `sim-parity` is not in CI). M0.3 still needs `make golden`.

Next prompt: P-M0.3.

## 2026-12-03 16:55 IST — R6b — Claude Code / Opus 5.5

Done (evidence: `SRC` documents; `UNIT` hook demo + `make check`): closed index §3 rows 20–22.
- D-029 Status log: tracker prefix (first 14 527 bytes = header–§10, incl. §1 and §2) untouched; appended section
  "## Status log (append-only; supersedes D-026's in-place status updates)". Checked: Appendix AT is outside the prefix,
  so its status stays in place (D-026). Brief §W5 + file table + §A3 W12 note (v1.4), `CLAUDE.md` §1/§3/§5 updated.
- D-030 M0.1 layout deferral; Status log rows: Go 1.27.3 recorded; M0.1 `done` (CI run 47093077400, success on 32a5511).
- Pre-push guard `tools/git-hooks/pre-push` (`make check`, `set -euo pipefail`, no pipes); `core.hooksPath` set in this
  clone; README documents it. Demo on a scratch clone with a bare scratch remote: tampered
  `sim/frozen/FREEZE3_MANIFEST.json` → verify-frozen FAILED, hook "push blocked", `git push` exit 1, 0 refs pushed;
  after revert → verify-frozen ALL OK, `git push` exit 0.
- Index §3 rows 20 (by name), 21 (D-030), 22 (D-029) resolved; index rows for the hook and tracker updated.

Commit(s): "docs/tools: status log, M0.1 deferral, pre-push guard (R6b)".

Open / blocked: library R3 text (D-025 "Context policy" bullet: §2 status cells updatable) is executed history; not
edited — D-029 supersedes it. `core.hooksPath` is local git config: each new clone must run it once (README).

Next prompt: P-M0.2.

## 2026-12-03 16:36 IST — R6 — Claude Code / Opus 5.5

Done: CI and linux/amd64 tool pins (evidence: `UNIT`; CI = the same checks on GitHub-hosted linux/amd64).
- `tools/install.sh`: pins selected by `uname` (`Darwin/arm64`, `Linux/x86_64`), any other platform refused; same
  versions on both; linux/amd64 SHA-256 from each project's official checksum file (URLs in `deploy/VERSIONS.md`,
  accessed 2026-12-03), and each downloaded file re-hashed locally and matched. darwin/arm64 re-install: 5/5 sha256 ok.
- `.github/workflows/ci.yml` (push, pull_request; ubuntu-24.04): checkout v7.0.1, setup-go v7.1.0 (`go.mod`), setup-python
  v7.1.0 (3.13.18, D-024), `.venv` + `pip install -e '.[dev]' -r sim/requirements-frozen.txt`, `./tools/install.sh`,
  `make tool-versions`, `make check`, `make sim-test`. Actions pinned by commit SHA (VERSIONS.md). No secrets.
- Leftovers fixed: `CLAUDE.md` §1 status "Phase R complete (2026-12-03); next P-M0.2"; brief §E5 FREEZE-B0-DRAFT
  revision 6, brief v1.3 (index §3 row 19 resolved). README status, `.github/` row; index rows for `ci.yml`,
  `install.sh`; index §3 rows 20, 21.
- Local: `make check` exit 0 (golden SKIPPED until P-M0.3, as expected); `make sim-test` 34 OK / 11 passed / 9 passed
  + 1 xfailed; `make verify-frozen` ALL OK. actionlint and yamllint not installed: NOT RUN (PyYAML parse only).

Commit(s): "ci: workflow and linux/amd64 tool pins; make check green (R6)" (3b1551f); "fix: restore progress-tracker.md
prefix; record D-026 vs PROVENANCE conflict (R6)"; CI run URL in a last docs commit.
- **Correction (fix round 1).** 3b1551f also set tracker M0.1 to `in-progress`. That broke `make verify-frozen`:
  `sim/PROVENANCE.json` hash-checks the first 14 527 bytes of `progress-tracker.md` (prefix check), which include the §2
  table. The pre-push gate piped `make verify-frozen` into `tail`, the failure exit code was lost, and 3b1551f was pushed
  with a failing check (rule 1 breached). CI run 47092675339 failed on exactly that check (all other steps passed on
  linux/amd64). Fix: the tracker is restored byte-for-byte (M0.1 stays `todo`). No frozen file was changed.
- **CI green:** https://github.com/Aditya-Deshwal23/GrayBench/actions/runs/47093077400 — conclusion `success` on commit
  32a5511 (ubuntu-24.04): 5/5 linux/amd64 `sha256 ok`; `make check` (golden SKIPPED, verify-frozen ALL OK);
  `make sim-test` 34 OK / 11 passed / 9 passed + 1 xfailed. This is M0.1 evidence; the tracker cell cannot hold it
  yet (row 22).

Open / blocked:
- **Conflict for the user (index §3 row 22):** D-026 allows tracker §2 status cells to be updated with evidence, but the
  frozen `sim/PROVENANCE.json` prefix check makes any change inside the first 14 527 bytes fail `make verify-frozen`.
  No tracker §2 status cell can change until the user decides (e.g. record status in an appended section, or a decision
  to re-scope the prefix check — the latter changes frozen material).
- M0.1 would be `in-progress`, not `done`, even without that conflict: layout criterion not met (`console/{api,web}`,
  `deploy/helm/graybench/`, `deploy/arms/`, `go.sum` absent) and P01's "Go toolchain version recorded in
  progress-tracker.md §1" not met (Go 1.27.3 is in `deploy/VERSIONS.md`). Index §3 row 21.
- Library R6 decision-number slips (Python = D-024, layout = D-023): index §3 row 20.

Decisions pending: tracker status updates vs PROVENANCE prefix (row 22); M0.1 remainder (row 21); W15 at G-P; B0 values at P-M2.3b.

Next prompt: P-M0.2.    Notes for the next session: run `make verify-frozen` and `make sim-test` first; B0 must not
run (pilot included) without the user's instruction.

## 2026-12-03 16:22 IST — R5 — Claude Code / Opus 5.5

Done: permanent agent context v2 (evidence: `SRC`; checks `UNIT`). Decision D-028 "Agent context v2" appended.
- `CLAUDE.md` v2 (118 lines) from library Appendix A; §2 rule 1 = the user-authored push-policy paragraph of commit
  `9536314`, verbatim (checked with `cmp`), cited as D-022; status "Phase R through R4 done (2026-12-03); next R6"
  (wording set by the user). Where each v1 passage lives: checkpoint addendum R5.
- `AGENTS.md` (6 lines, Appendix B; push line per D-022). `.github/copilot-instructions.md` = ai-workflow §5 block exact
  + one W16 line; `.github/instructions/{go,python,web}.instructions.md` (python applyTo uses `sim/golden`, D-028).
- `PROJECT_FILE_INDEX.md` v2 (every tracked file outside `sim/frozen`, `sim/gb5`; §2, §3 carried forward, rows 14–18
  new); `README.md` v2 (old "Never push" line dropped). Brief v1.2 and library: dated D-022 pointer lines; brief §0.4
  marked superseded by HANDOFF.
- Separate commit: `experiments/b0-realism/prereg.md` §13.13 (F-POOL may spill into read via cache misses; expectation
  only, H1 unchanged); `FREEZE-B0-DRAFT.json` revision 6 (prereg.md hash only). No B0 data exists.

Commit(s): "docs: agent context v2 — CLAUDE.md, AGENTS.md, .github, index, README (R5)"; "exp: B0 prereg note — F-POOL
read spill expectation (R5)" — SHAs in the R5 report; pushed per D-022 after the pre-push gate.

Open / blocked:
- Library Appendix A names `docs/design/` and `deploy/TESTBED.md` (not yet created): omitted from CLAUDE.md (index §3
  row 17). `cmd/svc` banner "service" (row 18). FIXATIONS still missing (row 13).
- The path checker used for R5 lives outside the repo (session scratchpad); R6 may add a permanent one.
- tracker M0.1 stays `todo`: CI (`.github/workflows/ci.yml`) and a cross-platform green `make check` are R6.

Decisions pending: W15 at G-P; B0 values at P-M2.3b.

Next prompt: R6.    Notes for the next session: run `make verify-frozen` and `make sim-test` first; B0 must not run
(pilot included) without the user's instruction.

## 2026-12-03 — R4 — Claude Code / Opus 5.5

Done: Gate B0 draft reconciled with the source documents (evidence: `SRC` for documents; `UNIT` for analyze_b0 tests on
SYNTHETIC fixtures; no B0 data, pilot or fault injection exists). Decision D-027 "B0 reconciliation" appended.
- `experiments/b0-realism/prereg.md` Revision 5 (still DRAFT): §13 appended (approval quote; reconciliation table;
  classes and workload; fault set W6; intensities with simulator rationale; pre-declared F-CPU / F-CACHE spill; W7 kept
  60 s + 180 s with the cost table and export p99 sample estimate; calibration arm; receipt logging; seeds; loadgen → CSV
  conversion; per-value cross-check vs architecture §10, 07 §2, `model.py`); pointers to §13 in §2–§11; old
  `experiments/b0`, `PREREG-B0.md`, `PLAN.md` path mentions and the Python 3.14 mention corrected.
- `B0-CONFIG.json` revision 5 (`R_B0_rps`, `target_pods` null); `analyze_b0.py`: reports `control_fault_types`,
  requires `R_B0_rps` and `target_pods`; tests 19 → 22; fixtures regenerated (real class and fault names).
- `FREEZE-B0-DRAFT.json` revision 5 (10/10 hashes match; python 3.13.18).
- Seeds 90000–90009, 90100–90109, 90200–90204, 90900–90909 registered; brief v1.1 (§E5, §A3 W6/W7, §F6).

Commit(s): "exp: reconcile B0 draft with source documents (R4)" — SHA in the R4 report.

Open / blocked:
- B0 still needs: R_B0 pilot, target pods, final freeze — P-M2.3b (also the depstub base delay and pod limits, which
  turn the fixed factors into ms, goroutines and bytes).
- `t0_us` (loadgen run start on LoadgenMonoUs) is not in brief §E9; P-M2.1 adds it (contract change, record then).
- The F-POOL simulator analogue also predicts spill (complex ×3 → search, export ×2.6) if the simulator's usage vectors
  carried over; not pre-declared (the user named F-CPU and F-CACHE only). Testbed export and search have no DB path
  (architecture §4). User may add a dated note before the final freeze.
- Seed blocks 90200 / 90900 sit inside the B0 90000 block, not in the brief §F6 "91000+" sequence (approved as such).
- From R3, still open: `cmd/svc` banner "service"; README / brief / library "No push" lines (R5); FIXATIONS missing.

Decisions pending: none for B0 until P-M2.3b; W15 at G-P.

Next prompt: R5.    Notes for the next session: run `make verify-frozen` and `make sim-test` first; B0 must not run
(pilot included) without the user's instruction.

## 2026-12-03 15:55 IST — R3 — Claude Code / Opus 5.5

Done: layout migration to brief §R1 (evidence: `SRC` for moves/docs; `UNIT` for tests; frozen suites rerun, no new
results). Decisions D-023 Layout, D-024 Python, D-025 Names, D-026 Context policy appended; code-standards.md
"Amendment 2026-12-03-W1". Moves with `git mv` (map: `PROJECT_FILE_INDEX.md` §5). The documents and `evidence/` moves
were run by the user (the agent's attempt was blocked by the tool permission classifier). Removed (approved):
`faultd/main{,_test}.go`, `experiments/{prereg,results}/README.md`, `picker/README.md` (→ `internal/picker/doc.go`).
- `.venv` Python 3.13.18; exact pins in `deploy/VERSIONS.md`. `graybench` CLI: 14 stub subcommands, exit 2.
- `make test`: Go 21 tests (faultd banner test removed, picker banner test added), runner 1, B0 19 — same counts.
- `make sim-test`: frozen 34 OK, gb5 11 passed, audit6 9 passed + 1 xfailed. `make verify-frozen`: ALL OK (PROVENANCE
  186 = 147 + 39 audit6/gobench files, byte-identical to the refinement zip).
- `FREEZE-B0-DRAFT.json` revision 4 (path change only; 10/10 hashes unchanged). `tools/verify_frozen.py`: `sim/audit6`
  only (no `evidence/` fallback; negative-tested on a scratch copy).

Commit(s): the R3 series (docs moves; sim moves; Go; Python; tooling; context) — SHAs in the R3 report.

Open / blocked:
- Stamped B0 files (`prereg.md`, `analyze_b0.py`, `make_fixtures.py`, B0-CONFIG `_comment`) still mention
  `experiments/b0/…` and `PREREG-B0.md`: kept, because revision 4 is "no content change"; R4 may update them with a
  re-stamp.
- `cmd/svc/main.go` banner still says component "service" (behaviour unchanged by design; binary is `bin/svc`).
- code-standards.md §1 "Python 3.12 (3.13 also tested)" is superseded by D-024 (Supersedes column); no separate
  amendment block was requested.
- `README.md` "Never push" line, brief/library "No push" lines: R5. FIXATIONS still missing.

Decisions pending: B0 reconciliation (W6, W7) → R4, next free number D-027.

Next prompt: R4.    Notes for the next session: activate nothing; use `.venv/bin/python` (Makefile does); run
`make verify-frozen` and `make sim-test` first.

## 2026-12-03 15:10 IST — R2 — Claude Code / Opus 5.5

Done: Step 0 (action plan P1-7) — evidence: `SRC` (document work only; nothing executed on infrastructure).
- Amendment 2026-11-29-R1 appended to the six root source-of-truth files, without the one-line instruction comment,
  one blank line before the block; appended bytes equal `AMENDMENT_<name>.md` minus line 1; prefixes intact
  (`make verify-frozen` a) 147/147, 6 prefix checks).
- `progress-tracker.md`: "Decision log continuation" (D-012…D-020 from 16 §1/§3, R-001…R-022 first sentences,
  D-021 Step 0 applied, D-022 Push policy) and "Appendix AT" (58 rows: U17 S5 I11 K6 R9 O1 X7 P2). Rows extracted by
  script from the sources, verified cell-by-cell; constant column count per table.
- Brief §A3: W17 marked applied. `PROJECT_FILE_INDEX.md`: six-file row, §3 row 11 resolved, row 13 FIXATIONS gap.

Commit(s): the R2 commit "docs: Step 0 — append 2026-11-29 amendments, decision log continuation, Appendix AT (R2)".

Open / blocked:
- R-rows cite `docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md`, valid after the R3 move (noted in the table).
- D-018…D-020 are in 16 §3, not §1 (R2 prompt said §1); copied from §3, noted in the table.
- Matrix §2–§7 have no Gate column: Appendix AT Gate cell names the matrix section instead (no inferred gate).
- `CLAUDE.md` §1 status ("Next … Step 0") and `README.md` not updated (R5 rewrites them).
- FIXATIONS document still missing (non-blocking, index §3 row 13).

Decisions pending: Layout, Python, Names, Context policy, B0 reconciliation (next free numbers from D-023); W1–W16.

Next prompt: R3.    Notes for the next session: the six root files and the continuation are append-only, except
Appendix AT Status/Evidence and tracker §2 status cells (W12, still a proposal).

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
