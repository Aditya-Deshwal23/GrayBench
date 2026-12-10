// The Switchyard console against the REAL console API and `vite preview` (make console-e2e). On a
// machine without the testbed (CI) the testbed is "not answering" and the preflight refuses, which
// is the correct state there. Nothing here starts a run: every POST is blocked and fails the test.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const PAGES = [
  ["/overview", "Overview"],
  ["/testbed", "Testbed"],
  ["/run", "Testbed run"],
  ["/replay", "Traffic replay"],
  ["/results", "Results"],
  ["/picker", "Picker"],
  ["/fault-lab", "Fault lab"],
  ["/experiments", "Experiments"],
  ["/audit", "Audit trail"],
] as const;

async function guard(page: Page): Promise<string[]> {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`page error: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problems.push(`console error: ${m.text()}`);
  });
  await page.route("**/v1/demo/runs", async (route) => {
    if (route.request().method() !== "GET") {
      problems.push(`blocked ${route.request().method()} ${route.request().url()}`);
      await route.abort();
    } else {
      await route.continue();
    }
  });
  return problems;
}

async function open(page: Page, path: string, heading: string) {
  await page.goto(path);
  await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  await expect(page.getByRole("status", { name: /^Loading/ })).toHaveCount(0, { timeout: 20_000 });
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

for (const [path, heading] of PAGES) {
  test(`${heading}: loads with landmarks, no errors, nothing started`, async ({ page }) => {
    const problems = await guard(page);
    await open(page, path, heading);
    await expect(page.getByRole("banner")).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Pages" })).toBeVisible();
    await expect(page.getByRole("main")).toBeVisible();
    await page.waitForTimeout(500);
    expect(problems).toEqual([]);
  });
}

for (const theme of ["dark", "light"] as const) {
  for (const [path, heading] of PAGES) {
    test(`axe: 0 serious or critical issues on ${path} (${theme})`, async ({ page }) => {
      await page.goto("/overview");
      await page.evaluate((t) => window.localStorage.setItem("graybench.theme", t), theme);
      await open(page, path, heading);
      await page.waitForTimeout(500);
      expect(await axe(page)).toEqual([]);
    });
  }
}

test("keyboard: skip link, g chords, the palette and the shortcut sheet", async ({ page }) => {
  await open(page, "/overview", "Overview");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await page.keyboard.press("g");
  await page.keyboard.press("y");
  await expect(page).toHaveURL(/\/replay$/);
  await page.keyboard.press("g");
  await page.keyboard.press("r");
  await expect(page).toHaveURL(/\/run$/);
  await page.keyboard.press("ControlOrMeta+k");
  const palette = page.getByRole("combobox", { name: "Find a page or a terminal command" });
  await expect(palette).toBeFocused();
  await palette.fill("results");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/results$/);
  await page.keyboard.press("?");
  await expect(page.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("dark first; the theme switch persists across a reload", async ({ page }) => {
  await open(page, "/overview", "Overview");
  const bg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(await bg()).toBe("rgb(19, 32, 43)"); // Switchyard dark --bg #13202B
  await page.getByTestId("theme-toggle").click();
  expect(await bg()).toBe("rgb(237, 241, 243)"); // light --bg #EDF1F3
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.dataset["theme"])).toBe("light");
});

test("replay: recorded, paused on load; Play and Space move it; never autoplays", async ({
  page,
}) => {
  await open(page, "/replay", "Traffic replay");
  await expect(
    page.getByText("A replay of a run recorded on 8 Dec 2026 — not new traffic.", { exact: false }),
  ).toBeVisible();
  const slider = page.getByRole("slider", { name: "Replay position in seconds" });
  const start = await slider.inputValue();
  await page.waitForTimeout(1000);
  expect(await slider.inputValue()).toBe(start);
  await page.getByRole("button", { name: "Play" }).click();
  await page.waitForTimeout(600);
  await page.getByRole("button", { name: "Pause" }).click();
  expect(Number(await slider.inputValue())).toBeGreaterThan(Number(start));
  const paused = await slider.inputValue();
  await page.locator("h1").click();
  await page.keyboard.press("ArrowRight");
  expect(Number(await slider.inputValue())).toBeCloseTo(Number(paused) + 1, 1);
});

test("testbed run: refused or ready, the start never fires by itself", async ({ page }) => {
  const problems = await guard(page);
  await open(page, "/run", "Testbed run");
  const preflight = page.getByRole("region", { name: "Preflight" });
  await expect(
    preflight.getByText(/Ready: every check passed|Refused|Busy: a run is in progress/),
  ).toBeVisible();
  const start = page.getByRole("button", { name: /Start testbed run/ });
  if ((await preflight.getByText(/Refused|Busy: a run is in progress/).count()) > 0)
    await expect(start).toBeDisabled();
  await page.waitForTimeout(1500);
  expect(problems).toEqual([]);
});

test.describe("390 px wide", () => {
  test.use({ viewport: { width: 390, height: 844 } });
  for (const [path, heading] of PAGES) {
    test(`${path}: no horizontal page overflow`, async ({ page }) => {
      await open(page, path, heading);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      );
      expect(overflow).toBeLessThanOrEqual(1);
    });
  }
});
