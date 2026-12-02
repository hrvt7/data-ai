import type { Metadata } from "next";

import { StatusText } from "@/components/ui/StatusText";
import { Badge, type Tone } from "@/components/ui/Badge";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { engineConnection, getDataSource } from "@/lib/api";
import { dateTime, monthLabel } from "@/lib/format";

export const metadata: Metadata = { title: "Beállítások" };

function Rows({ rows }: { rows: [string, React.ReactNode][] }) {
  return (
    <dl className="grid grid-cols-1 text-[13px] sm:grid-cols-[14rem_1fr]">
      {rows.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="border-b border-line pt-2.5 text-muted sm:py-2.5">{k}</dt>
          <dd className="border-b border-line pb-2.5 text-ink sm:py-2.5">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export default async function SettingsPage() {
  const source = getDataSource();
  const meta = await source.meta();
  const engine = engineConnection();
  const engineStatus = source.kind === "api" ? "Összekötve" : engine.configured ? "Beállítva" : "Nincs összekötve";
  const integrations: [string, string, Tone, string][] = [
    ["Python-motor (CRI API)", engineStatus, source.kind === "api" ? "positive" : "neutral",
      source.kind === "api" ? `${engine.url} · motor v${meta.code_version}` : "Demóadatok: a motor szintetikus Alpenkorn-adatai, előre kiszámolva."],
    ["SharePoint (Parquet-export)", "Nincs összekötve", "neutral", "Tervezett: gold táblák Parquetben, Power BI forrásként."],
    ["Power BI", "Nincs összekötve", "neutral", "Tervezett: a Power BI csak megjeleníti a motor számait."],
    ["Ügyfél-ERP közvetlen kapcsolat", "Nincs tervben", "neutral", "Az adat CRI-sablonban érkezik (CSV/XLSX)."],
  ];
  return (
    <>
      <PageHeader eyebrow="Rendszer" title="Beállítások" description="A munkaterület és a kapcsolatok állapota (csak megtekintés)." />
      <PageBody>
        <Section title="Ügyfél és adat">
          <Rows rows={[
            ["Ügyfél", <>{meta.company} {meta.synthetic && <Badge tone="warning">szintetikus</Badge>}</>],
            ["Adatforrás", <code key="s">{meta.source}</code>],
            ["Időszak", meta.period ? `${monthLabel(meta.period.first_month, false)} – ${monthLabel(meta.period.last_month, false)}` : "–"],
            ["Riportpénznem", `${meta.currency} (minden összeg rögzített havi árfolyamon átváltva)`],
            ["Szimulátor seed", meta.seed === null ? "– (valódi feltöltés)" : <span key="seed" className="num">{meta.seed}</span>],
            [meta.synthetic ? "Generálva" : "Feldolgozva", meta.generated_at ? dateTime(meta.generated_at) : "–"],
            ["Motorverzió", <code key="v">cri {meta.code_version}</code>],
          ]} />
        </Section>
        <Section title="Felület">
          <Rows rows={[
            ["Nyelv", <>Magyar <span className="text-muted">· a riportok németül is</span></>],
            ["Szám- és dátumformátum", "hu-HU"],
            ["Hozzáférés", <span key="u" className="text-ink-2">Belső munkaállomás, ügyfél nem lép be.</span>],
          ]} />
        </Section>
        <Section title="Integrációk">
          <ul className="flex flex-col">
            {integrations.map(([name, status, tone, note]) => (
              <li key={name} className="grid grid-cols-1 gap-1 border-b border-line py-3 sm:grid-cols-[14rem_1fr_auto] sm:items-center sm:gap-4">
                <p className="text-[13px] font-medium text-ink">{name}</p>
                <p className="text-[12.5px] text-ink-2">{note}</p>
                <StatusText tone={tone === "neutral" ? "neutral" : tone}>{status}</StatusText>
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
