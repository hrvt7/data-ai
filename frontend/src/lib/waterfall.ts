/**
 * Arranges the Python price-waterfall measures into chart steps (layout only: every
 * value shown is an engine output; nothing is calculated beyond bar positions).
 */
import type { WaterfallMeasures } from "@/types/cri";
import { t } from "@/lib/i18n";

export interface WaterfallStep {
  key: keyof WaterfallMeasures;
  label: string;
  kind: "total" | "deduction";
  value: number; // signed: deductions are negative
  start: number; // bar bottom
  end: number; // bar top
}

const ORDER: { key: keyof WaterfallMeasures; kind: WaterfallStep["kind"] }[] = [
  { key: "list_revenue_eur", kind: "total" },
  { key: "price_deviation_eur", kind: "deduction" },
  { key: "gross_amount_eur", kind: "total" },
  { key: "on_invoice_discount_eur", kind: "deduction" },
  { key: "net_invoice_eur", kind: "total" },
  { key: "off_invoice_eur", kind: "deduction" },
  { key: "net_net_eur", kind: "total" },
  { key: "cogs_eur", kind: "deduction" },
  { key: "contribution_eur", kind: "total" },
];

export function waterfallSteps(m: WaterfallMeasures): WaterfallStep[] {
  let level = 0;
  return ORDER.map(({ key, kind }) => {
    const label = t.measures[key];
    if (kind === "total") {
      level = m[key];
      return { key, label, kind, value: m[key], start: 0, end: m[key] };
    }
    const value = -m[key];
    const start = level;
    level = level + value;
    return { key, label, kind, value, start: Math.min(start, level), end: Math.max(start, level) };
  });
}
