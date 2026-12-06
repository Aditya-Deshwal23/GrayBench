// AppShell: landmarks, rail tree from /v1/experiments, top-bar chips, keyboard map, tabs, drawers.
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { REAL_ROUTES, fixtures, renderApp, serve } from "./helpers";

beforeEach(() => {
  serve(REAL_ROUTES);
});

function key(k: string, extra: Partial<KeyboardEventInit> = {}) {
  act(() => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, ...extra }));
  });
}

describe("AppShell", () => {
  it("has the landmarks, a skip link and the seven sections plus the experiment tree", async () => {
    renderApp("/overview");
    expect(await screen.findByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Skip to main content" })).toBeInTheDocument();
    const tree = screen.getByRole("tree", { name: "Sections and experiments" });
    for (const name of [
      "Overview",
      "Experiments",
      "Run monitor",
      "Results",
      "Picker",
      "Testbed",
      "Audit",
    ]) {
      expect(within(tree).getByRole("treeitem", { name })).toBeInTheDocument();
    }
    for (const e of fixtures.experiments.experiments) {
      expect(await within(tree).findByRole("treeitem", { name: e.id })).toBeInTheDocument();
    }
    for (const p of fixtures.experiments.planned) {
      expect(
        within(tree).getByRole("treeitem", {
          name: (name) => name.startsWith(p.title) && name.endsWith("planned"),
        }),
      ).toBeInTheDocument();
    }
    expect(within(tree).getByRole("treeitem", { name: "Overview" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("top bar: EG version from /v1/testbed and the picker badge planned (M7.4)", async () => {
    renderApp("/overview");
    expect(
      await screen.findByRole("button", { name: /^EG v1.9.4 \(Envoy Gateway\)/ }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Picker: planned (M7.4)" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent("overview");
  });

  it("rail keyboard: arrows, End, Enter navigate; ← collapses the experiment group", async () => {
    renderApp("/overview");
    const tree = await screen.findByRole("tree");
    const overview = within(tree).getByRole("treeitem", { name: "Overview" });
    overview.focus();
    fireEvent.keyDown(overview, { key: "ArrowDown" });
    const experiments = within(tree).getByRole("treeitem", { name: "Experiments" });
    expect(document.activeElement).toBe(experiments);
    fireEvent.keyDown(experiments, { key: "ArrowLeft" });
    expect(experiments).toHaveAttribute("aria-expanded", "false");
    fireEvent.keyDown(experiments, { key: "End" });
    const audit = within(tree).getByRole("treeitem", { name: "Audit" });
    expect(document.activeElement).toBe(audit);
    fireEvent.keyDown(audit, { key: "Enter" });
    expect(await screen.findByRole("heading", { level: 1, name: "Audit" })).toBeInTheDocument();
  });

  it("g p / g o jump; [ and ] switch tabs; ? opens the shortcut sheet", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    key("g");
    key("p");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Picker inspector" }),
    ).toBeInTheDocument();
    const tabs = screen.getByRole("tablist", { name: "Open tabs" });
    expect(
      within(tabs)
        .getAllByRole("tab")
        .map((t) => t.textContent),
    ).toEqual(["Overview", "Picker"]);
    key("[");
    expect(await screen.findByRole("heading", { level: 1, name: "Overview" })).toBeInTheDocument();
    key("]");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Picker inspector" }),
    ).toBeInTheDocument();
    key("?");
    expect(await screen.findByRole("dialog", { name: "Keyboard shortcuts" })).toBeInTheDocument();
  });

  it(". toggles the inspector; ` toggles the event console; ⌘K opens the palette", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    key(".");
    expect(await screen.findByRole("dialog", { name: "Inspector" })).toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    key("`");
    expect(screen.getByRole("region", { name: "Event console" })).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Run stream events" })).toBeInTheDocument();
    key("k", { metaKey: true });
    const input = await screen.findByRole("combobox");
    fireEvent.change(input, { target: { value: "picker" } });
    const listbox = screen.getByRole("listbox", { name: "Results" });
    expect(within(listbox).getAllByRole("option")[0]).toHaveTextContent("Picker");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(
      await screen.findByRole("heading", { level: 1, name: "Picker inspector" }),
    ).toBeInTheDocument();
  });

  it("the palette copies run ids and commands; it never mutates", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    key("k", { ctrlKey: true });
    const input = await screen.findByRole("combobox");
    const run = fixtures.overview.latest_runs[0]?.run_id ?? "";
    fireEvent.change(input, { target: { value: run } });
    const option = await screen.findByRole("option", { name: new RegExp(run) });
    expect(option).toHaveTextContent("copy");
    const actions = within(screen.getByRole("listbox"))
      .getAllByRole("option")
      .map((o) => o.textContent ?? "");
    expect(actions.every((a) => a.endsWith("copy") || a.endsWith("go to"))).toBe(true);
  });
});
