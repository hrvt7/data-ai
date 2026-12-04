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

export interface Period {
  first_month: string;
  last_month: string;
}

export interface DatasetMeta {
  synthetic: boolean;
  disclaimer: string;
  source: string;
  /** Simulator seed; null for real uploads. */
  seed: number | null;
  generated_at: string | null;
  code_version: string;
  currency: string;
  /** Null when no processed data is available yet. */
  period: Period | null;
  company: string;
  uploads: UploadSummary[];
  /** The upload the analysis pages show (API mode). */
  current_upload_id?: string | null;
}

export type PvmComponent = "price" | "volume" | "mix" | "new" | "lost" | "not_bridged";

export interface PvmItem {
  customer_id?: string;
  sku_id: string;
  base_units: number;
  current_units: number;
  base_revenue_eur: number;
  current_revenue_eur: number;
  change_eur: number;
  price_eur: number;
  volume_eur: number;
  mix_eur: number;
  new_eur: number;
  lost_eur: number;
  not_bridged_eur: number;
}

/** A price–volume–mix bridge (Python: `cri.metrics.pvm`, `cri.views.pvm_view`). */
export interface PvmBridge {
  id: string;
  label: string;
  base: Period;
  current: Period;
  by: string[];
  base_revenue_eur: number;
  current_revenue_eur: number;
  change_eur: number;
  components: Record<PvmComponent, number>;
  item_count: number;
  top_items: PvmItem[];
}

export type PromoMechanic = "pct_off" | "multibuy" | "display";

/** One evaluated promotion (Python: `cri.metrics.promo.promo_evaluation`). */
export interface PromoResult {
  promo_id: string;
  customer_id: string;
  sku_id: string;
  start_date: string;
  end_date: string;
  mechanic: PromoMechanic;
  depth_pct: number;
  evaluable: boolean;
  promo_units: number;
  baseline_units: number | null;
  uplift: number | null;
  investment_eur: number | null;
  fee_eur: number;
  incremental_contribution_eur: number | null;
  roi: number | null;
  paid_off: boolean | null;
}

export interface PromoSummary {
  mechanic?: PromoMechanic;
  depth_pct?: number;
  customer_id?: string;
  promo_count: number;
  evaluable_count: number;
  paid_off_count: number;
  median_uplift: number | null;
  investment_eur: number;
  fee_eur: number;
  incremental_contribution_eur: number;
}

export interface PromoEvaluation {
  promotions: PromoResult[];
  by_mechanic: PromoSummary[];
  by_customer: PromoSummary[];
}

/** One SKU × customer case of a list price increase (Python: `cri.metrics.leakage`). */
export interface PassThroughFinding {
  customer_id: string;
  sku_id: string;
  increase_date: string;
  currency: string;
  old_price: number;
  new_price: number | null;
  first_new_price_date: string | null;
  delay_days: number | null;
  late_lines: number;
  late_units: number;
  leakage_eur: number | null;
  status: "late" | "not_passed_through" | "on_time";
}

/** Late pass-through per customer and increase date. */
export interface PassThroughCustomer {
  customer_id: string;
  increase_date: string;
  sku_count: number;
  first_new_price_date: string | null;
  delay_days: number | null;
  late_sku_count: number;
  not_passed_through_count: number;
  late_lines: number;
  leakage_eur: number;
}

export interface PassThrough {
  findings: PassThroughFinding[];
  by_customer: PassThroughCustomer[];
}

/** Headline totals for the findings layer (Python: `cri.views.headlines_view`). */
export interface Headlines {
  promo: {
    promo_count: number;
    evaluable_count: number;
    paid_off_count: number;
    loss_count: number;
    incremental_contribution_eur: number;
    loss_eur: number;
  };
  pass_through: { leakage_eur: number; customer_count: number; not_passed_through_count: number };
  opportunity: {
    months: number;
    total_annual_eur: number;
    low_annual_eur: number;
    by_lever: Record<"off_invoice_excess" | "loss_making_promotions" | "late_pass_through", number>;
    share_of_contribution: number | null;
  } | null;
}

/** Analysis views of one processed upload (Python: `cri.views.dataset_view`). */
export interface Dataset {
  period: Period | null;
  customers: Customer[];
  products: Product[];
  cube: CubeRow[];
  customer_totals: CustomerTotals[];
  sku_totals: SkuTotals[];
  waterfall_total: Totals | null;
  pvm: PvmBridge[];
  promo?: PromoEvaluation;
  pass_through?: PassThrough;
  headlines?: Headlines;
}

/** Client format → template mapping (Python: `cri.workspace.mapping`, ADR 0013). */
export type ColumnRule = { from: string; map?: Record<string, string> } | { value: string };

export interface TableMapping {
  source: string;
  columns: Record<string, ColumnRule>;
  date_format: string;
  decimal: "." | ",";
}

export interface MappingSpec {
  version: number;
  tables: Record<string, TableMapping>;
}

export interface SourceSummary {
  source_id: string;
  file_name: string;
  headers: string[];
  row_count: number;
  sample: string[][];
  distinct: Record<string, string[]>;
}

export interface TargetColumn {
  name: string;
  type: string;
  required: boolean;
  codes: string[];
}

export interface InspectResult {
  template: boolean;
  sources: SourceSummary[];
  suggestion: MappingSpec;
  from_saved: boolean;
  problems: string[];
  targets: Record<string, { required: boolean; columns: TargetColumn[] }>;
  date_formats: string[];
}

export interface Client {
  client_id: string;
  name: string;
  country: string | null;
  note: string | null;
  created_at: string;
  upload_count: number;
  ready_count: number;
  last_upload_at: string | null;
}

export interface UploadDetail extends UploadSummary {
  client_id: string;
  client_name: string;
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
  /** ADR 0021: what the pipeline did with the row; null in older reports. */
  handling: "blocking" | "quarantine" | "warning" | null;
}

/** Share of the data that entered the analysis after quarantine (ADR 0021). Shares are decimal strings. */
export interface QualityCoverage {
  invoice_lines: number;
  excluded_lines: number;
  excluded_rows: number;
  net_eur_abs: string;
  excluded_net_eur_abs: string;
  value_readable: boolean;
  excluded_share: string;
  covered_share: string;
  max_excluded_share: string;
  customers_over_warning: Record<string, string>;
  tables: Record<string, { rows: number; excluded: number }>;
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
  coverage: QualityCoverage | null;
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

/** Report language of the Net Revenue Check. */
export type ReportLang = "de" | "hu";

/** AI interpretation content (ADR 0017): titles and notes per page key, findings. */
export interface InterpretationContent {
  titles: Record<string, string>;
  notes: Record<string, string>;
  /** Longer professional explanation per page (web only, not printed). */
  explanations?: Record<string, string>;
  findings: { title: string; finding: string; why?: string; action: string }[];
}

/** A stored AI interpretation of one upload and language. */
export interface Interpretation {
  lang: ReportLang;
  model: string;
  status: "draft" | "approved";
  approved_by: string | null;
  created_at: string;
  updated_at: string;
  content: InterpretationContent;
  check: { numbers: number; problems: NumberProblem[] };
  dropped: string[];
  pages: string[];
}

/** A number in an AI text that is not one of the computed figures. */
export interface NumberProblem {
  where: string;
  number: string;
  text: string;
}
