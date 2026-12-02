"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { eur, eurCompact } from "@/lib/format";
import { waterfallSteps } from "@/lib/waterfall";
import type { WaterfallMeasures } from "@/types/cri";

const SHORT: Record<string, string> = {
  list_revenue_eur: "Listaár",
  price_deviation_eur: "Áreltérés",
  gross_amount_eur: "Bruttó",
  on_invoice_discount_eur: "Számlakedv.",
  net_invoice_eur: "Nettó",
  off_invoice_eur: "Számlán kívül",
  net_net_eur: "Nettó-nettó",
  cogs_eur: "COGS",
  contribution_eur: "Fedezet",
};

export function WaterfallChart({ measures, height = 300 }: { measures: WaterfallMeasures; height?: number }) {
  const steps = waterfallSteps(measures).map((s) => ({
    ...s,
    short: SHORT[s.key],
    base: s.start,
    span: s.end - s.start,
  }));
  return (
    <figure className="w-full" aria-label="Árlépcső: a listaáras árbevételtől a fedezetig">
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={steps} margin={{ top: 8, right: 4, left: 4, bottom: 0 }} barCategoryGap="18%">
            <CartesianGrid vertical={false} stroke="var(--color-line)" strokeDasharray="2 4" />
            <XAxis
              dataKey="short"
              tickLine={false}
              axisLine={{ stroke: "var(--color-line-strong)" }}
              tick={{ fontSize: 10.5, fill: "var(--color-muted)" }}
              interval={0}
              angle={-35}
              textAnchor="end"
              height={58}
            />
            <YAxis
              tickFormatter={(v: number) => eurCompact(v)}
              tickLine={false}
              axisLine={false}
              width={64}
              tick={{ fontSize: 11, fill: "var(--color-muted)" }}
            />
            <Tooltip
              cursor={{ fill: "var(--color-line)", opacity: 0.35 }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const s = payload[0].payload as (typeof steps)[number];
                return (
                  <div className="rounded-2xl bg-ink px-3.5 py-2.5 text-[12px] text-white shadow-lg">
                    <p className="font-medium text-lime">{s.label}</p>
                    <p className="num text-white/80">{eur(s.value)}</p>
                  </div>
                );
              }}
            />
            <Bar dataKey="base" stackId="w" fill="transparent" isAnimationActive={false} />
            <Bar dataKey="span" stackId="w" isAnimationActive={false} radius={[6, 6, 6, 6]} maxBarSize={44}>
              {steps.map((s) => (
                <Cell
                  key={s.key}
                  fill={
                    s.kind === "total"
                      ? s.key === "contribution_eur"
                        ? s.value < 0
                          ? "var(--color-negative)"
                          : "var(--color-accent-2)"
                        : "var(--color-ink)"
                      : s.value > 0
                        ? "var(--color-accent-2)"
                        : "var(--color-rust)"
                  }
                  fillOpacity={s.kind === "total" ? (s.key === "contribution_eur" ? 1 : 0.9) : 0.75}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">
        {steps.map((s) => `${s.label}: ${eur(s.value)}`).join("; ")}
      </figcaption>
    </figure>
  );
}
