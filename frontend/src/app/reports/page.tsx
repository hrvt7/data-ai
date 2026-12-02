import type { Metadata } from "next";
import Link from "next/link";

import { ReportDownloads } from "@/components/reports/ReportDownloads";
import { StatusText } from "@/components/ui/StatusText";
import { engineConnection } from "@/lib/api";
import { WorkflowSteps } from "@/components/ui/WorkflowSteps";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";

export const metadata: Metadata = { title: "Riportok" };

const REPORTS = [
  { name: "Power BI", desc: "A kiszámolt táblák Power BI-ban is megnyithatók: a meglévő riportok mellé, saját vizualizációval, ugyanazokkal a számokkal.",
    status: "planned" as const, needs: "Fejlesztés alatt" },
  { name: "Önkiszolgáló elemzés (Metabase)", desc: "Saját kérdések és diagramok a kiszámolt táblákon, böngészőben, Macen is. Minden hibátlan feltöltés után frissül.",
    status: "available" as const, needs: "Helyi gépen: localhost:3001, indítás: tools/metabase/start.sh" },
  { name: "Adatminőségi hibalista", desc: "Feltöltésenként, forrásfájllal és sorszámmal, az ügyfél IT-csapatának.",
    status: "available" as const, needs: "Az Adatminőség oldalon", href: "/quality" },
  { name: "Táblázatos exportok", desc: "Minden elemzés táblája CSV-ben.",
    status: "available" as const, needs: "Az elemzési modulokban, a „CSV export” gombbal", href: "/analysis" },
];

export default function ReportsPage() {
  return (
    <>
      <div className="pt-6 lg:pt-8"><WorkflowSteps current="/reports" /></div>
      <PageHeader title="Riportok"
        description="Ügyfélnek csak jóváhagyott riport megy ki." />
      <PageBody>
        <Section title="Letölthető riportok" description="Németül az ügyfélnek, magyarul ellenőrzéshez.">
          <ReportDownloads engineConfigured={engineConnection().configured} />
        </Section>
        <Section title="Egyéb kimenetek">
          <ul className="flex flex-col">
            {REPORTS.map((r) => (
              <li key={r.name} className="grid grid-cols-1 gap-2 border-b border-line py-4 sm:grid-cols-[1fr_auto] sm:items-start">
                <div>
                  <p className="text-[14px] font-medium text-ink">{r.href ? <Link href={r.href} className="hover:text-accent">{r.name}</Link> : r.name}</p>
                  <p className="mt-0.5 text-[13px] text-ink-2">{r.desc}</p>
                  <p className="mt-1 text-[12.5px] text-ink-2">{r.needs}</p>
                </div>
                <div className="justify-self-start sm:justify-self-end">
                  {r.status === "available" ? <StatusText tone="positive">Elérhető</StatusText> : <StatusText tone="warning">Fejlesztés alatt</StatusText>}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
