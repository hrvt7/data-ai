import { DashboardView } from "@/components/dashboard/DashboardView";
import { FindingBanner } from "@/components/dashboard/FindingBanner";
import { PageHeader } from "@/components/ui/PageHeader";
import { getDataSource } from "@/lib/api";

export default async function DashboardPage() {
  const source = getDataSource();
  const [meta, months, customers, products, leakage, headlines, totals] = await Promise.all([
    source.meta(),
    source.months(),
    source.customers(),
    source.products(),
    source.passThrough(),
    source.headlines(),
    source.customerTotals(),
  ]);
  const worst = totals.filter((t) => t.contribution_margin !== null)
    .reduce<(typeof totals)[number] | null>((w, t) => (w === null || (t.contribution_margin as number) < (w.contribution_margin as number) ? t : w), null);
  const problem = worst && worst.contribution_eur < 0
    ? { customer_id: worst.customer_id, name: customers.find((c) => c.customer_id === worst.customer_id)?.name ?? worst.customer_id,
        contribution_margin: worst.contribution_margin, discount_rate: worst.discount_rate }
    : null;
  const categories = [...new Set(products.map((p) => p.category))];
  const countries = [...new Set(customers.map((c) => c.country))].sort();
  return (
    <>
      <PageHeader
        eyebrow={`${meta.company} · ${meta.currency}`}
        title="Kereskedelmi áttekintés"
        description="Hol marad el az árrés a listaártól a fedezetig, vevőnként és termékenként."
      />
      <DashboardView lead={<FindingBanner headlines={headlines} problem={problem} />} months={months} customers={customers} categories={categories} countries={countries} leakage={leakage.by_customer} />
    </>
  );
}
