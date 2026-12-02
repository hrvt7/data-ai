import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { Insight } from "@/components/analysis/Insight";
import { WaterfallChart } from "@/components/charts/WaterfallChart";
import { Badge } from "@/components/ui/Badge";
import { MetricStrip } from "@/components/ui/Metrics";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { WaterfallTable } from "@/components/ui/WaterfallTable";
import { getDataSource } from "@/lib/api";
import { demoIds } from "@/lib/api/demo";
import { eur, eurCompact, eurPrecise, integer, percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";

// Prerender the demo ids; other ids (API mode) render on request.
export function generateStaticParams() {
  return demoIds.products.map((sku) => ({ sku }));
}

export async function generateMetadata({ params }: PageProps<"/products/[sku]">): Promise<Metadata> {
  const { sku } = await params;
  const detail = await getDataSource().productDetail(sku);
  return { title: detail?.product.sku_name ?? "Termék" };
}

export default async function ProductPage({ params }: PageProps<"/products/[sku]">) {
  const { sku } = await params;
  const source = getDataSource();
  const [detail, all, overview, promo, customers] = await Promise.all([
    source.productDetail(sku), source.skuTotals(), source.overview(), source.promotions(), source.customers(),
  ]);
  if (!detail) notFound();
  const { product, totals, rank } = detail;
  const negative = totals.contribution_eur < 0;
  const name = new Map(customers.map((c) => [c.customer_id, c.name]));
  const promos = promo.promotions.filter((p) => p.sku_id === product.sku_id && p.evaluable);
  const worstPromo = promos.reduce<(typeof promos)[number] | null>(
    (w, p) => (w === null || (p.incremental_contribution_eur ?? 0) < (w.incremental_contribution_eur ?? 0) ? p : w), null);
  const findings = [
    <>Fedezeti hányad <strong className={`num font-semibold ${negative ? "text-negative" : "text-ink"}`}>{percent(totals.contribution_margin)}</strong>, a teljes portfólióé <span className="num">{percent(overview.totals.contribution_margin)}</span>.</>,
    promos.length > 0 && (
      <><Link href="/analysis/promotion-evaluation" className="font-medium text-ink underline underline-offset-2">Akciók</Link>: {promos.filter((p) => p.paid_off).length} / {promos.length} térült meg.</>
    ),
    worstPromo && (worstPromo.incremental_contribution_eur ?? 0) < 0 && (
      <>A legnagyobb akciós veszteség: <Link href={`/customers/${worstPromo.customer_id}`} className="font-medium text-ink underline underline-offset-2">{name.get(worstPromo.customer_id) ?? worstPromo.customer_id}</Link>, {worstPromo.start_date}, <span className="num text-negative">{eur(worstPromo.incremental_contribution_eur)}</span>.</>
    ),
  ].filter(Boolean);
  const facts: [string, string][] = [
    ["SKU", product.sku_id],
    ["Kategória", categoryLabel(product.category)],
    ["Szegmens", product.segment],
    ["Kiszerelés", `${product.pack_size_g} g · ${product.pack_type}`],
    ["Ársáv", t.tiers[product.price_tier]],
  ];
  return (
    <>
      <PageHeader eyebrow={`${categoryLabel(product.category)} · ${product.sku_id}`} title={product.sku_name}
        description={<span className="flex flex-wrap items-center gap-2"><span>{rank}. a {all.length} termék között a fedezet (€) szerint</span>
          {negative && <Badge tone="negative">Negatív fedezet</Badge>}</span>}
        actions={<Link href="/products" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-ink"><ArrowLeft size={14} /> {t.nav.products}</Link>} />
      <PageBody>
        <Insight items={findings} />
        <MetricStrip
          metrics={[
            { label: t.measures.units, value: integer(totals.units) },
            { label: t.measures.net_invoice_eur, value: eurCompact(totals.net_invoice_eur), detail: `${eurPrecise(totals.net_price_per_unit_eur)} / db` },
            { label: t.measures.contribution_eur, value: eurCompact(totals.contribution_eur), tone: negative ? "negative" : "default" },
            { label: t.measures.contribution_margin, value: percent(totals.contribution_margin), tone: negative ? "negative" : "default", detail: "a nettó árbevétel %-ában" },
          ]}
        />
        <div className="grid grid-cols-1 gap-4 lg:gap-5 xl:grid-cols-[1.4fr_1fr]">
          <Section title="Árlépcső" description="Teljes időszak, minden vevő, EUR."><WaterfallChart measures={totals} /></Section>
          <Section title="Termékadatok">
            <dl className="grid grid-cols-[8rem_1fr] text-[13px]">
              {facts.map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="border-b border-line py-2 text-muted">{k}</dt>
                  <dd className="border-b border-line py-2 text-ink">{v}</dd>
                </div>
              ))}
            </dl>
          </Section>
        </div>
        <Section title="Árlépcső táblázatosan"><WaterfallTable measures={totals} /></Section>
      </PageBody>
    </>
  );
}
