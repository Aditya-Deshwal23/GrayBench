// The rail-yard track map of the traffic replay (Switchyard, D-067): geometry and canvas drawing.
// Ported from the stage-1 exploration (docs/design/explorations/2026-12-08/switchyard/app.js). The
// map shows the recorded run only: dots are requests in flight, ticks are answers in the last second.
import { answered, inFlight, progress, type ReplayIndex } from "./replay";
import { US_PER_S } from "./constants";

export interface Point {
  x: number;
  y: number;
}

export interface YardLayout {
  w: number;
  h: number;
  lg: Point;
  gateways: Point[];
  pods: Point[];
  paths: Point[][][];
  ladder: number[];
  narrow: boolean;
}

const NARROW_PX = 560;
const POD_INSET = { wide: 176, narrow: 86 };
const LG_X = { wide: 70, narrow: 44 };
const GW_X = { wide: 0.24, narrow: 0.3 };
const GW_Y = [0.3, 0.7];
const POD_TOP = 0.12;
const POD_SPAN = 0.76;
const LADDER = { wide: [0.44, 0.52], narrow: [0.48, 0.56] };
const GW_EXIT = { wide: 52, narrow: 34 };
const POD_GAP = 8;
const CORNER = 12;
const LG_EDGE = { out: 56, bend: 76, gwIn: 56 };
const TICK = { inset: 14, lane: 24, y: 5, w: 2, h: 8, fade: 0.85 };
const DOT_R = 4;
const SELECT_R = 8;
const LINE_W = 2;
export const HIT_RADIUS_PX = 12;

export function layoutYard(w: number, h: number, nGateways: number, nPods: number): YardLayout {
  const narrow = w < NARROW_PX;
  const mode = narrow ? "narrow" : "wide";
  const podX = w - POD_INSET[mode];
  const lg = { x: LG_X[mode], y: h / 2 };
  const gateways = Array.from({ length: nGateways }, (_, i) => ({
    x: w * GW_X[mode],
    y: h * (GW_Y[i] ?? (i + 1) / (nGateways + 1)),
  }));
  const step = nPods > 1 ? POD_SPAN / (nPods - 1) : 0;
  const pods = Array.from({ length: nPods }, (_, i) => ({ x: podX, y: h * (POD_TOP + step * i) }));
  const ladder = LADDER[mode].map((f) => w * f);
  const paths = gateways.map((g, gi) =>
    pods.map((p) => [
      { x: g.x + GW_EXIT[mode], y: g.y },
      { x: ladder[gi] ?? ladder[0] ?? g.x, y: g.y },
      { x: ladder[gi] ?? ladder[0] ?? g.x, y: p.y },
      { x: p.x - POD_GAP, y: p.y },
    ]),
  );
  return { w, h, lg, gateways, pods, paths, ladder, narrow };
}

/** The point a share f (0…1) along a polyline. */
export function along(path: readonly Point[], f: number): Point {
  const seg: number[] = [];
  let total = 0;
  for (let i = 1; i < path.length; i++) {
    const a = path[i - 1];
    const b = path[i];
    const l = a && b ? Math.hypot(b.x - a.x, b.y - a.y) : 0;
    seg.push(l);
    total += l;
  }
  let d = f * total;
  for (let i = 0; i < seg.length; i++) {
    const len = seg[i] ?? 0;
    const a = path[i];
    const b = path[i + 1];
    if (!a || !b) break;
    if (d <= len || i === seg.length - 1) {
      const u = len ? Math.min(1, d / len) : 0;
      return { x: a.x + (b.x - a.x) * u, y: a.y + (b.y - a.y) * u };
    }
    d -= len;
  }
  return path.at(-1) ?? { x: 0, y: 0 };
}

function track(ctx: CanvasRenderingContext2D, path: readonly Point[]): void {
  const first = path[0];
  const last = path.at(-1);
  if (!first || !last) return;
  ctx.beginPath();
  ctx.moveTo(first.x, first.y);
  for (let i = 1; i < path.length - 1; i++) {
    const p = path[i];
    const q = path[i + 1];
    if (p && q) ctx.arcTo(p.x, p.y, q.x, q.y, CORNER);
  }
  ctx.lineTo(last.x, last.y);
  ctx.stroke();
}

export interface YardColours {
  track: string;
  accent: string;
  classes: string[];
}

export interface Hit {
  i: number;
  x: number;
  y: number;
}

export interface DrawResult {
  hits: Hit[];
  perPod: number[];
  perGateway: number[];
}

/** Draws the map at replay time t; returns the dot positions (for clicks) and in-flight counts. */
export function drawYard(
  ctx: CanvasRenderingContext2D,
  geo: YardLayout,
  ix: ReplayIndex,
  t: number,
  selected: number,
  colours: YardColours,
): DrawResult {
  const c = ix.run.requests.columns;
  ctx.clearRect(0, 0, geo.w, geo.h);
  ctx.lineWidth = LINE_W;
  ctx.strokeStyle = colours.track;
  for (const g of geo.gateways) {
    ctx.beginPath();
    ctx.moveTo(geo.lg.x + LG_EDGE.out, geo.lg.y);
    ctx.lineTo(geo.lg.x + LG_EDGE.bend, geo.lg.y);
    ctx.lineTo(g.x - LG_EDGE.gwIn, g.y);
    ctx.stroke();
  }
  for (const row of geo.paths) for (const p of row) track(ctx, p);

  const selPod = selected >= 0 ? (c.pod[selected] ?? -1) : -1;
  const selGw = selected >= 0 ? (c.gateway[selected] ?? -1) : -1;
  const selPath = selPod >= 0 ? geo.paths[selGw]?.[selPod] : undefined;
  if (selPath) {
    ctx.strokeStyle = colours.accent;
    track(ctx, selPath);
  }

  // answered in the last second: ticks beside each pod, fresh on the right
  const ladderEnd = geo.ladder.at(-1) ?? 0;
  for (const i of answered(ix, t - 1, t)) {
    const done = ((c.t_send_us[i] ?? 0) + (c.latency_us[i] ?? 0)) / US_PER_S;
    const age = t - done;
    const p = geo.pods[c.pod[i] ?? -1];
    if (age < 0 || age > 1 || !p) continue;
    const lane = p.x - TICK.inset - ladderEnd - TICK.lane;
    ctx.globalAlpha = 1 - age * TICK.fade;
    ctx.fillStyle = colours.classes[c.class[i] ?? 0] ?? colours.track;
    ctx.fillRect(p.x - TICK.inset - age * lane, p.y + TICK.y, TICK.w, TICK.h);
  }
  ctx.globalAlpha = 1;

  const hits: Hit[] = [];
  const perPod = new Array<number>(geo.pods.length).fill(0);
  const perGateway = new Array<number>(geo.gateways.length).fill(0);
  for (const i of inFlight(ix, t)) {
    const gi = c.gateway[i] ?? -1;
    const pi = c.pod[i] ?? -1;
    if (gi >= 0 && gi < perGateway.length) perGateway[gi] = (perGateway[gi] ?? 0) + 1;
    const path = pi >= 0 ? geo.paths[gi]?.[pi] : undefined;
    if (!path) continue;
    perPod[pi] = (perPod[pi] ?? 0) + 1;
    const pt = along(path, progress(ix, i, t));
    ctx.fillStyle = colours.classes[c.class[i] ?? 0] ?? colours.track;
    ctx.beginPath();
    ctx.arc(pt.x, pt.y, DOT_R, 0, Math.PI * 2);
    ctx.fill();
    hits.push({ i, x: pt.x, y: pt.y });
    if (i === selected) {
      ctx.strokeStyle = colours.accent;
      ctx.lineWidth = LINE_W;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, SELECT_R, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
  return { hits, perPod, perGateway };
}

/** The nearest dot within r px of (x, y), or −1. */
export function nearest(hits: readonly Hit[], x: number, y: number, r: number): number {
  let best = -1;
  let bd = r * r;
  for (const p of hits) {
    const d = (p.x - x) ** 2 + (p.y - y) ** 2;
    if (d <= bd) {
      bd = d;
      best = p.i;
    }
  }
  return best;
}

/** A crisp canvas sized to its CSS box. */
export function fitCanvas(
  canvas: HTMLCanvasElement,
): { ctx: CanvasRenderingContext2D; w: number; h: number } | null {
  const dpr = window.devicePixelRatio || 1;
  const r = canvas.getBoundingClientRect();
  const w = Math.max(1, Math.round(r.width * dpr));
  const h = Math.max(1, Math.round(r.height * dpr));
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w: r.width, h: r.height };
}

/** Strip charts: the SVG path of per-second values (gaps where a second has no request). */
export function stripPath(
  values: readonly (number | null)[],
  w: number,
  h: number,
  ymax: number,
): string {
  const n = values.length;
  const pad = 2;
  let d = "";
  let pen = false;
  values.forEach((v, k) => {
    if (v === null) {
      pen = false;
      return;
    }
    const x = ((k + 0.5) / n) * w;
    const y = h - (v / ymax) * (h - pad * 2) - pad;
    d += `${pen ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`;
    pen = true;
  });
  return d;
}

export const STRIP = { heightPx: 52, headroom: 1.12, margin: 1.04, pad: 2, labelDy: 3 } as const;

/** Strip charts are drawn in a fixed view box and stretched (lines keep their width). */
export const STRIP_VIEW_W = 1000;

/** The x of the middle of second k in a strip of width w over n seconds. */
export function stripX(k: number, n: number, w: number): number {
  return ((k + 0.5) / n) * w;
}

/** The y of value v in a strip of height h scaled to ymax. */
export function stripY(v: number, h: number, ymax: number): number {
  return h - (v / ymax) * (h - STRIP.pad * 2) - STRIP.pad;
}
