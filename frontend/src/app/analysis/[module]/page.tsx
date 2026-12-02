import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Insight } from "@/components/analysis/Insight";
import { NotConnected } from "@/components/analysis/NotConnected";
import { PassThroughView } from "@/components/analysis/PassThroughView";
import { PromoModule } from "@/components/analysis/PromoModule";
import { PvmModule } from "@/components/analysis/PvmModule";
import { ModuleStatusBadge } from "@/components/analysis/StatusBadge";
import { WaterfallModule } from "@/components/analysis/WaterfallModule";
import { CustomerTable } from "@/components/customers/CustomerTable";
import { ProductTable } from "@/components/products/ProductTable";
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
  const [customers, products, totals, passThrough, heads] = await Promise.all([
    source.customers(), source.products(), source.customerTotals(), source.passThrough(), source.headlines(),
  ]);
  const name = new Map(customers.map((c) => [c.customer_id, c.name]));
  const rows = [...totals].sort((a, b) => (b.discount_rate ?? 0) - (a.discount_rate ?? 0));
  if (!rows.length) return <NoData />;
  const worstLate = [...passThrough.by_customer].sort((a, b) => b.leakage_eur - a.leakage_eur)[0];
  const topOff = [...totals].sort((a, b) => b.off_invoice_eur - a.off_invoice_eur)[0];
  return (
    <>
      <Insight items={[
        heads && heads.pass_through.leakage_eur > 0 && (
          <>Késve átvezetett áremelés miatt <strong className="num font-semibold text-negative">−{eur(heads.pass_through.leakage_eur)}</strong> árbevétel esett ki, {heads.pass_through.customer_count} vevőnél.</>
        ),
        worstLate && worstLate.leakage_eur > 0 && (
          <>A legnagyobb kiesés: <Link href={`/customers/${worstLate.customer_id}`} className="font-medium text-ink underline underline-offset-2">{name.get(worstLate.customer_id)}</Link>, {worstLate.delay_days} nap késés, <span className="num">−{eur(worstLate.leakage_eur)}</span>.</>
        ),
        topOff && <>A legtöbb számlán kívüli feltétel: {name.get(topOff.customer_id)}, <span className="num">{eur(topOff.off_invoice_eur)}</span>.</>,
      ].filter(Boolean)} />
      <Section title="Levonások vevőnként" description="A listaártól a nettó-nettó árbevételig tartó levonások, EUR, teljes időszak."
        actions={<ExportButton fileName="levonasok.csv" headers={["customer_id", "vevo", "aremeltres_eur", "szamlan_szereplo_kedvezmeny_eur", "szamlan_kivuli_eur", "kedvezmenyrata"]}
          rows={rows.map((r) => [r.customer_id, name.get(r.customer_id) ?? r.customer_id, r.price_deviation_eur, r.on_invoice_discount_eur, r.off_invoice_eur, r.discount_rate])} />}>
        <div className="overflow-x-auto">
          <table className="w-full text-[13px] sm:min-w-[560px]">
            <thead><tr className="border-b border-line-strong text-[11.5px] text-ink-2">
              <th scope="col" className="py-2 text-left font-medium">Vevő</th>
              <th scope="col" className="hidden py-2 text-right font-medium sm:table-cell">{t.measures.price_deviation_eur}</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.on_invoice_discount_eur}</th>
              <th scope="col" className="py-2 text-right font-medium">{t.measures.off_invoice_eur}</th>
              <th scope="col" className="hidden py-2 text-right font-medium sm:table-cell">{t.measures.discount_rate}</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.customer_id} className="border-b border-line">
                  <td className="py-2"><Link href={`/customers/${r.customer_id}`} className="font-medium text-ink hover:text-accent">{name.get(r.customer_id)}</Link></td>
                  <td className="num hidden whitespace-nowrap py-2 text-right sm:table-cell">{eur(r.price_deviation_eur)}</td>
                  <td className="num whitespace-nowrap py-2 pl-3 text-right">{eur(r.on_invoice_discount_eur)}</td>
                  <td className="num whitespace-nowrap py-2 pl-3 text-right">{eur(r.off_invoice_eur)}</td>
                  <td className="num hidden whitespace-nowrap py-2 text-right sm:table-cell">{percent(r.discount_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      <PassThroughView data={passThrough}
        names={Object.fromEntries(customers.map((c) => [c.customer_id, c.name]))}
        productNames={Object.fromEntries(products.map((p) => [p.sku_id, p.sku_name]))} />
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
    <details className="card group p-5 sm:p-6">
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 text-[15px] font-semibold text-ink">
        Hogyan számolunk
        <span className="pill h-9 shrink-0 border border-line-strong text-[13px] font-normal text-ink-2 group-open:hidden">Megnyitás</span>
      </summary>
      <div className="mt-4 grid grid-cols-1 gap-6 text-[13.5px] md:grid-cols-[1.6fr_1fr]">
        <ul className="flex list-disc flex-col gap-1.5 pl-4 text-ink-2 marker:text-faint">{module.method.map((m) => <li key={m}>{m}</li>)}</ul>
        <div>
          <p className="eyebrow mb-1.5">Felhasznált táblák</p>
          <ul className="flex flex-col gap-1">{module.requires.map((r) => <li key={r}><code className="text-ink-2">{r}</code></li>)}</ul>
        </div>
      </div>
    </details>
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
