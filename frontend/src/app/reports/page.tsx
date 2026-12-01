import type { Metadata } from "next";
import Link from "next/link";

import { Badge } from "@/components/ui/Badge";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";

export const metadata: Metadata = { title: "Riportok" };

const REPORTS = [
  { name: "Net Revenue Check – diagnózis", desc: "Egyszeri, 3 hetes diagnózis zárójelentése: árlépcső, vevői és SKU-profitabilitás, szivárgás, adatminőség.",
    status: "planned" as const, needs: "PDF-riport (Phase 1+), Fruzsina jóváhagyása kiküldés előtt" },
  { name: "Commercial Pulse – havi riport", desc: "Havi követés: mit hoztak az árazási és akciós döntések az előző hónapban.",
    status: "planned" as const, needs: "PVM és akcióértékelés a motorban" },
  { name: "Power BI adatcsomag", desc: "Parquet-export a gold táblákból SharePointra; a Power BI csak megjelenít.",
    status: "planned" as const, needs: "T13 spike lefuttatása Windowson" },
  { name: "Adatminőségi hibalista", desc: "Markdown hibalista feltöltésenként (quality.md), forrásfájllal és sorszámmal.",
    status: "available" as const, needs: "A pipeline már elkészíti; letöltés a motor API-jával lesz elérhető", href: "/quality" },
  { name: "Táblázatos exportok", desc: "Az elemzési modulok táblái CSV-ben, a motor számaival.",
    status: "available" as const, needs: "Az elemzési modulokban, „CSV export” gombbal", href: "/analysis" },
];

export default function ReportsPage() {
  return (
    <>
      <PageHeader eyebrow="Elemzés" title="Riportok"
        description="Ügyfélnek csak Fruzsina jóváhagyásával megy ki riport. A PDF-riportgenerálás még nem létezik; az alábbi lista mutatja, mi érhető el most." />
      <PageBody>
        <Section title="Riportkönyvtár">
          <ul className="flex flex-col">
            {REPORTS.map((r) => (
              <li key={r.name} className="grid grid-cols-1 gap-2 border-b border-line py-4 sm:grid-cols-[1fr_auto] sm:items-start">
                <div>
                  <p className="text-[14px] font-medium text-ink">{r.href ? <Link href={r.href} className="hover:text-accent">{r.name}</Link> : r.name}</p>
                  <p className="mt-0.5 text-[13px] text-ink-2">{r.desc}</p>
                  <p className="mt-1 text-[12px] text-muted">{r.needs}</p>
                </div>
                {r.status === "available" ? <Badge tone="positive">Elérhető</Badge> : <Badge>Fejlesztés alatt</Badge>}
              </li>
            ))}
          </ul>
        </Section>
      </PageBody>
    </>
  );
}
