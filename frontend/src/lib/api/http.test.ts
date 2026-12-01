import { afterEach, describe, expect, it, vi } from "vitest";

import cube from "@/data/demo/cube.json";
import customerTotals from "@/data/demo/customer_totals.json";
import customers from "@/data/demo/customers.json";
import products from "@/data/demo/products.json";
import skuTotals from "@/data/demo/sku_totals.json";
import waterfallTotal from "@/data/demo/waterfall_total.json";

import { EngineError, engineClient, httpSource } from "./http";

const upload = { upload_id: "up-00007", status: "ready", client_name: "Teszt Kft.", label: "nov", processed_at: "2026-12-01T09:00:00" };
const dataset = { period: { first_month: "2024-12", last_month: "2026-11" }, customers, products, cube, customer_totals: customerTotals, sku_totals: skuTotals, waterfall_total: waterfallTotal };

function mockApi(routes: Record<string, unknown>) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (url: string) => {
    const path = url.replace("http://engine", "");
    calls.push(path);
    if (!(path in routes)) return new Response(JSON.stringify({ detail: `Nincs ilyen: ${path}` }), { status: 404 });
    return new Response(JSON.stringify(routes[path]), { status: 200 });
  });
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("API data source", () => {
  it("analyses the current ready upload with the shared cube logic", async () => {
    const calls = mockApi({ "/api/current": { upload }, "/api/uploads/up-00007/dataset": dataset });
    const source = httpSource("http://engine/");
    const overview = await source.overview();
    expect(overview.totals.contribution_eur).toBeCloseTo(waterfallTotal.contribution_eur, 1);
    expect((await source.customerDetail("C04"))?.totals.contribution_eur).toBeLessThan(0);
    expect(calls.filter((c) => c.endsWith("/dataset"))).toHaveLength(1); // loaded once
  });

  it("is empty — not invented — when nothing is processed yet", async () => {
    mockApi({ "/api/current": { upload: null }, "/api/uploads": [] });
    const source = httpSource("http://engine");
    expect(await source.months()).toEqual([]);
    expect((await source.overview()).months).toEqual([]);
    expect(await source.leakage()).toEqual([]);
    expect(await source.quality()).toBeNull();
  });

  it("shows the newest processed upload's quality by default", async () => {
    const report = { upload_id: "up-00009", finding_count: 3 };
    mockApi({
      "/api/uploads": [{ upload_id: "up-00010", status: "uploaded" }, { upload_id: "up-00009", status: "quality_failed" }],
      "/api/uploads/up-00009/quality": report,
    });
    expect(await httpSource("http://engine").quality()).toEqual(report);
  });

  it("reports engine errors in Hungarian with the status", async () => {
    mockApi({});
    await expect(engineClient("http://engine").dataset("up-1")).rejects.toMatchObject({ status: 404 });
    vi.stubGlobal("fetch", async () => {
      throw new TypeError("network");
    });
    const error = await engineClient("http://engine").health().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(EngineError);
    expect((error as EngineError).message).toMatch(/nem érhető el/);
  });
});
