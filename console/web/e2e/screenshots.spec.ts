// Documentation screenshots (not tests of behaviour): the Switchyard console's pages in both themes
// at 1440 × 900, real data from this machine (its real testbed state, whatever it is), into
// docs/design/screens/ (make console-screens). Nothing is started.
import { expect, test } from "@playwright/test";

const OUT = "../../docs/design/screens";

for (const theme of ["dark", "light"] as const) {
  for (const [name, path, heading] of [
    ["overview", "/overview", "Overview"],
    ["testbed-run", "/run", "Testbed run"],
    ["replay", "/replay", "Traffic replay"],
    ["results", "/results", "Results"],
    ["picker", "/picker", "Picker"],
  ] as const) {
    test(`${name} (${theme})`, async ({ page }) => {
      await page.goto("/overview");
      await page.evaluate((t) => window.localStorage.setItem("graybench.theme", t), theme);
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByRole("status", { name: /^Loading/ })).toHaveCount(0);
      await page.waitForTimeout(1500);
      await page.screenshot({ path: `${OUT}/${name}-${theme}.png` });
    });
  }
}
