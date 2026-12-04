import type { Metadata } from "next";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";

import { FindingsTable, severityTone } from "@/components/quality/FindingsTable";
import { StatusText } from "@/components/ui/StatusText";
import { FindingsCsvButton } from "@/components/quality/FindingsCsvButton";
import { MetricStrip } from "@/components/ui/Metrics";
import { WorkflowSteps } from "@/components/ui/WorkflowSteps";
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
        <div className="pt-6 lg:pt-8"><WorkflowSteps current="/quality" /></div>
        <PageHeader title="Adatminőség" description="Mi akadályozza, hogy az adat elemzésre kerüljön." />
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
  // Group findings into causes: same rule, table and value (display grouping only, no new figures).
  const byCause = new Map<string, { key: string; first: (typeof report.findings)[number]; rows: number[] }>();
  for (const f of report.findings) {
    const byValue = f.column !== null && (f.column.endsWith("_id") || f.column === "currency");
    const key = `${f.rule_id}|${f.table}|${byValue ? f.value ?? "" : ""}`;
    const c = byCause.get(key) ?? { key, first: f, rows: [] };
    c.rows.push(f.source_row);
    byCause.set(key, c);
  }
  const causes = [...byCause.values()].sort((a, b) => b.rows.length - a.rows.length);
  const tables = Object.entries(report.row_counts).sort(([a], [b]) => a.localeCompare(b));
  const perTable = new Map<string, number>();
  for (const f of report.findings) perTable.set(f.table, (perTable.get(f.table) ?? 0) + 1);
  return (
    <>
      <div className="pt-6 lg:pt-8"><WorkflowSteps current="/quality" /></div>
      <PageHeader title="Adatminőség"
        description={<>31 szabály alapján ellenőrizve. Feltöltés: <strong className="font-medium text-ink">{upload?.label ?? report.upload_id}</strong> ({report.upload_id}).
          {engineUrl && <> <a href={`${engineUrl.replace(/\/+$/, "")}/api/uploads/${encodeURIComponent(report.upload_id)}/quality.md`} download className="text-accent hover:underline">Hibalista letöltése (Markdown)</a></>}</>} />
      <PageBody>
        {report.status === "quality_failed" && (
          <div className="tile tile-ink flex flex-col gap-5 p-5 sm:p-7 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="flex items-center gap-2 text-[12.5px] font-medium text-white/70"><ShieldAlert size={15} aria-hidden className="text-lime" /> Ez a feltöltés nem került elemzésre</p>
              <p className="display mt-3 text-[28px] leading-[1.08] font-bold tracking-[-0.03em] text-white sm:text-[36px]">
                <span className="text-lime">{integer(report.invalid_rows)}</span> hibás sor, {integer(causes.length)} javítandó ok.
              </p>
              <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-white/70">Egy ok javítása a forrásfájlban az összes érintett sort rendbe teszi. Javítás után töltsd fel újra a fájlokat.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <FindingsCsvButton findings={report.findings} uploadId={report.upload_id} />
              <Link href="/import" className="pill h-11 shrink-0 justify-center bg-lime font-semibold text-ink hover:bg-[#ffdb5c]">Javított fájl feltöltése</Link>
            </div>
          </div>
        )}
        {report.coverage && report.coverage.excluded_rows > 0 && (
          <Section title="Karantén" description="A hibás tételsorok kimaradtak az elemzésből (ADR 0021); a többi soron fut az elemzés.">
            <p className="text-[14px] text-ink">
              <span className="num font-semibold">{integer(report.coverage.excluded_rows)}</span> sor karanténban
              ({integer(report.coverage.excluded_lines)} számlasor). Elemzésbe került a nettó árbevétel{" "}
              <span className="num font-semibold">{percent(Number(report.coverage.covered_share))}</span>-a
              {report.status === "quality_failed" && <> – a kizárás meghaladja a {percent(Number(report.coverage.max_excluded_share))} küszöböt, ezért nincs elemzés</>}.
            </p>
            {Object.keys(report.coverage.customers_over_warning).length > 0 && (
              <p className="mt-2 text-[13px] text-ink-2">
                Figyelem: vevőnként 10% feletti kizárás: {Object.entries(report.coverage.customers_over_warning)
                  .map(([c, s]) => `${c} (${percent(Number(s))})`).join(", ")}.
              </p>
            )}
          </Section>
        )}
        <MetricStrip
          metrics={[
            { label: "Ellenőrzött sor", value: integer(report.total_rows), detail: `${tables.length} tábla` },
            { label: "Hibás sor", value: integer(report.invalid_rows), tone: report.invalid_rows ? "default" : "positive",
              detail: `${percent(report.total_rows ? report.invalid_rows / report.total_rows : 0)} az összesből` },
            { label: "Hibaok", value: integer(causes.length), tone: causes.length ? "default" : "positive",
              detail: `${integer(report.finding_count)} megállapítás mögött` },
            { label: "Hibátlan tábla", value: `${integer(tables.filter(([name]) => !perTable.get(name)).length)} / ${integer(tables.length)}`, detail: "tábla hiba nélkül" },
          ]}
        />
        {causes.length > 0 && (
          <Section title="Hibaokok" description="A leggyakoribb elöl. Egy ok javítása a forrásfájlban az összes érintett sort rendbe teszi.">
            <ol className="flex flex-col">
              {causes.slice(0, 8).map((c) => (
                <li key={c.key} className="grid grid-cols-[1fr_auto] items-start gap-4 border-b border-line py-3">
                  <div className="min-w-0">
                    <p className="flex flex-wrap items-center gap-2 text-[14px] font-medium text-ink">
                      {c.first.category_label}{c.first.value && c.key.split("|")[2] ? <code className="text-[13px] font-normal text-ink-2">{c.first.value}</code> : null}
                      <StatusText tone={severityTone[c.first.severity]}>{t.severity[c.first.severity]}</StatusText>
                    </p>
                    <p className="mt-1 text-[13px] text-ink-2">{c.first.reason}</p>
                    <p className="mt-1 text-[12px] text-ink-2"><code>{c.first.source_file}</code>, sor: <span className="num">{c.rows.slice(0, 12).join(", ")}{c.rows.length > 12 ? ` és még ${c.rows.length - 12}` : ""}</span></p>
                  </div>
                  <span className="num whitespace-nowrap text-[14px] font-semibold text-ink">{integer(c.rows.length)} sor</span>
                </li>
              ))}
            </ol>
          </Section>
        )}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 lg:gap-5">
          <Section title="Hibakategóriák" description="Súlyosság szerint.">
            <ul className="flex flex-col">
              {report.categories.filter((c) => c.count > 0).map((c) => (
                <li key={c.id} className="grid grid-cols-[1fr_6rem_2.5rem] items-center gap-3 border-b border-line py-2.5">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 text-[13px] text-ink">{c.label} <StatusText tone={severityTone[c.severity]}>{t.severity[c.severity]}</StatusText></p>
                  </div>
                  <ShareBar value={c.count} max={maxCount} />
                  <span className={`num text-right text-[13px] ${c.count ? "text-ink" : "text-faint"}`}>{c.count}</span>
                </li>
              ))}
            </ul>
            {report.categories.some((c) => c.count === 0) && (
              <p className="mt-3 text-[12.5px] text-ink-2">
                Hibátlan: {report.categories.filter((c) => c.count === 0).map((c) => c.label).join(", ")}.
              </p>
            )}
          </Section>
          <Section title="Táblák" description="Sorok és hibák táblánként.">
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
                    <td className={`num py-2 text-right ${perTable.get(name) ? "font-semibold text-negative" : "text-faint"}`}>{perTable.get(name) ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Section>
        </div>
        <details id="findings" className="card group p-5 sm:p-6">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3">
            <span>
              <span className="block text-[15px] font-semibold text-ink">Részletes hibalista</span>
              <span className="mt-1 block text-[12.5px] text-ink-2">Mind a {integer(report.finding_count)} megállapítás forrásfájllal és sorszámmal.</span>
            </span>
            <span className="pill h-9 shrink-0 border border-line-strong text-ink-2 group-open:hidden">Megnyitás</span>
          </summary>
          <div className="mt-5"><FindingsTable findings={report.findings} categories={report.categories} /></div>
        </details>
      </PageBody>
    </>
  );
}
