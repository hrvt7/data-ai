import Link from "next/link";
import { ArrowUpRight, FileText } from "lucide-react";

import { percent } from "@/lib/format";
import type { Headlines } from "@/types/cri";

const LEVERS = [
  { key: "off_invoice_excess", label: "Számlán kívüli többletfeltételek", href: "/analysis/customer-profitability" },
  { key: "loss_making_promotions", label: "Veszteséges akciótípusok", href: "/analysis/promotion-evaluation" },
  { key: "late_pass_through", label: "Késve átvezetett áremelés", href: "/analysis/revenue-leakage" },
] as const;

/**
 * The overview's headline finding: how much contribution can be recovered per year
 * (engine opportunity sizing, ADR 0015) and from which levers. Quotes engine
 * figures only; the sentence is the biggest text on the screen.
 */
export interface ProblemCustomer {
  customer_id: string;
  name: string;
  contribution_margin: number | null;
  discount_rate: number | null;
}

const millions = (v: number) =>
  new Intl.NumberFormat("hu-HU", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v / 1_000_000);

export function FindingBanner({ headlines, problem }: { headlines: Headlines | null; problem?: ProblemCustomer | null }) {
  const opp = headlines?.opportunity;
  if (!opp || opp.total_annual_eur <= 0) return null;
  const levers = LEVERS.filter((l) => opp.by_lever[l.key] > 0);
  const peak = Math.max(...levers.map((l) => opp.by_lever[l.key]), 1);
  return (
    <section aria-label="Fő megállapítás" className="tile tile-ink rise grid grid-cols-1 gap-6 p-5 sm:p-7 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:gap-10 lg:p-8">
      <div className="flex flex-col justify-between gap-6">
        <div>
          <p className="text-[12.5px] font-medium text-white/65">Fő megállapítás · évesített becslés {opp.months} hónap adatából</p>
          <h2 className="display mt-3 text-[28px] leading-[1.08] font-bold tracking-[-0.03em] text-white sm:text-[40px]">
            Évente <span className="text-lime">{millions(opp.low_annual_eur)}–{millions(opp.total_annual_eur)} M €</span> fedezet nyerhető vissza.
          </h2>
          <p className="mt-3 max-w-xl text-[13.5px] leading-relaxed text-white/70">
            Az alsó érték óvatos becslés: a lehetőség fele valósul meg.
            {opp.share_of_contribution !== null && <> A felső érték az éves fedezet <span className="num text-white">{percent(opp.share_of_contribution)}</span>-ának felel meg.</>}
          </p>
        </div>
        <Link href="/reports" className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-full bg-lime px-5 text-[14px] font-semibold text-ink hover:bg-[#ffdb5c]">
          <FileText size={16} aria-hidden /> Riport megnyitása
        </Link>
      </div>
      <div className="flex flex-col justify-between gap-5">
        <div>
          <p className="text-[12.5px] font-medium text-white/65">Honnan jön, évente</p>
          <ul className="mt-3 flex flex-col gap-1">
            {levers.map((l) => (
              <li key={l.key}>
                <Link href={l.href} className="group -mx-2 block rounded-[8px] px-2 py-2 hover:bg-white/8">
                  <span className="flex items-baseline justify-between gap-3 text-[13.5px] text-white/85">
                    <span className="flex min-w-0 items-center gap-1.5"><span className="truncate">{l.label}</span><ArrowUpRight size={13} aria-hidden className="shrink-0 text-white/50 group-hover:text-white" /></span>
                    <span className="num shrink-0 text-[15px] font-semibold text-white">{millions(opp.by_lever[l.key])} M €</span>
                  </span>
                  <span className="mt-1.5 block h-2 rounded-full bg-white/10"><span className="block h-full rounded-full bg-rust" style={{ width: `${Math.max(3, (opp.by_lever[l.key] / peak) * 100)}%` }} /></span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
        {problem && (
          <Link href={`/customers/${problem.customer_id}`} className="flex items-center justify-between gap-3 rounded-[10px] bg-white/8 px-4 py-3 text-[13.5px] text-white/85 hover:bg-white/14">
            <span>
              Legnagyobb gond: <strong className="font-semibold text-white">{problem.name}</strong> veszteséges, fedezeti hányada{" "}
              <strong className="num font-semibold text-[#ff8a73]">{percent(problem.contribution_margin)}</strong>, kedvezményrátája{" "}
              <span className="num text-white">{percent(problem.discount_rate)}</span>.
            </span>
            <ArrowUpRight size={16} aria-hidden className="shrink-0" />
          </Link>
        )}
      </div>
    </section>
  );
}
