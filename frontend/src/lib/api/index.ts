import { demoSource } from "./demo";
import { NotConnectedError, type DataSource } from "./source";

export type { CustomerDetail, DataSource, ProductDetail } from "./source";
export { NotConnectedError } from "./source";

/**
 * The active data source. Today always the synthetic demo; when the Python engine
 * gets its HTTP API (ADR 0012), `NEXT_PUBLIC_CRI_API_URL` will select it here.
 */
export function getDataSource(): DataSource {
  return demoSource;
}

/** Whether a real engine connection is configured (not yet: see docs). */
export function engineConnection(): { configured: boolean; url: string | null } {
  const url = process.env.NEXT_PUBLIC_CRI_API_URL ?? null;
  return { configured: Boolean(url), url };
}

export function assertConnected(what: string): never {
  throw new NotConnectedError(what);
}
