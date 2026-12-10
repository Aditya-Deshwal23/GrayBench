// Pure helpers: formatting, fuzzy search, CSV, ages; the replay core on the REAL recorded fixture
// (the documented opening position of docs/design/EXPLORATIONS.md); the live-topology summary on the
// REAL captured /v1/testbed response; plainCell of VERSIONS.md cells.
import { describe, expect, it } from "vitest";
import { toCsv } from "../src/lib/csv";
import type { RecordedRun } from "../src/lib/fixtures";
import { formatClock, formatDate, formatMs, formatPct, shortPod } from "../src/lib/format";
import { fuzzyFilter, fuzzyScore } from "../src/lib/fuzzy";
import { isTypingTarget } from "../src/lib/keyboard";
import {
  answered,
  defaultSelection,
  inFlight,
  indexRun,
  lowerBound,
  openingTime,
  progress,
  recent,
  request,
} from "../src/lib/replay";
import { ageSeconds, formatAge } from "../src/lib/time";
import { along, layoutYard, nearest, stripPath } from "../src/lib/yard";
import { summarize } from "../src/features/testbed/live";
import { plainCell } from "../src/features/testbed/TestbedScreen";
import { fixtures } from "./helpers";

const ix = indexRun(fixtures.recordedRun as unknown as RecordedRun);

describe("format", () => {
  it("milliseconds follow their size; unknown is —, never 0", () => {
    expect(formatMs(0.8)).toBe("0.80");
    expect(formatMs(21.74)).toBe("21.7");
    expect(formatMs(206.4)).toBe("206");
    expect(formatMs(null)).toBe("—");
    expect(formatPct(-4.01)).toBe("−4.0 %");
    expect(formatClock(240)).toBe("4:00");
    expect(formatDate("2026-12-08")).toBe("8 Dec 2026");
    expect(shortPod("svc-6b66f79-cbfpw")).toBe("svc-…-cbfpw");
  });

  it("fuzzy, csv, ages and typing targets", () => {
    expect(fuzzyScore("rpl", "Traffic replay")).not.toBeNull();
    expect(fuzzyScore("zz", "Overview")).toBeNull();
    expect(fuzzyFilter(["Testbed", "Testbed run"], "run", (s) => s)).toEqual(["Testbed run"]);
    expect(toCsv(["a"], [["x,y"]])).toBe('a\r\n"x,y"\r\n');
    expect(ageSeconds("2026-12-10T12:00:00Z", Date.parse("2026-12-10T12:00:07Z"))).toBe(7);
    expect(formatAge(null)).toBe("—");
    const input = document.createElement("input");
    expect(isTypingTarget(input)).toBe(true);
    input.type = "range";
    expect(isTypingTarget(input)).toBe(false);
  });
});

describe("replay core on the recorded run", () => {
  it("requests are ordered by send time; lowerBound is monotonic", () => {
    const t = ix.run.requests.columns.t_send_us;
    expect(ix.n).toBe(ix.run.run.sent);
    expect(t.every((v, i) => i === 0 || (t[i - 1] ?? 0) <= v)).toBe(true);
    expect(lowerBound(ix, 0)).toBe(0);
    expect(lowerBound(ix, Number.MAX_SAFE_INTEGER)).toBe(ix.n);
  });

  it("opening position and default selection are the documented ones", () => {
    const t0 = openingTime(ix);
    expect(t0).toBeCloseTo(60.077, 3);
    expect(inFlight(ix, t0).length).toBeGreaterThanOrEqual(3);
    expect(request(ix, defaultSelection(ix, t0)).lid).toBe("91830-3218");
  });

  it("in flight, answered, recent and progress agree with the records", () => {
    const t = 120;
    for (const i of inFlight(ix, t)) {
      const r = request(ix, i);
      expect(r.sentS).toBeLessThanOrEqual(t);
      expect(r.doneS ?? Infinity).toBeGreaterThan(t);
      const p = progress(ix, i, t);
      expect(p).toBeGreaterThanOrEqual(0);
      expect(p).toBeLessThanOrEqual(1);
    }
    for (const i of answered(ix, t - 1, t)) {
      const r = request(ix, i);
      expect(r.doneS ?? -1).toBeGreaterThan(t - 1);
      expect(r.doneS ?? Infinity).toBeLessThanOrEqual(t);
    }
    const last = recent(ix, t, 10);
    expect(last).toHaveLength(10);
    expect(request(ix, last[0] ?? 0).sentS).toBeLessThanOrEqual(t);
  });

  it("yard geometry: paths for every gateway × pod; along and nearest", () => {
    const geo = layoutYard(800, 300, 2, 5);
    expect(geo.paths).toHaveLength(2);
    expect(geo.paths[0]).toHaveLength(5);
    const path = geo.paths[0]?.[0] ?? [];
    expect(along(path, 0)).toEqual(path[0]);
    expect(along(path, 1)).toEqual(path.at(-1));
    expect(nearest([{ i: 7, x: 10, y: 10 }], 12, 11, 12)).toBe(7);
    expect(nearest([{ i: 7, x: 10, y: 10 }], 40, 40, 12)).toBe(-1);
    expect(stripPath([1, null, 2], 300, 52, 4)).toMatch(/^M50\.0,.*M250\.0,/);
  });
});

describe("live topology and version cells", () => {
  it("summarizes the real captured testbed response", () => {
    const s = summarize(fixtures.testbed.live);
    expect(s.answering).toBe(true);
    expect([s.svcReady, s.svc]).toEqual([5, 5]);
    expect([s.envoyReady, s.envoy]).toEqual([2, 2]);
    expect(s.nodes).toBe(3);
    expect(summarize(fixtures.testbedUnavailable.live).answering).toBe(false);
  });

  it("plainCell drops Markdown marks and the explanatory note", () => {
    expect(plainCell("**v1.9.4** (newest patch on the 1.9 line)")).toBe("v1.9.4");
    expect(plainCell("`docker.io/library/postgres:18.7-alpine@sha256:01` — note")).toBe(
      "docker.io/library/postgres:18.7-alpine@sha256:01",
    );
  });
});
