import type { ReactNode } from "react";

/** Rule-based findings: engine figures selected and quoted, never computed. Not AI. */
export function Insight({ items }: { items: ReactNode[] }) {
  return (
    <aside aria-label="Megállapítások" className="card rise p-5 sm:p-6">
      <p className="mb-3 inline-flex items-center gap-2 text-[13px] font-medium text-ink-2">
        <span aria-hidden className="h-2.5 w-2.5 rounded-full bg-lime ring-1 ring-ink/15" /> Megállapítások
      </p>
      <ul className="flex flex-col gap-2 text-[14px] leading-relaxed text-ink">
        {items.map((item, i) => (
          <li key={i} className="grid grid-cols-[1rem_1fr]">
            <span aria-hidden className="text-ink-2">–</span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </aside>
  );
}
