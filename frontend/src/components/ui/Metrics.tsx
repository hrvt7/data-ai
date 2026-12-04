import type { ReactNode } from "react";

export interface Metric {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  tone?: "default" | "negative" | "positive";
  /** One tile per page may be the dark anchor or the yellow highlight. */
  surface?: "ink" | "lime";
}

/** Key figures as quiet tiles with large light numerals. */
export function MetricStrip({ metrics }: { metrics: Metric[] }) {
  return (
    <dl className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:gap-4">
      {metrics.map((m, i) => (
        <div key={m.label} className={`${m.surface === "ink" ? "tile tile-ink" : m.surface === "lime" ? "tile tile-lime" : "card"} rise flex min-h-[132px] flex-col justify-between gap-4 p-5`} style={{ ["--i" as string]: i }}>
          <dt className={`text-[12.5px] font-medium ${m.surface === "ink" ? "text-white/70" : m.surface === "lime" ? "text-ink/85" : "text-ink-2"}`}>{m.label}</dt>
          <div className="flex flex-col gap-1.5">
            <dd
              className={`display-num text-[34px] sm:text-[40px] ${
                m.surface === "ink" ? (m.tone === "negative" ? "text-[#ff8a73]" : "text-white") : m.surface === "lime" ? "text-ink" : m.tone === "negative" ? "text-negative" : m.tone === "positive" ? "text-positive" : "text-ink"
              }`}
            >
              {m.value}
            </dd>
            <dd className={`min-h-4 text-[12px] ${m.surface === "ink" ? "text-white/70" : m.surface === "lime" ? "text-ink/85" : "text-ink-2"}`}>{m.detail ?? "\u00a0"}</dd>
          </div>
        </div>
      ))}
    </dl>
  );
}
