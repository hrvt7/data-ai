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
  return (
    <section aria-label="Fő megállapítás" className="card rise grid grid-cols-1 gap-5 p-5 sm:gap-6 sm:p-6 lg:grid-cols-[1fr_auto] lg:items-end lg:p-8">
      <div>
        <p className="text-[13px] font-medium text-ink-2">Fő megállapítás · becslés</p>
        <h2 className="mt-2 max-w-3xl text-[23px] leading-[1.15] font-medium tracking-[-0.025em] text-ink sm:text-[32px]">
          Évente <span className="num">{millions(opp.low_annual_eur)}–{millions(opp.total_annual_eur)} M €</span> fedezet nyerhető vissza
          {opp.share_of_contribution !== null && (
            <span className="text-ink-2">, a mostani fedezet <span className="num">{percent(opp.share_of_contribution)}</span>-a</span>
          )}
          .
        </h2>
        <ul className="-mx-5 mt-4 flex gap-2 overflow-x-auto px-5 pb-1 sm:mx-0 sm:mt-5 sm:flex-wrap sm:overflow-visible sm:px-0">
          {LEVERS.filter((l) => opp.by_lever[l.key] > 0).map((l) => (
            <li key={l.key} className="shrink-0">
              <Link href={l.href} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line-strong px-4 text-[13px] text-ink hover:border-ink">
                {l.label} <span className="num font-semibold">{millions(opp.by_lever[l.key])} M €/év</span>
                <ArrowUpRight size={14} aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
        {problem && (
          <Link href={`/customers/${problem.customer_id}`} className="mt-4 flex max-w-3xl items-center justify-between gap-3 rounded-[10px] bg-negative-soft px-4 py-3 text-[14px] text-ink hover:bg-[#fadcd5]">
            <span>
              Legnagyobb gond: <strong className="font-semibold">{problem.name}</strong> veszteséges, fedezeti hányada{" "}
              <strong className="num font-semibold text-negative">{percent(problem.contribution_margin)}</strong>, kedvezményrátája{" "}
              <span className="num">{percent(problem.discount_rate)}</span>.
            </span>
            <ArrowUpRight size={16} aria-hidden className="shrink-0" />
          </Link>
        )}
        <p className="mt-4 text-[12px] text-ink-2">
          {opp.months} hónap adatából, évesítve. Az alsó érték óvatos becslés: a lehetőség fele valósul meg.
        </p>
      </div>
      <Link href="/reports" className="inline-flex min-h-12 items-center justify-center gap-2 self-start rounded-full bg-ink px-6 text-[14px] font-medium text-white hover:bg-[#3a362f] lg:self-end">
        <FileText size={16} aria-hidden /> Riport letöltése
      </Link>
    </section>
  );
}
