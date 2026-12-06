// The one place for numeric constants used by feature code (layout sizes, intervals, limits).
// Feature sources hold no other numeric literals (test/no-numeric-literals.test.ts).

/** Polling periods of the read-only API (ms). Freshness: stale when age > STALE_FACTOR × period. */
export const POLL_MS = {
  overview: 15_000,
  testbed: 5_000, // the API's kubectl TTL is 5 s (console/api/core.py testbed_ttl_s)
  currentRun: 2_000,
  experiments: 30_000,
  records: 60_000,
} as const;

/** ui-context §6: stale when the age exceeds twice the source's update period. */
export const STALE_FACTOR = 2;

/** SSE: heartbeat every 2 s (console/api stream); run monitor stale banner after 3 s (ui-context §5.3). */
export const SSE = {
  heartbeatMs: 2_000,
  staleAfterMs: 3_000,
  backoffStartMs: 1_000,
  backoffMaxMs: 30_000,
  backoffFactor: 2,
  maxEvents: 500,
} as const;

/** ui-context §6: show the loading skeleton only after 300 ms. */
export const LOADING_DELAY_MS = 300;

export const TABS_MAX = 8;
export const PAGE_SIZE = 50;
export const LATEST_RUNS = 5;

/** Layout (px), mirrored from docs/design/tokens.json for script use (CSS reads the variables). */
export const LAYOUT = {
  railBreakpoint: 1280,
  stackBreakpoint: 768,
  rowDense: 28,
  rowComfortable: 36,
  skeletonRows: 3,
  chartHeight: 180,
  chartMarginLeft: 48,
  plannedChainMax: 12,
} as const;

/** Keyboard: the second key of a "g x" chord must follow within this window (ms). */
export const CHORD_MS = 1_200;

/** Shortest SHA shown (Primer-like short hashes). */
export const SHORT_SHA = 7;

/** Heading level of a state view nested in a panel (panel titles are h2). */
export const PANEL_HEADING = 3 as const;
