// The last-run chart data come from the REAL series response; the table view shows exactly the
// plotted points (the chart itself is drawn by Observable Plot in the browser; e2e covers it).
import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LineChart } from "../src/components/LineChart";
import { seriesToChart } from "../src/features/overview/CurrentRun";
import { fixtures, renderWith } from "./helpers";

describe("LineChart from /v1/runs/{id}/series", () => {
  const series = fixtures.series;
  const chart = seriesToChart(series);

  it("maps every class and bin verbatim, SLO as the reference, p99 = max noted", () => {
    expect(chart.map((c) => c.name)).toEqual(series.classes.map((c) => c.class_name));
    chart.forEach((c, i) => {
      const source = series.classes[i];
      expect(c.reference).toBe(source?.slo_ms ?? null);
      expect(c.points).toHaveLength(source?.points.length ?? -1);
      expect(c.points.map((p) => p.y)).toEqual(source?.points.map((p) => p.value_ms));
      expect(c.colour).toBe(i + 1);
    });
    expect(chart.some((c) => c.points.some((p) => p.note === "p99 = max (n < 100)"))).toBe(true);
  });

  it("offers a table view of exactly the plotted points", () => {
    renderWith(
      <LineChart
        title="p99"
        series={chart}
        xLabel="t (s)"
        yLabel="p99 (ms)"
        referenceLabel="SLO (ms)"
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    const total = chart.reduce((n, c) => n + c.points.length, 0);
    expect(screen.getByText(`${total} rows`)).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getAllByRole("columnheader").length).toBeGreaterThan(
      0,
    );
  });
});
