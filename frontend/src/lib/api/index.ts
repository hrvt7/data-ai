/**
 * Selects the data source: the engine API when `NEXT_PUBLIC_CRI_API_URL` is set,
 * otherwise the synthetic demo export.
 */
import { demoSource } from "./demo";
import { engineClient, httpSource } from "./http";
import type { DataSource } from "./source";

export type { CustomerDetail, DataSource, ProductDetail } from "./source";
export { NotConnectedError } from "./source";

export function engineConnection(): { configured: boolean; url: string | null } {
  const url = process.env.NEXT_PUBLIC_CRI_API_URL || null;
  return { configured: Boolean(url), url };
}

let apiSource: DataSource | null = null;

export function getDataSource(): DataSource {
  const { url } = engineConnection();
  if (!url) return demoSource;
  // Server: a fresh source per call so every request sees current data.
  if (typeof window === "undefined") return httpSource(url);
  apiSource ??= httpSource(url);
  return apiSource;
}

export function getEngineClient() {
  const { url } = engineConnection();
  return url ? engineClient(url) : null;
}
