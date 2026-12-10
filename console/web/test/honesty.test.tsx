// Research-integrity checks of the product UI (UI-A2, UI-A3): every kind of data is labelled and
// kept apart; the recorded run is never presented as new traffic and never autoplays; Coming-later
// areas have no numbers and no controls; no task, gate, decision or evidence codes appear; the
// picker page shows no fictional state. These tests fail if a label is removed.
import { act, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { PAGES, fixtures, realRoutes, renderApp, serve } from "./helpers";
import { RUN_PASSED, list, view } from "./synthetic";

const CODES =
  /\bD-0\d\d\b|\bR-0\d\d\b|\bAT-[A-Z]\d|\bP-M\d|\bP-OPS|\bM\d+\.\d\b|\bG-(?:A|B0|C0|P|B2)\b|\bGate [A-Z]\b|\bPREREG\d|\b(?:SRC|UNIT|SIM|SEP|PROXY|K8S|K8S-dev|RFAULT|CUST|PROD)\b/;

beforeEach(() => {
  window.localStorage.clear();
  serve({
    ...realRoutes(),
    "GET /v1/demo/runs": { status: 200, body: list(RUN_PASSED) },
    [`GET /v1/demo/runs/${RUN_PASSED.run_id}`]: { status: 200, body: view(RUN_PASSED) },
  });
});

async function page(path: string): Promise<HTMLElement> {
  renderApp(path);
  const main = await screen.findByRole("main");
  await screen.findByRole("heading", { level: 1 });
  return main;
}

describe("labels and separation", () => {
  it("Traffic replay: Recorded run with date, machine and run id; not new traffic; paused", async () => {
    const main = await page("/replay");
    const run = fixtures.recordedRun.run;
    const head = await within(main).findByText(/A replay of a run recorded on 8 Dec 2026/);
    expect(head).toHaveTextContent("not new traffic");
    expect(within(main).getAllByText("Recorded run")[0]).toHaveAttribute("data-kind", "recorded");
    expect(main).toHaveTextContent(run.machine);
    expect(main).toHaveTextContent(run.run_id);
    const play = within(main).getByRole("button", { name: "Play" });
    expect(play).toHaveAttribute("aria-pressed", "false");
    const position = within(main).getByRole("slider", { name: "Replay position in seconds" });
    const before = (position as HTMLInputElement).value;
    await act(async () => {
      await new Promise((r) => setTimeout(r, 200));
    });
    expect((position as HTMLInputElement).value).toBe(before); // no autoplay
    // the documented opening position: first send after the warm-up with ≥ 3 in flight
    expect(Number(before)).toBeCloseTo(60.077, 2);
    expect(within(main).getByText("91830-3218")).toBeInTheDocument();
  });

  it("Results: three sections, each with its own label, never mixed in one table", async () => {
    const main = await page("/results");
    const sim = await within(main).findByRole("region", { name: /^Simulation/ });
    const recorded = await within(main).findByRole("region", { name: /^Recorded run/ });
    const runs = await within(main).findByRole("region", {
      name: "Testbed runs from this console",
    });
    expect(within(sim).getByText("Simulation")).toHaveAttribute("data-kind", "simulation");
    expect(within(recorded).getByText("Recorded run")).toHaveAttribute("data-kind", "recorded");
    expect(within(runs).getByText("Testbed run")).toHaveAttribute("data-kind", "testbed");
    expect(within(sim).queryByText("Recorded run")).toBeNull();
    expect(within(sim).queryByText("Testbed run")).toBeNull();
    expect(within(recorded).queryByText("Simulation")).toBeNull();
    expect(within(runs).queryByText("Simulation")).toBeNull();
    expect((await within(runs).findAllByText(RUN_PASSED.run_id)).length).toBe(2); // two classes
    expect(runs).toHaveTextContent("functional checks, not measurements");
  });

  it("Overview: every card says its kind; the console run is a functional check", async () => {
    const main = await page("/overview");
    for (const name of ["Fresh testbed run", "Traffic replay", "Simulation results"]) {
      expect(await within(main).findByRole("heading", { name })).toBeInTheDocument();
    }
    expect(main).toHaveTextContent("Development machine — not a measurement");
    expect(main).toHaveTextContent("Frozen simulator — never real traffic");
  });
});

describe("Coming later and honesty", () => {
  it.each(["/fault-lab", "/experiments", "/audit"])(
    "%s: Coming later, no numbers, no controls",
    async (path) => {
      const main = await page(path);
      expect(within(main).getByText("Coming later")).toHaveAttribute("data-kind", "later");
      expect(main.textContent).not.toMatch(/\d/);
      expect(within(main).queryAllByRole("button")).toEqual([]);
      expect(main.querySelectorAll("input, select, textarea, button, a")).toHaveLength(0);
    },
  );

  it("Picker: the stub and the not-implemented algorithm; no fictional picker state", async () => {
    const main = await page("/picker");
    expect(await within(main).findByText("Functional stub")).toBeInTheDocument();
    expect(within(main).getByText(/Not implemented outside simulation/)).toBeInTheDocument();
    expect(main).toHaveTextContent("No live picker state exists to show");
    const later = within(main).getByRole("region", { name: /live state/ });
    expect(later.textContent).not.toMatch(/\d/);
    expect(later.querySelectorAll("input, select, textarea, button")).toHaveLength(0);
    expect(within(main).getByText("Recorded routing check of the stub")).toBeInTheDocument();
    expect(main).toHaveTextContent("Functional check on a development machine, not a measurement");
  });

  it.each(PAGES)("%s shows no task, gate, decision or evidence codes", async (path) => {
    await page(path);
    await act(async () => {
      await new Promise((r) => setTimeout(r, 50));
    });
    const text = document.body.textContent ?? "";
    expect(text.match(CODES)?.[0] ?? null).toBeNull();
  });
});
