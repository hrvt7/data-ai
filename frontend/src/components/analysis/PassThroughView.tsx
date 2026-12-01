"use client";

import Link from "next/link";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Badge } from "@/components/ui/Badge";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { Section } from "@/components/ui/Section";
import { EmptyState } from "@/components/ui/States";
import { eur, eurPrecise, integer } from "@/lib/format";
import type { LeakageTruth, PassThrough, PassThroughCustomer, PassThroughFinding } from "@/types/cri";

const price = (v: number | null, currency: string) =>
  v === null ? "–" : currency === "EUR" ? eurPrecise(v) : `${v.toLocaleString("hu-HU", { minimumFractionDigits: 2 })} ${currency}`;

/** Engine detection of late price pass-through; in the demo also checked against the planted truths. */
export function PassThroughView({ data, names, productNames, truths }: {
  data: PassThrough;
  names: Record<string, string>;
  productNames: Record<string, string>;
  truths: LeakageTruth[];
}) {
  const truthOf = new Map(truths.map((t) => [t.customer_id, t.value_eur]));
  const summary = data.by_customer;
  if (!summary.length) {
    return <EmptyState title="Az adatban nincs listaár-emelés.">Árszivárgást akkor keres a motor, ha a dim_price_list egy terméknél magasabb új árat tartalmaz.</EmptyState>;
  }
  const customerCols: Column<PassThroughCustomer & { key: string }>[] = [
    { key: "c", header: "Vevő", render: (r) => <Link href={`/customers/${r.customer_id}`} className="font-medium text-ink hover:text-accent">{names[r.customer_id] ?? r.customer_id}</Link>,
      sortValue: (r) => names[r.customer_id] ?? r.customer_id },
    { key: "inc", header: "Áremelés", hideBelow: "md", render: (r) => <span className="num text-ink-2">{r.increase_date}</span> },
    { key: "first", header: "Első új árú számla", hideBelow: "sm", render: (r) => <span className="num">{r.first_new_price_date ?? "–"}</span> },
    { key: "d", header: "Késés", align: "right", render: (r) => (r.delay_days === null ? "–" : `${r.delay_days} nap`), sortValue: (r) => r.delay_days },
    { key: "sku", header: "Késő termék", align: "right", hideBelow: "lg", render: (r) => `${integer(r.late_sku_count)} / ${integer(r.sku_count)}`, sortValue: (r) => r.late_sku_count },
    { key: "open", header: "Nem átvezetve", align: "right", hideBelow: "lg",
      render: (r) => (r.not_passed_through_count ? <Badge tone="warning">{r.not_passed_through_count} termék</Badge> : "–") },
    { key: "l", header: "Bevételkiesés", align: "right", sortValue: (r) => r.leakage_eur,
      render: (r) => <span className={r.leakage_eur > 0 ? "text-negative" : "text-faint"}>{r.leakage_eur > 0 ? `−${eur(r.leakage_eur)}` : "0 €"}</span> },
    ...(truths.length
      ? [{ key: "t", header: "Szimulátor-igazság", align: "right" as const, hideBelow: "md" as const,
          render: (r: PassThroughCustomer) => {
            const truth = truthOf.get(r.customer_id) ?? 0;
            const ok = Math.abs(truth - r.leakage_eur) < 0.01;
            return <span className="inline-flex items-center gap-2">{truth ? `−${eur(truth)}` : "0 €"} <Badge tone={ok ? "positive" : "negative"}>{ok ? "egyezik" : "eltér"}</Badge></span>;
          } }]
      : []),
  ];
  const findingCols: Column<PassThroughFinding & { key: string }>[] = [
    { key: "c", header: "Vevő · termék", render: (f) => `${names[f.customer_id] ?? f.customer_id} · ${productNames[f.sku_id] ?? f.sku_id}`,
      sortValue: (f) => `${names[f.customer_id]}${productNames[f.sku_id]}` },
    { key: "p", header: "Régi → új ár", align: "right", hideBelow: "md", render: (f) => `${price(f.old_price, f.currency)} → ${price(f.new_price, f.currency)}` },
    { key: "n", header: "Késő sor / db", align: "right", hideBelow: "sm", render: (f) => `${integer(f.late_lines)} / ${integer(f.late_units)}`, sortValue: (f) => f.late_units },
    { key: "d", header: "Késés", align: "right", render: (f) => (f.delay_days === null ? "–" : `${f.delay_days} nap`), sortValue: (f) => f.delay_days },
    { key: "l", header: "Kiesés", align: "right", sortValue: (f) => f.leakage_eur,
      render: (f) => (f.status === "not_passed_through" ? <Badge tone="warning">Nem átvezetve</Badge> : <span className="text-negative">−{eur(f.leakage_eur)}</span>) },
  ];
  return (
    <>
      <Section title="Késve átvezetett áremelés vevőnként" description="A motor a számlákból maga keresi meg: az emelés után még régi áron számlázott, nem akciós sorok, a vevő saját új árához mérve."
        actions={<ExportButton fileName="arszivargas_vevok.csv"
          headers={["customer_id", "vevo", "aremeles", "elso_uj_aru_szamla", "keses_nap", "keso_termek", "nem_atvezetve", "kieses_eur"]}
          rows={summary.map((r) => [r.customer_id, names[r.customer_id] ?? "", r.increase_date, r.first_new_price_date, r.delay_days, r.late_sku_count, r.not_passed_through_count, r.leakage_eur])} />}>
        <DataTable rows={summary.map((r) => ({ ...r, key: `${r.customer_id}-${r.increase_date}` }))} columns={customerCols}
          rowKey={(r) => r.key} initialSort={{ key: "l", dir: "desc" }} caption="Árszivárgás vevőnként" />
      </Section>
      <Section title="Érintett termékek" description="Vevő × termék esetek, amelyekben az új ár késett vagy nem érkezett meg."
        actions={<ExportButton fileName="arszivargas_tetelek.csv"
          headers={["customer_id", "sku_id", "aremeles", "penznem", "regi_ar", "uj_ar", "elso_uj_aru_szamla", "keses_nap", "keso_sor", "keso_db", "kieses_eur", "allapot"]}
          rows={data.findings.map((f) => [f.customer_id, f.sku_id, f.increase_date, f.currency, f.old_price, f.new_price, f.first_new_price_date, f.delay_days, f.late_lines, f.late_units, f.leakage_eur, f.status])} />}>
        <DataTable rows={data.findings.map((f) => ({ ...f, key: `${f.customer_id}-${f.sku_id}-${f.increase_date}` }))} columns={findingCols}
          rowKey={(f) => f.key} initialSort={{ key: "l", dir: "desc" }} caption="Érintett termékek" pageSize={25} />
      </Section>
    </>
  );
}
