import { DashboardView } from "@/components/dashboard/DashboardView";
import { FindingBanner } from "@/components/dashboard/FindingBanner";
import { PageHeader } from "@/components/ui/PageHeader";
import { getDataSource } from "@/lib/api";

export default async function DashboardPage() {
  const source = getDataSource();
  const [meta, months, customers, products, leakage, headlines] = await Promise.all([
    source.meta(),
    source.months(),
    source.customers(),
    source.products(),
    source.passThrough(),
    source.headlines(),
  ]);
  const categories = [...new Set(products.map((p) => p.category))];
  const countries = [...new Set(customers.map((c) => c.country))].sort();
  return (
    <>
      <PageHeader
        eyebrow={`${meta.company} · ${meta.currency}`}
        title="Kereskedelmi áttekintés"
        description="Hol marad el az árrés a listaártól a fedezetig, vevőnként és termékenként."
      />
      <DashboardView lead={<FindingBanner headlines={headlines} />} months={months} customers={customers} categories={categories} countries={countries} leakage={leakage.by_customer} />
    </>
  );
}
