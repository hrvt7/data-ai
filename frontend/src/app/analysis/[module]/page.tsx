import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Insight } from "@/components/analysis/Insight";
import { NotConnected } from "@/components/analysis/NotConnected";
import { PromoModule } from "@/components/analysis/PromoModule";
import { PvmModule } from "@/components/analysis/PvmModule";
import { ModuleStatusBadge } from "@/components/analysis/StatusBadge";
import { WaterfallModule } from "@/components/analysis/WaterfallModule";
import { CustomerTable } from "@/components/customers/CustomerTable";
import { ProductTable } from "@/components/products/ProductTable";
import { Badge } from "@/components/ui/Badge";
import { NoData } from "@/components/ui/NoData";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { MODULES, moduleById, type AnalysisModule } from "@/lib/analysis";
import { getDataSource } from "@/lib/api";
import { eur, percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";

export function generateStaticParams() {
  return MODULES.map((m) => ({ module: m.id }));
}

export async function generateMetadata({ params }: PageProps<"/analysis/[module]">): Promise<Metadata> {
  const { module } = await params;
  return { title: moduleById(module)?.title ?? "Elemzés" };
}

async function CustomerProfitability() {
  const source = getDataSource();
  const [customers, totals] = await Promise.all([source.customers(), source.customerTotals()]);
  const byId = new Map(customers.map((c) => [c.customer_id, c]));
  const rows = totals.flatMap((r) => (byId.get(r.customer_id) ? [{ ...r, customer: byId.get(r.customer_id)! }] : []));
  if (!rows.length) return <NoData />;
  const sorted = [...rows].sort((a, b) => (a.contribution_margin ?? 0) - (b.contribution_margin ?? 0));
  const worst = sorted[0];
  const best = sorted.at(-1);
  const negative = rows.filter((r) => r.contribution_eur < 0);
  const topDiscount = [...rows].sort((a, b) => (b.discount_rate ?? 0) - (a.discount_rate ?? 0))[0];
  return (
    <>
      <Insight items={[
        negative.length ? <>Veszteséges vevő: {negative.map((r) => `${r.customer.name} (${eur(r.contribution_eur)})`).join(", ")}.</> : "Nincs veszteséges vevő.",
        worst && best && <>Fedezeti hányad: legalacsonyabb {worst.customer.name} {percent(worst.contribution_margin)}, legmagasabb {best.customer.name} {percent(best.contribution_margin)}.</>,
        topDiscount && <>Legmagasabb kedvezményráta: {topDiscount.customer.name}, {percent(topDiscount.discount_rate)}.</>,
      ].filter(Boolean)} />
      <Section title="Vevők" description="Teljes időszak, EUR."
        actions={<ExportButton fileName="vevoi_profitabilitas.csv"
          headers={["customer_id", "vevo", "netto_arbevetel_eur", "kedvezmenyrata", "szamlan_kivuli_eur", "fedezet_eur", "fedezeti_hanyad"]}
          rows={rows.map((r) => [r.customer_id, r.customer.name, r.net_invoice_eur, r.discount_rate, r.off_invoice_eur, r.contribution_eur, r.contribution_margin])} />}>
        <CustomerTable rows={rows} />
      </Section>
    </>
  );
}

async function SkuProfitability() {
  const source = getDataSource();
  const [products, totals] = await Promise.all([source.products(), source.skuTotals()]);
  const byId = new Map(products.map((p) => [p.sku_id, p]));
  const rows = totals.flatMap((r) => (byId.get(r.sku_id) ? [{ ...r, product: byId.get(r.sku_id)! }] : []));
  if (!rows.length) return <NoData />;
  const sorted = [...rows].sort((a, b) => (a.contribution_margin ?? 0) - (b.contribution_margin ?? 0));
  const bigVolumeLowMargin = [...rows].sort((a, b) => b.units - a.units).slice(0, 10)
    .sort((a, b) => (a.contribution_margin ?? 0) - (b.contribution_margin ?? 0))[0];
  return (
    <>
      <Insight items={[
        <>Legalacsonyabb fedezeti hányad: {sorted[0]?.product.sku_name} ({percent(sorted[0]?.contribution_margin)}).</>,
        <>Legmagasabb: {sorted.at(-1)?.product.sku_name} ({percent(sorted.at(-1)?.contribution_margin)}).</>,
        bigVolumeLowMargin && <>A 10 legnagyobb volumenű termék közül a leggyengébb fedezetű: {bigVolumeLowMargin.product.sku_name} ({percent(bigVolumeLowMargin.contribution_margin)}).</>,
      ].filter(Boolean)} />
      <Section title="Termékek" actions={<ExportButton fileName="sku_profitabilitas.csv"
        headers={["sku_id", "termek", "kategoria", "mennyiseg", "netto_arbevetel_eur", "fedezet_eur", "fedezeti_hanyad"]}
        rows={rows.map((r) => [r.sku_id, r.product.sku_name, categoryLabel(r.product.category), r.units, r.net_invoice_eur, r.contribution_eur, r.contribution_margin])} />}>
        <ProductTable rows={rows} />
      </Section>
    </>
  );
}

async function RevenueLeakage() {
  const source = getDataSource();
  const [customers, totals, leakage] = await Promise.all([source.customers(), source.customerTotals(), source.leakage()]);
  const name = new Map(customers.map((c) => [c.customer_id, c.name]));
  const rows = [...totals].sort((a, b) => (b.discount_rate ?? 0) - (a.discount_rate ?? 0));
  if (!rows.length) return <NoData />;
  return (
    <>
      <Section title="Levonások vevőnként (motor)" description="A listaártól a nettó-nettó árbevételig tartó levonások, EUR, teljes időszak."
        actions={<ExportButton fileName="levonasok.csv" headers={["customer_id", "vevo", "aremeltres_eur", "szamlan_szereplo_kedvezmeny_eur", "szamlan_kivuli_eur", "kedvezmenyrata"]}
          rows={rows.map((r) => [r.customer_id, name.get(r.customer_id) ?? r.customer_id, r.price_deviation_eur, r.on_invoice_discount_eur, r.off_invoice_eur, r.discount_rate])} />}>
        <div className="-mx-5 overflow-x-auto sm:mx-0">
          <table className="w-full min-w-[560px] text-[13px]">
            <thead><tr className="border-b border-line-strong text-[11.5px] text-muted">
              <th scope="col" className="py-2 text-left font-medium">Vevő</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.price_deviation_eur}</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.on_invoice_discount_eur}</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.off_invoice_eur}</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.discount_rate}</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.customer_id} className="border-b border-line">
                  <td className="py-2"><Link href={`/customers/${r.customer_id}`} className="font-medium text-ink hover:text-accent">{name.get(r.customer_id)}</Link></td>
                  <td className="num py-2 text-right">{eur(r.price_deviation_eur)}</td>
                  <td className="num py-2 text-right">{eur(r.on_invoice_discount_eur)}</td>
                  <td className="num py-2 text-right">{eur(r.off_invoice_eur)}</td>
                  <td className="num py-2 text-right">{percent(r.discount_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      {leakage.length > 0 && <Section title="Ismert szivárgások (szimulátor-igazság)"
        description="A szimulátorba szándékosan beoltott, előre ismert szivárgások. Ellenőrzési mérce a jövőbeli felderítő algoritmushoz — nem a motor felderítése.">
        <ul className="flex flex-col">
          {leakage.map((l) => (
            <li key={l.id} className="flex items-start justify-between gap-4 border-b border-line py-3">
              <div>
                <p className="flex items-center gap-2 text-[13px] font-medium text-ink">{name.get(l.customer_id)} <Badge tone="warning">truths.json</Badge></p>
                <p className="mt-0.5 text-[12.5px] text-muted">{l.claim}</p>
              </div>
              <span className="num shrink-0 text-[13px] text-negative">−{eur(l.value_eur)}</span>
            </li>
          ))}
        </ul>
      </Section>}
      <Section title="Automatikus felderítés"><NotConnected module={moduleById("revenue-leakage")!} /></Section>
    </>
  );
}

async function Pvm() {
  const source = getDataSource();
  const [bridges, customers, products] = await Promise.all([source.pvm(), source.customers(), source.products()]);
  if (!bridges.length) {
    return customers.length ? (
      <NotConnectedNote text="Az adatban nincs két összevethető időszak (legalább két hónap kell)." />
    ) : (
      <NoData />
    );
  }
  return (
    <PvmModule bridges={bridges}
      customerNames={Object.fromEntries(customers.map((c) => [c.customer_id, c.name]))}
      productNames={Object.fromEntries(products.map((p) => [p.sku_id, p.sku_name]))} />
  );
}

async function Promotions() {
  const source = getDataSource();
  const [data, customers, products] = await Promise.all([source.promotions(), source.customers(), source.products()]);
  if (!data.promotions.length) {
    return customers.length ? <NotConnectedNote text="Az adatban nincs akció (fact_promo), így nincs mit értékelni." /> : <NoData />;
  }
  return (
    <PromoModule data={data}
      customerNames={Object.fromEntries(customers.map((c) => [c.customer_id, c.name]))}
      productNames={Object.fromEntries(products.map((p) => [p.sku_id, p.sku_name]))} />
  );
}

function NotConnectedNote({ text }: { text: string }) {
  return <p className="border border-dashed border-line-strong px-6 py-8 text-[13px] text-ink-2">{text}</p>;
}

function Method({ module }: { module: AnalysisModule }) {
  return (
    <Section title="Módszer és adatigény">
      <div className="grid grid-cols-1 gap-6 text-[13px] md:grid-cols-[1.6fr_1fr]">
        <ul className="flex list-disc flex-col gap-1.5 pl-4 text-ink-2 marker:text-faint">{module.method.map((m) => <li key={m}>{m}</li>)}</ul>
        <div>
          <p className="eyebrow mb-1.5">Szükséges adat</p>
          <ul className="flex flex-col gap-1">{module.requires.map((r) => <li key={r}><code className="text-ink-2">{r}</code></li>)}</ul>
          <p className="eyebrow mb-1 mt-4">Motor</p>
          <p className="break-words"><code className="text-[12px] text-muted">{module.engine}</code></p>
        </div>
      </div>
    </Section>
  );
}

export default async function ModulePage({ params }: PageProps<"/analysis/[module]">) {
  const { module: id } = await params;
  const mod = moduleById(id);
  if (!mod) notFound();
  const source = getDataSource();
  let body: React.ReactNode;
  if (mod.id === "price-waterfall") {
    const [months, customers, products] = await Promise.all([source.months(), source.customers(), source.products()]);
    body = <WaterfallModule months={months} customers={customers} categories={[...new Set(products.map((p) => p.category))]}
      countries={[...new Set(customers.map((c) => c.country))].sort()} />;
  } else if (mod.id === "customer-profitability") body = <CustomerProfitability />;
  else if (mod.id === "sku-profitability") body = <SkuProfitability />;
  else if (mod.id === "revenue-leakage") body = <RevenueLeakage />;
  else if (mod.id === "pvm") body = <Pvm />;
  else if (mod.id === "promotion-evaluation") body = <Promotions />;
  else body = <NotConnected module={mod} />;

  return (
    <>
      <PageHeader eyebrow="Elemzés" title={mod.title}
        description={<span className="flex flex-col gap-2"><span>{mod.question}</span><span><ModuleStatusBadge status={mod.status} /></span></span>}
        actions={<Link href="/analysis" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-ink"><ArrowLeft size={14} /> Modulok</Link>} />
      <PageBody>
        {body}
        <Method module={mod} />
      </PageBody>
    </>
  );
}
