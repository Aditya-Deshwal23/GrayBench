---
applyTo: "console/web/**"
---
# GrayBench console web rules (condensed from ui-context.md §2, §6, §8 and its amendment; the source wins on any difference)
- Never edit sim/frozen, sim/gb5, sim/audit6, sim/gobench or docs/{final-package,refinement,research,history}.
- Read-only for routing: the console never changes routing, endpoints, faults or modes; operational commands appear as copyable CLI lines.
- Tables first, charts second; every chart has a table view. Every metric shows unit, time window, source and freshness age; only metrics from the refinement report §8 catalog.
- Evidence badge on every result: Simulator or Real testbed (never "production"); simulation results are labelled SIM. Unknown is shown as — with a reason, never 0. Failed and excluded runs are always visible and counted. Confirmatory results stay hidden until the run set is complete. No invented, interpolated or decorative metrics; no mock data outside tests.
- Calm motion: no animated counters, no auto-scrolling tables, no layout shift on live updates.
- Every component implements the states loading (> 300 ms, skeleton rows), empty (sentence on what creates data), stale (age > 2× expected interval: amber icon + age), partial (missing columns — with reason), error (message with request id, retry), disconnected (banner, backoff retry, last data kept as stale) and sealed (confirmatory incomplete).
- Charts allowed: line over time (p99 per class), forest plot, small table-heatmaps. No pie, gauge, radar, 3-D, dual-axis or decorative sparklines. Lines 2 px, markers ≥ 8 px, one y-axis, log scale only when labelled, thin grey reference lines; tooltips on every mark; legend for ≥ 2 series plus direct labels for ≤ 4.
- Tables: sticky header, sortable, filter row, pagination over 50 rows, numeric columns monospace and right-aligned with units in the header.
