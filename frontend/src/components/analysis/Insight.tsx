import { Lightbulb } from "lucide-react";
import type { ReactNode } from "react";

/** Rule-based observations built from engine outputs. Not AI, no new figures. */
export function Insight({ items }: { items: ReactNode[] }) {
  return (
    <aside className="border-l-2 border-accent bg-accent-soft/40 px-4 py-3">
      <p className="eyebrow mb-1.5 flex items-center gap-1.5 text-accent-ink"><Lightbulb size={13} /> Megfigyelések</p>
      <ul className="flex list-disc flex-col gap-1 pl-4 text-[13px] text-ink-2 marker:text-accent">
        {items.map((item, i) => <li key={i}>{item}</li>)}
      </ul>
      <p className="mt-2 text-[11.5px] text-muted">Szabályalapú szöveg a motor számaiból; nem AI-értelmezés.</p>
    </aside>
  );
}
