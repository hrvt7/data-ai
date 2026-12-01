/**
 * Structural checks of a client-format mapping in the editor (which columns are
 * filled). The authoritative check is the engine's `validate_mapping` on upload.
 */
import type { InspectResult, MappingSpec } from "@/types/cri";

export const DATE_FORMAT_LABELS: Record<string, string> = {
  iso: "2026-03-31 (ISO)",
  dmy_dot: "31.03.2026",
  ymd_dot: "2026.03.31",
  dmy_slash: "31/03/2026",
  mdy_slash: "03/31/2026",
  ymd_compact: "20260331",
};

export const TABLE_LABELS: Record<string, string> = {
  dim_product: "Termékek",
  dim_customer: "Vevők",
  dim_price_list: "Árlista",
  dim_fx_rate: "Árfolyamok",
  fact_cogs: "Önköltség",
  fact_sell_in: "Számlasorok",
  map_retailer_sku: "Láncos cikkszámok",
  fact_promo: "Akciók",
  fact_off_invoice: "Számlán kívüli feltételek",
  fact_sell_out: "Sell-out (kassza)",
};

export interface MappingIssue {
  table: string;
  level: "error" | "warning";
  text: string;
}

export function mappingIssues(spec: MappingSpec, inspect: InspectResult): MappingIssue[] {
  const issues: MappingIssue[] = [];
  const sources = new Map(inspect.sources.map((s) => [s.source_id, s]));
  const used = new Map<string, string>();
  for (const [table, target] of Object.entries(inspect.targets)) {
    const entry = spec.tables[table];
    if (!entry) {
      if (target.required) issues.push({ table, level: "error", text: "Kötelező tábla: válassz forrást." });
      continue;
    }
    const source = sources.get(entry.source);
    if (!source) {
      issues.push({ table, level: "error", text: "A kiválasztott forrás nincs a fájlok között." });
      continue;
    }
    if (used.has(entry.source)) {
      issues.push({ table, level: "warning", text: `Ugyanaz a forrás, mint: ${TABLE_LABELS[used.get(entry.source)!] ?? used.get(entry.source)}.` });
    }
    used.set(entry.source, table);
    const missing = target.columns.filter((c) => c.required && !entry.columns[c.name]).map((c) => c.name);
    if (missing.length) {
      issues.push({ table, level: "warning", text: `Kötelező mező hozzárendelés nélkül: ${missing.join(", ")} – a minőségellenőrzés hibát fog jelezni.` });
    }
    for (const [name, rule] of Object.entries(entry.columns)) {
      if ("from" in rule && !source.headers.includes(rule.from)) {
        issues.push({ table, level: "error", text: `${name}: a(z) „${rule.from}” oszlop nincs a forrásban.` });
      }
    }
  }
  return issues;
}

export function hasBlockingIssues(issues: MappingIssue[]): boolean {
  return issues.some((i) => i.level === "error");
}
