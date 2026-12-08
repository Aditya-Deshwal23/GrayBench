// Screenshots of the stage-1 design explorations (task C3, D-056); opens each page from disk
// (file://, no server). Uses the Playwright already installed for console/web (no new dependency).
//
//   .tools/node/bin/node tools/design/shoot_explorations.mjs [docs/design/explorations/2026-12-08] [direction…]
//
// Per direction: replay and fault-lab in light and dark at 1440 x 900, and the replay at 390 px wide
// (full page, the direction's default theme). Fails on any page error or console error.
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../..");
const require = createRequire(path.join(root, "console/web/package.json"));
const { chromium } = require("@playwright/test");

const base = path.resolve(root, process.argv[2] ?? "docs/design/explorations/2026-12-08");
const only = process.argv.slice(3);
const DIRECTIONS = ["switchyard", "ledger", "plotter"].filter((d) => !only.length || only.includes(d));

const browser = await chromium.launch();
const problems = [];
for (const dir of DIRECTIONS) {
  const folder = path.join(base, dir);
  if (!existsSync(folder)) continue;
  const tokens = JSON.parse(readFileSync(path.join(folder, "tokens.json"), "utf8"));
  const out = path.join(folder, "screens");
  mkdirSync(out, { recursive: true });
  const shots = [];
  for (const theme of ["light", "dark"]) {
    shots.push({ page: "index.html", name: `replay-${theme}`, theme, w: 1440, h: 900, full: false });
    shots.push({ page: "fault-lab.html", name: `fault-lab-${theme}`, theme, w: 1440, h: 900, full: false });
  }
  shots.push({ page: "index.html", name: "replay-390", theme: tokens.default_theme, w: 390, h: 844, full: true });
  for (const s of shots) {
    const context = await browser.newContext({ viewport: { width: s.w, height: s.h }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.on("pageerror", (e) => problems.push(`${dir}/${s.name}: ${e.message}`));
    page.on("console", (m) => m.type() === "error" && problems.push(`${dir}/${s.name}: console ${m.text()}`));
    const url = pathToFileURL(path.join(folder, s.page)).href + `?theme=${s.theme}`;
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(out, `${s.name}.png`), fullPage: s.full });
    await context.close();
    console.log(`${dir}/screens/${s.name}.png`);
  }
}
await browser.close();
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
