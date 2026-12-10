// Latency per class against its target: one strip per class (p99 solid, p50 faint, target dashed),
// a readout at the playhead and, with a pointer, per second. Values from the fixture's per-second
// table (nearest rank, by send time); empty seconds are gaps, never zero.
import { useMemo, useState, type CSSProperties, type MouseEvent } from "react";
import type { RecordedRun } from "../../lib/fixtures";
import { formatInt, formatMs } from "../../lib/format";
import { clamp } from "../../lib/replay";
import { STRIP, STRIP_VIEW_W, stripPath, stripX, stripY } from "../../lib/yard";

export function Strips({
  run,
  t,
  second,
  onSeek,
}: {
  run: RecordedRun;
  t: number;
  second: number;
  onSeek: (t: number) => void;
}) {
  const [hover, setHover] = useState<{ cls: number; k: number } | null>(null);
  const duration = run.run.duration_s;
  const ps = run.per_second.classes;
  const h = STRIP.heightPx;
  const shapes = useMemo(
    () =>
      run.classes.map((c) => {
        const p99 = ps.p99_ms[c.name] ?? [];
        const p50 = ps.p50_ms[c.name] ?? [];
        const peak = Math.max(
          c.slo_ms * STRIP.headroom,
          ...p99.filter((v): v is number => v !== null),
        );
        const ymax = peak * STRIP.margin;
        return {
          ymax,
          ySlo: stripY(c.slo_ms, h, ymax),
          p99: stripPath(p99, STRIP_VIEW_W, h, ymax),
          p50: stripPath(p50, STRIP_VIEW_W, h, ymax),
        };
      }),
    [run, ps, h],
  );
  const secondAt = (e: MouseEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    return clamp(Math.floor(((e.clientX - r.left) / r.width) * duration), 0, duration - 1);
  };
  const head = (t / duration) * STRIP_VIEW_W;
  const warm = (run.run.warmup_s / duration) * STRIP_VIEW_W;

  return (
    <div className="strips">
      {run.classes.map((c, ci) => {
        const shape = shapes[ci];
        if (!shape) return null;
        const k = hover?.cls === ci ? hover.k : second;
        const p99 = ps.p99_ms[c.name]?.[k] ?? null;
        const p50 = ps.p50_ms[c.name]?.[k] ?? null;
        const n = ps.n[c.name]?.[k] ?? 0;
        const over = p99 !== null && p99 > c.slo_ms;
        const hoverX = hover?.cls === ci ? stripX(hover.k, duration, STRIP_VIEW_W) : -1;
        return (
          <div
            key={c.name}
            className="strip"
            style={{ "--c": `var(--series-${ci + 1})` } as CSSProperties}
          >
            <div className="who">
              <strong>{c.name}</strong>
              <span>target {formatInt(c.slo_ms)} ms</span>
            </div>
            {/* Pointer shortcuts only: keyboard users read the same values at the playhead (← →). */}
            <svg
              viewBox={`0 0 ${STRIP_VIEW_W} ${h}`}
              preserveAspectRatio="none"
              role="img"
              aria-label={`${c.name}: p99 and p50 latency per second over the run, with the ${formatInt(c.slo_ms)} ms target`}
              onMouseMove={(e) => setHover({ cls: ci, k: secondAt(e) })}
              onMouseLeave={() => setHover(null)}
              onClick={(e) => onSeek(secondAt(e))}
            >
              <rect className="warm" x={0} y={0} width={warm} height={h} />
              <line
                className="slo"
                x1={0}
                x2={STRIP_VIEW_W}
                y1={shape.ySlo}
                y2={shape.ySlo}
                vectorEffect="non-scaling-stroke"
              />
              <path className="p50" d={shape.p50} vectorEffect="non-scaling-stroke" />
              <path className="p99" d={shape.p99} vectorEffect="non-scaling-stroke" />
              <line
                className="hover-line"
                x1={hoverX}
                x2={hoverX}
                y1={0}
                y2={h}
                vectorEffect="non-scaling-stroke"
              />
              <line
                className="head-line"
                x1={head}
                x2={head}
                y1={0}
                y2={h}
                vectorEffect="non-scaling-stroke"
              />
            </svg>
            <div className="now num">
              {p99 === null ? (
                <>
                  <strong>—</strong>
                  <span>no requests</span>
                  <span>in second {k}</span>
                </>
              ) : (
                <>
                  <strong className={over ? "over" : undefined}>{formatMs(p99)} ms</strong>
                  <span>p50 {formatMs(p50)} ms</span>
                  <span>
                    {n} requests{hover?.cls === ci ? `, second ${k}` : ""}
                  </span>
                </>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
