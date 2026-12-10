// Testbed run (D-067 (4), UI-A3 §2 item 7): the preflight refuses with reasons and fix commands; the
// start asks for confirmation with the server's profile; exactly one POST with exactly {profile,
// confirm}; conflict and refusal are shown as "Not started"; a failed run is never shown as success;
// leftovers come with commands the console does not run; nothing starts on page load.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { realRoutes, renderApp, serve, type Routes } from "./helpers";
import {
  DEPLOY_COMMAND,
  PREFLIGHT_BUSY,
  PREFLIGHT_READY,
  PREFLIGHT_REFUSED,
  RUN_FAILED,
  RUN_LEFTOVERS,
  RUN_PASSED,
  RUN_RUNNING,
  list,
  view,
} from "./synthetic";

function routes(extra: Routes = {}): Routes {
  return { ...realRoutes(), ...extra };
}

const posts = <T extends { method: string }>(calls: T[]): T[] =>
  calls.filter((c) => c.method !== "GET");

beforeEach(() => {
  window.localStorage.clear();
});

describe("Testbed run: preflight and start", () => {
  it("refused: the reason, the fix command and a disabled start; nothing is sent", async () => {
    const served = serve(routes());
    renderApp("/run");
    const preflight = await screen.findByRole("region", { name: "Preflight" });
    expect(await within(preflight).findByText("Refused")).toBeInTheDocument();
    expect(within(preflight).getAllByText(/0 of 7 svc pods Ready/).length).toBeGreaterThan(0);
    expect(within(preflight).getByText(DEPLOY_COMMAND)).toBeInTheDocument();
    const start = screen.getByRole("button", { name: /Start testbed run/ });
    expect(start).toHaveAttribute("disabled", "");
    fireEvent.click(start);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText("No testbed run yet")).toBeInTheDocument();
    expect(posts(served.calls)).toEqual([]);
  });

  it("ready: the confirmation names target, profile, rate, duration, seed, no fault, not a measurement", async () => {
    const served = serve(
      routes({ "GET /v1/demo/preflight": { status: 200, body: PREFLIGHT_READY } }),
    );
    renderApp("/run");
    const start = await screen.findByRole("button", { name: /Start testbed run/ });
    await waitFor(() => expect(start.hasAttribute("disabled")).toBe(false));
    expect(posts(served.calls)).toEqual([]); // nothing on page load
    fireEvent.click(start);
    const dialog = await screen.findByRole("dialog", { name: "Start a testbed run?" });
    for (const text of [
      "kind-graybench",
      "Healthy functional check",
      "50 requests/s for 60 s",
      "69011",
      "none — no fault is injected",
      "Envoy's own balancing (Envoy Gateway default); no picker in the path",
    ]) {
      expect(within(dialog).getAllByText(text, { exact: false }).length).toBeGreaterThan(0);
    }
    expect(dialog).toHaveTextContent("not a measurement and not a research result");
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(posts(served.calls)).toEqual([]); // cancel sends nothing
  });

  it("confirm sends exactly one POST with exactly {profile, confirm} and shows the new run", async () => {
    const served = serve(
      routes({
        "GET /v1/demo/preflight": { status: 200, body: PREFLIGHT_READY },
        "POST /v1/demo/runs": { status: 202, body: view(RUN_RUNNING) },
        [`GET /v1/demo/runs/${RUN_RUNNING.run_id}`]: { status: 200, body: view(RUN_RUNNING) },
      }),
    );
    renderApp("/run");
    const start = await screen.findByRole("button", { name: /Start testbed run/ });
    await waitFor(() => expect(start.hasAttribute("disabled")).toBe(false));
    fireEvent.click(start);
    const dialog = await screen.findByRole("dialog", { name: "Start a testbed run?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Start run" }));
    const detail = await screen.findByRole("region", { name: `Run ${RUN_RUNNING.run_id}` });
    expect(within(detail).getAllByText("Running").length).toBeGreaterThan(0);
    expect(within(detail).getByText(/load running 22 s of 60 s/)).toBeInTheDocument();
    const sent = posts(served.calls);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.path).toBe("/v1/demo/runs");
    expect(JSON.parse(sent[0]?.body ?? "")).toEqual({
      profile: "healthy-functional-check",
      confirm: true,
    });
    expect(sent[0]?.headers.get("x-graybench-action")).toBe("start-testbed-run");
    expect(sent[0]?.headers.get("content-type")).toBe("application/json");
  });

  it("409: Not started, one run at a time", async () => {
    serve(
      routes({
        "GET /v1/demo/preflight": { status: 200, body: PREFLIGHT_READY },
        "POST /v1/demo/runs": {
          status: 409,
          body: { detail: "console run console-x is still running" },
        },
      }),
    );
    renderApp("/run");
    const start = await screen.findByRole("button", { name: /Start testbed run/ });
    await waitFor(() => expect(start.hasAttribute("disabled")).toBe(false));
    fireEvent.click(start);
    fireEvent.click(await screen.findByRole("button", { name: "Start run" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Not started");
    expect(alert).toHaveTextContent("one testbed run at a time");
  });

  it("a run in progress: the preflight reads Busy (not Refused), the run comes first, start disabled", async () => {
    const served = serve(
      routes({
        "GET /v1/demo/preflight": { status: 200, body: PREFLIGHT_BUSY },
        "GET /v1/demo/runs": { status: 200, body: list(RUN_RUNNING) },
        [`GET /v1/demo/runs/${RUN_RUNNING.run_id}`]: { status: 200, body: view(RUN_RUNNING) },
      }),
    );
    renderApp("/run");
    const preflight = await screen.findByRole("region", { name: "Preflight" });
    expect(await within(preflight).findByText("Busy: a run is in progress")).toBeInTheDocument();
    expect(within(preflight).queryByText("Refused")).toBeNull();
    const detail = await screen.findByRole("region", { name: `Run ${RUN_RUNNING.run_id}` });
    expect(
      detail.compareDocumentPosition(preflight) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const start = screen.getByRole("button", { name: /Start testbed run/ });
    expect(start).toHaveAttribute("disabled", "");
    expect(posts(served.calls)).toEqual([]);
  });

  it("another refusal next to a run in progress still reads Refused", async () => {
    serve(
      routes({
        "GET /v1/demo/preflight": {
          status: 200,
          body: {
            ...PREFLIGHT_BUSY,
            checks: PREFLIGHT_BUSY.checks.map((c) =>
              c.id === "power" ? { ...c, passed: false, detail: "on battery" } : c,
            ),
          },
        },
        "GET /v1/demo/runs": { status: 200, body: list(RUN_RUNNING) },
        [`GET /v1/demo/runs/${RUN_RUNNING.run_id}`]: { status: 200, body: view(RUN_RUNNING) },
      }),
    );
    renderApp("/run");
    const preflight = await screen.findByRole("region", { name: "Preflight" });
    expect(await within(preflight).findByText("Refused")).toBeInTheDocument();
    expect(within(preflight).queryByText("Busy: a run is in progress")).toBeNull();
  });

  it("412: Not started, and the preflight shows the server's refusal", async () => {
    let refused = false;
    serve(
      routes({
        "GET /v1/demo/preflight": () => ({
          status: 200,
          body: refused ? PREFLIGHT_REFUSED : PREFLIGHT_READY,
        }),
        "POST /v1/demo/runs": () => {
          refused = true;
          return {
            status: 412,
            body: { detail: PREFLIGHT_REFUSED.refusal, preflight: PREFLIGHT_REFUSED },
          };
        },
      }),
    );
    renderApp("/run");
    const start = await screen.findByRole("button", { name: /Start testbed run/ });
    await waitFor(() => expect(start.hasAttribute("disabled")).toBe(false));
    fireEvent.click(start);
    fireEvent.click(await screen.findByRole("button", { name: "Start run" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("the preflight refused");
    const preflight = screen.getByRole("region", { name: "Preflight" });
    expect(await within(preflight).findByText("Refused")).toBeInTheDocument();
  });
});

describe("Testbed run: results", () => {
  it("a failed run reads Failed with its reason, never Passed", async () => {
    serve(
      routes({
        "GET /v1/demo/runs": { status: 200, body: list(RUN_FAILED) },
        [`GET /v1/demo/runs/${RUN_FAILED.run_id}`]: { status: 200, body: view(RUN_FAILED) },
      }),
    );
    renderApp("/run");
    const detail = await screen.findByRole("region", { name: `Run ${RUN_FAILED.run_id}` });
    const status = within(detail).getAllByRole("status")[0];
    expect(status).toHaveTextContent("Failed");
    expect(status).toHaveTextContent("the check reported FAIL 1/6 checks failed: slo");
    expect(detail.textContent).not.toMatch(/Passed/);
    expect(within(detail).getByText(/list p99 300.5 ms > 250 ms/)).toBeInTheDocument();
  });

  it("a passed run shows its own per-class results, labelled a functional check", async () => {
    serve(
      routes({
        "GET /v1/demo/runs": { status: 200, body: list(RUN_PASSED) },
        [`GET /v1/demo/runs/${RUN_PASSED.run_id}`]: { status: 200, body: view(RUN_PASSED) },
      }),
    );
    renderApp("/run");
    const detail = await screen.findByRole("region", { name: `Run ${RUN_PASSED.run_id}` });
    expect(within(detail).getAllByText("Passed").length).toBeGreaterThan(0);
    expect(detail).toHaveTextContent("functional check, not a measurement");
    const table = within(detail).getByRole("table", { name: /Per-class results/ });
    const rows = within(table).getAllByRole("row");
    expect(rows[2]).toHaveTextContent("list");
    expect(rows[2]).toHaveTextContent("no — over");
    expect(within(detail).getByText("Cleaned up")).toBeInTheDocument();
  });

  it("leftovers: the commands to run by hand; the console does not run them", async () => {
    const served = serve(
      routes({
        "GET /v1/demo/runs": { status: 200, body: list(RUN_LEFTOVERS) },
        [`GET /v1/demo/runs/${RUN_LEFTOVERS.run_id}`]: { status: 200, body: view(RUN_LEFTOVERS) },
      }),
    );
    renderApp("/run");
    const detail = await screen.findByRole("region", { name: `Run ${RUN_LEFTOVERS.run_id}` });
    expect(within(detail).getByText("Something was left behind")).toBeInTheDocument();
    expect(within(detail).getByText(/the console does not run them/)).toBeInTheDocument();
    for (const command of RUN_LEFTOVERS.cleanup.commands) {
      expect(within(detail).getByText(command)).toBeInTheDocument();
    }
    expect(posts(served.calls)).toEqual([]);
  });

  it("the run list selects earlier runs; the log is a labelled, focusable region", async () => {
    serve(
      routes({
        "GET /v1/demo/runs": { status: 200, body: list(RUN_PASSED, RUN_FAILED) },
        [`GET /v1/demo/runs/${RUN_PASSED.run_id}`]: { status: 200, body: view(RUN_PASSED) },
        [`GET /v1/demo/runs/${RUN_FAILED.run_id}`]: { status: 200, body: view(RUN_FAILED) },
      }),
    );
    renderApp("/run");
    await screen.findByRole("region", { name: `Run ${RUN_PASSED.run_id}` });
    const earlier = screen.getByRole("list", { name: "Earlier runs" });
    fireEvent.click(within(earlier).getByRole("button", { name: new RegExp(RUN_FAILED.run_id) }));
    const failed = await screen.findByRole("region", { name: `Run ${RUN_FAILED.run_id}` });
    const log = within(failed).getByRole("log");
    expect(log).toHaveAttribute("tabindex", "0");
  });
});
