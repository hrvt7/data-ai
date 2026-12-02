import Link from "next/link";
import { ArrowUpRight, FileText } from "lucide-react";

import { eurCompact, percent } from "@/lib/format";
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
export function FindingBanner({ headlines }: { headlines: Headlines | null }) {
  const opp = headlines?.opportunity;
  if (!opp || opp.total_annual_eur <= 0) return null;
  return (
    <section aria-label="Fő megállapítás" className="card rise grid grid-cols-1 gap-6 p-6 lg:grid-cols-[1fr_auto] lg:items-end lg:p-8">
      <div>
        <p className="text-[13px] font-medium text-ink-2">Fő megállapítás · becslés</p>
        <h2 className="mt-2 max-w-3xl text-[26px] leading-[1.15] font-medium tracking-[-0.025em] text-ink sm:text-[32px]">
          Évente <span className="num">{eurCompact(opp.low_annual_eur)}–{eurCompact(opp.total_annual_eur)}</span> fedezet nyerhető vissza
          {opp.share_of_contribution !== null && (
            <span className="text-ink-2">, a mostani fedezet <span className="num">{percent(opp.share_of_contribution)}</span>-a</span>
          )}
          .
        </h2>
        <ul className="mt-5 flex flex-wrap gap-2">
          {LEVERS.filter((l) => opp.by_lever[l.key] > 0).map((l) => (
            <li key={l.key}>
              <Link href={l.href} className="inline-flex min-h-11 items-center gap-2 rounded-full bg-paper px-4 text-[13px] text-ink hover:bg-ink hover:text-white">
                {l.label} <span className="num font-semibold">{eurCompact(opp.by_lever[l.key])}</span>
                <ArrowUpRight size={14} aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[12px] text-ink-2">
          A teljes {opp.months} hónapos időszak alapján, évesítve. Az alsó érték az óvatos becslés (a felének megvalósulása).
        </p>
      </div>
      <Link href="/reports" className="inline-flex min-h-12 items-center justify-center gap-2 self-start rounded-full bg-ink px-6 text-[14px] font-medium text-white hover:bg-accent lg:self-end">
        <FileText size={16} aria-hidden /> Riport letöltése
      </Link>
    </section>
  );
}
