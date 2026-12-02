import type { Metadata } from "next";
import Link from "next/link";

import { ReportDownloads } from "@/components/reports/ReportDownloads";
import { Badge } from "@/components/ui/Badge";
import { engineConnection } from "@/lib/api";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";

export const metadata: Metadata = { title: "Riportok" };

const REPORTS = [
  { name: "Commercial Pulse – havi riport", desc: "Havi követés: a hónap az előző év azonos hónapjához, árbevétel-híd, vevők, akciók, figyelendő pontok.",
    status: "available" as const, needs: "Fent, a letöltések között; hónap választható" },
  { name: "Power BI adatcsomag", desc: "Parquet-export a gold táblákból SharePointra; a Power BI csak megjelenít.",
    status: "planned" as const, needs: "T13 spike lefuttatása Windowson" },
  { name: "Adatminőségi hibalista", desc: "Markdown hibalista feltöltésenként (quality.md), forrásfájllal és sorszámmal.",
    status: "available" as const, needs: "Az Adatminőség oldalon, „Hibalista letöltése” linkkel (a helyi motorral)", href: "/quality" },
  { name: "Táblázatos exportok", desc: "Az elemzési modulok táblái CSV-ben, a motor számaival.",
    status: "available" as const, needs: "Az elemzési modulokban, „CSV export” gombbal", href: "/analysis" },
];

export default function ReportsPage() {
  return (
    <>
      <PageHeader eyebrow="Elemzés" title="Riportok"
        description="Ügyfélnek csak Fruzsina jóváhagyásával megy ki riport. A Net Revenue Check PDF a Python-motorból készül; a többi riport állapotát a lista mutatja." />
      <PageBody>
        <Section title="Net Revenue Check – diagnózis"
          description="A 3 hetes diagnózis zárójelentése németül és magyarul. A fekvő riport a vezetőségnek szól: visszanyerhető összeg, akciócímek, RGM-ábrák, akcióterv, vevői adatlap. A részletes melléklet a teljes táblákat tartalmazza. A Commercial Pulse a havi követés.">
          <ReportDownloads engineConfigured={engineConnection().configured} />
        </Section>
        <Section title="Riportkönyvtár">
          <ul className="flex flex-col">
            {REPORTS.map((r) => (
              <li key={r.name} className="grid grid-cols-1 gap-2 border-b border-line py-4 sm:grid-cols-[1fr_auto] sm:items-start">
                <div>
                  <p className="text-[14px] font-medium text-ink">{r.href ? <Link href={r.href} className="hover:text-accent">{r.name}</Link> : r.name}</p>
                  <p className="mt-0.5 text-[13px] text-ink-2">{r.desc}</p>
                  <p className="mt-1 text-[12px] text-muted">{r.needs}</p>
                </div>
                <div className="justify-self-start sm:justify-self-end">
                  {r.status === "available" ? <Badge tone="positive">Elérhető</Badge> : <Badge>Fejlesztés alatt</Badge>}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
