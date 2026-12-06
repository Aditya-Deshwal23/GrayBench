// Overview, Picker and the planned sections rendered in the real shell from REAL API responses.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { REAL_ROUTES, fixtures, renderApp, serve, type Routes } from "./helpers";

const GATE_ORDER = ["G-A", "G-B0", "G-C0", "Enforce", "G-P", "PREREG-R", "G-B2"];

describe("Overview (real /v1/overview, /v1/testbed, /v1/runs/current)", () => {
  beforeEach(() => {
    serve(REAL_ROUTES);
  });

  it("gate rail: seven gates in brief §G1 order with status word and reason", async () => {
    renderApp("/overview");
    const rail = await screen.findByRole("list", { name: "Gates (brief §G1 order)" });
    const buttons = within(rail).getAllByRole("button", { expanded: false });
    expect(buttons.map((b) => b.querySelector("code")?.textContent)).toEqual(GATE_ORDER);
    for (const gate of fixtures.overview.gates) {
      const row = buttons.find((b) => b.querySelector("code")?.textContent === gate.id);
      expect(row).toHaveTextContent(gate.reason);
      expect(row).toHaveTextContent(gate.status === "in_progress" ? "in progress" : gate.status);
    }
  });

  it("a blocked gate shows the quoted record when expanded", async () => {
    renderApp("/overview");
    const rail = await screen.findByRole("list", { name: "Gates (brief §G1 order)" });
    const gate = fixtures.overview.gates.find((g) => g.status === "blocked");
    if (!gate) throw new Error("fixture has no blocked gate");
    const button = within(rail)
      .getAllByRole("button")
      .find((b) => b.querySelector("code")?.textContent === gate.id);
    if (!button) throw new Error("gate row missing");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    const quote = gate.blocked_by[0]?.quote ?? "";
    expect(screen.getByText(quote)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: `Blocked by ${gate.blocked_by[0]?.record}` }),
    ).toBeInTheDocument();
  });

  it("Gate A, repository, hosts, last runs with the dirty flag, evidence summary", async () => {
    renderApp("/overview");
    const gateA = await screen.findByRole("region", { name: "Gate A interviews" });
    const g = fixtures.overview.gate_a;
    expect(gateA).toHaveTextContent(`${g.complete_in_persona} of ${g.required}`);
    expect(gateA).toHaveTextContent(`≥ ${g.pass_threshold} of ${g.required}`);
    const repo = screen.getByRole("region", { name: "Repository" });
    expect(repo).toHaveTextContent(fixtures.overview.repo.head?.sha_short ?? "missing");
    const runs = screen.getByRole("table", { name: "Last 5 run attempts" });
    const bodyRows = within(runs).getAllByRole("row").slice(2);
    expect(bodyRows).toHaveLength(fixtures.overview.latest_runs.length);
    expect(runs).toHaveTextContent("rejected_baseline"); // failed attempts are listed
    const dirty = fixtures.overview.latest_runs[0]?.dirty;
    expect(bodyRows[0]).toHaveTextContent(dirty ? "yes" : "no");
    const hosts = screen.getByRole("table", { name: "Hosts (D-042)" });
    expect(hosts).toHaveTextContent("measurement");
    expect(screen.getByRole("table", { name: "Evidence levels" })).toBeInTheDocument();
  });

  it("testbed health from live kubectl data, and the current run idle with the last run", async () => {
    renderApp("/overview");
    const table = await screen.findByRole("table", {
      name: "Testbed components (live kubectl get)",
    });
    for (const d of fixtures.testbed.live.deployments) expect(table).toHaveTextContent(d.name);
    const current = screen.getByRole("region", { name: "Current run" });
    await waitFor(() => expect(current).toHaveTextContent("Idle"));
    expect(current).toHaveTextContent(fixtures.runsCurrent.last_run?.run_id ?? "missing");
  });

  it("testbed unavailable: the API's reason, verbatim, and the command that starts it", async () => {
    serve({ ...REAL_ROUTES, "/v1/testbed": { status: 200, body: fixtures.testbedUnavailable } });
    renderApp("/overview");
    const panel = await screen.findByRole("region", { name: "Testbed health" });
    await waitFor(() => expect(panel).toHaveTextContent("unavailable"));
    expect(panel).toHaveTextContent(fixtures.testbedUnavailable.live.reason ?? "missing");
    expect(
      within(panel).getByRole("button", { name: /Copy command: make up/ }),
    ).toBeInTheDocument();
  });

  it("network failure: the error state with Retry (client-side; no data saved)", async () => {
    const routes: Routes = { ...REAL_ROUTES };
    delete routes["/v1/overview"];
    serve(routes);
    renderApp("/overview");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("network error");
    expect(within(alert).getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});

describe("Picker inspector (real /v1/picker/state)", () => {
  beforeEach(() => {
    serve(REAL_ROUTES);
  });

  it("is planned: milestone, chain with statuses, disabled controls, catalog names", async () => {
    renderApp("/picker");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Picker inspector" }),
    ).toBeInTheDocument();
    const planned = await screen.findByRole("region", { name: "Picker state (planned)" });
    const state = fixtures.pickerState;
    expect(planned).toHaveTextContent(`planned (${state.planned.building_milestone.id})`);
    for (const label of ["Mode ▾", "Scope ▾", "Gateway ▾"]) {
      expect(screen.getByRole("button", { name: label })).toHaveAttribute("aria-disabled", "true");
    }
    const chain = within(planned).getByRole("list", { name: "Prerequisite chain" });
    expect(within(chain).getAllByRole("listitem")).toHaveLength(
      state.planned.prerequisite_chain.length,
    );
    for (const title of [
      "Cell matrix (pod × class)",
      "Guards",
      "Probe budget",
      "Transitions",
      "Fail-open by reason",
      "Receipt rejects",
      "Cap releases",
      "Share estimates",
      "Exchange ages",
      "Class-table hash and mode",
    ]) {
      expect(screen.getByRole("region", { name: title })).toHaveTextContent("planned");
    }
    const catalog = screen.getByRole("region", { name: "Full metric catalog (R-021)" });
    expect(within(catalog).getAllByRole("listitem")).toHaveLength(state.catalog.length);
  });
});

describe("Sections built later show the planned state from the real chain", () => {
  it.each([
    ["/experiments", "Experiments", "M12.3", "C3"],
    ["/results", "Results", "M12.3", "C3"],
    ["/run-monitor", "Run monitor", "M12.4", "C3"],
    ["/testbed", "Testbed", "M12.4", "C3"],
    ["/audit", "Audit", "M12.4", "C4"],
  ])("%s → planned (%s, %s)", async (path, label, milestone, task) => {
    serve(REAL_ROUTES);
    renderApp(path);
    const region = await screen.findByRole("region", {
      name: `${label} — screen not built yet (planned)`,
    });
    expect(region).toHaveTextContent(`planned (${milestone})`);
    expect(region).toHaveTextContent(`console task ${task}`);
    expect(region.querySelector("table")).toBeNull();
  });

  it("an API error on the chain shows the real request id", async () => {
    const source = fixtures.errorChainSource;
    serve({
      ...REAL_ROUTES,
      "/v1/milestones/M12.3/chain": {
        status: source.http_status,
        body: fixtures.errorChain,
        requestId: source.request_id,
      },
    });
    renderApp("/experiments");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(source.request_id ?? "missing");
  });
});
