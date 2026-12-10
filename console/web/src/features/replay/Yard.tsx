// The track map: load generator → two gateways → five pods (canvas), with DOM labels. Dots are the
// recorded requests in flight at the replay time; ticks are answers in the last second.
import { useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { formatMillicores } from "../../lib/format";
import type { ReplayIndex } from "../../lib/replay";
import { HIT_RADIUS_PX, drawYard, fitCanvas, layoutYard, nearest, type Hit } from "../../lib/yard";

export function Yard({
  ix,
  t,
  selected,
  onSelect,
  perPod,
  perGateway,
  second,
}: {
  ix: ReplayIndex;
  t: number;
  selected: number;
  onSelect: (i: number) => void;
  perPod: readonly number[];
  perGateway: readonly number[];
  second: number;
}) {
  const stage = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const hits = useRef<Hit[]>([]);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  const [themeVersion, setThemeVersion] = useState(0);
  const run = ix.run;

  useEffect(() => {
    const el = stage.current;
    if (!el) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      setSize((s) => (s && s.w === r.width && s.h === r.height ? s : { w: r.width, h: r.height }));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const mo = new MutationObserver(() => setThemeVersion((v) => v + 1));
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => mo.disconnect();
  }, []);

  const geo = useMemo(
    () => (size ? layoutYard(size.w, size.h, run.gateways.length, run.pods.length) : null),
    [size, run],
  );

  useEffect(() => {
    const el = canvas.current;
    if (!el || !geo) return;
    const fit = fitCanvas(el);
    if (!fit) return;
    const css = getComputedStyle(document.documentElement);
    const colour = (name: string) => css.getPropertyValue(name).trim();
    hits.current = drawYard(fit.ctx, geo, ix, t, selected, {
      track: colour("--track"),
      accent: colour("--accent"),
      classes: run.classes.map((_, i) => colour(`--series-${i + 1}`)),
    }).hits;
  }, [geo, ix, t, selected, themeVersion, run]);

  const onClick = (e: MouseEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = nearest(hits.current, e.clientX - r.left, e.clientY - r.top, HIT_RADIUS_PX);
    if (i >= 0) onSelect(i);
  };

  const place = (p: { x: number; y: number } | undefined) =>
    p ? { left: `${p.x}px`, top: `${p.y}px` } : { display: "none" };

  return (
    <div className="yard-stage" ref={stage}>
      <p className="visually-hidden">
        Track map at {t.toFixed(1)} s: the load generator feeds {run.gateways.length} gateways; each
        sends requests to {run.pods.length} pods. Dots are requests in flight, coloured by request
        class. The same requests are listed in the detail column, where each can be selected.
      </p>
      {/* A pointer shortcut only (hidden from assistive technology): every request is reachable by
          keyboard in the list beside the map. */}
      <canvas ref={canvas} aria-hidden="true" onClick={onClick} />
      <div className="node" style={place(geo?.lg)}>
        <div className="box">Load generator</div>
        <div className="sub">{run.run.rate_per_s} req/s</div>
      </div>
      {run.gateways.map((g, i) => (
        <div key={g.id} className="node" style={place(geo?.gateways[i])}>
          <div className="box">Gateway {g.id}</div>
          <div className="sub">{perGateway[i] ?? 0} in flight</div>
        </div>
      ))}
      {run.pods.map((p, i) => (
        <div key={p.uid} className="node pod" style={place(geo?.pods[i])}>
          <div className="box">
            {p.name.split("-").at(-1)}{" "}
            <span className="num">
              {formatMillicores(run.per_second.pod_cpu_cores[p.name]?.[second] ?? null)}m CPU
            </span>
          </div>
          <div className="sub">
            {p.node}; {perPod[i] ?? 0} in flight
          </div>
        </div>
      ))}
    </div>
  );
}
