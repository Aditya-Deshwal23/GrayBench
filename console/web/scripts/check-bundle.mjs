// Performance budget (ui-context §9): the initial JavaScript (entry + its static imports) must be
// ≤ 300 KB gzipped, and Observable Plot must be loaded lazily (never in the initial chunks).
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
const plotInitial = [...initial].filter(
  (key) => key.includes("@observablehq/plot") || key.includes("/d3"),
);
const plotLazy = Object.entries(manifest).some(
  ([key, chunk]) => key.includes("@observablehq/plot") && chunk.isDynamicEntry,
);
console.log(`initial JS (entry + static imports):\n${lines.join("\n")}`);
console.log(`total ${(total / 1024).toFixed(1)} KB gzipped (budget ${BUDGET_BYTES / 1024} KB)`);
console.log(`Observable Plot: ${plotLazy ? "lazy (dynamic import)" : "NOT found as a lazy chunk"}`);
if (total > BUDGET_BYTES || plotInitial.length || !plotLazy) {
  console.error("bundle check FAILED");
  process.exit(1);
}
console.log("bundle check OK");
