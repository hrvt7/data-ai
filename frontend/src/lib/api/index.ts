/**
 * Selects the data source: the engine API when `NEXT_PUBLIC_CRI_API_URL` is set,
 * otherwise the synthetic demo export.
 */
import { demoSource } from "./demo";
import { engineClient, httpSource } from "./http";
import type { DataSource } from "./source";

export type { CustomerDetail, DataSource, ProductDetail } from "./source";
export { NotConnectedError } from "./source";

/**
 * Where the engine is. `NEXT_PUBLIC_CRI_API_URL` is what the browser uses: a full URL
 * (local development) or "/" when the engine is served from the same address as the
 * web app (server deployment behind one HTTPS proxy, ADR 0021). On the server side,
 * `CRI_API_INTERNAL_URL` (e.g. http://127.0.0.1:8000) is used when set.
 */
export function engineConnection(): { configured: boolean; url: string | null } {
  const pub = process.env.NEXT_PUBLIC_CRI_API_URL || null;
  const internal = typeof window === "undefined" ? process.env.CRI_API_INTERNAL_URL || null : null;
  return { configured: Boolean(pub || internal), url: internal ?? pub };
}

/** The engine address as the browser sees it (for download links rendered on the server). */
export function publicEngineUrl(): string | null {
  return process.env.NEXT_PUBLIC_CRI_API_URL || null;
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
