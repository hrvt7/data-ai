import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { ModuleStatusBadge } from "@/components/analysis/StatusBadge";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { MODULES } from "@/lib/analysis";
import { getDataSource } from "@/lib/api";
import { eur, eurCompact, integer, percent } from "@/lib/format";

export const metadata: Metadata = { title: "Elemzések" };

interface Headline {
  value: string;
  label: string;
  tone?: "negative";
}

const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${eurCompact(Math.abs(v))}`;

/** One engine figure per module, selected (never computed) from the engine's views. */
async function headlines(): Promise<Record<string, Headline | undefined>> {
  const source = getDataSource();
  const [overview, customers, products, customerTotals, skuTotals, pvm, heads] = await Promise.all([
    source.overview(),
    source.customers(),
    source.products(),
    source.customerTotals(),
    source.skuTotals(),
    source.pvm(),
    source.headlines(),
  ]);
  const name = new Map(customers.map((c) => [c.customer_id, c.name]));
  const skuName = new Map(products.map((p) => [p.sku_id, p.sku_name]));
  const lowest = <T extends { contribution_margin: number | null }>(rows: T[]) =>
    rows.filter((r) => r.contribution_margin !== null).reduce<T | null>(
      (w, r) => (w === null || (r.contribution_margin as number) < (w.contribution_margin as number) ? r : w), null);
  const worstCustomer = lowest(customerTotals);
  const worstSku = lowest(skuTotals);
  const bridge = pvm[0];
  const out: Record<string, Headline | undefined> = {};
  if (overview.totals.discount_rate !== null)
    out["price-waterfall"] = { value: percent(overview.totals.discount_rate), label: "kedvezményráta a teljes időszakban" };
  if (worstCustomer)
    out["customer-profitability"] = {
      value: percent(worstCustomer.contribution_margin),
      label: `${name.get(worstCustomer.customer_id) ?? worstCustomer.customer_id}${(worstCustomer.contribution_margin as number) < 0 ? " veszteséges" : ": a legalacsonyabb fedezeti hányad"}`,
      tone: (worstCustomer.contribution_margin as number) < 0 ? "negative" : undefined,
    };
  if (worstSku)
    out["sku-profitability"] = {
      value: percent(worstSku.contribution_margin),
      label: `${skuName.get(worstSku.sku_id) ?? worstSku.sku_id}: a legalacsonyabb fedezeti hányad`,
    };
  if (bridge) out["pvm"] = { value: signed(bridge.change_eur), label: `nettó árbevétel-változás, ${bridge.label}` };
  if (heads?.promo.evaluable_count)
    out["promotion-evaluation"] = {
      value: `${integer(heads.promo.loss_count)} / ${integer(heads.promo.evaluable_count)}`,
      label: `akció veszteséges, összesen ${signed(heads.promo.incremental_contribution_eur)} többletfedezet`,
      tone: heads.promo.loss_count > heads.promo.paid_off_count ? "negative" : undefined,
    };
  if (heads?.pass_through.leakage_eur)
    out["revenue-leakage"] = {
      value: `−${eur(heads.pass_through.leakage_eur)}`,
      label: `késve átvezetett áremelés ${heads.pass_through.customer_count} vevőnél`,
      tone: "negative",
    };
  return out;
}

export default async function AnalysisPage() {
  const figures = await headlines();
  return (
    <>
      <PageHeader eyebrow="Elemzés" title="Elemzési modulok"
        description="Minden modul egy üzleti kérdésre felel. A kártyán a modul legfontosabb száma." />
      <PageBody>
        <ul className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:gap-4 xl:grid-cols-3">
          {MODULES.map((m, i) => {
            const h = figures[m.id];
            return (
              <li key={m.id}>
                <Link href={`/analysis/${m.id}`} className="card rise group flex h-full min-h-[240px] flex-col justify-between gap-6 p-6 hover:shadow-[0_1px_2px_rgb(17_19_20/0.05),0_22px_44px_-16px_rgb(17_19_20/0.2)]" style={{ ["--i" as string]: i }}>
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="text-[17px] font-semibold tracking-[-0.015em] text-ink">{m.title}</h2>
                    <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-paper text-ink transition-colors group-hover:bg-ink group-hover:text-white">
                      <ArrowUpRight size={17} aria-hidden />
                    </span>
                  </div>
                  {h ? (
                    <div>
                      <p className={`display-num text-[44px] ${h.tone === "negative" ? "text-negative" : "text-ink"}`}>{h.value}</p>
                      <p className="mt-2 text-[13px] text-ink-2">{h.label}</p>
                    </div>
                  ) : (
                    <ModuleStatusBadge status={m.status} />
                  )}
                  <p className="text-[13px] leading-relaxed text-ink-2">{m.question}</p>
                </Link>
              </li>
            );
          })}
        </ul>
      </PageBody>
    </>
  );
}
