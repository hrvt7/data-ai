import type { Metadata } from "next";

import { CustomerTable } from "@/components/customers/CustomerTable";
import { MetricStrip } from "@/components/ui/Metrics";
import { NoData } from "@/components/ui/NoData";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { getDataSource } from "@/lib/api";
import { percent } from "@/lib/format";
import { t } from "@/lib/i18n";

export const metadata: Metadata = { title: "Vevők" };

export default async function CustomersPage() {
  const source = getDataSource();
  const [customers, totals] = await Promise.all([source.customers(), source.customerTotals()]);
  const byId = new Map(customers.map((c) => [c.customer_id, c]));
  const rows = totals.flatMap((r) => {
    const customer = byId.get(r.customer_id);
    return customer ? [{ ...r, customer }] : [];
  });
  const best = [...rows].sort((a, b) => (b.contribution_margin ?? 0) - (a.contribution_margin ?? 0))[0];
  const worst = [...rows].sort((a, b) => (a.contribution_margin ?? 0) - (b.contribution_margin ?? 0))[0];
  const negative = rows.filter((r) => r.contribution_eur < 0);
  return (
    <>
      <PageHeader eyebrow="Kereskedelem" title={t.nav.customers}
        description="Vevőnkénti árlépcső és profitabilitás a teljes időszakra. A számlán kívüli feltételeket a motor számlasor-szinten osztja fel." />
      <PageBody>
        {rows.length === 0 ? <NoData /> : <>
        <MetricStrip
          metrics={[
            { label: "Vevők száma", value: rows.length, detail: `${new Set(customers.map((c) => c.country)).size} piac` },
            { label: "Legjobb fedezeti hányad", value: percent(best?.contribution_margin), detail: best?.customer.name },
            { label: "Leggyengébb fedezeti hányad", value: percent(worst?.contribution_margin),
              tone: (worst?.contribution_margin ?? 0) < 0 ? "negative" : "default", detail: worst?.customer.name },
            { label: "Veszteséges vevők", value: negative.length, tone: negative.length ? "negative" : "default",
              detail: negative.length ? negative.map((r) => r.customer.name).join(", ") : "nincs" },
          ]}
        />
        <Section title="Vevői profitabilitás" description="Teljes időszak, EUR. A fedezet = nettó-nettó árbevétel − önköltség.">
          <CustomerTable rows={rows} />
        </Section>
        </>}
      </PageBody>
    </>
  );
}
