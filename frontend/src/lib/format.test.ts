import { describe, expect, it } from "vitest";

import { eurCompact, percent } from "./format";

describe("display formatting", () => {
  it("keeps small amounts exact and shortens large ones", () => {
    expect(eurCompact(6624.4)).toMatch(/^6\s?624 €$/);
    expect(eurCompact(856_000)).toMatch(/^856 E €$/);
    expect(eurCompact(42_056_368)).toMatch(/^42,1 M €$/);
    expect(eurCompact(null)).toBe("–");
  });
  it("formats ratios as Hungarian percent", () => {
    expect(percent(0.2463)).toMatch(/^24,6\s?%$/);
  });
});
