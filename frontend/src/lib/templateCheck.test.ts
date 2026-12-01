import { describe, expect, it } from "vitest";

import template from "@/data/demo/template.json";

import { fileKind, missingRequiredTables, parseHeader, precheckCsv } from "./templateCheck";

describe("template pre-check", () => {
  const cols = template.columns.dim_customer;

  it("accepts the exact template header", () => {
    expect(precheckCsv("dim_customer.csv", cols.join(","), template).status).toBe("ok");
  });

  it("handles semicolons, quotes and BOM", () => {
    expect(parseHeader(`﻿"a";"b" ;c\r`)).toEqual(["a", "b", "c"]);
  });

  it("reports missing and unexpected columns", () => {
    const r = precheckCsv("dim_customer.csv", [...cols.slice(1), "extra"].join(","), template);
    expect(r.status).toBe("error");
    expect(r.missing).toEqual([cols[0]]);
    expect(r.unexpected).toEqual(["extra"]);
  });

  it("only extra columns is a warning", () => {
    expect(precheckCsv("dim_customer.csv", [...cols, "note"].join(","), template).status).toBe("warning");
  });

  it("rejects unknown table names", () => {
    expect(precheckCsv("sales.csv", "a,b", template).status).toBe("error");
  });

  it("detects file kinds and missing required tables", () => {
    expect(fileKind("x.XLSX")).toBe("xlsx");
    expect(fileKind("x.txt")).toBeNull();
    expect(missingRequiredTables(["dim_product"], template)).toContain("fact_sell_in");
  });
});
