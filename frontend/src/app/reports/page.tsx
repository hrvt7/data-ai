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
  { name: "Power BI adatcsomag", desc: "Parquet-export a gold táblákból SharePointra; a Power BI csak megjelenít.",
    status: "planned" as const, needs: "Tervezett, a Power BI-bekötés tesztje után" },
  { name: "Adatminőségi hibalista", desc: "Markdown hibalista feltöltésenként (quality.md), forrásfájllal és sorszámmal.",
    status: "available" as const, needs: "Az Adatminőség oldalon, „Hibalista letöltése” linkkel (a helyi motorral)", href: "/quality" },
  { name: "Táblázatos exportok", desc: "Az elemzési modulok táblái CSV-ben, a motor számaival.",
    status: "available" as const, needs: "Az elemzési modulokban, „CSV export” gombbal", href: "/analysis" },
];

export default function ReportsPage() {
  return (
    <>
      <div className="pt-6 lg:pt-8"><WorkflowSteps current="/reports" /></div>
      <PageHeader title="Riportok"
        description="Ügyfélnek csak Fruzsina jóváhagyásával megy ki riport." />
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
                  {r.status === "available" ? <StatusText tone="positive">Elérhető</StatusText> : <StatusText>Tervezett</StatusText>}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
