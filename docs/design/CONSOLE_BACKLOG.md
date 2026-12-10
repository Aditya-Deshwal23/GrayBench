# Console backlog (paused after task C2, D-047)

Created 2026-12-07 (P-M5.1 Phase 0). The console stays as built and records-driven; this list is worked through only
when the console work resumes at the end of the plan (D-047). Until then console changes only keep `make check` and CI
green. Nothing here is a decision; each item names its source.

## 1. Known limitations of task C2 (HANDOFF 2026-12-06, task C2 entry)

1. On the development Mac, 127.0.0.1:5173 is held by another (non-GrayBench) Vite project; `make console-web` stops with
   a clear message — workaround `WEB_PORT=5175 make console-web` or `make console` (4173).
2. Tabs: the close glyph is mouse-only (a tablist may own only tabs); keyboard users press Delete on the tab.
3. Experiment tree items open the Experiments section (planned until the Experiments screens exist).
4. Picker panels map catalog metrics by name in console code (`console/web/src/features/picker/PickerScreen.tsx`); the
   metric texts are the API's.
5. Fixtures were captured from a dirty working tree (see 2 d).

## 2. Review findings (user review after task C2, recorded 2026-12-07)

| # | Finding | Checked in the repo (2026-12-07) |
|---|---|---|
| a | `SRC` and `UNIT` both map to the pill label "Record" (`console/api/core.py` `_LABELS`), so the Overview evidence summary shows two identical "Record" rows and unit-tested work reads as documentation | yes: `_LABELS["SRC"]` and `_LABELS["UNIT"]` are both `"Record"`; the overview fixture `evidence_counts` has two rows labelled "Record" |
| b | Cells truncated at 1440 px: Last 5 runs status, Testbed health version header, Milestones status text | not re-checked (visual finding from the review) |
| c | Milestones titles show "—" for M12 and M12.0 | yes: in `console/web/test/fixtures/overview/response.json` both have `title: null` (rows that exist only in the Status log, not in tracker §2) |
| d | Fixtures captured from a dirty tree — recapture from a clean tree | yes: every `SOURCE.json` under `console/web/test/fixtures/` and `console/api/tests/fixtures/` has `"dirty": true` |
| e | Deferred screens and M12.5: Experiments, Experiment detail, Results (M12.3); Run monitor, Testbed, Audit (rest of M12.4); polish incl. loadgen `--live-bins` and the SSE `bin`/`share`/`picker_transition` events (M12.5; D-045 (5)) | tracker Status log M12.4 "in progress"; D-045 (5) |

## 3. When the console resumes

Recapture the fixtures from a clean tree first (2 d), so the other fixes are tested against current data.

## 4. Resolved by C3 stage 2 (2026-12-10, D-067)

Rebuilt in Switchyard: 1.2 (tab strip removed), 1.3 (experiment tree removed; Experiments is Coming later), 1.4 (the
Picker page no longer maps catalog metrics), 2a (evidence pills replaced by the plain kind-of-data labels), 2b
(layout redone; checked at 1440 and 390 px), 2c (milestone titles no longer shown), 2e (pages built or shown as
Coming later; no planned state). Still open: 1.1 (port 5173 on the development Mac; `WEB_PORT=…` or `make console`),
2d (the web's `testbed` fixtures are still the 2026-12-06 capture from a dirty tree).
