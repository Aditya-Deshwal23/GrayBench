import { describe, expect, it } from "vitest";
import { toCsv } from "../src/lib/csv";
import { fuzzyFilter, fuzzyScore } from "../src/lib/fuzzy";
import { shortSha } from "../src/lib/hash";
import { isTypingTarget } from "../src/lib/keyboard";
import { ageSeconds, formatAge, formatStamp } from "../src/lib/time";
import { formatMs, formatNumber } from "../src/lib/units";

describe("lib", () => {
  it("fuzzy: ordered subsequence, word starts rank first, no match is null", () => {
    expect(fuzzyScore("pk", "Picker")).not.toBeNull();
    expect(fuzzyScore("zz", "Picker")).toBeNull();
    const ranked = fuzzyFilter(["Run monitor", "Results", "Experiments"], "res", (x) => x);
    expect(ranked[0]).toBe("Results");
  });

  it("csv quotes commas, quotes and newlines", () => {
    expect(toCsv(["a", "b"], [["x,y", 'say "hi"']])).toBe('a,b\r\n"x,y","say ""hi"""\r\n');
  });

  it("time: ages from the same wall clock; unknown is —", () => {
    const now = Date.parse("2026-12-06T10:00:10Z");
    expect(ageSeconds("2026-12-06T10:00:00Z", now)).toBe(10);
    expect(ageSeconds(null, now)).toBeNull();
    expect(formatAge(null)).toBe("—");
    expect(formatAge(125)).toBe("2 min ago");
    expect(formatStamp("2026-12-05T15:26:07.534063Z")).toBe("2026-12-05 15:26:07Z");
  });

  it("units and hashes", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatMs(3015)).toBe("3.02");
    expect(shortSha("25d50acf40fd1231301fc0918c31260b6a20db82")).toBe("25d50ac");
  });

  it("keyboard shortcuts never fire while typing", () => {
    const input = document.createElement("input");
    const box = document.createElement("input");
    box.type = "checkbox";
    expect(isTypingTarget(input)).toBe(true);
    expect(isTypingTarget(box)).toBe(false);
  });
});
