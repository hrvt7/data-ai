import { eur, eurMillions2 } from "@/lib/format";
import { waterfallSteps, type WaterfallStep } from "@/lib/waterfall";
import type { WaterfallMeasures } from "@/types/cri";

/**
 * The price waterfall as horizontal steps: one row per step, the bar placed on a
 * shared scale, the value written at the end. Horizontal labels read on any width
 * (no rotated axis), and every bar carries its value. Colours carry meaning only:
 * ink = a level, rust = money leaking between list price and net-net, grey = cost
 * of goods (not leakage), green = margin kept, red = a negative margin.
 */
const SHORT: Record<string, string> = {
  list_revenue_eur: "Listaár",
  price_deviation_eur: "Áreltérés",
  gross_amount_eur: "Bruttó",
  on_invoice_discount_eur: "Számlakedvezmény",
  net_invoice_eur: "Nettó",
  off_invoice_eur: "Számlán kívül",
  net_net_eur: "Nettó-nettó",
  cogs_eur: "Önköltség",
  contribution_eur: "Fedezet",
};

export function WaterfallChart({ measures }: { measures: WaterfallMeasures; height?: number }) {
  const steps = waterfallSteps(measures);
  const lo = Math.min(0, ...steps.map((s) => s.start));
  const hi = Math.max(...steps.map((s) => s.end), 1);
  // The largest commercial deduction (cost of goods aside) is printed in ink, bold.
  const deductions = steps.filter((x) => x.kind !== "total" && x.key !== "cogs_eur" && x.value < 0);
  const biggest = deductions.reduce<string | null>((k, x) => (k === null || x.value < (deductions.find((d) => d.key === k)?.value ?? 0) ? x.key : k), null);
  const pos = (v: number) => ((v - lo) / (hi - lo)) * 100;
  return (
    <figure aria-label="Árlépcső: a listaáras árbevételtől a fedezetig" className="w-full">
      <ol className="flex flex-col">
        {steps.map((s, i) => (
          <li key={s.key} className={`grid grid-cols-[8.25rem_1fr_4.5rem] items-center gap-3 py-[5px] sm:grid-cols-[9.5rem_1fr_6.5rem] ${s.kind === "total" && i > 0 ? "border-t border-line" : ""}`}>
            <span title={s.label} className={`text-[12.5px] leading-tight ${s.kind === "total" ? "font-medium text-ink" : s.key === biggest ? "pl-3 font-semibold text-ink" : "pl-3 text-ink-2"}`}>{SHORT[s.key] ?? s.label}</span>
            <span className="relative h-6" aria-hidden>
              {lo < 0 && <span className="absolute inset-y-0 w-px bg-ink/30" style={{ left: `${pos(0)}%` }} />}
              <span
                className={`absolute inset-y-0 rounded-[5px] ${fill(s)}`}
                style={{ left: `${pos(s.start)}%`, width: `${Math.max(0.6, pos(s.end) - pos(s.start))}%` }}
              />
            </span>
            <span className={`num text-right text-[12.5px] ${s.kind === "total" ? "font-medium text-ink" : s.key === biggest ? "font-semibold text-ink" : "text-ink-2"} ${s.key === "contribution_eur" && s.value < 0 ? "text-negative" : ""}`}>
              {eurMillions2(s.value)}
            </span>
          </li>
        ))}
      </ol>
      <figcaption className="sr-only">{steps.map((s) => `${s.label}: ${eur(s.value)}`).join("; ")}</figcaption>
    </figure>
  );
}

function fill(s: WaterfallStep): string {
  if (s.key === "contribution_eur") return s.value < 0 ? "bg-negative" : "bg-lime";
  if (s.kind === "total") return "bg-ink";
  if (s.key === "cogs_eur") return "bg-faint";
  return s.value > 0 ? "bg-positive" : "bg-rust";
}
