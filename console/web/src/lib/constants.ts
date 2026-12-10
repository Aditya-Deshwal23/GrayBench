// The one place for numeric constants used by feature code (intervals, limits, layout numbers).
// Feature sources hold no other numeric literals (test/drift.test.mjs; only 0 and 1 are allowed).

/** Polling periods of the console API (ms). Freshness: stale when age > STALE_FACTOR × period. */
export const POLL_MS = {
  testbed: 5_000, // the API's kubectl TTL is 5 s (console/api/core.py testbed_ttl_s)
  preflight: 5_000,
  runs: 5_000,
  activeRun: 1_000, // while a console testbed run is running
} as const;

/** ui-context §6: stale when the age exceeds twice the source's update period. */
export const STALE_FACTOR = 2;

/** ui-context §6: show the loading skeleton only after 300 ms. */
export const LOADING_DELAY_MS = 300;

/** Retries of a failed read, with backoff (ms). */
export const RETRY = { count: 2, startMs: 1_000, factor: 2, maxMs: 30_000 } as const;

export const PAGE_SIZE = 50;
export const SKELETON_ROWS = 3;
/** Console runs listed beside the current one. */
export const RUN_LIST_MAX = 20;
/** Shown in the Overview "latest console run" card and the Results list. */
export const LATEST_RUNS = 5;

/** Keyboard: the second key of a "g x" chord must follow within this window (ms). */
export const CHORD_MS = 1_200;

/** Shortest SHA shown (short hashes). */
export const SHORT_SHA = 7;
/** Characters of a SHA-256 shown in provenance lines. */
export const SHORT_SHA256 = 12;

/** Heading level of a state view nested in a panel (panel titles are h2). */
export const PANEL_HEADING = 3 as const;

/** Number formats: digits after the decimal point. */
export const DIGITS = { ms: 1, msSmall: 2, rate: 2, regret: 3, pct: 1, cores: 3 } as const;
/** Values below this are shown with DIGITS.msSmall decimals. */
export const SMALL_MS = 10;
/** Values at or above this are shown without decimals. */
export const LARGE_MS = 100;

export const MS_PER_S = 1_000;
export const US_PER_MS = 1_000;
export const US_PER_S = 1_000_000;
export const S_PER_MIN = 60;
export const PERCENT = 100;
export const MILLI = 1_000;
/** Two-digit seconds in m:ss clocks. */
export const CLOCK_PAD = 2;
/** Tenths of a second per second (replay clock). */
export const TENTHS_PER_S = 10;
/** Octicon size in feature code (px). */
export const ICON_PX = 16;
/** Columns of the replay's load table (pod, CPU, in flight). */
export const LOAD_TABLE_COLUMNS = 3;
