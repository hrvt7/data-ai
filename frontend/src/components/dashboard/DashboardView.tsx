"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { BarList } from "@/components/charts/BarList";
import { TrendChart } from "@/components/charts/TrendChart";
import { WaterfallChart } from "@/components/charts/WaterfallChart";
import { OverviewFilters } from "@/components/dashboard/OverviewFilters";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { MetricStrip } from "@/components/ui/Metrics";
import { Section } from "@/components/ui/Section";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { getDataSource } from "@/lib/api";
import { eur, eurCompact, monthLabel, percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";
import type { Customer, CustomerTotals, LeakageTruth, Overview, OverviewFilters as Filters } from "@/types/cri";

export function DashboardView({
  months,
  customers,
  categories,
  countries,
  leakage,
  mode,
}: {
  months: string[];
  customers: Customer[];
  categories: string[];
  countries: string[];
  leakage: LeakageTruth[];
  mode: "demo" | "api";
}) {
  const [filters, setFilters] = useState<Filters>({});
  const [overview, setOverview] = useState<Overview | null>(null);

  useEffect(() => {
    let current = true;
    getDataSource()
      .overview(filters)
      .then((o) => current && setOverview(o));
    return () => {
      current = false;
    };
  }, [filters]);

  const nameOf = useMemo(() => new Map(customers.map((c) => [c.customer_id, c])), [customers]);

  const columns: Column<CustomerTotals>[] = [
    { key: "name", header: "Vevő", render: (r) => nameOf.get(r.customer_id)?.name ?? r.customer_id,
      sortValue: (r) => nameOf.get(r.customer_id)?.name ?? r.customer_id },
    { key: "channel", header: "Csatorna", hideBelow: "md",
      render: (r) => <span className="text-ink-2">{t.channels[nameOf.get(r.customer_id)?.channel ?? ""] ?? "–"}</span> },
    { key: "net", header: t.measures.net_invoice_eur, align: "right", render: (r) => eur(r.net_invoice_eur), sortValue: (r) => r.net_invoice_eur },
    { key: "disc", header: t.measures.discount_rate, align: "right", hideBelow: "sm", render: (r) => percent(r.discount_rate), sortValue: (r) => r.discount_rate },
    { key: "off", header: "Számlán kívül", align: "right", hideBelow: "lg", render: (r) => eur(r.off_invoice_eur), sortValue: (r) => r.off_invoice_eur },
    { key: "contrib", header: t.measures.contribution_eur, align: "right",
      render: (r) => <span className={r.contribution_eur < 0 ? "text-negative" : ""}>{eur(r.contribution_eur)}</span>,
      sortValue: (r) => r.contribution_eur },
    { key: "margin", header: "Fedezet %", align: "right",
      render: (r) => <span className={(r.contribution_margin ?? 0) < 0 ? "text-negative" : ""}>{percent(r.contribution_margin)}</span>,
      sortValue: (r) => r.contribution_margin },
  ];

  const filteredLeakage = leakage.filter((l) => !filters.customerId || l.customer_id === filters.customerId);
  const period =
    overview && overview.months.length
      ? `${monthLabel(overview.months[0].month)} – ${monthLabel(overview.months.at(-1)!.month)}`
      : "";

  return (
    <div className="flex flex-col gap-10 px-5 py-8 sm:px-8 lg:px-10">
      <OverviewFilters value={filters} onChange={setFilters} months={months} customers={customers}
        categories={categories} countries={countries} />

      {!overview ? (
        <LoadingState />
      ) : overview.months.length === 0 ? (
        months.length === 0 ? (
          <EmptyState title="Még nincs elemezhető adat.">
            Tölts fel adatot az <Link href="/import" className="text-accent hover:underline">Adatimport</Link> oldalon; a hibátlanul feldolgozott feltöltés eredménye itt jelenik meg.
          </EmptyState>
        ) : (
          <EmptyState title={t.common.empty}>Válassz szélesebb időszakot vagy töröld a szűrőket.</EmptyState>
        )
      ) : (
        <>
          <div>
            <p className="eyebrow mb-3">{period} · EUR</p>
            <MetricStrip
              metrics={[
                { label: t.measures.net_invoice_eur, value: eurCompact(overview.totals.net_invoice_eur),
                  detail: `${t.measures.list_revenue_eur}: ${eurCompact(overview.totals.list_revenue_eur)}` },
                { label: t.measures.contribution_eur, value: eurCompact(overview.totals.contribution_eur),
                  tone: overview.totals.contribution_eur < 0 ? "negative" : "default",
                  detail: `${t.measures.cogs_eur}: ${eurCompact(overview.totals.cogs_eur)}` },
                { label: t.measures.contribution_margin, value: percent(overview.totals.contribution_margin),
                  detail: "fedezet / nettó árbevétel" },
                { label: t.measures.discount_rate, value: percent(overview.totals.discount_rate),
                  detail: `számlán kívül további ${eurCompact(overview.totals.off_invoice_eur)}` },
              ]}
            />
          </div>

          <div className="grid grid-cols-1 gap-10 xl:grid-cols-[1.35fr_1fr]">
            <Section title="Árbevétel és fedezet alakulása" description="Havi nettó árbevétel és fedezet a kiválasztott szűrőkkel.">
              <TrendChart data={overview.months} />
            </Section>
            <Section title="Árlépcső" description="Listaártól a fedezetig: hol marad el a pénz."
              actions={<Link href="/analysis/price-waterfall" className="inline-flex items-center gap-1 text-[12.5px] text-accent hover:underline">Részletek <ArrowUpRight size={13} /></Link>}>
              <WaterfallChart measures={overview.totals} height={260} />
            </Section>
          </div>

          <Section id="customers" title="Vevői profitabilitás" description="Kattints egy oszlopfejre a rendezéshez; a vevő nevére a részletekért."
            actions={<Link href="/customers" className="inline-flex items-center gap-1 text-[12.5px] text-accent hover:underline">Összes vevő <ArrowUpRight size={13} /></Link>}>
            <DataTable rows={overview.customers} columns={columns} rowKey={(r) => r.customer_id}
              rowHref={(r) => `/customers/${r.customer_id}`} initialSort={{ key: "contrib", dir: "desc" }} caption="Vevői profitabilitás" />
          </Section>

          <div className="grid grid-cols-1 gap-10 lg:grid-cols-2">
            <Section title="Kategóriák teljesítménye" description="Fedezet termékkategóriánként."
              actions={<Link href="/products" className="inline-flex items-center gap-1 text-[12.5px] text-accent hover:underline">Termékek <ArrowUpRight size={13} /></Link>}>
              <BarList
                items={[...overview.categories]
                  .sort((a, b) => b.contribution_eur - a.contribution_eur)
                  .map((c) => ({
                    key: c.category,
                    label: categoryLabel(c.category),
                    sublabel: `${percent(c.contribution_margin)} fedezet`,
                    value: c.contribution_eur,
                    display: eur(c.contribution_eur),
                  }))}
              />
            </Section>
            <Section title="Szivárgási jelek" description={mode === "demo"
              ? "A szimulátorba beoltott, ismert szivárgások (truths.json), teljes időszak. Nem a motor felderítése — az még fejlesztés alatt."
              : "Automatikus szivárgásfelderítés még nincs a motorban; a levonások az Elemzések / Bevételszivárgás modulban láthatók."}>
              {mode === "api" ? (
                <EmptyState title="Nincs még összekötve">A motor még nem keres szivárgást; helyettesítő számot nem mutatunk.</EmptyState>
              ) : filteredLeakage.length === 0 ? (
                <EmptyState title="Ennél a szűrésnél nincs igazolt szivárgás." />
              ) : (
                <ul className="flex flex-col">
                  {filteredLeakage.map((l) => (
                    <li key={l.id} className="flex items-start justify-between gap-4 border-b border-line py-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <Link href={`/customers/${l.customer_id}`} className="text-[13px] font-medium text-ink hover:text-accent">
                            {nameOf.get(l.customer_id)?.name ?? l.customer_id}
                          </Link>
                          <Badge tone="negative">Késve átvezetett áremelés</Badge>
                        </div>
                        <p className="mt-1 text-[12.5px] text-muted">{l.claim}</p>
                      </div>
                      <span className="num shrink-0 text-[13px] text-negative">−{eur(l.value_eur)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </div>
        </>
      )}
    </div>
  );
}
