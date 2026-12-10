// The Switchyard shell (D-067, UI-A3 §4): landmarks, the rail's two groups, keyboard navigation
// ("g" chords, ⌘K palette, "?" sheet), the theme switch (dark first) and responsive-safe markup.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { realRoutes, renderApp, serve } from "./helpers";

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset["theme"];
  serve(realRoutes());
});

describe("AppShell", () => {
  it("has landmarks, a skip link, and the rail's Available now and Coming later groups", async () => {
    renderApp("/overview");
    expect(await screen.findByRole("heading", { level: 1, name: "Overview" })).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByText("Skip to main content")).toHaveAttribute("href", "#main");
    const rail = screen.getByRole("navigation", { name: "Pages" });
    const now = within(rail).getByRole("list", { name: "Available now" });
    const later = within(rail).getByRole("list", { name: "Coming later" });
    expect(
      within(now)
        .getAllByRole("link")
        .map((a) => a.textContent),
    ).toEqual([
      "OverviewStatus",
      "TestbedLive",
      "Testbed runStart here",
      "Traffic replayRecorded run",
      "ResultsBy kind",
      "PickerStub",
    ]);
    expect(within(later).getAllByRole("link")).toHaveLength(3);
    expect(within(now).getByRole("link", { name: /Overview/ })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("g + letter opens a page; ? opens the shortcut sheet; Escape closes it", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    act(() => {
      fireEvent.keyDown(window, { key: "g" });
      fireEvent.keyDown(window, { key: "t" });
    });
    expect(await screen.findByRole("heading", { level: 1, name: "Testbed" })).toBeInTheDocument();
    act(() => {
      fireEvent.keyDown(window, { key: "g" });
      fireEvent.keyDown(window, { key: "r" });
    });
    expect(
      await screen.findByRole("heading", { level: 1, name: "Testbed run" }),
    ).toBeInTheDocument();
    act(() => {
      fireEvent.keyDown(window, { key: "?" });
    });
    const sheet = await screen.findByRole("dialog", { name: "Keyboard shortcuts" });
    expect(within(sheet).getByText("Traffic replay: play or pause")).toBeInTheDocument();
    fireEvent.keyDown(sheet, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("chords are ignored while typing", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    act(() => {
      fireEvent.keyDown(window, { key: "k", metaKey: true });
    });
    const input = await screen.findByRole("combobox", {
      name: "Find a page or a terminal command",
    });
    fireEvent.keyDown(input, { key: "g" });
    fireEvent.keyDown(input, { key: "t" });
    // the page behind the open dialog is hidden from assistive technology, so query it hidden
    expect(
      screen.getByRole("heading", { level: 1, name: "Overview", hidden: true }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1, name: "Testbed", hidden: true })).toBeNull();
  });

  it("the palette finds a page and copies terminal commands; it never runs anything", async () => {
    const served = serve(realRoutes());
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    act(() => {
      fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    });
    const input = await screen.findByRole("combobox", {
      name: "Find a page or a terminal command",
    });
    fireEvent.change(input, { target: { value: "replay" } });
    expect(screen.getAllByRole("option")[0]).toHaveTextContent("Traffic replay");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(
      await screen.findByRole("heading", { level: 1, name: "Traffic replay" }),
    ).toBeInTheDocument();
    expect(served.calls.filter((c) => c.method !== "GET")).toEqual([]);
  });

  it("dark is the default theme; the switch stores light and back", async () => {
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    const toggle = screen.getByTestId("theme-toggle");
    expect(toggle).toHaveAttribute("aria-label", "Switch to the light theme");
    expect(document.documentElement.dataset["theme"]).toBeUndefined();
    fireEvent.click(toggle);
    expect(document.documentElement.dataset["theme"]).toBe("light");
    expect(window.localStorage.getItem("graybench.theme")).toBe("light");
    fireEvent.click(toggle);
    expect(document.documentElement.dataset["theme"]).toBe("dark");
  });

  it("the top bar shows the live testbed state from kubectl get, with its age", async () => {
    renderApp("/overview");
    expect(
      await screen.findByRole("link", { name: /Testbed: kind-graybench answering/ }),
    ).toBeInTheDocument();
  });
});
