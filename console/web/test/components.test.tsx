// Components: DataTable on REAL rows (the captured testbed pods), the state views, freshness,
// key/value (unknown is — with a reason), copy command, the kind-of-data tag.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataTable, type ColumnSpec } from "../src/components/DataTable";
import { FreshnessIndicator, isStale } from "../src/components/FreshnessIndicator";
import { KeyValueList } from "../src/components/KeyValueList";
import { CopyCommand } from "../src/components/CopyCommand";
import { EmptyView, ErrorView, LoadingView, UnavailableView } from "../src/components/StateView";
import { Tag } from "../src/components/Tag";
import { ApiError } from "../src/api/client";
import { fixtures, renderWith } from "./helpers";

type Pod = (typeof fixtures.testbed.live.pods)[number];
const COLUMNS: ColumnSpec<Pod>[] = [
  { id: "name", header: "Pod", value: (p) => p.name },
  { id: "restarts", header: "Restarts", numeric: true, value: (p) => p.restarts },
];

describe("DataTable on real pods", () => {
  it("table semantics, sorting with aria-sort, filtering and the row count", () => {
    renderWith(
      <DataTable
        caption="Pods"
        columns={COLUMNS}
        rows={fixtures.testbed.live.pods}
        rowId={(p) => p.name}
        empty={{ sentence: "none" }}
      />,
    );
    const table = screen.getByRole("table", { name: "Pods" });
    const header = within(table).getByRole("columnheader", { name: /Pod/ });
    fireEvent.click(within(header).getByRole("button"));
    expect(header).toHaveAttribute("aria-sort", "ascending");
    fireEvent.change(screen.getByRole("textbox", { name: "Filter Pod" }), {
      target: { value: "svc-" },
    });
    expect(screen.getByText(/of \d+ rows match/)).toHaveTextContent("5 of");
  });

  it("empty: the sentence instead of a table", () => {
    renderWith(
      <DataTable
        caption="Runs"
        columns={COLUMNS}
        rows={[]}
        rowId={(p) => p.name}
        empty={{ sentence: "No runs yet." }}
      />,
    );
    expect(screen.getByText("No runs yet.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
  });
});

describe("states", () => {
  it("loading shows skeleton rows only after the delay", () => {
    vi.useFakeTimers();
    render(<LoadingView label="x" />);
    const rows = document.querySelectorAll<HTMLElement>(".skeleton-row");
    expect(rows[0]?.style.visibility).toBe("hidden");
    act(() => vi.advanceTimersByTime(400));
    expect(rows[0]?.style.visibility).toBe("visible");
    vi.useRealTimers();
  });

  it("error shows the request id and a working retry; unavailable shows the reason and commands", () => {
    const retry = vi.fn();
    render(
      <ErrorView
        title="The run"
        error={new ApiError("500 boom", 500, "req-123")}
        onRetry={retry}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("req-123");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledOnce();
    render(
      <UnavailableView
        title="Cluster"
        reason={fixtures.testbedUnavailable.live.reason ?? ""}
        commands={["make kind-up"]}
      />,
    );
    expect(screen.getByText("make kind-up")).toBeInTheDocument();
    render(<EmptyView title="Nothing" sentence="Start one." />);
    expect(screen.getByText("Start one.")).toBeInTheDocument();
  });

  it("freshness turns stale past twice the period, in words", () => {
    expect(isStale(9, 5000)).toBe(false);
    expect(isStale(11, 5000)).toBe(true);
    render(<FreshnessIndicator at={new Date(Date.now() - 30_000).toISOString()} periodMs={5000} />);
    expect(screen.getByText(/stale, 30 s old/)).toBeInTheDocument();
  });

  it("unknown is — with its reason, never 0; the tag names its kind", () => {
    renderWith(
      <KeyValueList items={[{ label: "Exit code", value: null, reason: "still running" }]} />,
    );
    expect(screen.getByRole("button", { name: "unknown: still running" })).toHaveTextContent("—");
    render(<Tag kind="simulation" />);
    expect(screen.getByText("Simulation")).toHaveAttribute("data-kind", "simulation");
  });

  it("copy command copies and announces politely", async () => {
    const write = vi.fn(async () => undefined);
    Object.assign(navigator, { clipboard: { writeText: write } });
    render(<CopyCommand command="make kind-up" />);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Copy command: make kind-up/ }));
    });
    expect(write).toHaveBeenCalledWith("make kind-up");
    expect(screen.getByRole("status")).toHaveTextContent("Copied");
  });
});
