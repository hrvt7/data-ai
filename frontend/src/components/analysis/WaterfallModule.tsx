"use client";

import { useEffect, useState } from "react";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Insight } from "@/components/analysis/Insight";
import { WaterfallChart } from "@/components/charts/WaterfallChart";
import { OverviewFilters } from "@/components/dashboard/OverviewFilters";
import { Section } from "@/components/ui/Section";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { WaterfallTable } from "@/components/ui/WaterfallTable";
import { getDataSource } from "@/lib/api";
import { eur, percent } from "@/lib/format";
import { t } from "@/lib/i18n";
import { waterfallSteps } from "@/lib/waterfall";
import type { Customer, OverviewFilters as Filters, Totals } from "@/types/cri";

export function WaterfallModule(props: { months: string[]; customers: Customer[]; categories: string[]; countries: string[] }) {
  const [filters, setFilters] = useState<Filters>({});
  const [totals, setTotals] = useState<Totals | null | undefined>(undefined);
  useEffect(() => {
    let current = true;
    getDataSource().overview(filters).then((o) => current && setTotals(o.months.length ? o.totals : null));
    return () => { current = false; };
  }, [filters]);

  const steps = totals ? waterfallSteps(totals) : [];
  const deductions = steps.filter((s) => s.kind === "deduction" && s.key !== "cogs_eur").sort((a, b) => a.value - b.value);
  const biggest = deductions[0];

  return (
    <div className="flex flex-col gap-8">
      <OverviewFilters value={filters} onChange={setFilters} {...props} />
      {totals === undefined ? <LoadingState /> : totals === null ? <EmptyState title={t.common.empty} /> : (
        <>
          <Insight items={[
            <>A listaáras árbevételből ({eur(totals.list_revenue_eur)}) {eur(totals.net_net_eur)} nettó-nettó árbevétel marad.</>,
            biggest && <>A legnagyobb kereskedelmi levonás: <strong className="font-medium text-ink">{biggest.label.toLowerCase()}</strong>, {eur(-biggest.value)}.</>,
            <>Kedvezményráta {percent(totals.discount_rate)}, fedezeti hányad {percent(totals.contribution_margin)}.</>,
            totals.promo_deviation_eur > 0 && <>Az áreltérésből {eur(totals.promo_deviation_eur)} akciós (a többi tartós eltérés a listaártól).</>,
          ].filter(Boolean)} />
          <Section title="Árlépcső" description="A kiválasztott szűrőkkel, EUR."
            actions={<ExportButton fileName="arlepcso.csv" headers={["lepcso", "eur"]}
              rows={steps.map((s) => [s.label, s.value])} />}>
            <WaterfallChart measures={totals} height={320} />
          </Section>
          <Section title="Árlépcső táblázatosan"><WaterfallTable measures={totals} /></Section>
        </>
      )}
    </div>
  );
}
