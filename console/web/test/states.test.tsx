// Every StateView state, with role/name assertions. Planned and error use REAL API responses;
// loading, disconnected and network error are client-side states (never saved as data).
import { act, fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import {
  DisabledControl,
  DisconnectedBanner,
  EmptyView,
  ErrorView,
  LoadingView,
  PartialNote,
  PlannedView,
  SealedView,
  StaleNote,
  UnavailableView,
} from "../src/components/StateView";
import { LOADING_DELAY_MS } from "../src/lib/constants";
import { fixtures, renderWith } from "./helpers";

describe("StateView family", () => {
  it("loading: skeleton rows of fixed height, visible only after the delay", () => {
    vi.useFakeTimers();
    renderWith(<LoadingView label="gates" rows={3} />);
    const status = screen.getByRole("status", { name: "Loading gates" });
    expect(status).toHaveAttribute("aria-busy", "true");
    const rows = status.querySelectorAll(".skeleton-row");
    expect(rows).toHaveLength(3);
    expect((rows[0] as HTMLElement).style.visibility).toBe("hidden");
    act(() => {
      vi.advanceTimersByTime(LOADING_DELAY_MS);
    });
    expect((rows[0] as HTMLElement).style.visibility).toBe("visible");
    vi.useRealTimers();
  });

  it("empty: a sentence and the command that creates data", () => {
    renderWith(
      <EmptyView
        title="Runs"
        sentence="No run attempts yet."
        command="graybench run experiments/smoke"
      />,
    );
    expect(screen.getByRole("heading", { name: "Runs" })).toBeInTheDocument();
    expect(screen.getByText("No run attempts yet.")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Copy command: graybench run experiments\/smoke/ }),
    ).toBeInTheDocument();
  });

  it("unavailable: the API's own reason (real response, missing kubectl context)", () => {
    const reason = fixtures.testbedUnavailable.live.reason ?? "";
    renderWith(<UnavailableView title="Live testbed" reason={reason} command="make up" />);
    expect(screen.getByText("unavailable")).toBeInTheDocument();
    expect(screen.getByText(reason)).toBeInTheDocument();
    expect(reason).toContain("context was not found");
  });

  it("stale: amber icon and 'stale, N s old' in words", () => {
    renderWith(<StaleNote ageSeconds={14} />);
    expect(screen.getByRole("status")).toHaveTextContent("stale, 14 s old");
  });

  it("partial: rows stay; each missing source is named with its reason", () => {
    renderWith(
      <PartialNote missing={[{ what: "run.json", reason: "raw run data is git-ignored" }]} />,
    );
    expect(screen.getByText("partial")).toBeInTheDocument();
    expect(screen.getByText("raw run data is git-ignored")).toBeInTheDocument();
  });

  it("error: message, the API request id and a working Retry", () => {
    const source = fixtures.errorChainSource;
    const error = new ApiError(
      `404 ${fixtures.errorChain.detail}`,
      source.http_status,
      source.request_id,
    );
    const retry = vi.fn();
    renderWith(<ErrorView title="Chain" error={error} onRetry={retry} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("unknown tracker task 'M99.9'");
    expect(alert).toHaveTextContent(source.request_id ?? "missing");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("error without a response: says so instead of inventing a request id", () => {
    renderWith(
      <ErrorView
        title="Overview"
        error={new ApiError("network error: offline", null, null)}
        onRetry={() => undefined}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("no response from the API");
  });

  it("disconnected: a banner with the retry plan and the age of the last event", () => {
    renderWith(<DisconnectedBanner retryInMs={4000} lastEventAge={9} />);
    const banner = screen.getByRole("status");
    expect(banner).toHaveTextContent("Disconnected");
    expect(banner).toHaveTextContent("retrying in 4 s");
    expect(banner).toHaveTextContent("9 s ago");
  });

  it("sealed: lock, hatch and 'k of N runs remaining' — or unknown with the reason", () => {
    const { container, rerender } = renderWith(<SealedView total={30} remaining={12} reason="" />);
    expect(screen.getByRole("heading", { name: /sealed/ })).toBeInTheDocument();
    expect(screen.getByText("12 of 30 runs remaining")).toBeInTheDocument();
    expect(container.querySelector("pattern#hatch")).not.toBeNull();
    rerender(<SealedView total={null} remaining={null} reason="no experiment.yaml yet" />);
    expect(
      screen.getByText(/runs remaining: unknown — no experiment.yaml yet/),
    ).toBeInTheDocument();
  });

  it("planned: building milestone, prerequisite chain with statuses, disabled controls, no numbers", () => {
    const planned = fixtures.pickerState.planned;
    renderWith(
      <PlannedView
        title="Picker state"
        willShow={planned.will_show}
        building={planned.building_milestone}
        chain={planned.prerequisite_chain}
        controls={<DisabledControl label="Gateway ▾" milestone="M7.4" />}
      />,
    );
    const region = screen.getByRole("region", { name: "Picker state (planned)" });
    expect(region).toHaveTextContent("planned (M7.4)");
    const chain = screen.getByRole("list", { name: "Prerequisite chain" });
    expect(chain.querySelectorAll("li")).toHaveLength(planned.prerequisite_chain.length);
    for (const item of planned.prerequisite_chain) expect(chain).toHaveTextContent(item.id);
    const control = screen.getByRole("button", { name: "Gateway ▾" });
    expect(control).toHaveAttribute("aria-disabled", "true");
    expect(region.querySelector(".skeleton-row")).toBeNull();
  });
});
