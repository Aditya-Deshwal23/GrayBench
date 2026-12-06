// Documentation screenshots (not tests of behaviour): Overview and Picker, both themes, 1440 × 900,
// real data from this machine, into docs/design/screens/ (make console-screens).
import { expect, test } from "@playwright/test";

const OUT = "../../docs/design/screens";

for (const scheme of ["light", "dark"] as const) {
  for (const [name, path, heading] of [
    ["overview", "/overview", "Overview"],
    ["picker", "/picker", "Picker inspector"],
  ] as const) {
    test(`${name} (${scheme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByRole("status", { name: /^Loading/ })).toHaveCount(0);
      await page.waitForTimeout(1500);
      await page.screenshot({ path: `${OUT}/${name}-${scheme}.png` });
    });
  }
}
