import { describe, expect, it } from "vitest";

import waterfallTotal from "@/data/demo/waterfall_total.json";

import { toCsv } from "./csv";
import { waterfallSteps } from "./waterfall";

describe("waterfall layout", () => {
  it("each deduction bar spans from the previous total to the next", () => {
    const steps = waterfallSteps(waterfallTotal);
    expect(steps.map((s) => s.kind).join(",")).toBe("total,deduction,total,deduction,total,deduction,total,deduction,total");
    for (let i = 1; i < steps.length - 1; i += 2) {
      const before = steps[i - 1].end;
      const after = steps[i + 1].end;
      expect(Math.abs(Math.min(before, after) - steps[i].start)).toBeLessThan(0.01);
      expect(Math.abs(Math.max(before, after) - steps[i].end)).toBeLessThan(0.01);
    }
  });

  it("CSV export keeps values and quotes separators", () => {
    const csv = toCsv(["a", "b"], [["x;y", 1.5], [null, 2]]);
    expect(csv).toContain('"x;y";1,5');
    expect(csv.startsWith("﻿a;b")).toBe(true);
  });
});
