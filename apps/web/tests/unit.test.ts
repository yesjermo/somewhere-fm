import { describe, expect, it } from "vitest";
import { REVEAL_MESSAGES } from "@/components/matching/MatchReveal";
import { preferredDistance } from "@/lib/network/engine";
import { hash01, hourLabel, label, monthShort, pct, place } from "@/lib/format";
import { parseOcrLines, parseWrappedTwin } from "@/lib/ocr";
import { describe as describeHalf, joinedLabel } from "@/components/wrapped/parts";

describe("preferredDistance", () => {
  it("maps similarity 1 to d_min and 0 to d_max", () => {
    expect(preferredDistance(1)).toBe(70);
    expect(preferredDistance(0)).toBe(340);
    expect(preferredDistance(0.5)).toBe(205);
  });
  it("is monotonically decreasing in similarity", () => {
    let prev = Infinity;
    for (let s = 0; s <= 1.0001; s += 0.05) {
      const d = preferredDistance(s);
      expect(d).toBeLessThanOrEqual(prev);
      prev = d;
    }
  });
  it("clamps out-of-range similarity", () => {
    expect(preferredDistance(1.7)).toBe(70);
    expect(preferredDistance(-3)).toBe(340);
  });
});

describe("format helpers", () => {
  it("formats percentages and missing values", () => {
    expect(pct(0.714)).toBe("71%");
    expect(pct(null)).toBe("—");
  });
  it("labels with optional age", () => {
    expect(label({ alias: "mei", age: 22 })).toBe("mei, 22");
    expect(label({ alias: "mei", age: null })).toBe("mei");
  });
  it("falls back to 'somewhere'", () => {
    expect(place({ city: null, country: null })).toBe("somewhere");
    expect(place({ city: "tokyo", country: "japan" })).toBe("tokyo, japan");
  });
  it("formats months and hours", () => {
    expect(monthShort("2024-03")).toBe("mar 24");
    expect(hourLabel(25)).toBe("01:00");
    expect(hourLabel(-1)).toBe("23:00");
  });
  it("hashes deterministically into [0, 1)", () => {
    expect(hash01("demo-you")).toBe(hash01("demo-you"));
    for (const s of ["a", "b", "demo-mei", "u0001"]) {
      const v = hash01(s);
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThan(1);
    }
  });
});

describe("parseOcrLines", () => {
  it("reads 'artist - title' and 'title by artist'", () => {
    const rows = parseOcrLines("Slowdive - When the Sun Hits\nFade Into You by Mazzy Star\n12:04\nRecently played");
    expect(rows).toEqual([
      { artist: "slowdive", title: "when the sun hits" },
      { artist: "mazzy star", title: "fade into you" },
    ]);
  });
  it("ignores noise and caps at 20 rows", () => {
    const text = Array.from({ length: 30 }, (_, i) => `artist ${i} - song ${i}`).join("\n");
    expect(parseOcrLines(text)).toHaveLength(20);
    expect(parseOcrLines("•••\n\n  \nok")).toEqual([]);
  });
});

describe("match reveal copy", () => {
  it("starts with the searching message and ends with the tagline", () => {
    expect(REVEAL_MESSAGES[0]).toBe("looking for someone like you...");
    expect(REVEAL_MESSAGES.at(-1)).toBe("someone, somewhere, listens like you.");
  });
});

describe("wrapped card text", () => {
  it("formats joined dates", () => {
    expect(joinedLabel("2018-10")).toBe("oct 2018");
    expect(joinedLabel("2018")).toBe("2018");
    expect(joinedLabel(undefined)).toBeNull();
  });
  it("describes a card half, preferring city over country", () => {
    expect(describeHalf({ city: "helsinki", country: "finland", age: 24, zodiac: "gemini", joined: "2019-03", artists: ["a", "b"] })).toBe("helsinki · 24 · gemini · joined mar 2019 · a, b");
    expect(describeHalf({ country: "finland" }, false)).toBe("finland");
    expect(describeHalf({})).toBe("nothing yet");
  });
});

describe("parseWrappedTwin", () => {
  it("reads a labelled card", () => {
    const g = parseWrappedTwin("Your Wrapped Twin\nFrom Helsinki, Finland\n24 years old\nGemini\nJoined October 2018\nTop artists\n1. Tiffany Day\n2. 2hollis\n3. Charli xcx\nTop genre: hyperpop");
    expect(g).toEqual({ city: "Helsinki", country: "Finland", age: 24, zodiac: "gemini", joined: "2018-10", artists: ["tiffany day", "2hollis", "charli xcx"], genre: "hyperpop" });
  });
  it("reads a comment-style line", () => {
    const g = parseWrappedTwin("my twin is from Oklahoma City, 26, Capricorn, joined in 2018");
    expect(g.city).toBe("Oklahoma City");
    expect(g.age).toBe(26);
    expect(g.zodiac).toBe("capricorn");
    expect(g.joined).toBe("2018");
  });
  it("doesn't take a star sign for a country", () => {
    expect(parseWrappedTwin("from Aachen, Capricorn")).toEqual({ city: "Aachen", zodiac: "capricorn" });
  });
  it("returns nothing for unrelated text", () => {
    expect(parseWrappedTwin("12:04\nRecently played\nsettings")).toEqual({});
  });
});
