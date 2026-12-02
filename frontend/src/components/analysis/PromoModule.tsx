"use client";

import { useState } from "react";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Insight } from "@/components/analysis/Insight";
import { BarList } from "@/components/charts/BarList";
import { StatusText } from "@/components/ui/StatusText";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { MetricStrip } from "@/components/ui/Metrics";
import { Section } from "@/components/ui/Section";
import { Select } from "@/components/ui/Select";
import { EmptyState } from "@/components/ui/States";
import { eur, eurCompact, integer, percent } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { PromoEvaluation, PromoMechanic, PromoResult, PromoSummary } from "@/types/cri";

export const MECHANICS: Record<PromoMechanic, string> = {
  pct_off: "Százalékos árengedmény",
  multibuy: "Többet fizet kevesebbért",
  display: "Kihelyezés (árengedmény nélkül)",
};

const signed = (v: number | null) => (v === null ? "–" : `${v > 0 ? "+" : ""}${eur(v)}`);
const times = (v: number | null) => (v === null ? "–" : `${v.toLocaleString("hu-HU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}×`);
const mechanicLabel = (s: { mechanic?: PromoMechanic; depth_pct?: number }) =>
  `${MECHANICS[s.mechanic as PromoMechanic] ?? s.mechanic}${s.depth_pct ? ` · ${percent(s.depth_pct)}` : ""}`;

export function PromoModule({ data, customerNames, productNames }: {
  data: PromoEvaluation;
  customerNames: Record<string, string>;
  productNames: Record<string, string>;
}) {
  const [customer, setCustomer] = useState("");
  const [mechanic, setMechanic] = useState("");
  const [verdict, setVerdict] = useState("");

  const all = data.promotions;
  const ok = all.filter((p) => p.evaluable);
  const paid = ok.filter((p) => p.paid_off).length;
  const incremental = data.by_mechanic.reduce((s, m) => s + m.incremental_contribution_eur, 0);
  const investment = data.by_mechanic.reduce((s, m) => s + m.investment_eur + m.fee_eur, 0);
  const best = [...data.by_mechanic].sort((a, b) => b.incremental_contribution_eur - a.incremental_contribution_eur)[0];
  const worst = [...data.by_mechanic].sort((a, b) => a.incremental_contribution_eur - b.incremental_contribution_eur)[0];

  const pctRows = data.by_mechanic.filter((m) => m.mechanic === "pct_off").sort((a, b) => (a.depth_pct ?? 0) - (b.depth_pct ?? 0));

  const visible = all.filter(
    (p) =>
      (!customer || p.customer_id === customer) &&
      (!mechanic || p.mechanic === mechanic) &&
      (!verdict || (verdict === "yes" ? p.paid_off === true : verdict === "no" ? p.paid_off === false : !p.evaluable)),
  );

  const mechColumns: Column<PromoSummary & { key: string }>[] = [
    { key: "m", header: "Mechanika · mélység", render: mechanicLabel, sortValue: mechanicLabel },
    { key: "n", header: "Akció", align: "right", render: (r) => integer(r.promo_count), sortValue: (r) => r.promo_count },
    { key: "u", header: "Medián uplift", align: "right", hideBelow: "sm", render: (r) => times(r.median_uplift), sortValue: (r) => r.median_uplift },
    { key: "p", header: "Megtérült", align: "right", hideBelow: "sm",
      render: (r) => `${integer(r.paid_off_count)} / ${integer(r.evaluable_count)}`, sortValue: (r) => r.evaluable_count ? r.paid_off_count / r.evaluable_count : null },
    { key: "i", header: "Ráfordítás", align: "right", hideBelow: "md", render: (r) => eur(r.investment_eur + r.fee_eur), sortValue: (r) => r.investment_eur + r.fee_eur },
    { key: "c", header: "Többletfedezet", align: "right",
      render: (r) => <span className={r.incremental_contribution_eur < 0 ? "text-negative" : "text-positive"}>{signed(r.incremental_contribution_eur)}</span>,
      sortValue: (r) => r.incremental_contribution_eur },
  ];

  const promoColumns: Column<PromoResult>[] = [
    { key: "week", header: "Hét", hideBelow: "sm", render: (p) => <span className="num">{p.start_date}</span>, sortValue: (p) => p.start_date },
    { key: "who", header: "Vevő · termék", render: (p) => `${customerNames[p.customer_id] ?? p.customer_id} · ${productNames[p.sku_id] ?? p.sku_id}`,
      sortValue: (p) => `${customerNames[p.customer_id]}${productNames[p.sku_id]}` },
    { key: "mech", header: "Mechanika", hideBelow: "lg", render: (p) => <span className="text-ink-2">{mechanicLabel(p)}</span> },
    { key: "upl", header: "Uplift", align: "right", hideBelow: "sm", render: (p) => times(p.uplift), sortValue: (p) => p.uplift },
    { key: "inv", header: "Ráfordítás", align: "right", hideBelow: "md",
      render: (p) => (p.investment_eur === null ? "–" : eur(p.investment_eur + p.fee_eur)), sortValue: (p) => (p.investment_eur ?? 0) + p.fee_eur },
    { key: "inc", header: "Többletfedezet", align: "right", sortValue: (p) => p.incremental_contribution_eur,
      render: (p) => <span className={(p.incremental_contribution_eur ?? 0) < 0 ? "text-negative" : ""}>{signed(p.incremental_contribution_eur)}</span> },
    { key: "v", header: "Ítélet", render: (p) => (!p.evaluable ? <StatusText>Nem értékelhető</StatusText> : p.paid_off ? <StatusText tone="positive">Megtérült</StatusText> : <StatusText tone="negative">Veszteséges</StatusText>) },
  ];

  return (
    <div className="flex flex-col gap-10">
      <MetricStrip metrics={[
        { label: "Akciók", value: integer(all.length), detail: `${integer(ok.length)} értékelhető` },
        { label: "Megtérült", value: ok.length ? percent(paid / ok.length) : "–", detail: `${integer(paid)} akció` },
        { label: "Ráfordítás", value: eurCompact(investment), detail: "árengedmény + akciós díj" },
        { label: "Többletfedezet", value: eurCompact(incremental), tone: incremental < 0 ? "negative" : "positive", detail: "az alapvonalhoz képest" },
      ]} />

      <Insight items={[
        best && <>Legjobb: <strong className="font-medium text-ink">{mechanicLabel(best).toLowerCase()}</strong>, {signed(best.incremental_contribution_eur)} ({integer(best.paid_off_count)} / {integer(best.evaluable_count)} megtérült).</>,
        worst && worst !== best && <>Leggyengébb: <strong className="font-medium text-ink">{mechanicLabel(worst).toLowerCase()}</strong>, {signed(worst.incremental_contribution_eur)}.</>,
        pctRows.length > 1 && <>Százalékos akció {percent(pctRows[0].depth_pct)} mélységnél medián {times(pctRows[0].median_uplift)} uplift, {signed(pctRows[0].incremental_contribution_eur)}; {percent(pctRows.at(-1)!.depth_pct)} mélységnél {times(pctRows.at(-1)!.median_uplift)}, {signed(pctRows.at(-1)!.incremental_contribution_eur)}.</>,
      ].filter(Boolean)} />

      <Section title="Mechanika és mélység szerint"
        actions={<ExportButton fileName="akciok_mechanika.csv" headers={["mechanika", "melyseg", "akcio", "median_uplift", "megterult", "ertekelheto", "raforditas_eur", "tobbletfedezet_eur"]}
          rows={data.by_mechanic.map((m) => [m.mechanic ?? "", m.depth_pct ?? null, m.promo_count, m.median_uplift, m.paid_off_count, m.evaluable_count, m.investment_eur + m.fee_eur, m.incremental_contribution_eur])} />}>
        <DataTable rows={data.by_mechanic.map((m) => ({ ...m, key: `${m.mechanic}-${m.depth_pct}` }))} columns={mechColumns}
          rowKey={(r) => r.key} initialSort={{ key: "c", dir: "desc" }} caption="Akciók mechanika szerint" />
      </Section>

      <Section title="Vevők szerint" description="Többletfedezet vevőnként, minden akció együtt.">
        <BarList items={[...data.by_customer].sort((a, b) => b.incremental_contribution_eur - a.incremental_contribution_eur).map((c) => ({
          key: c.customer_id ?? "", label: customerNames[c.customer_id ?? ""] ?? c.customer_id ?? "",
          sublabel: `${integer(c.promo_count)} akció · medián ${times(c.median_uplift)}`,
          value: c.incremental_contribution_eur, display: signed(c.incremental_contribution_eur), href: `/customers/${c.customer_id}`,
        }))} />
      </Section>

      <Section title="Akciók egyenként"
        actions={<ExportButton fileName="akciok.csv"
          headers={["promo_id", "customer_id", "sku_id", "het", "mechanika", "melyseg", "akcios_menny", "alapvonal_menny", "uplift", "raforditas_eur", "dij_eur", "tobbletfedezet_eur", "roi", "megterult"]}
          rows={visible.map((p) => [p.promo_id, p.customer_id, p.sku_id, p.start_date, p.mechanic, p.depth_pct, p.promo_units, p.baseline_units, p.uplift, p.investment_eur, p.fee_eur, p.incremental_contribution_eur, p.roi, p.paid_off === null ? "" : p.paid_off ? "igen" : "nem"])} />}>
        <div className="mb-5 flex flex-wrap items-end gap-3">
          <Select label="Vevő" value={customer} onChange={setCustomer} allLabel={t.filters.all}
            options={[...new Set(all.map((p) => p.customer_id))].sort().map((id) => ({ value: id, label: customerNames[id] ?? id }))} />
          <Select label="Mechanika" value={mechanic} onChange={setMechanic} allLabel={t.filters.all}
            options={Object.entries(MECHANICS).map(([value, label]) => ({ value, label }))} />
          <Select label="Ítélet" value={verdict} onChange={setVerdict} allLabel={t.filters.all}
            options={[{ value: "yes", label: "Megtérült" }, { value: "no", label: "Veszteséges" }, { value: "na", label: "Nem értékelhető" }]} />
          <p className="num ml-auto self-center text-[12.5px] text-muted">{integer(visible.length)} / {integer(all.length)} akció</p>
        </div>
        {visible.length === 0 ? <EmptyState title={t.common.empty} /> : (
          <DataTable rows={visible} columns={promoColumns} rowKey={(p) => p.promo_id} initialSort={{ key: "inc", dir: "asc" }} caption="Akciók" pageSize={15} />
        )}
      </Section>
    </div>
  );
}
