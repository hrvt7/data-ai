import type { Metadata } from "next";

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
      source.kind === "api" ? `${engine.url} · motor v${meta.code_version}` : "A felület a demóadat-adaptert használja. Helyi bekötés: docs/frontend-architecture.md."],
    ["SharePoint (Parquet-export)", "Nincs összekötve", "neutral", "Tervezett: gold táblák Parquetben, Power BI forrásként."],
    ["Power BI", "Nincs összekötve", "neutral", "A Power BI csak megjelenít; T13 spike Windowson."],
    ["Ügyfél-ERP közvetlen kapcsolat", "Nincs tervben", "neutral", "Az adat CRI-sablonban érkezik (CSV/XLSX)."],
  ];
  return (
    <>
      <PageHeader eyebrow="Rendszer" title="Beállítások" description="A munkaterület és a kapcsolatok állapota. A beállítások egyelőre csak megjeleníthetők." />
      <PageBody>
        <Section title="Ügyfél és adat">
          <Rows rows={[
            ["Ügyfél", <>{meta.company} {meta.synthetic && <Badge tone="warning">szintetikus</Badge>}</>],
            ["Adatforrás", <code key="s">{meta.source}</code>],
            ["Időszak", meta.period ? `${monthLabel(meta.period.first_month, false)} – ${monthLabel(meta.period.last_month, false)}` : "–"],
            ["Riportpénznem", `${meta.currency} (minden összeg a dim_fx_rate rögzített havi árfolyamával)`],
            ["Szimulátor seed", meta.seed === null ? "– (valódi feltöltés)" : <span key="seed" className="num">{meta.seed}</span>],
            [meta.synthetic ? "Generálva" : "Feldolgozva", meta.generated_at ? dateTime(meta.generated_at) : "–"],
            ["Motorverzió", <code key="v">cri {meta.code_version}</code>],
          ]} />
        </Section>
        <Section title="Felület">
          <Rows rows={[
            ["Nyelv", <>Magyar <span className="text-muted">· német előkészítve (src/lib/i18n)</span></>],
            ["Szám- és dátumformátum", "hu-HU"],
            ["Felhasználó", <span key="u" className="text-muted">Belső eszköz; felhasználókezelés még nincs (Ádám, Fruzsina).</span>],
          ]} />
        </Section>
        <Section title="Integrációk">
          <ul className="flex flex-col">
            {integrations.map(([name, status, tone, note]) => (
              <li key={name} className="grid grid-cols-1 gap-1 border-b border-line py-3 sm:grid-cols-[14rem_1fr_auto] sm:items-center sm:gap-4">
                <p className="text-[13px] font-medium text-ink">{name}</p>
                <p className="text-[12.5px] text-muted">{note}</p>
                <Badge tone={tone}>{status}</Badge>
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
