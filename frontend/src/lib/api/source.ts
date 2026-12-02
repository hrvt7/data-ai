/**
 * The data-source adapter: the only place the UI gets analytical data from.
 *
 * `demo` reads the JSON that `uv run cri frontend-demo` writes from the Python engine
 * (synthetic Alpenkorn Foods data). `api` is the planned connection to the engine's
 * HTTP API; it is selected with `NEXT_PUBLIC_CRI_API_URL` and is not available yet.
 * Pages never import the JSON directly, so switching the source changes no component.
 */
import type {
  ActivityEvent,
  Customer,
  CustomerTotals,
  DatasetMeta,
  Headlines,
  LeakageTruth,
  Overview,
  OverviewFilters,
  Product,
  PassThrough,
  PassThroughCustomer,
  PromoEvaluation,
  PvmBridge,
  QualityReport,
  SkuTotals,
  Totals,
  UploadTemplate,
} from "@/types/cri";

export interface CustomerDetail {
  customer: Customer;
  totals: Totals;
  months: Overview["months"];
  categories: Overview["categories"];
  rank: number;
  /** Engine-detected late pass-through of this customer (null if none). */
  leakage: PassThroughCustomer | null;
}

export interface ProductDetail {
  product: Product;
  totals: SkuTotals;
  rank: number;
}

export interface DataSource {
  readonly kind: "demo" | "api";
  meta(): Promise<DatasetMeta>;
  customers(): Promise<Customer[]>;
  products(): Promise<Product[]>;
  months(): Promise<string[]>;
  overview(filters?: OverviewFilters): Promise<Overview>;
  /** Price–volume–mix bridges for the standard comparisons the data supports. */
  pvm(): Promise<PvmBridge[]>;
  /** Promotion evaluation (every promotion and summaries). */
  promotions(): Promise<PromoEvaluation>;
  customerTotals(): Promise<CustomerTotals[]>;
  skuTotals(): Promise<SkuTotals[]>;
  customerDetail(customerId: string): Promise<CustomerDetail | null>;
  productDetail(skuId: string): Promise<ProductDetail | null>;
  /** Simulator truths about planted leakage (demo only; empty with real data). */
  leakage(): Promise<LeakageTruth[]>;
  /** Engine detection of late price pass-through. */
  passThrough(): Promise<PassThrough>;
  /** Engine headline totals (null when the data has none). */
  headlines(): Promise<Headlines | null>;
  /** Quality report of an upload (default: the newest processed one); null if none. */
  quality(uploadId?: string): Promise<QualityReport | null>;
  activity(): Promise<ActivityEvent[]>;
  template(): Promise<UploadTemplate>;
}

export class NotConnectedError extends Error {
  constructor(what: string) {
    super(`A Python-motor API-ja még nincs összekötve (${what}).`);
    this.name = "NotConnectedError";
  }
}
