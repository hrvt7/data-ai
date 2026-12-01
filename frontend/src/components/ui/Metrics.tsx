import type { ReactNode } from "react";

export interface Metric {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  tone?: "default" | "negative" | "positive";
}

/** A strip of key figures, separated by hairlines rather than boxed in cards. */
export function MetricStrip({ metrics }: { metrics: Metric[] }) {
  return (
    <dl className="grid grid-cols-2 border-y border-line md:grid-cols-4">
      {metrics.map((m, i) => (
        <div
          key={m.label}
          className={`flex flex-col gap-1.5 px-1 py-5 md:px-5 ${i % 2 === 1 ? "border-l border-line pl-4" : ""} ${
            i >= 2 ? "border-t border-line md:border-t-0" : ""
          } ${i > 0 ? "md:border-l md:border-line" : ""} ${i === 0 ? "md:pl-0" : ""}`}
        >
          <dt className="eyebrow">{m.label}</dt>
          <dd
            className={`num text-[26px] font-medium leading-none tracking-[-0.02em] ${
              m.tone === "negative" ? "text-negative" : m.tone === "positive" ? "text-positive" : "text-ink"
            }`}
          >
            {m.value}
          </dd>
          {m.detail && <dd className="text-[12.5px] text-muted">{m.detail}</dd>}
        </div>
      ))}
    </dl>
  );
}
