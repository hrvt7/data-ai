import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { ModuleStatusBadge } from "@/components/analysis/StatusBadge";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { MODULES } from "@/lib/analysis";

export const metadata: Metadata = { title: "Elemzések" };

export default function AnalysisPage() {
  return (
    <>
      <PageHeader eyebrow="Elemzés" title="Elemzési modulok"
        description="Minden modul egy üzleti kérdésre felel. Ahol a számítás még nem létezik a Python-motorban, a modul ezt jelzi, és nem mutat helyettesítő számot." />
      <PageBody>
        <ol className="grid border-t border-line md:grid-cols-2">
          {MODULES.map((m, i) => (
            <li key={m.id} className={`border-b border-line ${i % 2 === 0 ? "md:border-r md:pr-8" : "md:pl-8"}`}>
              <Link href={`/analysis/${m.id}`} className="group flex h-full flex-col gap-3 py-6">
                <div className="flex items-center justify-between gap-3">
                  <span className="num text-[12px] text-faint">{String(i + 1).padStart(2, "0")}</span>
                  <ModuleStatusBadge status={m.status} />
                </div>
                <h2 className="font-serif text-[22px] leading-tight text-ink group-hover:text-accent">{m.title}</h2>
                <p className="text-[13.5px] text-ink-2">{m.question}</p>
                <p className="text-[12.5px] text-muted">{m.description}</p>
                <span className="mt-auto inline-flex items-center gap-1 text-[12.5px] text-accent">Megnyitás <ArrowRight size={13} className="transition-transform group-hover:translate-x-0.5" /></span>
              </Link>
            </li>
          ))}
        </ol>
      </PageBody>
    </>
  );
}
