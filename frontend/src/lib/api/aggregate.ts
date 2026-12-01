/**
 * Demo-adapter helpers: summing the additive measures that Python exported.
 *
 * This is not a business calculation of its own. The Python engine
 * (`cri.metrics.waterfall`) computes every measure per month × customer × category;
 * the demo adapter only adds those cells up for a filter and divides two sums for the
 * three display ratios, using exactly the definitions of
 * `cri.metrics.waterfall.customer_profitability`:
 *
 *   net price per unit  = net_invoice_eur / units
 *   discount rate       = (price_deviation_eur + on_invoice_discount_eur) / list_revenue_eur
 *   contribution margin = contribution_eur / net_invoice_eur
 *
 * When the API adapter is connected, the engine returns these values directly and this
 * file is no longer used for them.
 */
import type { Totals, WaterfallMeasures } from "@/types/cri";

export const MEASURE_KEYS = [
  "units",
  "list_revenue_eur",
  "price_deviation_eur",
  "promo_deviation_eur",
  "gross_amount_eur",
  "on_invoice_discount_eur",
  "net_invoice_eur",
  "off_invoice_eur",
  "net_net_eur",
  "cogs_eur",
  "contribution_eur",
] as const satisfies readonly (keyof WaterfallMeasures)[];

export function emptyMeasures(): WaterfallMeasures {
  return Object.fromEntries(MEASURE_KEYS.map((k) => [k, 0])) as unknown as WaterfallMeasures;
}

/** Sum measures; money is rounded to cents after summing to avoid float drift. */
export function sumMeasures(rows: readonly WaterfallMeasures[]): WaterfallMeasures {
  const total = emptyMeasures();
  for (const row of rows) {
    for (const key of MEASURE_KEYS) total[key] += row[key];
  }
  for (const key of MEASURE_KEYS) {
    total[key] = key === "units" ? Math.round(total[key]) : Math.round(total[key] * 100) / 100;
  }
  return total;
}

function ratio(numerator: number, denominator: number): number | null {
  return denominator ? Math.round((numerator / denominator) * 10_000) / 10_000 : null;
}

export function withRatios(measures: WaterfallMeasures): Totals {
  return {
    ...measures,
    net_price_per_unit_eur: ratio(measures.net_invoice_eur, measures.units),
    discount_rate: ratio(
      measures.price_deviation_eur + measures.on_invoice_discount_eur,
      measures.list_revenue_eur,
    ),
    contribution_margin: ratio(measures.contribution_eur, measures.net_invoice_eur),
  };
}

export function groupSum<T extends WaterfallMeasures>(
  rows: readonly T[],
  key: (row: T) => string,
): Map<string, Totals> {
  const groups = new Map<string, T[]>();
  for (const row of rows) {
    const k = key(row);
    const list = groups.get(k);
    if (list) list.push(row);
    else groups.set(k, [row]);
  }
  return new Map([...groups].map(([k, list]) => [k, withRatios(sumMeasures(list))]));
}
