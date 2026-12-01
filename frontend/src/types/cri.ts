/**
 * Types of the analytical outputs the Python CRI engine produces.
 *
 * They mirror `src/cri/metrics/waterfall.py` (price waterfall, customer profitability),
 * `src/cri/workspace/pipeline.py` (uploads, quality findings, processing log) and
 * `src/cri/frontend_demo.py` (the demo export). The frontend only displays these values;
 * every business figure is computed in Python.
 */

/** Additive measures of the price waterfall, in EUR (units: pieces). */
export interface WaterfallMeasures {
  units: number;
  list_revenue_eur: number;
  price_deviation_eur: number;
  promo_deviation_eur: number;
  gross_amount_eur: number;
  on_invoice_discount_eur: number;
  net_invoice_eur: number;
  off_invoice_eur: number;
  net_net_eur: number;
  cogs_eur: number;
  contribution_eur: number;
}

/** Ratios derived from the measures (Python: `customer_profitability`). */
export interface ProfitabilityRatios {
  net_price_per_unit_eur: number | null;
  discount_rate: number | null;
  contribution_margin: number | null;
}

export type Totals = WaterfallMeasures & ProfitabilityRatios;

/** One cell of the demo cube: month × customer × product category. */
export interface CubeRow extends WaterfallMeasures {
  month: string; // YYYY-MM
  customer_id: string;
  category: string;
}

export interface CustomerTotals extends Totals {
  customer_id: string;
}

export interface SkuTotals extends Totals {
  sku_id: string;
}

export interface Customer {
  customer_id: string;
  name: string;
  channel: "grocery" | "discount" | "drugstore" | "wholesale" | "export";
  country: string;
  invoice_currency: string;
}

export interface Product {
  sku_id: string;
  sku_name: string;
  category: string;
  segment: string;
  pack_type: string;
  pack_size_g: number;
  price_tier: "value" | "core" | "premium";
}

export type UploadStatus = "uploaded" | "processing" | "ready" | "quality_failed" | "failed";

export interface UploadSummary {
  upload_id: string;
  label: string | null;
  status: UploadStatus;
  message: string | null;
  created_at: string;
  processed_at: string | null;
  finding_count: number | null;
  file_count: number;
  size_bytes: number;
  run_id: string | null;
}

export interface DatasetMeta {
  synthetic: boolean;
  disclaimer: string;
  source: string;
  seed: number;
  generated_at: string;
  code_version: string;
  currency: string;
  period: { first_month: string; last_month: string };
  company: string;
  uploads: UploadSummary[];
}

export type Severity = "high" | "medium" | "low";

export interface QualityFinding {
  table: string;
  source_file: string;
  source_row: number;
  rule_id: string;
  category: string;
  category_label: string;
  column: string | null;
  value: string | null;
  reason: string;
  severity: Severity;
}

export interface QualityCategory {
  id: string;
  label: string;
  severity: Severity;
  rules: string[];
  count: number;
}

export interface QualityReport {
  upload_id: string;
  status: UploadStatus;
  row_counts: Record<string, number>;
  total_rows: number;
  invalid_rows: number;
  valid_rows: number;
  finding_count: number;
  categories: QualityCategory[];
  findings: QualityFinding[];
}

export interface ActivityEvent {
  upload_id: string;
  label: string | null;
  at: string;
  level: "info" | "warning" | "error";
  step: string;
  message: string;
}

export interface LeakageTruth {
  id: string;
  customer_id: string;
  claim: string;
  value_eur: number;
}

export interface UploadTemplate {
  required: string[];
  optional: string[];
  columns: Record<string, string[]>;
}

/** Filters of the executive overview. */
export interface OverviewFilters {
  fromMonth?: string;
  toMonth?: string;
  customerId?: string;
  category?: string;
  country?: string;
}

export interface MonthPoint {
  month: string;
  net_invoice_eur: number;
  contribution_eur: number;
}

export interface Overview {
  totals: Totals;
  months: MonthPoint[];
  customers: CustomerTotals[];
  categories: (Totals & { category: string })[];
}
