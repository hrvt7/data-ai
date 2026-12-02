import type { Metadata } from "next";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";

import { FindingsTable, severityTone } from "@/components/quality/FindingsTable";
import { Badge } from "@/components/ui/Badge";
import { MetricStrip } from "@/components/ui/Metrics";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { ShareBar } from "@/components/ui/ShareBar";
import { EmptyState } from "@/components/ui/States";
import { engineConnection, getDataSource } from "@/lib/api";
import { integer, percent } from "@/lib/format";
import { t } from "@/lib/i18n";

export const metadata: Metadata = { title: "Adatminőség" };

export default async function QualityPage({ searchParams }: PageProps<"/quality">) {
  const { upload: requested } = await searchParams;
  const source = getDataSource();
  const [report, meta] = await Promise.all([
    source.quality(typeof requested === "string" ? requested : undefined),
    source.meta(),
  ]);
  if (!report) {
    return (
      <>
        <PageHeader eyebrow="Adat" title="Adatminőség" description="A Python-motor 31 szabályos minőségellenőrzésének eredménye." />
        <PageBody>
          <EmptyState title="Még nincs feldolgozott feltöltés.">
            Tölts fel adatot az <Link href="/import" className="text-accent hover:underline">Adatimport</Link> oldalon; a feldolgozás után itt jelenik meg az eredmény.
          </EmptyState>
        </PageBody>
      </>
    );
  }
  const upload = meta.uploads.find((u) => u.upload_id === report.upload_id);
  const engineUrl = engineConnection().url;
  const maxCount = Math.max(1, ...report.categories.map((c) => c.count));
  const tables = Object.entries(report.row_counts).sort(([a], [b]) => a.localeCompare(b));
  const perTable = new Map<string, number>();
  for (const f of report.findings) perTable.set(f.table, (perTable.get(f.table) ?? 0) + 1);
  return (
    <>
      <PageHeader eyebrow="Adat" title="Adatminőség"
        description={<>A Python-motor 31 szabályos minőségellenőrzésének eredménye. Megjelenített feltöltés: <strong className="font-medium text-ink">{upload?.label ?? report.upload_id}</strong> ({report.upload_id}).
          {engineUrl && <> <a href={`${engineUrl.replace(/\/+$/, "")}/api/uploads/${encodeURIComponent(report.upload_id)}/quality.md`} download className="text-accent hover:underline">Hibalista letöltése (Markdown)</a></>}</>} />
      <PageBody>
        {report.status === "quality_failed" && (
          <div className="flex items-start gap-3 border-l-2 border-warning bg-warning-soft/50 px-4 py-3 text-[13px]">
            <ShieldAlert size={17} className="mt-0.5 shrink-0 text-warning" aria-hidden />
            <p className="text-ink-2"><strong className="font-medium text-ink">Ez a feltöltés nem került az elemzési rétegbe.</strong>{" "}
              Az ADR 0011 szabálya szerint csak hibamentes adat töltődik a <code>core</code> sémába; a hibákat a forrásban kell javítani, majd újra feltölteni.</p>
          </div>
        )}
        <MetricStrip
          metrics={[
            { label: "Ellenőrzött sor", value: integer(report.total_rows), detail: `${tables.length} tábla` },
            { label: "Hibás sor", value: integer(report.invalid_rows), tone: report.invalid_rows ? "negative" : "positive",
              detail: `${percent(report.total_rows ? report.invalid_rows / report.total_rows : 0)} az összesből` },
            { label: "Megállapítás", value: integer(report.finding_count), tone: report.finding_count ? "negative" : "positive" },
            { label: "Állapot", value: <span className="text-[18px]">{t.status[report.status]}</span> },
          ]}
        />
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1fr_1fr]">
          <Section title="Hibakategóriák" description="A szabályok kategóriákba sorolva, súlyossággal.">
            <ul className="flex flex-col">
              {report.categories.map((c) => (
                <li key={c.id} className="grid grid-cols-[1fr_6rem_2.5rem] items-center gap-3 border-b border-line py-2.5">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 text-[13px] text-ink">{c.label} <Badge tone={severityTone[c.severity]}>{t.severity[c.severity]}</Badge></p>
                    <p className="truncate text-[11.5px] text-muted" title={c.rules.join(", ")}>{c.rules.join(", ")}</p>
                  </div>
                  <ShareBar value={c.count} max={maxCount} tone="negative" />
                  <span className={`num text-right text-[13px] ${c.count ? "text-ink" : "text-faint"}`}>{c.count}</span>
                </li>
              ))}
            </ul>
          </Section>
          <Section title="Táblák" description="Beolvasott sorok és megállapítások táblánként.">
            <table className="w-full text-[13px]">
              <thead><tr className="border-b border-line-strong text-[11.5px] text-muted">
                <th scope="col" className="py-2 text-left font-medium">Tábla</th>
                <th scope="col" className="py-2 text-right font-medium">Sor</th>
                <th scope="col" className="py-2 text-right font-medium">Hiba</th></tr></thead>
              <tbody>
                {tables.map(([name, rows]) => (
                  <tr key={name} className="border-b border-line">
                    <td className="py-2"><code>{name}</code></td>
                    <td className="num py-2 text-right text-ink-2">{integer(rows)}</td>
                    <td className={`num py-2 text-right ${perTable.get(name) ? "text-negative" : "text-faint"}`}>{perTable.get(name) ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Section>
        </div>
        <Section id="findings" title="Részletes hibalista" description="Minden megállapítás forrásfájllal és sorszámmal, hogy az ügyfél rendszerében javítható legyen.">
          <FindingsTable findings={report.findings} categories={report.categories} />
        </Section>
      </PageBody>
    </>
  );
}
