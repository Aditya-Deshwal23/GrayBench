// Performance budget (ui-context §9): the initial JavaScript (entry + its static imports) must be
// ≤ 300 KB gzipped. Since C3 stage 2 (D-067) the console draws its charts as plain SVG and canvas;
// Observable Plot was removed, so no chart library may appear in the bundle at all.
// Reads dist/.vite/manifest.json from `vite build`.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const here = dirname(fileURLToPath(import.meta.url));
const DIST = resolve(here, "../dist");
const BUDGET_BYTES = 300 * 1024;
const manifest = JSON.parse(readFileSync(resolve(DIST, ".vite/manifest.json"), "utf8"));

const entries = Object.entries(manifest).filter(([, chunk]) => chunk.isEntry);
const initial = new Set();
const visit = (key) => {
  if (initial.has(key)) return;
  initial.add(key);
  for (const dep of manifest[key]?.imports ?? []) visit(dep);
};
for (const [key] of entries) visit(key);

let total = 0;
const lines = [];
for (const key of initial) {
  const file = manifest[key].file;
  if (!file.endsWith(".js")) continue;
  const gz = gzipSync(readFileSync(resolve(DIST, file))).length;
  total += gz;
  lines.push(`  ${file}  ${(gz / 1024).toFixed(1)} KB gz`);
}
const chartLibraries = Object.keys(manifest).filter(
  (key) => key.includes("@observablehq/plot") || key.includes("node_modules/d3"),
);
console.log(`initial JS (entry + static imports):\n${lines.join("\n")}`);
console.log(`total ${(total / 1024).toFixed(1)} KB gzipped (budget ${BUDGET_BYTES / 1024} KB)`);
console.log(
  `chart libraries in the bundle: ${chartLibraries.length ? chartLibraries.join(", ") : "none"}`,
);
if (total > BUDGET_BYTES || chartLibraries.length) {
  console.error("bundle check FAILED");
  process.exit(1);
}
console.log("bundle check OK");
