"use client";

import { useState } from "react";

import { ExportButton } from "@/components/analysis/ExportButton";
import { Insight } from "@/components/analysis/Insight";
import { BridgeChart } from "@/components/charts/BridgeChart";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { MetricStrip } from "@/components/ui/Metrics";
import { Section } from "@/components/ui/Section";
import { Select } from "@/components/ui/Select";
import { PVM_LABELS, PVM_ORDER } from "@/lib/bridge";
import { eur, eurCompact, integer, monthLabel, percent } from "@/lib/format";
import type { PvmBridge, PvmItem } from "@/types/cri";

const signed = (v: number) => `${v > 0 ? "+" : ""}${eur(v)}`;
const period = (p: PvmBridge["base"]) =>
  p.first_month === p.last_month ? monthLabel(p.first_month, false) : `${monthLabel(p.first_month)} – ${monthLabel(p.last_month)}`;

export function PvmModule({ bridges, customerNames, productNames }: {
  bridges: PvmBridge[];
  customerNames: Record<string, string>;
  productNames: Record<string, string>;
}) {
  const [id, setId] = useState(bridges[0]?.id ?? "");
  const bridge = bridges.find((b) => b.id === id) ?? bridges[0];
  if (!bridge) return null;
  const c = bridge.components;
  const continuingChange = c.price + c.volume + c.mix;
  const largest = PVM_ORDER.filter((k) => c[k]).sort((a, b) => Math.abs(c[b]) - Math.abs(c[a]))[0];
  const itemName = (r: PvmItem) => `${r.customer_id ? `${customerNames[r.customer_id] ?? r.customer_id} · ` : ""}${productNames[r.sku_id] ?? r.sku_id}`;

  const columns: Column<PvmItem & { key: string }>[] = [
    { key: "item", header: "Vevő · termék", render: itemName, sortValue: itemName },
    { key: "units", header: "Mennyiség (régi → új)", align: "right", hideBelow: "lg",
      render: (r) => `${integer(r.base_units)} → ${integer(r.current_units)}` },
    { key: "change", header: "Változás", align: "right", render: (r) => <span className={r.change_eur < 0 ? "text-negative" : ""}>{signed(r.change_eur)}</span>, sortValue: (r) => r.change_eur },
    { key: "price", header: "Ár", align: "right", render: (r) => signed(r.price_eur), sortValue: (r) => r.price_eur },
    { key: "qty", header: "Volumen + mix", align: "right", hideBelow: "sm", render: (r) => signed(r.volume_eur + r.mix_eur), sortValue: (r) => r.volume_eur + r.mix_eur },
    { key: "other", header: "Új / megszűnt / nem bontható", align: "right", hideBelow: "md",
      render: (r) => { const o = r.new_eur + r.lost_eur + r.not_bridged_eur; return o ? signed(o) : "–"; } },
  ];

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-end gap-4">
        <Select label="Összevetés" value={bridge.id} onChange={setId} options={bridges.map((b) => ({ value: b.id, label: b.label }))} />
        <p className="text-[13px] text-ink-2">
          {period(bridge.base)} <span className="text-muted">→</span> {period(bridge.current)}
        </p>
      </div>

      <MetricStrip metrics={[
        { label: "Alapidőszak", value: eurCompact(bridge.base_revenue_eur), detail: "nettó árbevétel" },
        { label: "Összevetett időszak", value: eurCompact(bridge.current_revenue_eur), detail: "nettó árbevétel" },
        { label: "Változás", value: eurCompact(bridge.change_eur), tone: bridge.change_eur < 0 ? "negative" : "positive",
          detail: bridge.base_revenue_eur ? percent(bridge.change_eur / bridge.base_revenue_eur) : undefined },
        { label: PVM_LABELS.price, value: eurCompact(c.price), tone: c.price < 0 ? "negative" : "positive" },
      ]} />

      <Insight items={[
        largest && <>A legnagyobb hatás: <strong className="font-medium text-ink">{PVM_LABELS[largest].toLowerCase()}</strong>, {signed(c[largest])}.</>,
        <>A mindkét időszakban értékesített tételeken az ár {signed(c.price)}, a volumen {signed(c.volume)}, a mix {signed(c.mix)} (együtt {signed(continuingChange)}).</>,
        (c.new || c.lost) ? <>Új tételek {signed(c.new)}, megszűnt tételek {signed(c.lost)}.</> : null,
        c.not_bridged ? <>{signed(c.not_bridged)} csak visszárus vagy nulla mennyiségű tételeken: nem bontható árra és volumenre.</> : null,
      ].filter(Boolean)} />

      <Section title="Árbevétel-híd" description="Nettó árbevétel, EUR. Tétel = vevő × termék."
        actions={<ExportButton fileName={`pvm_${bridge.id}.csv`} headers={["komponens", "eur"]}
          rows={[["alapidoszak", bridge.base_revenue_eur], ...PVM_ORDER.map((k) => [PVM_LABELS[k], c[k]] as [string, number]), ["osszevetett_idoszak", bridge.current_revenue_eur]]} />}>
        <BridgeChart bridge={bridge} />
      </Section>

      <Section title="Komponensek">
        <table className="w-full text-[13px]">
          <tbody>
            {PVM_ORDER.map((k) => (
              <tr key={k} className="border-b border-line">
                <th scope="row" className="py-2 text-left font-normal text-ink-2">{PVM_LABELS[k]}</th>
                <td className={`num py-2 text-right ${c[k] < 0 ? "text-negative" : c[k] > 0 ? "text-ink" : "text-faint"}`}>{signed(c[k])}</td>
              </tr>
            ))}
            <tr className="font-medium">
              <th scope="row" className="py-2 text-left">Teljes változás</th>
              <td className={`num py-2 text-right ${bridge.change_eur < 0 ? "text-negative" : ""}`}>{signed(bridge.change_eur)}</td>
            </tr>
          </tbody>
        </table>
      </Section>

      <Section title="A legnagyobb változású tételek" description={`A ${integer(bridge.item_count)} tételből az abszolút változás szerinti első ${bridge.top_items.length}.`}
        actions={<ExportButton fileName={`pvm_${bridge.id}_tetelek.csv`}
          headers={["customer_id", "sku_id", "regi_mennyiseg", "uj_mennyiseg", "valtozas_eur", "ar_eur", "volumen_eur", "mix_eur", "uj_eur", "megszunt_eur", "nem_bonthato_eur"]}
          rows={bridge.top_items.map((r) => [r.customer_id ?? "", r.sku_id, r.base_units, r.current_units, r.change_eur, r.price_eur, r.volume_eur, r.mix_eur, r.new_eur, r.lost_eur, r.not_bridged_eur])} />}>
        <DataTable rows={bridge.top_items.map((r) => ({ ...r, key: `${r.customer_id ?? ""}-${r.sku_id}` }))} columns={columns}
          rowKey={(r) => r.key} initialSort={{ key: "change", dir: "asc" }} caption="PVM tételek" />
      </Section>
    </div>
  );
}
