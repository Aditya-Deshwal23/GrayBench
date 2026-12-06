// Core components rendered from REAL fixtures: DataTable, EvidencePill, FreshnessIndicator,
// ProvenanceChip + Inspector, KeyValueList, CopyCommand, Badge.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Schemas } from "../src/api/client";
import { Badge, statusTone } from "../src/components/Badge";
import { CopyCommand } from "../src/components/CopyCommand";
import { DataTable, type ColumnSpec } from "../src/components/DataTable";
import { EvidencePill, RECORD } from "../src/components/EvidencePill";
import { FreshnessIndicator, isStale } from "../src/components/FreshnessIndicator";
import { InspectorDrawer } from "../src/components/Inspector";
import { KeyValueList } from "../src/components/KeyValueList";
import { ProvenanceChip } from "../src/components/Provenance";
import { PAGE_SIZE, POLL_MS } from "../src/lib/constants";
import { fixtures, renderWith } from "./helpers";

type Milestone = Schemas["Milestone"];

const columns: ColumnSpec<Milestone>[] = [
  { id: "id", header: "task", value: (m) => m.id },
  { id: "status", header: "status", value: (m) => m.status },
  { id: "date", header: "date", value: (m) => m.date, reason: () => "no date in the record" },
];

function clipboard() {
  const writeText = vi.fn(async () => undefined);
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  return writeText;
}

afterEach(() => vi.useRealTimers());

describe("DataTable (real milestones from /v1/overview)", () => {
  const rows = fixtures.overview.milestones as Milestone[];

  it("has table semantics, units in headers and a pager above 50 rows", () => {
    expect(rows.length).toBeGreaterThan(PAGE_SIZE);
    renderWith(
      <DataTable
        caption="Milestones"
        columns={columns}
        rows={rows}
        rowId={(m) => m.id}
        empty={{ sentence: "none" }}
      />,
    );
    const table = screen.getByRole("table", { name: "Milestones" });
    expect(within(table).getAllByRole("columnheader").length).toBeGreaterThanOrEqual(
      columns.length,
    );
    expect(within(table).getAllByRole("row")).toHaveLength(PAGE_SIZE + 2); // header + filter + page
    expect(screen.getByText(/Page 1 of 2/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText(/Page 2 of 2/)).toBeInTheDocument();
  });

  it("sorts with aria-sort and filters through the filter row", () => {
    renderWith(
      <DataTable
        caption="Milestones"
        columns={columns}
        rows={rows}
        rowId={(m) => m.id}
        empty={{ sentence: "none" }}
      />,
    );
    const header = screen.getByRole("columnheader", { name: /task/ });
    expect(header).toHaveAttribute("aria-sort", "none");
    fireEvent.click(within(header).getByRole("button"));
    expect(header.getAttribute("aria-sort")).toMatch(/ascending|descending/);
    fireEvent.change(screen.getByRole("textbox", { name: "Filter status" }), {
      target: { value: "in progress" },
    });
    const expected = rows.filter((m) => m.status.includes("in progress")).length;
    expect(screen.getByText(`${expected} of ${rows.length} rows match`)).toBeInTheDocument();
  });

  it("copies exactly the shown rows as CSV, unknown as —", async () => {
    const write = clipboard();
    const shown = rows.slice(0, 3);
    renderWith(
      <DataTable
        caption="Milestones"
        columns={columns}
        rows={shown}
        rowId={(m) => m.id}
        empty={{ sentence: "none" }}
      />,
    );
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Copy as CSV" }));
    });
    const csv = String(write.mock.calls[0]?.[0 as never] ?? "");
    const lines = csv.trim().split("\r\n");
    expect(lines[0]).toBe("task,status,date");
    expect(lines).toHaveLength(shown.length + 1);
    expect(lines[1]).toBe([shown[0]?.id, shown[0]?.status, shown[0]?.date ?? "—"].join(","));
  });

  it("density toggle and Enter on a row opens it", () => {
    const open = vi.fn();
    renderWith(
      <DataTable
        caption="Milestones"
        columns={columns}
        rows={rows.slice(0, 2)}
        rowId={(m) => m.id}
        onOpen={open}
        empty={{ sentence: "none" }}
      />,
    );
    const toggle = screen.getByRole("button", { name: "Comfortable rows" });
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Dense rows" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    const row = screen.getAllByRole("row")[2] as HTMLElement;
    fireEvent.keyDown(row, { key: "Enter" });
    expect(open).toHaveBeenCalledWith(rows[0]);
  });

  it("empty: the sentence and the command instead of a table", () => {
    renderWith(
      <DataTable
        caption="Runs"
        columns={columns}
        rows={[]}
        rowId={(m) => m.id}
        empty={{ sentence: "No runs.", command: "make up" }}
      />,
    );
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.getByText("No runs.")).toBeInTheDocument();
  });
});

describe("EvidencePill", () => {
  it("shape and text differ by level; the exact level is named", () => {
    const run = fixtures.overview.latest_runs[0];
    if (!run) throw new Error("fixture has no runs");
    renderWith(
      <>
        <EvidencePill info={run.evidence} />
        <EvidencePill info={RECORD} />
        <EvidencePill
          info={{ level: "SIM", label: "Simulator", tooltip: "Simulator-tested (SIM)" }}
        />
      </>,
    );
    expect(
      screen.getByRole("button", { name: "Evidence: Real testbed · dev host (K8S-dev)" }),
    ).toHaveAttribute("data-kind", "dev");
    expect(screen.getByRole("button", { name: "Evidence: Record (SRC)" })).toHaveAttribute(
      "data-kind",
      "record",
    );
    expect(screen.getByRole("button", { name: "Evidence: Simulator (SIM)" })).toHaveAttribute(
      "data-kind",
      "sim",
    );
  });
});

describe("FreshnessIndicator", () => {
  it("is stale only when the age exceeds twice the period", () => {
    expect(isStale(10, 5000)).toBe(false);
    expect(isStale(11, 5000)).toBe(true);
    expect(isStale(null, 5000)).toBe(false);
  });

  it("shows the age and turns stale with the word", () => {
    vi.useFakeTimers();
    const at = fixtures.testbed.generated_at.value;
    vi.setSystemTime(new Date(Date.parse(at) + 3000));
    const { rerender } = renderWith(<FreshnessIndicator at={at} periodMs={POLL_MS.testbed} />);
    expect(screen.getByText("3 s ago")).toBeInTheDocument();
    vi.setSystemTime(new Date(Date.parse(at) + 14000));
    rerender(<FreshnessIndicator at={at} periodMs={POLL_MS.testbed} label="t" />);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.getByText(/stale, 1[45] s old/)).toBeInTheDocument();
  });
});

describe("ProvenanceChip opens the Inspector", () => {
  it("lists every source path with its evidence and the generated_at", () => {
    const data = fixtures.overview;
    renderWith(
      <>
        <ProvenanceChip
          source="records"
          generatedAt={data.generated_at}
          periodMs={POLL_MS.overview}
          sources={data.sources}
          title="Gate rail"
        />
        <InspectorDrawer />
      </>,
    );
    fireEvent.click(screen.getByRole("button", { name: /Provenance of Gate rail/ }));
    const dialog = screen.getByRole("dialog", { name: "Provenance — Gate rail" });
    expect(dialog).toHaveTextContent(data.generated_at.value);
    const list = within(dialog).getByRole("list", { name: "Sources" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(data.sources.length);
    expect(dialog).toHaveTextContent("progress-tracker.md");
  });
});

describe("KeyValueList, CopyCommand, Badge", () => {
  it("unknown is — with its reason, never 0", () => {
    renderWith(
      <KeyValueList
        label="facts"
        items={[
          { label: "end", value: null, reason: "run not finished" },
          { label: "n", value: "0" },
        ]}
      />,
    );
    expect(screen.getByRole("button", { name: "unknown: run not finished" })).toHaveTextContent(
      "—",
    );
    expect(screen.getByText("0")).toBeInTheDocument();
  });

  it("copies the command and announces it politely", async () => {
    const write = clipboard();
    renderWith(<CopyCommand command="make console" />);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Copy command: make console" }));
    });
    expect(write).toHaveBeenCalledWith("make console");
    expect(screen.getByRole("status")).toHaveTextContent("Copied");
  });

  it("badge always carries the word; tones follow the record's status", () => {
    renderWith(<Badge tone={statusTone("blocked")} label="blocked" />);
    expect(screen.getByText("blocked").parentElement).toHaveAttribute("data-tone", "serious");
    expect(statusTone("done (known limitation)")).toBe("ok");
    expect(statusTone("rejected_baseline")).toBe("critical");
    expect(statusTone("todo")).toBe("neutral");
  });
});
