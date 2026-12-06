// Shell loads; keyboard paths through the rail, ⌘K, tabs and drawers; the theme toggle; axe with
// 0 serious or critical issues on Overview and Picker in both themes; no layout shift while the
// event console receives live SSE events. Real API (in CI the run and testbed endpoints answer
// "unavailable", which is the correct state there).
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const HEARTBEAT_WAIT_MS = 4500;

async function openOverview(page: Page) {
  await page.goto("/overview");
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Gates (brief §G1 order)" })).toBeVisible();
}

async function axe(page: Page) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  return result.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map(
      (v) =>
        `${v.id} (${v.impact}): ${v.nodes
          .map((n) => n.target.join(" "))
          .slice(0, 3)
          .join(" | ")}`,
    );
}

test("the shell loads with its landmarks, the seven gates and real data", async ({ page }) => {
  await openOverview(page);
  await expect(page.getByRole("banner")).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Sections" })).toBeVisible();
  await expect(page.getByRole("main")).toBeVisible();
  const gates = page
    .getByRole("list", { name: "Gates (brief §G1 order)" })
    .getByRole("button", { expanded: false });
  await expect(gates).toHaveCount(7);
  await expect(gates.locator("code")).toHaveText([
    "G-A",
    "G-B0",
    "G-C0",
    "Enforce",
    "G-P",
    "PREREG-R",
    "G-B2",
  ]);
  await expect(page.getByRole("button", { name: "Picker: planned (M7.4)" })).toBeVisible();
});

test("keyboard: rail tree, g-chords, tabs, ⌘K, inspector and shortcut sheet", async ({ page }) => {
  await openOverview(page);
  const tree = page.getByRole("tree", { name: "Sections and experiments" });
  await tree.getByRole("treeitem", { name: "Overview" }).focus();
  await page.keyboard.press("ArrowDown");
  await expect(tree.getByRole("treeitem", { name: "Experiments" })).toBeFocused();
  await page.keyboard.press("End");
  await expect(tree.getByRole("treeitem", { name: "Audit" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/audit$/);
  await expect(page.getByRole("heading", { level: 1, name: "Audit" })).toBeVisible();

  await page.locator("body").click({ position: { x: 700, y: 5 } });
  await page.keyboard.press("g");
  await page.keyboard.press("p");
  await expect(page).toHaveURL(/\/picker$/);
  await page.keyboard.press("g");
  await page.keyboard.press("o");
  await expect(page).toHaveURL(/\/overview$/);

  const tabs = page.getByRole("tablist", { name: "Open tabs" }).getByRole("tab");
  await expect(tabs).toHaveText(["Overview", "Audit", "Picker"]);
  await page.keyboard.press("[");
  await expect(page).toHaveURL(/\/picker$/);
  await page.keyboard.press("]");
  await expect(page).toHaveURL(/\/overview$/);

  await page.keyboard.press("ControlOrMeta+k");
  const palette = page.getByRole("combobox");
  await expect(palette).toBeFocused();
  await palette.fill("picker");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/picker$/);

  await page.keyboard.press(".");
  const inspector = page.getByRole("dialog", { name: "Inspector" });
  await expect(inspector).toBeVisible();
  for (let i = 0; i < 4; i += 1) await page.keyboard.press("Tab");
  expect(await inspector.evaluate((el) => el.contains(document.activeElement))).toBe(true); // focus trapped
  await page.keyboard.press("Escape");
  await expect(inspector).toBeHidden();

  await page.keyboard.press("?");
  await expect(page.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeVisible();
  await page.keyboard.press("Escape");
});

test("theme toggle switches and persists across a reload", async ({ page }) => {
  await openOverview(page);
  const toggle = page.getByTestId("theme-toggle");
  const before = (await page.evaluate(() => document.documentElement.dataset["theme"])) ?? "light";
  await toggle.click();
  const after = await page.evaluate(() => document.documentElement.dataset["theme"]);
  expect(after).not.toBe(before === "dark" ? "dark" : undefined);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.dataset["theme"])).toBe(after);
});

for (const scheme of ["light", "dark"] as const) {
  for (const path of ["/overview", "/picker"]) {
    test(`axe: 0 serious or critical issues on ${path} (${scheme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.getByRole("status", { name: /^Loading/ })).toHaveCount(0);
      await page.waitForTimeout(1000); // the lazily loaded chart and live chips settle
      expect(await axe(page)).toEqual([]);
    });
  }
}

test("no layout shift while the event console receives live events", async ({ page }) => {
  await openOverview(page);
  await page.locator("body").click({ position: { x: 700, y: 5 } });
  await page.keyboard.press("`");
  const consoleRegion = page.getByRole("region", { name: "Event console" });
  await expect(consoleRegion).toBeVisible();
  await consoleRegion.getByRole("checkbox", { name: "heartbeat" }).check();
  const log = page.getByRole("log", { name: "Run stream events" });
  const boxes = async () => ({
    main: await page.getByRole("main").boundingBox(),
    console: await consoleRegion.boundingBox(),
    log: await log.boundingBox(),
    gate: await page.getByRole("region", { name: "Gate rail" }).boundingBox(),
  });
  await expect(log.getByText("heartbeat").first()).toBeVisible({ timeout: HEARTBEAT_WAIT_MS });
  const first = await boxes();
  const count = await log.getByRole("listitem").count();
  await page.waitForTimeout(HEARTBEAT_WAIT_MS);
  expect(await log.getByRole("listitem").count()).toBeGreaterThan(count); // events arrived
  expect(await boxes()).toEqual(first); // and nothing moved or resized
});
