import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { eur, eurCompact, percent } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { Customer, CustomerTotals, MonthPoint, Totals } from "@/types/cri";

/**
 * The first screen of the overview: how much margin is kept (lime) and how much
 * leaks between list price and net-net (rust), with every customer placed on the
 * margin scale. Figures are the engine's; this only lays them out.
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
  const peak = Math.max(...last.map((m) => Math.abs(m.contribution_eur)), 1);
  const leaks = [
    { label: t.measures.price_deviation_eur, value: totals.price_deviation_eur },
    { label: t.measures.on_invoice_discount_eur, value: totals.on_invoice_discount_eur },
    { label: t.measures.off_invoice_eur, value: totals.off_invoice_eur },
  ];
  const leakTotal = leaks.reduce((s, l) => s + l.value, 0);
  const leakPeak = Math.max(...leaks.map((l) => l.value), 1);

  return (
    <div className="grid grid-cols-1 gap-3 lg:gap-4 xl:grid-cols-12">
      {/* Margin on the scale of customers */}
      <section aria-label={t.measures.contribution_margin} className="card rise lift flex flex-col justify-between gap-8 p-6 xl:col-span-5" style={{ ["--i" as string]: 0 }}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-[13px] font-medium text-ink-2">{t.measures.contribution_margin}</p>
            <p className="mt-1 text-[12px] text-muted">fedezet / nettó árbevétel, a kiválasztott időszakban</p>
          </div>
          <Link href="/customers" className="grid h-9 w-9 place-items-center rounded-full bg-paper text-ink-2 hover:bg-ink hover:text-white" aria-label="Vevők">
            <ArrowUpRight size={16} />
          </Link>
        </div>
        <div className="flex items-end gap-4">
          <p className="display-num text-[76px] text-ink sm:text-[92px]">{percent(totals.contribution_margin)}</p>
          <div className="mb-3 text-[12.5px] leading-snug text-muted">
            <p><span className="num text-ink">{eurCompact(totals.contribution_eur)}</span> fedezet</p>
            <p><span className="num text-ink">{eurCompact(totals.net_invoice_eur)}</span> nettó árbevétel</p>
          </div>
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
                <span className="block h-12 w-[3px] rounded-full bg-lime shadow-[0_0_0_3px_rgb(214_241_92/0.35)]" />
              </span>
            )}
          </div>
          <div className="mt-2 flex justify-between text-[11.5px] text-muted">
            <span className="num">{percent(Math.min(...values))}</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-lime" /> összesen · <span className="h-2 w-2 rounded-full bg-ink" /> vevők</span>
            <span className="num">{percent(Math.max(...values))}</span>
          </div>
          {worst && (worst.contribution_margin ?? 0) < 0 && (
            <p className="mt-4 rounded-2xl bg-negative-soft px-4 py-2.5 text-[12.5px] text-ink-2">
              <Link href={`/customers/${worst.customer_id}`} className="font-medium text-negative hover:underline">
                {names.get(worst.customer_id)?.name ?? worst.customer_id}
              </Link>{" "}
              veszteséges: fedezeti hányada <span className="num font-medium text-negative">{percent(worst.contribution_margin)}</span>.
            </p>
          )}
        </div>
      </section>

      {/* Kept: contribution, monthly bars */}
      <section aria-label={t.measures.contribution_eur} className="tile tile-lime rise lift flex min-h-[300px] flex-col justify-between p-6 xl:col-span-4" style={{ ["--i" as string]: 1 }}>
        <div className="flex items-start justify-between">
          <p className="text-[13px] font-medium text-white/85">Megtartott fedezet</p>
          <span className="rounded-full bg-white/20 px-2.5 py-1 text-[11px] font-medium backdrop-blur-sm">utolsó {last.length} hó</span>
        </div>
        <div>
          <p className="display-num text-[58px] text-white">{eurCompact(totals.contribution_eur)}</p>
          <p className="mt-2 text-[12.5px] text-white/75">{t.measures.cogs_eur}: <span className="num">{eurCompact(totals.cogs_eur)}</span></p>
        </div>
        <div aria-hidden className="flex h-16 items-end gap-2">
          {last.map((m) => (
            <span
              key={m.month}
              className={`flex-1 rounded-[5px] ${m.contribution_eur < 0 ? "bg-[#7d2a18]/60" : "bg-white/60"}`}
              style={{ height: `${Math.max(6, (Math.abs(m.contribution_eur) / peak) * 100)}%` }}
            />
          ))}
        </div>
      </section>

      {/* Leaked: list price to net-net */}
      <section aria-label="Bevételcsökkenés" className="tile tile-rust rise lift flex min-h-[300px] flex-col justify-between p-6 xl:col-span-3" style={{ ["--i" as string]: 2 }}>
        <div className="flex items-start justify-between">
          <p className="text-[13px] font-medium text-white/85">Elfolyik a nettó-nettóig</p>
          <Link href="/analysis/price-waterfall" aria-label="Árlépcső" className="grid h-8 w-8 place-items-center rounded-full bg-white/20 backdrop-blur-sm hover:bg-white/35">
            <ArrowUpRight size={15} />
          </Link>
        </div>
        <p className="display-num text-[52px] text-white">{eurCompact(leakTotal)}</p>
        <ul className="flex flex-col gap-2.5">
          {leaks.map((l) => (
            <li key={l.label} className="text-[11.5px] text-white/85">
              <div className="mb-1 flex justify-between gap-2"><span className="truncate">{l.label}</span><span className="num">{eur(l.value)}</span></div>
              <div className="h-1.5 rounded-full bg-white/20"><div className="h-full rounded-full bg-white/80" style={{ width: `${(l.value / leakPeak) * 100}%` }} /></div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
