// Drift and source checks (plain JS: they use Node APIs; no @types/node in the TS project):
// tokens.css = tokens.json; schema.d.ts = openapi.json; the favicon is the brand glyph; feature
// sources hold no numeric literals outside src/lib/constants.ts (only 0 and 1 are allowed).
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import { describe, expect, it } from "vitest";

const WEB = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ROOT = resolve(WEB, "../..");

function run(script) {
  return execFileSync(process.execPath, [join(WEB, "scripts", script), "--check"], {
    encoding: "utf8",
  });
}

function files(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

describe("drift", () => {
  it("src/design/tokens.css is generated from docs/design/tokens.json", () => {
    expect(run("gen-tokens.mjs")).toContain("tokens.css = tokens.json");
  });

  it("src/api/schema.d.ts is generated from console/api/openapi.json", () => {
    expect(run("gen-api.mjs")).toContain("schema.d.ts = openapi.json");
  });

  it("the favicon is the brand glyph, byte for byte", () => {
    const brand = readFileSync(join(ROOT, "docs/design/brand/glyph.svg"));
    const icon = readFileSync(join(WEB, "public/glyph.svg"));
    expect(icon.equals(brand)).toBe(true);
  });
});

describe("no numeric literals in feature sources", () => {
  it("src/features/** uses src/lib/constants.ts for every number except 0 and 1", () => {
    const offenders = [];
    for (const path of files(join(WEB, "src/features")).filter((p) => /\.tsx?$/.test(p))) {
      const source = ts.createSourceFile(
        path,
        readFileSync(path, "utf8"),
        ts.ScriptTarget.Latest,
        true,
      );
      const visit = (node) => {
        if (ts.isNumericLiteral(node) && !["0", "1"].includes(node.text)) {
          const { line } = source.getLineAndCharacterOfPosition(node.getStart());
          offenders.push(`${path.slice(WEB.length + 1)}:${line + 1} ${node.text}`);
        }
        ts.forEachChild(node, visit);
      };
      visit(source);
    }
    expect(offenders).toEqual([]);
  });
});
