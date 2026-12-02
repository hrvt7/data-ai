import type { ReactNode } from "react";

export interface Metric {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  tone?: "default" | "negative" | "positive";
}

/** Key figures as quiet tiles with large light numerals. */
export function MetricStrip({ metrics }: { metrics: Metric[] }) {
  return (
    <dl className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:gap-4">
      {metrics.map((m, i) => (
        <div key={m.label} className="card rise flex min-h-[132px] flex-col justify-between gap-4 p-5" style={{ ["--i" as string]: i }}>
          <dt className="text-[12.5px] font-medium text-ink-2">{m.label}</dt>
          <div className="flex flex-col gap-1.5">
            <dd
              className={`display-num text-[34px] sm:text-[40px] ${
                m.tone === "negative" ? "text-negative" : m.tone === "positive" ? "text-positive" : "text-ink"
              }`}
            >
              {m.value}
            </dd>
            <dd className="min-h-4 text-[12px] text-ink-2">{m.detail ?? "\u00a0"}</dd>
          </div>
        </div>
      ))}
    </dl>
  );
}
