// Replay of a recorded run (pure functions over the fixture; no clock, no I/O). Ported from the
// stage-1 exploration's shared replay core (docs/design/explorations/2026-12-08/shared/replay-core.js).
// Every value comes from the fixture; nothing is invented, sampled or interpolated. A request's place
// on the map is the share of its own recorded latency that has passed (send and answer times are the
// only times recorded), never a network position.
import type { RecordedRun } from "./fixtures";
import { US_PER_MS, US_PER_S } from "./constants";

export const SPEEDS = [0.25, 0.5, 1, 2, 4] as const;
/** Opening position: the first send after the warm-up with at least this many requests in flight. */
export const OPENING_IN_FLIGHT = 3;
/** Requests listed in "Sent just before this moment". */
export const RECENT_COUNT = 10;
/** Upper bound of a replay frame step (s), so a stalled tab does not jump. */
export const MAX_FRAME_S = 0.1;

export interface ReplayIndex {
  run: RecordedRun;
  n: number;
  maxLatencyUs: number;
}

export interface RequestView {
  index: number;
  lid: string;
  classIndex: number;
  className: string;
  sloMs: number;
  gatewayIndex: number;
  gatewayId: string;
  gatewayPod: string;
  podIndex: number;
  podName: string | null;
  podNode: string | null;
  sentS: number;
  latencyMs: number | null;
  doneS: number | null;
  status: number;
}

export function indexRun(run: RecordedRun): ReplayIndex {
  const lat = run.requests.columns.latency_us;
  let max = 0;
  for (const v of lat) if (v > max) max = v;
  return { run, n: lat.length, maxLatencyUs: max };
}

export function clamp(value: number, lo: number, hi: number): number {
  return Number.isFinite(value) ? Math.min(hi, Math.max(lo, value)) : lo;
}

/** First index with t_send_us >= x (requests are ordered by send time). */
export function lowerBound(ix: ReplayIndex, x: number): number {
  const t = ix.run.requests.columns.t_send_us;
  let lo = 0;
  let hi = ix.n;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((t[mid] ?? Infinity) < x) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

function col(values: readonly number[], i: number): number {
  return values[i] ?? -1;
}

/** Requests in flight at t seconds: sent at or before t and not yet answered. */
export function inFlight(ix: ReplayIndex, t: number): number[] {
  const c = ix.run.requests.columns;
  const tu = t * US_PER_S;
  const out: number[] = [];
  const end = lowerBound(ix, tu + 1);
  for (let i = lowerBound(ix, tu - ix.maxLatencyUs); i < end; i++) {
    const lat = col(c.latency_us, i);
    if (lat >= 0 && col(c.t_send_us, i) + lat > tu) out.push(i);
  }
  return out;
}

/** Requests answered in (a, b] seconds. */
export function answered(ix: ReplayIndex, a: number, b: number): number[] {
  const c = ix.run.requests.columns;
  const out: number[] = [];
  const end = lowerBound(ix, b * US_PER_S + 1);
  for (let i = lowerBound(ix, a * US_PER_S - ix.maxLatencyUs); i < end; i++) {
    const lat = col(c.latency_us, i);
    if (lat < 0) continue;
    const done = col(c.t_send_us, i) + lat;
    if (done > a * US_PER_S && done <= b * US_PER_S) out.push(i);
  }
  return out;
}

/** The k most recently sent requests at or before t, newest first. */
export function recent(ix: ReplayIndex, t: number, k: number): number[] {
  const out: number[] = [];
  for (let i = lowerBound(ix, t * US_PER_S + 1) - 1; i >= 0 && out.length < k; i--) out.push(i);
  return out;
}

export function request(ix: ReplayIndex, i: number): RequestView {
  const { run } = ix;
  const c = run.requests.columns;
  const classIndex = col(c.class, i);
  const podIndex = col(c.pod, i);
  const gatewayIndex = col(c.gateway, i);
  const cls = run.classes[classIndex];
  const pod = podIndex >= 0 ? run.pods[podIndex] : undefined;
  const gw = run.gateways[gatewayIndex];
  const latUs = col(c.latency_us, i);
  const sentUs = col(c.t_send_us, i);
  return {
    index: i,
    lid: c.lid[i] ?? "—",
    classIndex,
    className: cls?.name ?? "—",
    sloMs: cls?.slo_ms ?? Number.NaN,
    gatewayIndex,
    gatewayId: gw?.id ?? "—",
    gatewayPod: gw?.pod ?? "—",
    podIndex,
    podName: pod?.name ?? null,
    podNode: pod?.node ?? null,
    sentS: sentUs / US_PER_S,
    latencyMs: latUs >= 0 ? latUs / US_PER_MS : null,
    doneS: latUs >= 0 ? (sentUs + latUs) / US_PER_S : null,
    status: col(c.status, i),
  };
}

/** Share of the request's recorded lifetime elapsed at t (0 at send, 1 at its answer). */
export function progress(ix: ReplayIndex, i: number, t: number): number {
  const c = ix.run.requests.columns;
  const lat = col(c.latency_us, i);
  if (lat <= 0) return 1;
  return clamp((t * US_PER_S - col(c.t_send_us, i)) / lat, 0, 1);
}

/** The whole second k = [k, k+1) that contains t. */
export function second(ix: ReplayIndex, t: number): number {
  return clamp(Math.floor(t), 0, ix.run.run.duration_s - 1);
}

/** The first send after the warm-up with at least OPENING_IN_FLIGHT requests in flight. */
export function openingTime(ix: ReplayIndex): number {
  const w = ix.run.run.measured_window_s[0];
  const t = ix.run.requests.columns.t_send_us;
  for (let i = lowerBound(ix, w * US_PER_S); i < ix.n; i++) {
    const at = col(t, i) / US_PER_S;
    if (inFlight(ix, at).length >= OPENING_IN_FLIGHT) return at;
  }
  return w;
}

/** The most recently sent request still in flight at t (else the most recently sent one). */
export function defaultSelection(ix: ReplayIndex, t: number): number {
  const fl = inFlight(ix, t);
  return fl.at(-1) ?? recent(ix, t, 1)[0] ?? 0;
}

/** Keyboard steps of the replay (s): arrow keys, and with Shift. */
export const STEP_S = 1;
export const SHIFT_STEP_S = 10;
/** Speeds index of 1× (the opening speed). */
export const DEFAULT_SPEED_INDEX = 2;
