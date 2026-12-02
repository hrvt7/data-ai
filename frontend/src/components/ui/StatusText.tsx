import type { ReactNode } from "react";

import type { Tone } from "@/components/ui/Badge";

const dot: Record<Tone, string> = {
  neutral: "bg-faint",
  accent: "bg-accent",
  positive: "bg-positive",
  negative: "bg-negative",
  warning: "bg-warning",
};
const text: Record<Tone, string> = {
  neutral: "text-ink-2",
  accent: "text-accent-ink",
  positive: "text-positive",
  negative: "text-negative",
  warning: "text-warning",
};

/**
 * A quiet status in a table row: a coloured dot and a word. Used where the same
 * status repeats down a column (a pill on every row would make the colour meaningless).
 */
export function StatusText({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-[12.5px] font-medium ${text[tone]}`}>
      <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot[tone]}`} />
      {children}
    </span>
  );
}
