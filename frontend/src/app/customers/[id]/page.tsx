import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { BarList } from "@/components/charts/BarList";
import { TrendChart } from "@/components/charts/TrendChart";
import { WaterfallChart } from "@/components/charts/WaterfallChart";
import { Badge } from "@/components/ui/Badge";
import { MetricStrip } from "@/components/ui/Metrics";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { WaterfallTable } from "@/components/ui/WaterfallTable";
import { getDataSource } from "@/lib/api";
import { demoIds } from "@/lib/api/demo";
import { eur, eurCompact, eurPrecise, percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";

// Prerender the demo ids; other ids (API mode) render on request.
export function generateStaticParams() {
  return demoIds.customers.map((id) => ({ id }));
}

export async function generateMetadata({ params }: PageProps<"/customers/[id]">): Promise<Metadata> {
  const { id } = await params;
  const detail = await getDataSource().customerDetail(id);
  return { title: detail?.customer.name ?? "Vevő" };
}

export default async function CustomerPage({ params }: PageProps<"/customers/[id]">) {
  const { id } = await params;
  const detail = await getDataSource().customerDetail(id);
  if (!detail) notFound();
  const { customer, totals, months, categories, rank, leakage } = detail;
  const negative = totals.contribution_eur < 0;
  return (
    <>
      <PageHeader
        eyebrow={`${t.channels[customer.channel]} · ${t.countries[customer.country] ?? customer.country} · ${customer.customer_id}`}
        title={customer.name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <span>{rank}. a vevők között a fedezet (€) szerint · számlázási pénznem: {customer.invoice_currency}</span>
            {negative && <Badge tone="negative">Veszteséges vevő</Badge>}
            {leakage && <Badge tone="warning">Árszivárgás</Badge>}
          </span>
        }
        actions={
          <Link href="/customers" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-ink">
            <ArrowLeft size={14} /> {t.nav.customers}
          </Link>
        }
      />
      <PageBody>
        <MetricStrip
          metrics={[
            { label: t.measures.net_invoice_eur, value: eurCompact(totals.net_invoice_eur), detail: `${t.measures.net_price_per_unit_eur}: ${eurPrecise(totals.net_price_per_unit_eur)}` },
            { label: t.measures.discount_rate, value: percent(totals.discount_rate), detail: `számlán kívül ${eurCompact(totals.off_invoice_eur)}` },
            { label: t.measures.contribution_eur, value: eurCompact(totals.contribution_eur), tone: negative ? "negative" : "default" },
            { label: t.measures.contribution_margin, value: percent(totals.contribution_margin), tone: negative ? "negative" : "default", detail: "a nettó árbevétel %-ában" },
          ]}
        />
        {leakage && (
          <div className="border-l-2 border-warning bg-warning-soft/50 px-4 py-3 text-[13px]">
            <p className="font-medium text-ink">
              Késve átvezetett áremelés{leakage.leakage_eur > 0 ? `: −${eur(leakage.leakage_eur)}` : ""}
            </p>
            <p className="mt-0.5 text-ink-2">
              A {leakage.increase_date}-i listaár-emelés {leakage.first_new_price_date ? `${leakage.delay_days} nap késéssel érkezett meg (első új árú számla: ${leakage.first_new_price_date}), ${leakage.late_sku_count} terméknél` : "még nem érkezett meg"}
              {leakage.not_passed_through_count > 0 && `; ${leakage.not_passed_through_count} terméknél nincs átvezetve`}.{" "}
              <Link href="/analysis/revenue-leakage" className="text-accent hover:underline">Részletek →</Link>
            </p>
          </div>
        )}
        <div className="grid grid-cols-1 gap-10 xl:grid-cols-2">
          <Section title="Árlépcső" description="Teljes időszak, EUR.">
            <WaterfallChart measures={totals} />
            <div className="mt-6"><WaterfallTable measures={totals} /></div>
          </Section>
          <div className="flex flex-col gap-10">
            <Section title="Havi alakulás"><TrendChart data={months} height={220} /></Section>
            <Section title="Kategóriák" description="Fedezet kategóriánként ennél a vevőnél.">
              <BarList items={[...categories].sort((a, b) => b.contribution_eur - a.contribution_eur).map((c) => ({
                key: c.category, label: categoryLabel(c.category), sublabel: `${percent(c.contribution_margin)} fedezet`,
                value: c.contribution_eur, display: eur(c.contribution_eur) }))} />
            </Section>
          </div>
        </div>
      </PageBody>
    </>
  );
}
