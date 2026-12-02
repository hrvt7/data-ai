import type { ReactNode } from "react";

export type Tone = "neutral" | "accent" | "positive" | "negative" | "warning";

const tones: Record<Tone, string> = {
  neutral: "border-line-strong text-ink-2 bg-panel",
  accent: "border-accent/30 text-accent-ink bg-accent-soft",
  positive: "border-positive/25 text-positive bg-panel",
  negative: "border-negative/25 text-negative bg-negative-soft",
  warning: "border-warning/30 text-warning bg-warning-soft",
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-[2px] text-[11.5px] font-medium leading-[18px] ${tones[tone]}`}
    >
      {children}
    </span>
  );
}
