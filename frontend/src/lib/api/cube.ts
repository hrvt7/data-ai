/**
 * Analysis methods over one dataset (cube of engine measures + engine totals).
 * Shared by the demo source and the API source, so both behave identically.
 */
import type { CubeRow, Dataset, Overview, OverviewFilters, PassThrough, PromoEvaluation } from "@/types/cri";

import { groupSum, sumMeasures, withRatios } from "./aggregate";
import type { CustomerDetail, DataSource, ProductDetail } from "./source";

export function filterCube(rows: readonly CubeRow[], f: OverviewFilters = {}, countryOf?: Map<string, string>): CubeRow[] {
  return rows.filter(
    (r) =>
      (!f.fromMonth || r.month >= f.fromMonth) &&
      (!f.toMonth || r.month <= f.toMonth) &&
      (!f.customerId || r.customer_id === f.customerId) &&
      (!f.category || r.category === f.category) &&
      (!f.country || countryOf?.get(r.customer_id) === f.country),
  );
}

export function overviewOf(rows: CubeRow[]): Overview {
  const byMonth = groupSum(rows, (r) => r.month);
  const byCustomer = groupSum(rows, (r) => r.customer_id);
  const byCategory = groupSum(rows, (r) => r.category);
  return {
    totals: withRatios(sumMeasures(rows)),
    months: [...byMonth]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([month, t]) => ({ month, net_invoice_eur: t.net_invoice_eur, contribution_eur: t.contribution_eur })),
    customers: [...byCustomer].map(([customer_id, t]) => ({ customer_id, ...t })),
    categories: [...byCategory].map(([category, t]) => ({ category, ...t })),
  };
}

export const EMPTY_PROMO: PromoEvaluation = { promotions: [], by_mechanic: [], by_customer: [] };

export const EMPTY_PASS_THROUGH: PassThrough = { findings: [], by_customer: [] };

export const EMPTY_DATASET: Dataset = {
  period: null,
  customers: [],
  products: [],
  cube: [],
  customer_totals: [],
  sku_totals: [],
  waterfall_total: null,
  pvm: [],
};

type CubeMethods = Pick<
  DataSource,
  "customers" | "products" | "months" | "overview" | "pvm" | "promotions" | "passThrough" | "headlines" | "customerTotals" | "skuTotals" | "customerDetail" | "productDetail"
>;

/** Builds the analysis methods of a DataSource from a dataset loader. */
export function cubeMethods(load: () => Promise<Dataset>): CubeMethods {
  const countries = async () => new Map((await load()).customers.map((c) => [c.customer_id, c.country]));
  return {
    async customers() {
      return (await load()).customers;
    },
    async products() {
      return (await load()).products;
    },
    async months() {
      return [...new Set((await load()).cube.map((r) => r.month))].sort();
    },
    async overview(filters) {
      return overviewOf(filterCube((await load()).cube, filters, await countries()));
    },
    async pvm() {
      return (await load()).pvm ?? [];
    },
    async headlines() {
      return (await load()).headlines ?? null;
    },
    async passThrough() {
      return (await load()).pass_through ?? EMPTY_PASS_THROUGH;
    },
    async promotions() {
      return (await load()).promo ?? EMPTY_PROMO;
    },
    async customerTotals() {
      return (await load()).customer_totals;
    },
    async skuTotals() {
      return (await load()).sku_totals;
    },
    async customerDetail(customerId): Promise<CustomerDetail | null> {
      const data = await load();
      const customer = data.customers.find((c) => c.customer_id === customerId);
      const totals = data.customer_totals.find((c) => c.customer_id === customerId);
      if (!customer || !totals) return null;
      const ranked = [...data.customer_totals].sort((a, b) => b.contribution_eur - a.contribution_eur);
      const view = overviewOf(filterCube(data.cube, { customerId }));
      const known = (data.pass_through ?? EMPTY_PASS_THROUGH).by_customer
        .filter((l) => l.customer_id === customerId && (l.leakage_eur > 0 || l.not_passed_through_count > 0))
        .sort((a, b) => b.leakage_eur - a.leakage_eur)[0];
      return {
        customer,
        totals,
        months: view.months,
        categories: view.categories,
        rank: ranked.findIndex((c) => c.customer_id === customerId) + 1,
        leakage: known ?? null,
      };
    },
    async productDetail(skuId): Promise<ProductDetail | null> {
      const data = await load();
      const product = data.products.find((p) => p.sku_id === skuId);
      const totals = data.sku_totals.find((s) => s.sku_id === skuId);
      if (!product || !totals) return null;
      const ranked = [...data.sku_totals].sort((a, b) => b.contribution_eur - a.contribution_eur);
      return { product, totals, rank: ranked.findIndex((s) => s.sku_id === skuId) + 1 };
    },
  };
}
