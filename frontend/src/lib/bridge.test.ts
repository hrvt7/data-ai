import { describe, expect, it } from "vitest";

import pvm from "@/data/demo/pvm.json";
import type { PvmBridge } from "@/types/cri";

import { bridgeSteps } from "./bridge";

const bridges = pvm as PvmBridge[];

describe("PVM bridge layout", () => {
  it("demo bridges come from the engine and add up", () => {
    expect(bridges.length).toBeGreaterThan(0);
    for (const b of bridges) {
      const sum = Object.values(b.components).reduce((s, v) => s + v, 0);
      expect(Math.abs(sum - b.change_eur)).toBeLessThan(0.005);
      expect(Math.abs(b.current_revenue_eur - b.base_revenue_eur - b.change_eur)).toBeLessThan(0.005);
    }
  });

  it("chains the steps from the base to the current total and skips zero effects", () => {
    for (const b of bridges) {
      const steps = bridgeSteps(b);
      expect(steps[0].key).toBe("base");
      expect(steps.at(-1)?.key).toBe("current");
      const deltas = steps.filter((s) => s.kind === "delta");
      expect(deltas.every((s) => s.value !== 0)).toBe(true);
      const last = deltas.reduce((level, s) => level + s.value, b.base_revenue_eur);
      expect(Math.abs(last - b.current_revenue_eur)).toBeLessThan(0.01);
    }
  });
});
