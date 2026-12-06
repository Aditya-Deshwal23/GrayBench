// Line chart (Observable Plot, loaded lazily so it stays out of the initial bundle): small
// multiples, one plot per series with its own y-axis and a shared x-domain, 2 px lines, a thin grey reference line per facet (e.g. the
// class SLO), a crosshair with a tip, direct labels, and a table view of exactly the plotted
// points. Re-renders in place inside a fixed-height box, so live updates never shift the layout.
import { useEffect, useMemo, useRef, useState } from "react";
import { LAYOUT } from "../lib/constants";
import { formatNumber } from "../lib/units";
import { DataTable, type ColumnSpec } from "./DataTable";

export interface ChartPoint {
  x: number;
  y: number | null;
  n: number;
  note: string | null;
}

export interface ChartSeries {
  name: string;
  /** Index into the fixed series colours (--series-1…5); a class keeps its colour everywhere. */
  colour: number;
  reference: number | null;
  points: readonly ChartPoint[];
}

interface Row {
  series: string;
  x: number;
  y: number | null;
  n: number;
  note: string | null;
}

const FACET_HEIGHT = 56;
const MARGIN = { top: 8, right: 72, bottom: 32, left: LAYOUT.chartMarginLeft };
const DIGITS = 1;

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "currentColor";
}

export function LineChart({
  title,
  series,
  xLabel,
  yLabel,
  referenceLabel,
}: {
  title: string;
  series: readonly ChartSeries[];
  xLabel: string;
  yLabel: string;
  referenceLabel: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<"chart" | "table">("chart");
  const [error, setError] = useState<string | null>(null);
  const [theme, setTheme] = useState(() => document.documentElement.dataset["theme"] ?? "");
  const height = Math.max(series.length, 1) * (FACET_HEIGHT + MARGIN.top) + MARGIN.bottom;

  useEffect(() => {
    const observer = new MutationObserver(() =>
      setTheme(document.documentElement.dataset["theme"] ?? ""),
    );
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, []);

  const rows = useMemo<Row[]>(
    () =>
      series.flatMap((s) =>
        s.points.map((p) => ({ series: s.name, x: p.x, y: p.y, n: p.n, note: p.note })),
      ),
    [series],
  );

  useEffect(() => {
    if (view !== "chart") return undefined;
    let cancelled = false;
    void import("@observablehq/plot")
      .then((Plot) => {
        const el = box.current;
        if (cancelled || !el) return;
        const grey = cssVar("--text-3");
        const xs = rows.map((r) => r.x);
        const xDomain: [number, number] = [Math.min(...xs), Math.max(...xs)];
        const width = el.clientWidth || undefined;
        const charts = series.map((s, index) => {
          const data = rows.filter((r) => r.series === s.name);
          const colour = cssVar(`--series-${s.colour}`);
          const lastPoint = [...data].reverse().find((r) => r.y !== null);
          const isLast = index === series.length - 1;
          const plot = Plot.plot({
            width,
            height: FACET_HEIGHT + (isLast ? MARGIN.bottom : 0) + MARGIN.top,
            marginTop: MARGIN.top,
            marginRight: MARGIN.right,
            marginBottom: isLast ? MARGIN.bottom : 0,
            marginLeft: MARGIN.left,
            style: {
              background: "transparent",
              color: cssVar("--text-2"),
              fontFamily: "var(--font-mono)",
            },
            x: { domain: xDomain, label: isLast ? xLabel : null, axis: isLast ? "bottom" : null },
            y: { label: null, grid: true, nice: true, zero: true, ticks: 3 },
            marks: [
              s.reference !== null
                ? Plot.ruleY([s.reference], {
                    stroke: grey,
                    strokeWidth: 1,
                    strokeDasharray: "2,3",
                  })
                : null,
              Plot.lineY(data, { x: "x", y: "y", stroke: colour, strokeWidth: 2 }),
              lastPoint
                ? Plot.text([lastPoint], {
                    x: "x",
                    y: "y",
                    text: () => s.name,
                    dx: 6,
                    textAnchor: "start",
                    fill: colour,
                  })
                : null,
              Plot.crosshairX(data, { x: "x", y: "y" }),
              Plot.tip(
                data,
                Plot.pointerX({
                  x: "x",
                  y: "y",
                  channels: { class: "series", n: "n", note: "note" },
                  format: {
                    x: true,
                    y: (v: number) => formatNumber(v, DIGITS),
                    n: true,
                    note: true,
                    class: true,
                  },
                }),
              ),
            ],
          });
          for (const child of plot.querySelectorAll("[aria-label]"))
            child.removeAttribute("aria-label");
          plot.setAttribute("role", "img");
          plot.setAttribute(
            "aria-label",
            `${title}: ${s.name}, ${yLabel} over ${xLabel} (table view available)`,
          );
          return plot;
        });
        const chart = document.createElement("div");
        chart.append(...charts);
        el.replaceChildren(chart);
        setError(null);
      })
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : String(cause)));
    return () => {
      cancelled = true;
    };
  }, [series, rows, height, title, xLabel, yLabel, view, theme]);

  const columns = useMemo<ColumnSpec<Row>[]>(
    () => [
      { id: "series", header: "series", value: (r) => r.series },
      { id: "x", header: xLabel, numeric: true, value: (r) => r.x },
      {
        id: "y",
        header: yLabel,
        numeric: true,
        value: (r) => (r.y === null ? null : formatNumber(r.y, DIGITS)),
        reason: (r) => r.note,
      },
      { id: "n", header: "n", numeric: true, value: (r) => r.n },
      { id: "note", header: "note", value: (r) => r.note },
    ],
    [xLabel, yLabel],
  );

  return (
    <figure style={{ margin: 0 }}>
      <figcaption className="table-tools" style={{ padding: 0 }}>
        <span className="chart-legend">
          {series.map((s) => (
            <span key={s.name}>
              <span className="swatch" style={{ background: `var(--series-${s.colour})` }} />
              {s.name}
            </span>
          ))}
          <span>
            <span className="swatch" style={{ background: "var(--text-3)" }} />
            {referenceLabel}
          </span>
        </span>
        <span style={{ flex: 1 }} />
        <button
          type="button"
          className="btn"
          aria-pressed={view === "table"}
          onClick={() => setView(view === "chart" ? "table" : "chart")}
        >
          {view === "chart" ? "Table view" : "Chart view"}
        </button>
      </figcaption>
      {view === "chart" ? (
        <div ref={box} className="chart" style={{ height }} data-testid="line-chart">
          {error ? (
            <p className="muted">Chart failed to render: {error} — use the table view.</p>
          ) : null}
        </div>
      ) : (
        <DataTable
          caption={`${title} (table view)`}
          columns={columns}
          rows={rows}
          rowId={(r) => `${r.series}:${r.x}`}
          empty={{ sentence: "No points." }}
        />
      )}
    </figure>
  );
}
