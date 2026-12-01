import { PlugZap } from "lucide-react";

import type { AnalysisModule } from "@/lib/analysis";

export function NotConnected({ module }: { module: AnalysisModule }) {
  return (
    <div className="flex flex-col gap-4 border border-dashed border-line-strong bg-panel px-6 py-8">
      <div className="flex items-start gap-3">
        <PlugZap size={20} strokeWidth={1.5} className="mt-0.5 shrink-0 text-muted" aria-hidden />
        <div>
          <p className="text-[15px] font-medium text-ink">Ez az elemzés még nincs összekötve</p>
          <p className="mt-1 max-w-xl text-[13px] text-ink-2">
            A számítás még nem létezik a Python-motorban, ezért itt nincs eredmény, és demószámot sem mutatunk helyette.
            A modul a Metric Library következő lépéseiben készül el; a felület addig csak a módszert és az adatigényt mutatja.
          </p>
          <p className="mt-2 text-[12px] text-muted">Motor: {module.engine}</p>
        </div>
      </div>
    </div>
  );
}
