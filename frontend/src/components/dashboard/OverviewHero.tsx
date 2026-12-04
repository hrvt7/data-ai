import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { eur, eurCompact, monthLabel, percent } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { Customer, CustomerTotals, MonthPoint, Totals } from "@/types/cri";

/**
 * The first screen of the overview. One hero figure (the contribution margin, with
 * every customer placed on its scale), then two flat tiles: the margin kept in the
 * selected period (lime) and what leaks between list price and net-net (ink, with
 * rust marks). Figures are the engine's; this only lays them out.
 */
export function OverviewHero({
  totals,
  months,
  customers,
  names,
}: {
  totals: Totals;
  months: MonthPoint[];
  customers: CustomerTotals[];
  names: Map<string, Customer>;
}) {
  const margins = customers.filter((c) => c.contribution_margin !== null);
  const values = margins.map((c) => c.contribution_margin as number);
  const lo = Math.min(0, ...values, totals.contribution_margin ?? 0) - 0.03;
  const hi = Math.max(...values, totals.contribution_margin ?? 0) + 0.03;
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const worst = margins.reduce<CustomerTotals | null>(
    (w, c) => (w === null || (c.contribution_margin ?? 0) < (w.contribution_margin ?? 0) ? c : w),
    null,
  );
  const last = months.slice(-12);
  const period = months.length ? `${monthLabel(months[0].month)} – ${monthLabel(months.at(-1)!.month)}` : "";
  const peak = Math.max(...last.map((m) => Math.abs(m.contribution_eur)), 1);
  const leaks = [
    { label: t.measures.price_deviation_eur, value: totals.price_deviation_eur },
    { label: t.measures.on_invoice_discount_eur, value: totals.on_invoice_discount_eur },
    { label: t.measures.off_invoice_eur, value: totals.off_invoice_eur },
  ];
  const leakTotal = leaks.reduce((s, l) => s + l.value, 0);
  const leakPeak = Math.max(...leaks.map((l) => l.value), 1);

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:gap-4 xl:grid-cols-12">
      {/* Hero: margin on the scale of customers */}
      <section aria-label={t.measures.contribution_margin} className="card rise flex flex-col justify-between gap-6 p-5 sm:gap-7 sm:p-6 md:col-span-2 xl:col-span-6" style={{ ["--i" as string]: 0 }}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-[14px] font-medium text-ink">{t.measures.contribution_margin}</p>
            <p className="mt-1 text-[12.5px] text-ink-2">fedezet a nettó árbevétel %-ában · <span className="num">{period}</span></p>
          </div>
          <Link href="/analysis/customer-profitability" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-paper text-ink hover:bg-ink hover:text-white" aria-label="Vevői profitabilitás">
            <ArrowUpRight size={17} />
          </Link>
        </div>
        <div>
          <p className="display-num text-[72px] text-ink sm:text-[104px]">{percent(totals.contribution_margin)}</p>
          <p className="mt-3 text-[13px] text-ink-2">
            <span className="num text-ink">{eurCompact(totals.net_invoice_eur)}</span> nettó árbevételből
          </p>
        </div>
        <div>
          <div className="relative h-12">
            <div aria-hidden className="absolute inset-x-0 top-1/2 h-[10px] -translate-y-1/2 rounded-full bg-[repeating-linear-gradient(90deg,var(--color-line-strong)_0_2px,transparent_2px_7px)]" />
            {lo < 0 && <div aria-hidden className="absolute inset-y-1 w-px bg-ink/30" style={{ left: at(0) }} />}
            {margins.map((c) => {
              const v = c.contribution_margin as number;
              return (
                <span
                  key={c.customer_id}
                  title={`${names.get(c.customer_id)?.name ?? c.customer_id}: ${percent(v)}`}
                  className={`absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-white ${v < 0 ? "bg-negative" : "bg-ink"}`}
                  style={{ left: at(v) }}
                />
              );
            })}
            {totals.contribution_margin !== null && (
              <span className="absolute top-0 -translate-x-1/2" style={{ left: at(totals.contribution_margin) }}>
                <span className="block h-12 w-[3px] rounded-full bg-ink" />
              </span>
            )}
          </div>
          <div className="mt-2 flex justify-between text-[12px] text-ink-2">
            <span className="num">{percent(Math.min(...values))}</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-3 w-[3px] rounded-full bg-ink" /> összesen · <span className="h-2 w-2 rounded-full bg-ink" /> egy pont = egy vevő</span>
            <span className="num">{percent(Math.max(...values))}</span>
          </div>
          {worst && (worst.contribution_margin ?? 0) < 0 && (
            <Link href={`/customers/${worst.customer_id}`} className="mt-4 flex items-center justify-between gap-3 rounded-[10px] bg-negative-soft px-4 py-3 text-[13px] text-ink hover:bg-[#fadcd5]">
              <span>
                <span className="font-semibold">{names.get(worst.customer_id)?.name ?? worst.customer_id}</span> veszteséges: fedezeti hányada{" "}
                <span className="num font-semibold text-negative">{percent(worst.contribution_margin)}</span>
              </span>
              <ArrowUpRight size={16} className="shrink-0" />
            </Link>
          )}
        </div>
      </section>

      {/* Kept: flat lime, ink text */}
      <section aria-label="Megtartott fedezet" className="tile tile-lime rise flex flex-col justify-between gap-6 p-5 sm:min-h-[300px] sm:p-6 xl:col-span-3" style={{ ["--i" as string]: 1 }}>
        <div>
          <p className="text-[14px] font-medium">Megtartott fedezet</p>
          <p className="mt-1 text-[12.5px] text-ink/70 num">{period}</p>
        </div>
        <div>
          <p className="display-num text-[44px] sm:text-[48px]">{eurCompact(totals.contribution_eur)}</p>
          <p className="mt-2 text-[12.5px] text-ink/75">{t.measures.cogs_eur}: <span className="num text-ink">{eurCompact(totals.cogs_eur)}</span></p>
        </div>
        <div>
          <div aria-hidden className="flex h-14 items-end gap-1.5">
            {last.map((m, i) => (
              <span
                key={m.month}
                className={`flex-1 rounded-[4px] ${m.contribution_eur < 0 ? "bg-negative" : i === last.length - 1 ? "bg-ink" : "bg-ink/20"}`}
                style={{ height: `${Math.max(6, (Math.abs(m.contribution_eur) / peak) * 100)}%` }}
              />
            ))}
          </div>
          <p className="mt-2 text-[11.5px] text-ink/70">havi fedezet, utolsó {last.length} hónap</p>
        </div>
      </section>

      {/* Leaked: list price to net-net, flat ink with rust marks */}
      <section aria-label="Listaártól a nettó-nettóig" className="tile tile-ink rise flex flex-col justify-between gap-6 p-5 sm:min-h-[300px] sm:p-6 xl:col-span-3" style={{ ["--i" as string]: 2 }}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[14px] font-medium text-white">Listaártól a nettó-nettóig</p>
            <p className="mt-1 text-[12.5px] text-white/65">ennyi marad el a listaáras árbevételből</p>
          </div>
          <Link href="/analysis/price-waterfall" aria-label="Árlépcső" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/10 text-white hover:bg-white hover:text-ink">
            <ArrowUpRight size={17} />
          </Link>
        </div>
        <p className="display-num text-[44px] text-white sm:text-[48px]">{eurCompact(leakTotal)}</p>
        <ul className="flex flex-col gap-3">
          {leaks.map((l) => (
            <li key={l.label} className="text-[12px] text-white/80">
              <div className="mb-1 flex justify-between gap-2"><span className="truncate">{l.label}</span><span className="num text-white">{eur(l.value)}</span></div>
              <div className="h-1.5 rounded-full bg-white/10"><div className="h-full rounded-full bg-rust" style={{ width: `${(l.value / leakPeak) * 100}%` }} /></div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
