import { describe, expect, it } from "vitest";

import cube from "@/data/demo/cube.json";
import customerTotals from "@/data/demo/customer_totals.json";
import waterfallTotal from "@/data/demo/waterfall_total.json";
import type { CubeRow } from "@/types/cri";

import { MEASURE_KEYS, sumMeasures, withRatios } from "./aggregate";
import { demoSource, filterCube } from "./demo";

const close = (a: number, b: number) => Math.abs(a - b) <= 0.005 * Math.max(1, cube.length);

describe("demo adapter reproduces the Python totals", () => {
  it("summing the cube equals the engine waterfall total", async () => {
    const o = await demoSource.overview();
    for (const key of MEASURE_KEYS) {
      expect(close(o.totals[key], (waterfallTotal as Record<string, number>)[key]), key).toBe(true);
    }
  });

  it("ratios use the engine definitions", async () => {
    const o = await demoSource.overview();
    expect(o.totals.contribution_margin).toBe(waterfallTotal.contribution_margin);
    expect(o.totals.discount_rate).toBe(waterfallTotal.discount_rate);
    expect(o.totals.net_price_per_unit_eur).toBe(waterfallTotal.net_price_per_unit_eur);
  });

  it("per-customer sums equal the engine customer totals", async () => {
    const o = await demoSource.overview();
    for (const engine of customerTotals) {
      const ui = o.customers.find((c) => c.customer_id === engine.customer_id)!;
      expect(close(ui.contribution_eur, engine.contribution_eur)).toBe(true);
      expect(ui.contribution_margin).toBe(engine.contribution_margin);
    }
  });

  it("C04 stays loss-making, as the simulator truth says", async () => {
    const d = await demoSource.customerDetail("C04");
    expect(d?.totals.contribution_eur).toBeLessThan(0);
  });

  it("filters restrict the cube", () => {
    const rows = filterCube(cube as CubeRow[], { customerId: "C01", fromMonth: "2026-01", category: "granola" });
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.every((r) => r.customer_id === "C01" && r.month >= "2026-01" && r.category === "granola")).toBe(true);
    expect(filterCube(cube as CubeRow[], { country: "XX" })).toHaveLength(0);
  });

  it("unknown ids return null instead of invented data", async () => {
    expect(await demoSource.customerDetail("NOPE")).toBeNull();
    expect(await demoSource.productDetail("NOPE")).toBeNull();
  });

  it("withRatios returns null for a zero denominator", () => {
    const zero = withRatios(sumMeasures([]));
    expect(zero.contribution_margin).toBeNull();
    expect(zero.discount_rate).toBeNull();
  });

  it("is labelled synthetic", async () => {
    const meta = await demoSource.meta();
    expect(meta.synthetic).toBe(true);
    expect(meta.disclaimer).toMatch(/Szintetikus/);
  });
});

describe("demo quality report carries the engine coverage (ADR 0021)", () => {
  it("the dirty demo upload is analysed with its quarantine stated", async () => {
    const q = await demoSource.quality();
    expect(q?.status).toBe("ready");
    expect(q?.coverage?.excluded_rows).toBeGreaterThan(0);
    expect(Number(q?.coverage?.excluded_share)).toBeLessThanOrEqual(Number(q?.coverage?.max_excluded_share));
    expect(q?.findings.every((f) => f.handling === "quarantine")).toBe(true);
  });
});
