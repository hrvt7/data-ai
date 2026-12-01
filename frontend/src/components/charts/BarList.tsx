import Link from "next/link";

import { ShareBar } from "@/components/ui/ShareBar";

export interface BarItem {
  key: string;
  label: string;
  sublabel?: string;
  value: number;
  display: string;
  href?: string;
}

/** Ranked horizontal bars — lighter than a chart for 5–10 items. */
export function BarList({ items }: { items: BarItem[] }) {
  const max = Math.max(...items.map((i) => Math.abs(i.value)), 0);
  return (
    <ol className="flex flex-col">
      {items.map((item, i) => (
        <li key={item.key} className="grid grid-cols-[1.5rem_1fr_auto] items-center gap-x-3 border-b border-line py-2.5">
          <span className="num text-[12px] text-faint">{i + 1}</span>
          <div className="min-w-0">
            <div className="flex items-baseline justify-between gap-3">
              {item.href ? (
                <Link href={item.href} className="truncate text-[13px] font-medium text-ink hover:text-accent">
                  {item.label}
                </Link>
              ) : (
                <span className="truncate text-[13px] font-medium text-ink">{item.label}</span>
              )}
              {item.sublabel && <span className="hidden truncate text-[12px] text-muted sm:inline">{item.sublabel}</span>}
            </div>
            <div className="mt-1.5">
              <ShareBar value={item.value} max={max} />
            </div>
          </div>
          <span className={`num text-right text-[13px] ${item.value < 0 ? "text-negative" : "text-ink"}`}>{item.display}</span>
        </li>
      ))}
    </ol>
  );
}
