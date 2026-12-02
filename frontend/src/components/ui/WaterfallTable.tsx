import { eur, percent } from "@/lib/format";
import { waterfallSteps } from "@/lib/waterfall";
import type { WaterfallMeasures } from "@/types/cri";

/** The waterfall as a readable statement. Shares are of list revenue (display only). */
export function WaterfallTable({ measures }: { measures: WaterfallMeasures }) {
  const steps = waterfallSteps(measures);
  const base = measures.list_revenue_eur;
  return (
    <table className="w-full text-[13px]">
            <thead>
        <tr className="border-b border-line-strong text-[11.5px] text-ink-2">
          <th scope="col" className="py-2 text-left font-medium">Lépcső</th>
          <th scope="col" className="py-2 text-right font-medium">EUR</th>
          <th scope="col" className="py-2 text-right font-medium">a listaár %-ában</th>
        </tr>
      </thead>
      <tbody>
        {steps.map((s) => (
          <tr key={s.key} className={`border-b border-line ${s.kind === "total" ? "font-medium text-ink" : "text-ink-2"}`}>
            <th scope="row" className={`py-2 text-left font-[inherit] ${s.kind === "deduction" ? "pl-4" : ""}`}>{s.label}</th>
            <td className={`num whitespace-nowrap py-2 text-right ${s.key === "contribution_eur" && s.value < 0 ? "text-negative" : ""}`}>{eur(s.value)}</td>
            <td className="num whitespace-nowrap py-2 pl-3 text-right text-ink-2">{base ? percent(s.value / base) : "–"}</td>
          </tr>
        ))}
      </tbody>
      <caption className="caption-bottom pt-2 text-left text-[12px] text-ink-2">
        A % itt a listaáras árbevételhez mér; a fedezeti hányad a nettó árbevételhez.
      </caption>
    </table>
  );
}
