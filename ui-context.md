# GrayBench — UI Context (Console)

> Source of truth #6 of 6. The console is built **after** the picker state API (M7.4) and runner outputs (M2.1) are stable (tracker M12). It is a research and operations instrument for a load-balancing study, not a marketing dashboard. If a screen needs data the API does not provide, change the API task first; never fake it.

## 1. Product identity and users

- **Identity:** "GrayBench Console" — calm, exact, evidence-first. It always shows *where a number came from, when, and at what evidence level*.
- **Research engineer (primary):** designs experiments, freezes them, runs them, inspects failures. Needs dense tables, provenance, reproducibility.
- **Platform engineer (evaluator):** wants to know whether a policy is safe and better for their traffic. Needs per-scenario comparisons with intervals and plain-language verdicts.
- **Committee / demo viewer:** watches a live fault being steered around and rolled back. Needs one clear live view with no jargon on screen.

## 2. UX principles

1. Tables first, charts second; every chart has a table view.
2. Every metric shows unit, time window, source (loadgen / picker / faultd / simulator) and freshness age.
3. Evidence level badge on every result: `Simulator` · `Real testbed` (never "production").
4. Unknown is shown as unknown: `—` with a reason tooltip, never 0.
5. Failed and excluded runs are always visible and counted.
6. Confirmatory results stay hidden until the run set is complete (enforced by the API, mirrored in the UI).
7. Read-only for routing. The console never changes routing, endpoints, faults or modes. Operational commands are shown as copyable CLI lines (for example `graybench mode baseline`).
8. Calm motion: no animated counters, no auto-scrolling tables, no layout shift on live updates.

## 3. Design system

- **Typography:** Inter (UI text, 13/14/16/20 px; weights 400/500/600) and JetBrains Mono (IDs, numbers in tables, code; tabular figures). Numbers right-aligned in tables.
- **Spacing:** 4 px base scale (4, 8, 12, 16, 24, 32). Dense table rows 28 px; comfortable 36 px (user toggle).
- **Surfaces:** flat. Page background, raised panel (1 px border, no shadow), overlay (1 px border + subtle shadow for menus only). Corner radius 6 px. No gradients, glass, glow or decorative illustrations.
- **Colour tokens (CSS variables, light and dark defined separately):** `--bg`, `--surface`, `--border`, `--text-1`, `--text-2`, `--accent` (a single blue used for focus and primary actions), status `--ok`, `--warn`, `--serious`, `--critical` (always paired with an icon and a word). Series colours for charts in fixed order: `#257de0`, `#f47230`, `#00b894`, `#f2a600`, `#ee7fac` (light; validated for colour-vision separation; four of them are below 3:1 contrast, so charts always carry direct labels or a table view); dark-mode steps `#338ced`, `#e76624`, `#00a888`, `#d28e05`, `#e24d8b`. A policy keeps the same colour on every screen; colour never encodes rank.
- **Iconography:** one outline icon set, 16 px, only where it carries meaning (status, freshness, evidence level).

## 4. Information architecture

Left navigation: **Overview · Experiments · Run monitor · Results · Picker · Testbed · Audit**. Top bar: testbed name, Envoy Gateway version, picker mode badge (`baseline`/`shadow`/`canary 10 %`/`enforce`), data freshness, light/dark toggle.

## 5. Screens

### 5.1 Overview
Purpose: "is the testbed healthy and what is happening now?" Content: testbed health table (component, version, ready/total, last change); current run card (experiment, scenario, arm, seed, elapsed / planned, fault state); last 5 completed runs (status incl. failed); evidence-level summary. States: no run in progress → explicit "Idle" with the last-run time.

### 5.2 Experiments (list) and Experiment detail
List: id, title, kind (validation / confirmatory / realism / smoke), prereg status (draft / frozen / running / complete), seeds, arms × scenarios, runs done / planned / failed, freeze hash (short, copyable). Filters: kind, status. Sort by any column. Pagination 50.
Detail: prereg text (rendered Markdown, read-only) with its SHA-256; FREEZE manifest table (artefact, hash, version); plan grid (scenario × arm cells coloured by run status, with counts — status shown by icon + text, not colour alone); deviations log; links to Results when complete.

### 5.3 Run monitor (live)
Purpose: watch one run; the demo screen. Layout (top to bottom): fault timeline strip (fault type, pod, start/ramp/end, from faultd log); per-class p99 latency over time (1 s bins, one line per class, SLO as a thin reference line per class, crosshair tooltip showing all classes at that second); **share table** pod × class (fraction of that class sent to each pod in the last 5 s, fair share shown in header; cells deviating by > 50 % marked with an icon); picker events list (time, gateway, pod, class, transition, reason code, μ / lb / ub at decision). Live updates via SSE, appended without moving the scroll position; a "paused" toggle freezes the view.
States: run not started, streaming, stream stale (> 3 s without events: banner "stale since hh:mm:ss"), disconnected (retry with backoff, banner), run finished (summary).

### 5.4 Results
Purpose: answer "is arm X better than arm Y here, and how sure are we?" Content per experiment: scenario selector; paired-effect table (arm vs comparator: mean % change in np99_aff, 95 % interval, seeds better / total, verdict text such as "better (interval below 0)", "no detectable difference", "worse"); forest plot of the same rows (dot = estimate, bar = interval, vertical 0 line); worst-case regret table with bootstrap intervals; secondary metrics table (good_aff, np99_unaff, time-to-steer, time-to-restore, false exclusions, added latency, failed runs). Evidence badge and seed range on every table. Download CSV of exactly what is shown.
Hidden state: confirmatory experiment not complete → "Results are sealed until all N runs finish (k remaining)".

### 5.5 Picker inspector
Purpose: explain every decision of C3-CG. Content: mode, state scope, gateway selector; cells table (pod × class): W (samples), μ (log slowdown and ×factor), lb, ub, state (FULL / EXCLUDED / STAGE with time in state), last receipt age; guards panel (occupancy vs 0.7, accused count vs ceil(R/2), excluded count vs floor(R/2)); probe budget (slot-seconds used / available in the last 10 s); recent transitions with reason codes; fail-open counter and receipt rejects by reason.
States: picker not deployed (arm without picker) → explain and link to Testbed; picker unreachable → disconnected state; cells without receipts → `—` with "no evidence".

### 5.6 Testbed
Topology table: gateways (Envoy replicas, version, readiness), routes (class, path, SLO, current backend: Service or InferencePool), pods (UID, node, ready, epoch, CPU/memory limits), arms available (installed / not installed). Pinned versions table from `deploy/VERSIONS.md`.

### 5.7 Audit
Append-only timeline of: freeze events, arm apply/rollback, mode changes, faults injected, picker transitions, run start/end/failure. Filters by type, time, run. Each row links to its source record. No delete or edit actions exist.

## 6. States (every component implements all of them)

| State | Trigger | Display |
|---|---|---|
| loading | request in flight > 300 ms | skeleton rows in place of data (same height, no shift) |
| empty | valid response, zero rows | sentence explaining why and what creates data (e.g., "No runs yet — start with `graybench run …`") |
| stale | data age > 2× expected interval | amber icon + "stale, 14 s old" next to the value |
| partial | some sources missing (e.g., picker logs absent for a run) | rows shown, missing columns `—` with reason |
| error | API error | message with request id; retry button; no blank screens |
| disconnected | SSE closed | banner, automatic retry with backoff, last data kept and marked stale |
| sealed | confirmatory results incomplete | §5.4 hidden-state text |

## 7. API and event contracts (console API, read-only, `/v1`)

| Endpoint | Returns (key fields) | Used by |
|---|---|---|
| `GET /v1/testbed` | gateways[], routes[], pods[], arms[], versions{} | Overview, Testbed |
| `GET /v1/experiments` | id, title, kind, status, seeds, arms, scenarios, runs_done, runs_planned, runs_failed, freeze_sha | Experiments |
| `GET /v1/experiments/{id}` | prereg_md, prereg_sha, freeze[], plan[][] (status), deviations[] | Experiment detail |
| `GET /v1/experiments/{id}/results` | sealed (bool), effects[] (scenario, arm, comparator, pct, lo, hi, wins, n), regret[] (arm, value, lo, hi), secondary[] | Results |
| `GET /v1/runs/current` | experiment, scenario, arm, seed, t_elapsed_s, t_planned_s, faults[] | Overview, Run monitor |
| `GET /v1/runs/{run_id}/series?metric=p99&bin=1s` | per class: [t_s, value_ms, n] | Run monitor |
| `GET /v1/runs/{run_id}/share?window=5s` | pod × class fractions, fair_share | Run monitor |
| `GET /v1/picker/state` (proxied from picker `/v1/state`) | mode, scope, gateways[], cells[] (pod, class, W, mu, lb, ub, state, since_s, last_receipt_age_s), guards{}, probes{}, counters{} | Picker inspector |
| `GET /v1/audit?type=&since=&run=` | events[] (time, type, actor, subject, details, source_ref) | Audit |
| `SSE /v1/stream/run` | events: `bin` (t_s, class, p99_ms, n), `share`, `picker_transition`, `fault`, `run_state` | Run monitor |

All timestamps are ISO 8601 UTC with the source named; durations carry units in field names (`_s`, `_ms`). Every response includes `generated_at` and `source`.

## 8. Charts and tables

- Allowed charts: line chart over time (p99 per class), forest plot (effects with intervals), small table-heatmaps (share pod × class). No pie, gauge, radar, 3-D, dual-axis or decorative sparklines.
- Lines 2 px; markers ≥ 8 px; one y-axis per chart; log scale only when labelled; reference lines (SLO, 0 effect) thin and grey.
- Hover tooltips on every mark (crosshair for lines); legend whenever ≥ 2 series, plus direct labels for ≤ 4 series.
- Tables: sticky header, sortable columns, filter row, pagination for > 50 rows, numeric columns in monospace, right-aligned, with units in the header.

## 9. Responsive, accessibility and performance

Breakpoints: ≥ 1280 px full layout; 768–1279 px navigation collapses to icons with labels on focus; < 768 px read-only stacked tables (the console is not designed for phones, but nothing breaks). WCAG 2.2 AA: contrast for text, focus visible, all actions keyboard-reachable, status never by colour alone, charts have table equivalents, live regions announce run state changes politely (not every data point). Performance: initial load ≤ 300 KB JavaScript gzipped; table with 1 000 rows renders in ≤ 100 ms; SSE handling never blocks input for > 50 ms.

## 10. Frontend stack and conventions

TypeScript strict, React, Vite, TanStack Table, Observable Plot (single chart library), CSS variables for tokens, generated API client from the console OpenAPI. Feature folders per screen. Tests: vitest (components with fixtures from real runs), Playwright smoke with axe.

## 11. Strict rules

No fake, sample or placeholder data in the running app (fixtures only in tests). No metric without unit, window, source and freshness. No buttons that do nothing. Simulator results and real-testbed results are never mixed in one table without the evidence badge per row. The UI never exposes tokens, secrets or fault admin endpoints.

## 12. Build sequencing

M12.1 API contracts → M12.2 skeleton + tokens + state components → M12.3 Experiments + Results → M12.4 Run monitor + Picker inspector (+ Testbed, Audit) → M12.5 polish. Earlier than M12.1, the only UI is the runner's generated Markdown report.

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

The console stays strictly read-only with respect to routing decisions. It shows only metrics from the catalog in the
refinement report §8, each with its unit and age; values older than twice their update period are shown as **stale**.

**Additions:**
- **§5.5 Picker inspector:**
  - fail-open counts by reason;
  - evidence freshness per cell (`graybench_cell_last_receipt_age_seconds`);
  - guard blocks by guard;
  - cap releases;
  - share estimates per gateway with their age;
  - evidence-exchange age per peer;
  - class-table hash.
- **§5.6 Testbed:** a noise-calibration panel from A/A runs — slow-noise sd per class and per pod, and the replayed false-accusation rate with its 95 % interval — clearly labelled as measurement, not control.
- **§5.7 Audit:** `cap_release` events and mode changes alongside exclusions and recoveries.
- **§6 States:** "stale" is a first-class state for every metric widget.
- **§11 Strict rules:** no invented, interpolated or decorative metrics; simulation results are always labelled `SIM`.

## Amendment 2026-12-06-UI-A1 (console design language; append-only)

Decisions D-045 (console built now, ahead of M4–M11; the `planned` state) and D-046 (design language "Instrument"),
recorded in `progress-tracker.md` "Decision log continuation". This block changes only the items named below; every
other rule of this file stays in force, including §11 and Amendment 2026-11-29-R1. Per D-045 the §12 timing ("Earlier
than M12.1 …" and the M7.4 prerequisite in the header) is waived for sources that already exist; the §12 order (API →
skeleton → screens → polish) is unchanged.

**§3 Design system — changed items only.**
- Typography (supersedes the Inter / JetBrains Mono sentence): IBM Plex Sans for UI text and IBM Plex Mono for IDs,
  numbers in tables and code, self-hosted via @fontsource (OFL); sizes 13/14/16/20 px; weights 400/500/600; tabular
  figures; numbers right-aligned in tables.
- Iconography (supersedes "one outline icon set"): @primer/octicons-react at 16 px (MIT), only where it carries meaning
  (status, freshness, evidence level, navigation); never the GitHub mark, Copilot or sparkle icons.
- Colour tokens: the light and dark values in `docs/design/tokens.json` (brief §U2), re-verified by
  `tools/design/contrast.py` (`make design-check`, part of `make check`); this adds `--surface-2`, `--border-control`
  and `--text-3` to the tokens §3 names. The chart series colours and their fixed order are unchanged.

**§4 Information architecture — layout added** (the seven sections and the top-bar content stay): layout per
`docs/design/CONSOLE_DESIGN_LANGUAGE.md` — left rail 248 px (collapsed 56 px), top bar 48 px, tab strip 36 px,
inspector drawer 360 px, event drawer 240 px; breakpoints 1280 and 768 px (as §9).

**§6 States — new state `planned`.**

| State | Trigger | Display |
|---|---|---|
| planned | the source does not exist yet (D-045) | panel title; one sentence on what it will show (catalog metric names with units, where they exist); the building milestone and its prerequisite chain with current statuses. The panel's controls may be shown disabled (`aria-disabled`, tooltip naming the milestone) so the final layout is visible; they never send requests. No numbers, no sample rows, no skeletons (skeletons mean loading). |

**Evidence pills (display of §2 item 3; the exact level stays in the tooltip, brief §F5; never "production"):**
Simulator (`SIM`, dashed outline) · Real testbed (`K8S`, solid outline) · Real testbed · dev host (`K8S-dev`, solid
outline, D-042; tooltip "Real testbed — development host (D-042), not a measured result") · Record (`SRC`/`UNIT`,
neutral). Shape and text differ, not only colour.

**§7 API and event contracts — additions (read-only, `/v1`, GET only, bound to 127.0.0.1).**

| Endpoint | Returns (key fields) | Used by |
|---|---|---|
| `GET /v1/overview` | repository state (branch, HEAD, dirty, origin/main as of the last fetch), milestones (newest Status log row per task, else the tracker §2 cell, each with its source line), gates G-A, G-B0, G-C0, G-P, G-B2 (tracker §4 text), Gate A count (`experiments/gate-a/tally.py`), hosts (D-042), evidence counts | Overview |
| `GET /v1/acceptance` | `progress-tracker.md` Appendix AT rows, verbatim | Overview, Audit |
| `GET /v1/seeds` | `experiments/SEED_REGISTRY.md` rows and usage notes | Experiments, Audit |
| `GET /v1/testbed/noise` | the §5.6 noise-calibration panel of Amendment 2026-11-29-R1 (library P-M12.1): `not_measured` with its reason until A/A runs exist on a measurement host (D-042) | Testbed |

- "Every response includes `generated_at` and `source`": `generated_at` is the API host's UTC wall clock, labelled
  with its clock; `source` is carried as `sources[]`, one entry per input (repo-relative path, SHA-256 or commit,
  evidence level, observed_at). Unknown values are `null` with a reason, never 0.
- Responses for sources that do not exist yet carry `availability: planned` (building milestone, prerequisite chain,
  what will appear) — for example `GET /v1/picker/state` until M7.4.
- `SSE /v1/stream/run`: until loadgen `--live-bins` exists (D-045 (5)) the stream carries `run_state`, `fault` and a
  `heartbeat` every 2 s, with monotonic event IDs and `Last-Event-ID` resume; `bin`, `share` and `picker_transition`
  are planned.

## Amendment 2026-12-08-UI-A2 (console becomes the product interface; append-only)

Decision D-056 (user decision 2026-12-08), recorded in `progress-tracker.md` "Decision log continuation". This block
changes only the items named below; no earlier text of this file is rewritten. §7 (API contracts), §8 (charts and
tables), §9 (responsive, accessibility, performance), §10 (stack) and Amendment 2026-11-29-R1 stay in force unless named.

**§1 Product identity — purpose added.** The console is the GrayBench product interface: an application in the style of
professional developer tools (a workspace, not a marketing page). It demonstrates, with real recorded runs, what
GrayBench does today, and shows every future capability as a plain "Coming later" placeholder. "Calm, exact,
evidence-first" stays.

**§2 item 3 and Amendment UI-A1 "Evidence pills" — plain labels.** Evidence codes (`SRC`, `UNIT`, `SIM`, `K8S`,
`K8S-dev`, …), gates, decision rows, milestone and task codes and progress tracking leave the UI; they stay in the
repository documents. The UI uses three plain labels:
- **Recorded run** — always with its date, the machine it ran on and its run id; a development-machine run also says
  that it is a functional check, not a measurement;
- **Simulation** — results of the frozen simulator (never mixed with recorded runs in one table without the label per
  row, as §11);
- **Coming later** — a capability that has no source yet.

**§6 States — `planned` replaced by `coming later`.** A "Coming later" area shows its title and, in plain words, what it
will show and what it needs before it can exist. It carries **no numbers and no controls** (not even disabled ones), no
sample rows and no skeletons; milestone codes and prerequisite chains are not shown (they stay in the tracker). This
supersedes the planned-state display of Amendment UI-A1 (D-045 (2)).

**§2 item 7 — read-only, sharpened.** No routing controls of any kind, not even disabled ones.

**§11 Strict rules — what "real data" means for the product.** Demo data are fixtures extracted from real recorded runs
and from the frozen simulator results by a documented, tested tool (`tools/console/`) with a provenance manifest
(source file and SHA-256, run id, seed, machine, commit and image tags, extraction-script commit). Nothing is invented,
sampled, interpolated or decorative. Every number shows its unit and source.

**Research integrity (new).** No real fault-effect numbers appear in the console before Gate B0 has run (its
pre-registration must stay clean). Fault scenarios appear only from the simulator, labelled "Simulation".

**Kept unchanged:** WCAG 2.2 AA contrast (`tools/design/contrast.py`), keyboard navigation, light and dark themes,
calm motion (§2 item 8; animation only for replays and state changes, under user control).

**Design language.** D-046 ("Instrument", Amendment UI-A1 §3) stays in force until the user picks one of the stage-1
design directions (`docs/design/EXPLORATIONS.md`); stage 2 records that choice. Sequencing: D-047 (console waits until the
end of the plan) is superseded for the console; §4 information architecture is re-decided in stage 2.

## Amendment 2026-12-10-UI-A3 (console stage 2: Switchyard and the console's testbed run; append-only)

Decision D-067 (user decisions 2026-12-10), recorded in `progress-tracker.md` "Decision log continuation". This block
changes only the items named below; no earlier text of this file is rewritten. Amendment UI-A2 (plain labels, "Coming
later", read-only for routing, real data only, research integrity) stays in force.

**§3 Design system — Switchyard** (supersedes the typography, colour and layout values of Amendment UI-A1 for the
console; `docs/design/EXPLORATIONS.md` "Switchyard"). Tokens in `docs/design/tokens.json` (Switchyard values; WCAG 2.2
AA checked by `tools/design/contrast.py`); Atkinson Hyperlegible Next (UI) + Atkinson Hyperlegible Mono (numbers, ids,
code), self-hosted (OFL); dark theme first, light theme by toggle (stored), both checked; compact density: 13 px UI
text, 26 px table rows, 3 px radius, 1 px borders; top bar 44 px, rail 208 px. Breakpoints stay 1280 and 768 px (§9).
Chart series colours and order are unchanged (frozen, §3). Motion only for replays the user starts and for state
changes; `prefers-reduced-motion` is respected.

**§4 Information architecture** (re-decided as UI-A2 announced). Rail group "Available now": **Overview** (what runs
now, the last console run, the recorded run), **Testbed** (configured facts kept apart from live observations),
**Testbed run** (start one fresh functional check; earlier console runs), **Traffic replay** (the recorded run),
**Results** (separated by kind, each row labelled), **Picker** (what is implemented: the functional stub and its
recorded routing check). Rail group "Coming later": **Fault lab**, **Experiments**, **Audit trail**. Searchable
navigation by command palette (⌘K / Ctrl+K); keyboard: `g` then `o` Overview, `t` Testbed, `r` Testbed run, `y` Traffic
replay, `s` Results, `p` Picker, `f` Fault lab, `e` Experiments, `a` Audit trail; `?` shortcuts. The tab strip, the
inspector drawer and the event console of Amendment UI-A1 are not part of the Switchyard console; pages that need detail
use an in-page detail column.

**§2 item 3 / UI-A2 labels — one label added.** **Testbed run**: a run started from this console, always with its date
and time, the machine, the run id and the words "development machine — functional check, not a measurement". It is
kept visually apart from **Recorded run** (fixtures of earlier runs, never presented as new traffic, never autoplayed)
and **Simulation**.

**§2 item 7 — the one action.** The console may start exactly one kind of operation: a testbed run of the allow-listed
profile "healthy functional check" (D-067 (4)): no fault, no arm, no routing, endpoint, picker-mode or fault control.
It starts only after the user reads a confirmation that names the target cluster, the profile, rate, duration, seed,
"no fault" and "functional check, not a measurement"; it is refused, with a plain reason and the terminal commands that
fix it, whenever the preflight fails; one run at a time; never on page load; never retried automatically; a failed or
refused run is shown as failed or refused, never as success.

**§7 API additions** (`/v1`, bound to 127.0.0.1; GET unless named).

| Endpoint | Returns | Used by |
|---|---|---|
| `GET /v1/demo/preflight` | the allow-listed profile (what would run, fixed by the server) and the live preflight checks (each: passed or refused, the reason, the terminal command that fixes it), the active run if any | Testbed run, Overview |
| `POST /v1/demo/runs` | body `{"profile", "confirm": true}` only; JSON from the console's origin with the header `X-GrayBench-Action: start-testbed-run`; `202` the new run · `409` a run is active · `412` preflight refused (with the checks) · `403` / `415` / `422` refused requests | Testbed run |
| `GET /v1/demo/runs`, `GET /v1/demo/runs/{run_id}` | console runs, newest first: server-generated id, status and steps, the check results, per-class results of the run's own report, the cleanup check, the log tail; read from `.graybench-data/console-demo/` | Testbed run, Overview, Results |
| `GET /v1/demo-data/{name}` | the committed fixtures of `console/demo-data/v1` (`manifest`, `recorded-run`, `routing-proof`, `simulation`), verbatim, with their SHA-256 | Traffic replay, Results, Picker, Overview |

**Dated note 2026-12-10 (D-068).** The Switchyard console of this amendment is built (`console/web`; C3 stage 2) and
its design is frozen: no visual redesign without a new user request; bug, accessibility, correctness and safety fixes
remain allowed. The first real console testbed run is started by the user; none had run when the freeze was recorded.
