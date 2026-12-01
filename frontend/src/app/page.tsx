import { ActivityList } from "@/components/dashboard/ActivityList";
import { DashboardView } from "@/components/dashboard/DashboardView";
import { PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { EmptyState } from "@/components/ui/States";
import { getDataSource } from "@/lib/api";

export default async function DashboardPage() {
  const source = getDataSource();
  const [meta, months, customers, products, leakage, activity] = await Promise.all([
    source.meta(),
    source.months(),
    source.customers(),
    source.products(),
    source.leakage(),
    source.activity(),
  ]);
  const categories = [...new Set(products.map((p) => p.category))];
  const countries = [...new Set(customers.map((c) => c.country))].sort();
  return (
    <>
      <PageHeader
        eyebrow={`${meta.company} · ${meta.currency}`}
        title="Kereskedelmi áttekintés"
        description="Hol szivárog el a bevétel és az árrés a listaártól a fedezetig, vevőnként, termékenként és havonta. Minden szám a Python-motor kimenete."
      />
      <DashboardView months={months} customers={customers} categories={categories} countries={countries} leakage={leakage} mode={source.kind} />
      <div className="px-5 pb-12 sm:px-8 lg:px-10">
        <Section title="Legutóbbi feldolgozások" description={`A Python-pipeline eseménynaplója${source.kind === "demo" ? " (demó-feltöltések)" : ""}.`}>
          {activity.length ? <ActivityList events={activity} limit={8} /> : <EmptyState title="Még nincs feldolgozás." />}
        </Section>
      </div>
    </>
  );
}
