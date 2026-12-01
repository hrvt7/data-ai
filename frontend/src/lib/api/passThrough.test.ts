import { describe, expect, it } from "vitest";

import leakage from "@/data/demo/leakage.json";
import passThrough from "@/data/demo/pass_through.json";
import type { LeakageTruth, PassThrough } from "@/types/cri";

import { demoSource } from "./demo";

const detected = passThrough as PassThrough;

describe("late pass-through detection (demo export)", () => {
  it("the engine finds exactly the planted leakage per customer", () => {
    for (const truth of leakage as LeakageTruth[]) {
      const found = detected.by_customer.find((c) => c.customer_id === truth.customer_id);
      expect(found, truth.customer_id).toBeDefined();
      expect(Math.abs(found!.leakage_eur - truth.value_eur)).toBeLessThan(0.01);
    }
  });

  it("customer detail carries the detected case, not a planted truth", async () => {
    const detail = await demoSource.customerDetail("C03");
    expect(detail?.leakage?.delay_days).toBeGreaterThan(0);
    expect((await demoSource.customerDetail("C01"))?.leakage).toBeNull();
  });
});
