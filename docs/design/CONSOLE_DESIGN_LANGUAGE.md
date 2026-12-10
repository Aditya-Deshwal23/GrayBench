# GrayBench Console — design language "Instrument"

**Status: FINAL — approved 2026-12-06 (D-046; `ui-context.md` Amendment 2026-12-06-UI-A1).** Written in task C1
(library P-M12.0 step 1 a–i, with D-045 and D-046 applied). Implemented by task C2 (P-M12.2–P-M12.4): section 10 ("Real
now vs planned") is the contract C2 builds, panel by panel. `ui-context.md` (with its amendments) stays the source of
truth; where this document and `ui-context.md` differ, `ui-context.md` wins and the difference is a defect here.

Machine-readable values: `docs/design/tokens.json` (checked by `tools/design/contrast.py`, `make design-check`).
Brand files: `docs/design/brand/` (original; no third-party marks).

## 1. Principles

The identity is **Instrument**: a calm, exact, evidence-first lab instrument for a load-balancing study. It is not a
marketing dashboard and must not look like a generated "AI dashboard". Every `ui-context.md` rule is kept:

1. Tables first, charts second; every chart has a table view (ui-context §2.1).
2. Every metric shows its unit, time window, source and freshness age (§2.2); only metrics from the refinement report §8
   catalog are shown for the picker and operations (R-021, read per D-045 (3)).
3. An evidence pill on every result; never "production" (§2.3, brief §F5).
4. Unknown is `—` with a reason, never 0 (§2.4).
5. Failed and excluded runs are always visible and counted (§2.5).
6. Confirmatory and pre-registered results stay sealed until the run set is complete — the API enforces it, the UI
   mirrors it (§2.6).
7. Read-only for routing: the console never changes routing, endpoints, faults or modes; operational commands appear
   only as copyable CLI lines (§2.7). The console API serves GET only and binds 127.0.0.1 (D-045 (8)).
8. Calm motion: no animated counters, no auto-scrolling, no layout shift on live updates (§2.8).
9. Nothing that does not exist yet is drawn as if it did: it is shown in the state `planned` (D-045 (2); §6 below).
10. No fake, sample or placeholder data in the running app; fixtures only in tests (§11).

**Banned** (never, on any screen): gradients; glassmorphism and blur; glow; emoji; sparkle, magic-wand, robot or other
"AI" iconography; purple or purple-on-dark themes; hero banners; rounded card grids (`2xl` cards in rows); decorative
illustrations; animated or counting numbers; chat widgets; pie, gauge, radar, 3-D and dual-axis charts; decorative
sparklines; colour as the only carrier of status; the GitHub mark, Copilot icons or any other brand's mark.

## 2. Borrowed interaction patterns (patterns only — no logos, brand colours or trade dress)

| Source pattern | GrayBench use | Screen(s) |
|---|---|---|
| Postman-like collection tree | experiment → run set (scenario × arm) → run attempt, in the left rail under the seven sections | left rail; Experiments, Run monitor |
| Postman-like multi-tab workspace | up to 8 open tabs (experiments, runs, pods); `[` `]` switch | tab strip |
| Postman-like request/response split | **Evidence ⇄ Verdict** split: inputs and provenance on the left, the verdict text on the right | Results, Experiment detail |
| Postman-like bottom console | **Event console** drawer: SSE events, filter, pause | all screens (drawer) |
| GitHub/Primer-like breadcrumbs | `experiments / smoke / f_cpu · baseline · 91200` | top bar |
| GitHub/Primer-like Checks list | **Gate rail** G-A · G-B0 · G-C0 · G-P · G-B2 as a checks list with expandable evidence (tracker §4 text) | Overview |
| GitHub/Primer-like short SHAs | short hashes with copy (`bb97b15`, `15993b00…`) | everywhere |
| GitHub/Primer-like label pills, neutral greys | evidence pills; status badges with icon + word | everywhere |
| Linear-like ⌘K palette | read-only command palette: navigate and copy CLI lines only | global |
| Linear-like keyboard-first | `g o` `g e` `g r` `g p` `g t` `g a`; `/` filter; `?` help; `[` `]` tabs; `.` inspector; `` ` `` console | global |
| Grafana/Honeycomb-like small multiples | per-class p99 small multiples with a shared crosshair | Run monitor |
| Grafana/Honeycomb-like compare | arm vs comparator compare view | Results |

## 3. Tokens

CSS variables, light and dark defined separately; values only from `docs/design/tokens.json` (brief §U2, D-046).

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#F6F6F3` | `#0F1012` | page background |
| `--surface` | `#FFFFFF` | `#16181B` | raised panel (1 px border, no shadow) |
| `--surface-2` | `#EFEFEB` | `#1D2024` | table header, inset, selected row |
| `--border` | `#DEDED8` | `#2A2D33` | decorative separators only |
| `--border-control` | `#85888E` | `#6B7079` | control outlines (≥ 3:1) |
| `--text-1` | `#18191B` | `#E7E8EA` | primary text |
| `--text-2` | `#55595F` | `#A3A7AE` | secondary text |
| `--text-3` | `#63676E` | `#8A8F97` | tertiary text, units (≥ 4.5:1) |
| `--accent` | `#2B57D1` | `#7C9DFF` | focus ring, links, selected-state bar — the single blue; no filled accent buttons |
| `--ok` | `#1D7A46` | `#45B97C` | status word + icon |
| `--warn` | `#8A6100` | `#D9A62E` | status word + icon (stale uses this) |
| `--serious` | `#B04A0B` | `#EE8A45` | status word + icon |
| `--critical` | `#C0262D` | `#F2727A` | status word + icon |

Chart series colours, fixed order, unchanged (ui-context §3): light `#257de0 #f47230 #00b894 #f2a600 #ee7fac`;
dark `#338ced #e76624 #00a888 #d28e05 #e24d8b`. A policy or class keeps its colour everywhere; colour never encodes
rank; every chart has direct labels (≤ 4 series) or a legend plus a table view, because four light colours are below
3:1 (contrast table, Appendix A). Class order for colours: the order of `deploy/classes.yaml` (read, list, search,
export).

Other tokens (ui-context §3): spacing 4, 8, 12, 16, 24, 32 px; radius 6 px; table rows 28 px (dense) or 36 px
(comfortable, user toggle); flat surfaces, shadows on overlays only.

**Contrast (WCAG 2.2 AA).** Text ≥ 4.5:1 and UI boundaries ≥ 3:1 on every background they are used on; result: 60
gated pairs, 0 failures (Appendix A, pasted from the script on 2026-12-06). `make design-check` re-runs it in
`make check`; a failing pair fails the build.

## 4. Typography (D-046, option A)

- **IBM Plex Sans** for UI text; **IBM Plex Mono** for IDs, hashes, numbers in tables and code. Self-hosted via
  `@fontsource/ibm-plex-sans` and `@fontsource/ibm-plex-mono` (OFL); no font CDN.
- Sizes 13 / 14 / 16 / 20 px (13 dense tables and captions; 14 body; 16 section titles; 20 screen titles). Weights 400
  / 500 / 600 (600 for headings only). `font-variant-numeric: tabular-nums` for every number. No letter-spacing tricks.
- Numbers right-aligned in tables; the unit goes in the column header (`p99 (ms)`), never repeated in cells.

## 5. Layout

| Region | Size | Behaviour |
|---|---|---|
| Left rail | 248 px; collapsed 56 px (icons only, labels on focus/hover) | seven sections + experiment tree; collapses below 1280 px |
| Top bar | 48 px | wordmark, breadcrumbs, EG version chip, picker-mode badge, freshness, ⌘K, theme toggle |
| Tab strip | 36 px | ≤ 8 tabs; close, reorder; `[` `]` |
| Main grid | fluid, 16 px gutters | tables first; charts with a table toggle |
| Inspector drawer | 360 px, right | provenance and row detail; `.` toggles; focus trapped while open |
| Event console drawer | 240 px, bottom | SSE events; `` ` `` toggles; pause; filter |
| Breakpoints | ≥ 1280 full; 768–1279 rail collapsed; < 768 stacked read-only tables | nothing breaks below 768 |

Shell (every screen):

Values in angle brackets are layout placeholders, not data; every other value in these wireframes is copied from a
record or run file named in section 10.

```text
+------------------------------------------------------------------------------------------------------+
| [#] GrayBench | experiments / smoke / f_cpu . baseline . 91200 |EG v1.9.4| Picker: planned (M7.4)| 3 s |K| o|  48
+--------------+-------------------------------------------------------------------+-------------------+
| > Overview   | [Overview] [smoke  x] [sim-gb5  x]                                 | INSPECTOR  (360)  |  36
|   Experiments+-------------------------------------------------------------------+ path, SHA-256,    |
|   Run monitor|                                                                   | generated_at,     |
|   Results    |                         main grid                                 | evidence, clock   |
|   Picker     |                                                                   |                   |
|   Testbed    |                                                                   |                   |
|   Audit      +-------------------------------------------------------------------+                   |
|   - smoke    | EVENT CONSOLE (240)  run_state . fault . heartbeat   [pause] [/ filter]|                  |
|   - b0-real..|                                                                   |                   |
+--------------+-------------------------------------------------------------------+-------------------+
   248 / 56
```

### 5.1 Wireframes of the seven screens

**Overview** (`g o`) — "is the testbed healthy and what is happening now?"

```text
+-- Gate rail (tracker §4) ------------------------------------------------------------------------+
| [o] G-A   pending   Gate A interviews 0 of 8 (tally.py)                      [Record]  > evidence  |
| [!] G-B0  blocked   D-042: B0 begins only on a declared measurement host     [Record]  > evidence  |
| [!] G-C0  blocked   D-042: C0 measurements need a measurement host           [Record]  > evidence  |
| [o] G-P   pending   M8 not started                                          [Record]  > evidence  |
| [!] G-B2  blocked   D-042                                                    [Record]  > evidence  |
+---------------------------------------------------+----------------------------------------------+
| Testbed health (live kubectl, dev host)           | Current run                                  |
| component | version | ready/total | restarts      | Idle — last run smoke f_cpu . 91200 ok       |
| envoy     | <ver>   | <r>/<t>     | <n>           | [Real testbed . dev host]                    |
| svc       | <tag>   | <r>/<t>     | <n>           +----------------------------------------------+
| postgres  | <ver>   | <r>/<t>     | <n>           | Last 5 runs (failed included)                |
+---------------------------------------------------+ run | scenario | status | start (runner wall) |
| Milestones (newest Status log row, else §2)       |                                              |
| M2.1 done [UNIT + K8S-dev] . M2.3a done (known limitation) [SIM] . M3 in progress . M12 ...      |
+--------------------------------------------------------------------------------------------------+
| Repository: main @ bb97b15 "docs: …" . clean . origin/main (last fetch) . Evidence counts by level |
+--------------------------------------------------------------------------------------------------+
```

**Experiments** (`g e`) — list, then detail in a tab.

```text
| id          | title / description          | kind      | status   | seeds        | arms x scen. | runs d/p/f | freeze   | evidence |
| smoke       | P-M2.1 kind functional smoke | smoke     | complete | 91200        | 1 x 2        | 2/2/7      | —        | [dev host]|
| b0-realism  | PREREG-B0 — Gate B0 … DRAFT  | realism   | draft    | 90000–90009… | —            | 0/—/0      | <draft>  | [Record] |
| sim-gb5     | PREREG5 …                    | confirm.  | complete | 72000–72029  | 18 x 18      | 9720/9720/0| <sha>    | [Simulator]|
| sim-gate4   | PREREG4 …                    | confirm.  | complete | 60000–60015  | 10 x 9       | …          | …        | [Simulator]|
| sim-gate3   | PREREG3 …                    | confirm.  | complete | 50000–50015  | 22 x 9       | …          | …        | [Simulator]|
| planned: Gate C0 (M5.1–M5.3) . M8 picker runs . M10 prereg . M11 confirmatory   [planned]        |

Detail tab:  [Prereg (rendered, SHA-256 1599…)] [FREEZE table: artefact | sha256 | matches now]
             [Plan grid scenario x arm: icon + text + count] [Run attempts incl. failed] [Deviations]
```

**Run monitor** (`g r`) — one run; the demo screen.

```text
+-- Fault strip ----------------------------------------------------------------------------------+
| F-CPU pod#0  scheduled [20 s, 40 s) ramp 300 ms (scenario s) | ack +9.8 ms / +40.8 ms (runner mono)|
| faultd log: start . ramp_step . ramp_step . stop  (pod clock, opaque)                            |
+-- p99 per class, 1 s bins (small multiples, shared crosshair; SLO thin grey line) ---------------+
| read   ____/\__________   list  ___/\____   search ____/\/\___   export ___/\___     [table]     |
| warm-up | measured window [10 s, 70 s)  (loadgen clock)                                          |
+-- Share pod x class, last 5 s window (fair share 1/5 = 0.200 in header) ------------------------+
| pod      | read  | list  | search | export | unknown |     (deviation > 50 % marked with an icon) |
+-- Picker events ---------------------------------------------------------------------------------+
| planned — picker audit events arrive with M7.4 (chain …); controls disabled                      |
+--------------------------------------------------------------------------------------------------+
  live: run_state / fault via SSE; stale banner after 3 s without events; [Paused] toggle
```

**Results** (`g r` from an experiment, or the Results section) — "is arm X better than arm Y here, and how sure?"

```text
| Evidence (left)                                  | Verdict (right)                                      |
| sim-gb5 [Simulator] seeds 72000–72029, n = 30   | H1 passed (7 of 7 >= 6 needed)                       |
| scenario v | hypothesis v                        |                                                      |
| scenario | arm | comparator | % change | 95 % CI | wins/n | p (Holm) | verdict                     |
| cell4u   | c3cg2_pg | c3cg_v1 | -48.6 | [-53.1, -43.5] | 30/30 | 2.1e-14 | better (interval below 0) |
| forest plot of the same rows (0 line)                                       [table view]        |
| Worst-case regret: arm | value | 95 % bootstrap CI | worst scenario                               |
| Secondary metrics (stored CSV) . R2 flags . decision flags D1–D3, K1, K2 (PREREG5 §7, verbatim)    |
| b0-realism: [lock] Results are sealed until all N runs finish (k remaining: unknown — reason)      |
```

**Picker inspector** (`g p`) — planned until M7.4.

```text
+-- Picker inspector ----------------------------------------------- [planned] ------------------+
| Will show: mode, scope, gateway; cells (W, mu, lb, ub, state, since, last receipt age);        |
| guards; probe budget; transitions; fail-open by reason; receipt rejects; cap releases;         |
| share estimates with age; exchange age; class-table hash — report §8 metric names + units.     |
| Built by M7.4 "Decision log, audit log, /v1/state, /v1/decisions, Prometheus metrics"          |
| Prerequisites: M7.2 todo -> M7.1 todo -> M6.5 todo, M5.1 todo -> …                             |
| [gateway v] (disabled, tooltip "arrives with M7.4")  — no numbers, no sample rows, no skeletons |
+------------------------------------------------------------------------------------------------+
```

**Testbed** (`g t`)

```text
| Nodes | GatewayClass | Gateways (conditions, observedGeneration) | HTTPRoutes (class, path, SLO, backend) |
| Pods: name | node | phase | ready | restarts | image + digest | app                [Real testbed . dev host]|
| Pinned versions (deploy/VERSIONS.md tables)                                              [Record] |
| Records (deploy/TESTBED.md sections: title, lines, markdown)                             [Record] |
| Arms available — planned (deploy/arms/, M4.1)                                                      |
| Noise calibration — not measured: needs A/A runs on a measurement host (D-042); AT-R03 v2 first.   |
|   AT-R03 / AT-R04 rows and M2.3a Status log rows (SIM estimator validation), verbatim             |
```

**Audit** (`g a`) — append-only timeline, newest first.

```text
| time (as recorded) | type        | subject | details (verbatim)                 | source            |
| 2026-12-06         | decision    | D-046   | Console design language …          | progress-tracker.md:262 |
| 2026-12-05T15:26Z  | run_attempt | smoke … | ok                                 | raw/state.jsonl:9 |
| 2026-12-05T15:26Z  | fault       | F-CPU   | ack start (runner wall)            | run.json          |
| filters: type v . since . run      picker events (exclusion, recovery, cap_release, mode_change): planned (M7.4) |
```

## 6. Components

Every component implements all eight states. Shared definitions (ui-context §6 and Amendment UI-A1):

| State | Trigger | Display |
|---|---|---|
| loading | request in flight > 300 ms | skeleton rows of the final height; no layout shift |
| empty | valid response, zero rows | one sentence on why, plus a CopyCommand with the CLI that creates data |
| stale | age > 2× the source's period | amber `--warn` icon + "stale, 14 s old" beside the value |
| partial | some sources missing | rows shown; missing cells `—` with the reason in a tooltip |
| error | API error | message, request id, Retry |
| disconnected | SSE closed | banner, backoff retry, last data kept and marked stale |
| sealed | pre-registered/confirmatory set incomplete | lock icon, SVG hatch, "k of N runs remaining" (or "unknown — reason") |
| planned | the source does not exist yet (D-045) | title, one sentence on what will appear (catalog names + units), building milestone and prerequisite chain with statuses; controls disabled (`aria-disabled`, tooltip names the milestone); no numbers, no sample rows, no skeletons |

| Component | Anatomy | State notes (beyond the shared table) | Keyboard | Accessibility |
|---|---|---|---|---|
| AppShell | top bar, left rail, tab strip, main, inspector, event console | disconnected banner sits under the top bar, never covers content | `g` + key jumps; `?` shortcut sheet; Esc closes overlays | landmarks `banner`, `navigation`, `main`, `complementary`; skip link |
| LeftRail tree | seven sections; experiment → run set → run tree | loading: skeleton tree rows; planned items carry a `planned` badge | ↑ ↓ move, → expand, ← collapse, Enter open, Home/End | `role="tree"`, `aria-expanded`, `aria-current="page"` |
| TopBar | wordmark, breadcrumbs, EG chip, mode badge, freshness, ⌘K, theme | mode badge is `planned (M7.4)` until the picker exists | Tab order left → right | breadcrumbs in `nav aria-label="Breadcrumb"` |
| TabStrip | tabs (≤ 8), close buttons | a 9th open replaces the least recently used, with a polite announcement | `[` `]` switch; Ctrl+W closes the focused tab | `role="tablist"`, roving tabindex |
| InspectorDrawer | header (object id + copy), KeyValueList of provenance, raw source link | partial: missing provenance fields `—` with reason | `.` toggles; Esc closes; focus trapped | `role="dialog"` (non-modal region when pinned), labelled by its header |
| EventConsole | toolbar (pause, filter, clear view), append-only list | disconnected: banner inside the drawer; paused: "Paused — n new" | `` ` `` toggles; Space pause; `/` filter | `role="log"`, `aria-live="polite"` for run_state only |
| DataTable | sticky header, filter row, rows, pager (> 50), density toggle, Copy as CSV | partial cells `—` + tooltip; empty: sentence + CopyCommand | ↑ ↓ rows; Enter opens the inspector; `/` filter | `<table>` semantics, `aria-sort`, numeric cells right-aligned monospace |
| ProvenanceChip | `source · run · age` | stale age turns `--warn` with the word "stale" | Enter opens the inspector | text, not colour, carries the age |
| EvidencePill | Simulator (dashed outline) · Real testbed (solid) · Real testbed · dev host (solid, D-042) · Record (neutral) | — | focusable only when it has a tooltip | exact level in the tooltip; shape + text, not colour alone |
| FreshnessIndicator | icon + "3 s ago" | stale at 2× period; disconnected shows the last time | — | `aria-live` off (avoids chatter) |
| StateView family | Loading, Empty, Stale, Partial, Error, Disconnected, Sealed, Planned | the eight states above | Retry is a button; CopyCommand copies | each view has a heading and plain-language text |
| GateRail | checks list: icon, gate id, status word, one-line reason, evidence link | blocked shows the record id (e.g. D-042) and its quote | ↑ ↓; Enter expands evidence | `role="list"`; status in text |
| CellMatrix | pods × classes; glyph FULL ●, STAGE ◐, EXCLUDED ○ + text | planned until M7.4; cells without receipts `—` "no evidence" | arrow keys move cell focus | grid role; glyph + word, never colour alone |
| FaultTimelineStrip | lanes per fault: scheduled window (scenario s), runner acks, faultd events (opaque) | clocks are labelled per mark; nothing is converted across clocks | ← → between marks | each mark has a text label and a table view |
| LinePlot / ForestPlot / HeatTable | Observable Plot wrappers + table toggle | p99 bins with n < 100 carry "p99 = max (n < 100)" | Tab to the table toggle; crosshair follows focus | table equivalent always available; direct labels |
| CopyCommand | monospace command + copy button | — | Enter copies | announces "copied" politely |
| CommandPalette | input, results (sections, experiments, runs, pods, classes), actions navigate/copy only | planned targets listed with a `planned` badge | ⌘K / Ctrl+K opens; ↑ ↓; Enter | Radix dialog; `aria-activedescendant` |
| KeyValueList | label / value rows, units in labels | unknown values `—` + reason | — | `<dl>` semantics |
| Badge | icon + word (ok, warn, serious, critical, planned, sealed) | — | — | word always present |
| Tooltip | Radix tooltip, 400 ms delay | — | shows on focus | `aria-describedby`; never the only place for required information |

## 7. Motion

120 ms opacity on overlays only (drawers, palette, tooltips, menus). `prefers-reduced-motion: reduce` → no
transition at all. Live updates append rows in place without moving the scroll position or resizing panels; numbers
replace without animation; no auto-scroll while the user has scrolled up in the event console.

## 8. Wordmark

"GrayBench" in IBM Plex Mono 500 next to an original 2 × 2 grid glyph whose one grey cell stands for the slow
pod-class cell: `docs/design/brand/glyph.svg` (16 × 16) and `docs/design/brand/wordmark.svg`. Cells use
`currentColor` (follows the theme) and one fixed grey `#8A8F97`. No third-party marks anywhere.

## 9. Dependencies (approved by D-046; exact versions pinned when added and recorded in `deploy/VERSIONS.md`)

Web (added in P-M12.2, task C2), each against "minimal dependencies" (code-standards §1):

| Package | Why it is needed |
|---|---|
| react, react-dom | the frozen UI stack (ui-context §10) |
| vite, @vitejs/plugin-react | the frozen build tool and its React plugin |
| typescript | TypeScript strict, no `any` (code-standards §11) |
| @tanstack/react-table | the frozen table engine (sorting, filtering, pagination without our own grid code) |
| @observablehq/plot | the single chart library (ui-context §8) |
| @tanstack/react-query | caching, retries with backoff and stale tracking of API reads, instead of hand-written fetch state |
| @tanstack/react-router | typed routes and search params for tabs and breadcrumbs |
| Radix primitives: dialog, dropdown-menu, tabs, tooltip, popover, scroll-area | accessible focus management and keyboard behaviour we would otherwise re-implement |
| @primer/octicons-react | one 16 px outline icon set, MIT (never the GitHub mark) |
| @fontsource/ibm-plex-sans, @fontsource/ibm-plex-mono | self-hosted OFL fonts, no font CDN |
| openapi-typescript, openapi-fetch | the generated, typed client from `console/api/openapi.json` (drift fails `make check`) |
| vitest, @testing-library/react, jsdom | component tests on real fixtures |
| playwright, @axe-core/playwright | smoke test and WCAG checks (0 serious/critical) |
| eslint (typescript-eslint, react-hooks, jsx-a11y), prettier | lint (no `any`, hooks rules, a11y rules) and formatting checks in `make check` |
| Node.js (current Active LTS, pinned with SHA-256 like the other tools) | runs the web toolchain |

Console API (task C1): Python extra `console` — fastapi (read-only HTTP API with typed models and OpenAPI), uvicorn
(local ASGI server), pydantic (response models), httpx (FastAPI's test client only). Pins in `pyproject.toml` and
`deploy/VERSIONS.md`.

## 10. Real now vs planned (the contract task C2 implements)

Built from the repository on 2026-12-06 (HEAD `bb97b15` before this task's API commits). "Real" means the panel reads an
existing record or run file through the endpoint named; "planned" means the source does not exist yet and the panel
shows the `planned` state (D-045). Raw run data (`experiments/*/raw/**` except `manifest.json`) is git-ignored: on a
fresh clone the run panels answer "unavailable" with the reason instead.

| Screen | Panel | Data source | Evidence (pill) | Endpoint | Now | Building milestone (if planned) |
|---|---|---|---|---|---|---|
| Overview | Gate rail G-A, G-B0, G-C0, G-P, G-B2 | `progress-tracker.md` §4 (verbatim), Status log, §2, D-042 | Record (`SRC`) | `GET /v1/overview` `gates` | real | — |
| Overview | Milestones | tracker Status log (newest row per task), else §2 cell | Record (`SRC`) | `GET /v1/overview` `milestones` | real | — |
| Overview | Gate A interviews | `experiments/gate-a/tally.py` over `notes/` (never `private/`): 0 of 8 | Record (`SRC`) | `GET /v1/overview` `gate_a` | real | — |
| Overview | Repository | read-only git: branch, HEAD, dirty, origin/main as of the last fetch | Record (`SRC`) | `GET /v1/overview` `repo` | real | — |
| Overview | Hosts | D-042 (development host); measurement host: none declared | Record (`SRC`) | `GET /v1/overview` `hosts` | real | — |
| Overview | Testbed health | live `kubectl get -o json`, context `kind-graybench` | Real testbed · dev host (`K8S-dev`) | `GET /v1/testbed` `live` | real (unavailable + reason when the cluster is down) | — |
| Overview | Current run / Idle + last run | newest `run.json` with status running, else the last run | `K8S-dev` | `GET /v1/runs/current` | real | — |
| Overview | Last 5 runs (failed included) | `experiments/*/raw/state.jsonl` + `run.json` | `K8S-dev` | `GET /v1/overview` `latest_runs` | real | — |
| Overview | Evidence summary | evidence levels of the milestones and experiments | Record (`SRC`) | `GET /v1/overview` `evidence_counts` | real | — |
| Experiments | List: `smoke` | `experiments/smoke/experiment.yaml`, `raw/state.jsonl`, `raw/manifest.json` | `K8S-dev` | `GET /v1/experiments` | real | — |
| Experiments | List: `b0-realism` | `prereg.md` (DRAFT), `B0-CONFIG.json`, `FREEZE-B0-DRAFT.json`; 0 runs; needs a measurement host (D-042) | Record (`SRC`) | `GET /v1/experiments` | real | — |
| Experiments | List: `sim-gb5`, `sim-gate4`, `sim-gate3` | `sim/gb5/`, `sim/frozen/results4/`, `sim/frozen/results3/` (frozen evidence) | Simulator (`SIM`) | `GET /v1/experiments` | real | — |
| Experiments | List: Gate C0, M8 picker runs, M10 prereg, M11 confirmatory | no experiment folder yet | — | `GET /v1/experiments` `planned` | planned | M5.1–M5.3; M8.1–M8.6; M10.1–M10.2; M11.1–M11.3 |
| Experiments | Detail: prereg + SHA-256 | b0 `prereg.md`; `PREREG5.md`; `PREREG4.md`; `PREREG3.md` + addendum; smoke has none (kind smoke) | Record / `SIM` | `GET /v1/experiments/{id}` | real | — |
| Experiments | Detail: FREEZE table (re-checked now) | `FREEZE-B0-DRAFT.json` (draft stamp), `FREEZE5_MANIFEST.json`, `PREREG4_STAMP.json`, `FREEZE3_MANIFEST.json` | Record | `GET /v1/experiments/{id}` | real | — |
| Experiments | Detail: plan grid | smoke: plan × `state.jsonl`; sims: `conf.csv`, `test4_by_seed.csv`, `test3_by_seed.csv` counts | `K8S-dev` / `SIM` | `GET /v1/experiments/{id}` | real; b0: planned (no `experiment.yaml`) | b0: M2.3 (P-M2.3b) |
| Experiments | Detail: run attempts (failed included) | `state.jsonl` + `run.json` (local paths redacted) | `K8S-dev` | `GET /v1/experiments/{id}` | real | — |
| Experiments | Detail: deviations | b0 prereg §10; doc 16 §2 X1–X12 (PREREG5 programme); none recorded for PREREG3/4 | Record | `GET /v1/experiments/{id}` | real | — |
| Experiments | Seed registry | `experiments/SEED_REGISTRY.md` rows + usage notes; next free block | Record (`SRC`) | `GET /v1/seeds` | real | — |
| Results | sim-gb5 | `gate5_eval.json`: H1, H2, H5, H7 effect rows; H3/H4 regret separation; H6 safety; worst-case regret with bootstrap CI; R2 and decision flags; `conf_secondary.csv` | Simulator (`SIM`) | `GET /v1/experiments/sim-gb5/results` | real (complete, unsealed) | — |
| Results | sim-gate4 / sim-gate3 | `gate4_eval.json` / `gate3_eval.json` stored regret tables; `secondary_means.csv` | Simulator (`SIM`) | `GET /v1/experiments/{id}/results` | real | — |
| Results | smoke per-class p50/p99 | `raw/<run>/summary.json`, SHA-256 checked against `raw/manifest.json` | `K8S-dev` (not a measured result) | `GET /v1/experiments/smoke/results` | real | — |
| Results | b0-realism | no runs | — | `GET /v1/experiments/b0-realism/results` | sealed (k unknown + reason) | M2.3 (P-M2.3b/c; needs a measurement host, D-042) |
| Results | C0, M8, M10, M11 results | none | — | `GET /v1/experiments` `planned` | planned | M5.x; M8.x; M10.x; M11.x |
| Run monitor | p99/p50 per class per 1/5/10 s bin with n (completed runs) | `requests.jsonl.gz` (SHA-checked), `loadgen_summary.json` phases | `K8S-dev` | `GET /v1/runs/{run_id}/series` | real | — |
| Run monitor | Share pod × class per 5 s window, fair share | `requests.jsonl.gz` | `K8S-dev` | `GET /v1/runs/{run_id}/share` | real | — |
| Run monitor | Fault strip | `experiment.yaml` windows ("scheduled", scenario s), `run.json` `fault_alignment` (runner mono), `faults-*.jsonl` (pod clock, opaque) | `K8S-dev` | `GET /v1/runs/{run_id}/series` `faults` | real | — |
| Run monitor | Live run_state / fault events | `run.json`, `state.jsonl` changes; `.graybench-data/<run_id>/faults-*.jsonl` | `K8S-dev` | `SSE /v1/stream/run` | real (no run in progress now) | — |
| Run monitor | Live per-second bins and live share | loadgen `--live-bins` (not built) | — | SSE `bin`, `share` | planned | M12.5 (console polish; D-045 (5)) |
| Run monitor | Picker events | picker audit log (not built) | — | SSE `picker_transition` | planned | M7.4 |
| Picker | Mode, scope, cells, guards, probe budget, transitions, fail-open, receipt rejects, cap releases, share estimates, exchange age, class-table hash | picker `/v1/state` + report §8 catalog (not built) | — | `GET /v1/picker/state` | planned | M7.4 (chain from tracker §2 "Depends on") |
| Testbed | Topology: nodes, GatewayClass, Gateways, HTTPRoutes, pods, deployments, services, EndpointSlices | live `kubectl get -o json` (allow-listed kinds and namespaces) | `K8S-dev` | `GET /v1/testbed` `live` | real | — |
| Testbed | Route classes: path, SLO | `deploy/classes.yaml` (table hash) | Record (`SRC`) | `GET /v1/testbed` `classes` | real | — |
| Testbed | Pinned versions | `deploy/VERSIONS.md` tables | Record (`SRC`) | `GET /v1/testbed` `versions` | real | — |
| Testbed | Records | `deploy/TESTBED.md` sections | Record (levels inside the text) | `GET /v1/testbed` `records` | real | — |
| Testbed | Arms available | `deploy/arms/` (not created; D-030) | — | `GET /v1/testbed` `arms` | planned | M4.1 |
| Testbed | Noise calibration | A/A receipts on a measurement host (none) | not measured | `GET /v1/testbed/noise` | not measured; AT-R03/AT-R04 rows and M2.3a Status log rows (SIM estimator validation) verbatim | M2.3 (P-M2.3b: AT-R03 v2 first) |
| Top bar | EG version chip | `deploy/VERSIONS.md` pin + live controller image | Record + `K8S-dev` | `GET /v1/testbed` | real | — |
| Top bar | Picker mode badge | picker mode (not built) | — | `GET /v1/picker/state` | planned | M7.2 / M7.4 |
| Top bar | Freshness | `generated_at` + `sources[].observed_at` of every response | — | every endpoint | real | — |
| Audit | Decisions D-/R- (verbatim) | tracker §8 and decision-log continuation | Record (`SRC`) | `GET /v1/audit?type=decision` | real | — |
| Audit | Status log rows | tracker Status log | Record (`SRC`) | `GET /v1/audit?type=status` | real | — |
| Audit | Run attempts, start/end/failure | `state.jsonl` + `run.json` | `K8S-dev` | `GET /v1/audit?type=run_attempt` | real | — |
| Audit | Faults injected (completed runs) | `run.json` `fault_alignment` acks (runner wall) | `K8S-dev` | `GET /v1/audit?type=fault` | real | — |
| Audit | Freeze events | `written` fields of FREEZE-B0-DRAFT, PREREG5_STAMP, FREEZE5, FREEZE3, PREREG4_STAMP | Record / `SIM` | `GET /v1/audit?type=freeze` | real | — |
| Audit | Acceptance tests | tracker Appendix AT (verbatim) | Record (`SRC`) | `GET /v1/acceptance` | real | — |
| Audit | Picker events: exclusion, recovery, cap_release, mode_change | picker audit log (not built) | — | `GET /v1/audit` (types listed as planned) | planned | M7.4 (mode changes M7.2) |

**Addendum 2026-12-06 (task C2, Phase 1; supervisor's C1 review; this document stays FINAL).** Notes to rows of the
table above; the rows themselves stay as written.
- Row "Results | sim-gb5": the endpoint also serves **H8** ("reported": `c3cg2_sh` vs `c3cg2_pg` per scenario, Holm)
  and **H9** ("component retention": each ablation arm vs `c3cg2_pg`), which `sim/gb5/PREREG5.md` §6 pre-registers
  (lines 83–86). Every `H<n> (kind):` line of the prereg is served with its label, kind and line reference; H8 effect
  rows carry the same fields as H1–H7; H9 adds `retention[]` (per ablation: significantly worse / better without,
  retained with evidence, worst-case regret) exactly as stored in `gate5_eval.json`. Nothing pre-registered is omitted.
- Row "Overview | Gate rail": the rail serves the **seven** gates of brief §G1 in its order — G-A, G-B0, G-C0,
  Enforce, G-P, PREREG-R, G-B2 — each with timing, pass rule and consequence quoted verbatim with line references
  (tracker §2/§4 for the five; R-009, R-012 and acceptance matrix §8 for Enforce; 00 §5, final package 02 §3, tracker
  M10 and the action plan for PREREG-R), a short `reason` beside the status, and prerequisite test rows (Enforce).
- New: `GET /` returns a JSON index (name, HEAD commit, links to `/docs`, `/openapi.json`, `/v1/overview`, and the web
  console URLs) instead of 404.

## Appendix A — contrast table (WCAG 2.2; `python3 -I tools/design/contrast.py`, 2026-12-06)

| Theme | Foreground | Background | Ratio | Role | Required | Result |
|---|---|---|---:|---|---:|---|
| light | `--text-1` | `--bg` | 16.25:1 | text | 4.5:1 | PASS |
| light | `--text-1` | `--surface` | 17.59:1 | text | 4.5:1 | PASS |
| light | `--text-1` | `--surface-2` | 15.26:1 | text | 4.5:1 | PASS |
| light | `--text-2` | `--bg` | 6.51:1 | text | 4.5:1 | PASS |
| light | `--text-2` | `--surface` | 7.05:1 | text | 4.5:1 | PASS |
| light | `--text-2` | `--surface-2` | 6.11:1 | text | 4.5:1 | PASS |
| light | `--text-3` | `--bg` | 5.25:1 | text | 4.5:1 | PASS |
| light | `--text-3` | `--surface` | 5.68:1 | text | 4.5:1 | PASS |
| light | `--text-3` | `--surface-2` | 4.93:1 | text | 4.5:1 | PASS |
| light | `--accent` | `--bg` | 5.73:1 | text | 4.5:1 | PASS |
| light | `--accent` | `--surface` | 6.20:1 | text | 4.5:1 | PASS |
| light | `--accent` | `--surface-2` | 5.38:1 | text | 4.5:1 | PASS |
| light | `--ok` | `--bg` | 4.94:1 | text | 4.5:1 | PASS |
| light | `--ok` | `--surface` | 5.35:1 | text | 4.5:1 | PASS |
| light | `--ok` | `--surface-2` | 4.64:1 | text | 4.5:1 | PASS |
| light | `--warn` | `--bg` | 5.12:1 | text | 4.5:1 | PASS |
| light | `--warn` | `--surface` | 5.54:1 | text | 4.5:1 | PASS |
| light | `--warn` | `--surface-2` | 4.81:1 | text | 4.5:1 | PASS |
| light | `--serious` | `--bg` | 5.06:1 | text | 4.5:1 | PASS |
| light | `--serious` | `--surface` | 5.48:1 | text | 4.5:1 | PASS |
| light | `--serious` | `--surface-2` | 4.76:1 | text | 4.5:1 | PASS |
| light | `--critical` | `--bg` | 5.45:1 | text | 4.5:1 | PASS |
| light | `--critical` | `--surface` | 5.90:1 | text | 4.5:1 | PASS |
| light | `--critical` | `--surface-2` | 5.12:1 | text | 4.5:1 | PASS |
| light | `--border-control` | `--bg` | 3.28:1 | ui_boundary | 3.0:1 | PASS |
| light | `--border-control` | `--surface` | 3.55:1 | ui_boundary | 3.0:1 | PASS |
| light | `--border-control` | `--surface-2` | 3.08:1 | ui_boundary | 3.0:1 | PASS |
| light | `--accent` | `--bg` | 5.73:1 | ui_boundary | 3.0:1 | PASS |
| light | `--accent` | `--surface` | 6.20:1 | ui_boundary | 3.0:1 | PASS |
| light | `--accent` | `--surface-2` | 5.38:1 | ui_boundary | 3.0:1 | PASS |
| light | `--border` | `--bg` | 1.25:1 | decorative | — | reported (decorative) |
| light | `--border` | `--surface` | 1.35:1 | decorative | — | reported (decorative) |
| light | `--border` | `--surface-2` | 1.17:1 | decorative | — | reported (decorative) |
| dark | `--text-1` | `--bg` | 15.53:1 | text | 4.5:1 | PASS |
| dark | `--text-1` | `--surface` | 14.51:1 | text | 4.5:1 | PASS |
| dark | `--text-1` | `--surface-2` | 13.34:1 | text | 4.5:1 | PASS |
| dark | `--text-2` | `--bg` | 7.88:1 | text | 4.5:1 | PASS |
| dark | `--text-2` | `--surface` | 7.37:1 | text | 4.5:1 | PASS |
| dark | `--text-2` | `--surface-2` | 6.77:1 | text | 4.5:1 | PASS |
| dark | `--text-3` | `--bg` | 5.85:1 | text | 4.5:1 | PASS |
| dark | `--text-3` | `--surface` | 5.47:1 | text | 4.5:1 | PASS |
| dark | `--text-3` | `--surface-2` | 5.03:1 | text | 4.5:1 | PASS |
| dark | `--accent` | `--bg` | 7.36:1 | text | 4.5:1 | PASS |
| dark | `--accent` | `--surface` | 6.88:1 | text | 4.5:1 | PASS |
| dark | `--accent` | `--surface-2` | 6.33:1 | text | 4.5:1 | PASS |
| dark | `--ok` | `--bg` | 7.69:1 | text | 4.5:1 | PASS |
| dark | `--ok` | `--surface` | 7.19:1 | text | 4.5:1 | PASS |
| dark | `--ok` | `--surface-2` | 6.61:1 | text | 4.5:1 | PASS |
| dark | `--warn` | `--bg` | 8.56:1 | text | 4.5:1 | PASS |
| dark | `--warn` | `--surface` | 8.00:1 | text | 4.5:1 | PASS |
| dark | `--warn` | `--surface-2` | 7.35:1 | text | 4.5:1 | PASS |
| dark | `--serious` | `--bg` | 7.58:1 | text | 4.5:1 | PASS |
| dark | `--serious` | `--surface` | 7.08:1 | text | 4.5:1 | PASS |
| dark | `--serious` | `--surface-2` | 6.51:1 | text | 4.5:1 | PASS |
| dark | `--critical` | `--bg` | 6.77:1 | text | 4.5:1 | PASS |
| dark | `--critical` | `--surface` | 6.32:1 | text | 4.5:1 | PASS |
| dark | `--critical` | `--surface-2` | 5.81:1 | text | 4.5:1 | PASS |
| dark | `--border-control` | `--bg` | 3.82:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--border-control` | `--surface` | 3.57:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--border-control` | `--surface-2` | 3.28:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--accent` | `--bg` | 7.36:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--accent` | `--surface` | 6.88:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--accent` | `--surface-2` | 6.33:1 | ui_boundary | 3.0:1 | PASS |
| dark | `--border` | `--bg` | 1.38:1 | decorative | — | reported (decorative) |
| dark | `--border` | `--surface` | 1.29:1 | decorative | — | reported (decorative) |
| dark | `--border` | `--surface-2` | 1.18:1 | decorative | — | reported (decorative) |

Chart series colours (frozen, ui-context.md §3) — reported, not gated:

| Theme | Colour | Background | Ratio |
|---|---|---|---:|
| light | `#257de0` | `--bg` | 3.81:1 |
| light | `#257de0` | `--surface` | 4.13:1 |
| light | `#f47230` | `--bg` | 2.66:1 |
| light | `#f47230` | `--surface` | 2.88:1 |
| light | `#00b894` | `--bg` | 2.34:1 |
| light | `#00b894` | `--surface` | 2.54:1 |
| light | `#f2a600` | `--bg` | 1.90:1 |
| light | `#f2a600` | `--surface` | 2.05:1 |
| light | `#ee7fac` | `--bg` | 2.35:1 |
| light | `#ee7fac` | `--surface` | 2.54:1 |
| dark | `#338ced` | `--bg` | 5.54:1 |
| dark | `#338ced` | `--surface` | 5.18:1 |
| dark | `#e76624` | `--bg` | 5.73:1 |
| dark | `#e76624` | `--surface` | 5.36:1 |
| dark | `#00a888` | `--bg` | 6.31:1 |
| dark | `#00a888` | `--surface` | 5.89:1 |
| dark | `#d28e05` | `--bg` | 6.90:1 |
| dark | `#d28e05` | `--surface` | 6.45:1 |
| dark | `#e24d8b` | `--bg` | 5.14:1 |
| dark | `#e24d8b` | `--surface` | 4.80:1 |

gated pairs: 60; failed: 0; reported only: 6 decorative + 20 chart

## Dated note 2026-12-10 — superseded for the console by Switchyard (D-067)

The user chose the Switchyard direction (`docs/design/EXPLORATIONS.md`) for the production console in C3 stage 2
(D-067; `ui-context.md` Amendment 2026-12-10-UI-A3). The colour, typography, density and layout values of this document
("Instrument", D-046) no longer apply to `console/web`; `docs/design/tokens.json` now holds the Switchyard values
(contrast gate unchanged). This document stays as written, as the record of D-046.
