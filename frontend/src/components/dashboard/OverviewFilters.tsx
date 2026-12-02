"use client";

import { RotateCcw, SlidersHorizontal } from "lucide-react";
import { useState } from "react";

import { Select } from "@/components/ui/Select";
import { monthLabel } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";
import type { Customer, OverviewFilters as Filters } from "@/types/cri";

type Preset = "all" | "12" | "3" | "custom";

/** Which preset the current from/to months correspond to (selection only). */
function presetOf(value: Filters, months: string[]): Preset {
  if (!value.fromMonth && !value.toMonth) return "all";
  const last = months.at(-1);
  if (value.toMonth === last && value.fromMonth === months.at(-12)) return "12";
  if (value.toMonth === last && value.fromMonth === months.at(-3)) return "3";
  return "custom";
}

/**
 * Overview filters: a segmented period control (the common choices one tap away,
 * own months under "Egyéni") and the customer, category and market selects. On a
 * phone the selects fold behind one button so the first screen shows the figures.
 */
export function OverviewFilters({
  value,
  onChange,
  months,
  customers,
  categories,
  countries,
}: {
  value: Filters;
  onChange: (next: Filters) => void;
  months: string[];
  customers: Customer[];
  categories: string[];
  countries: string[];
}) {
  const set = (patch: Partial<Filters>) => onChange({ ...value, ...patch });
  const monthOptions = months.map((m) => ({ value: m, label: monthLabel(m) }));
  const preset = presetOf(value, months);
  const [custom, setCustom] = useState(preset === "custom");
  const [open, setOpen] = useState(false);
  const selected = [value.customerId, value.category, value.country].filter(Boolean).length;
  const active = Object.values(value).some(Boolean);
  const choose = (p: Preset) => {
    setCustom(p === "custom");
    if (p === "all") set({ fromMonth: undefined, toMonth: undefined });
    if (p === "12") set({ fromMonth: months.at(-12), toMonth: months.at(-1) });
    if (p === "3") set({ fromMonth: months.at(-3), toMonth: months.at(-1) });
  };
  const segments: [Preset, string, string][] = [
    ["all", "Teljes időszak", "Teljes"], ["12", "Utolsó 12 hónap", "12 hó"], ["3", "Utolsó 3 hónap", "3 hó"], ["custom", "Egyéni", "Egyéni"],
  ];
  const current: Preset = custom ? "custom" : preset;
  return (
    <div className="rise flex flex-col gap-3" role="group" aria-label="Szűrők">
      <div className="flex flex-wrap items-center gap-2">
        <div role="radiogroup" aria-label="Időszak" className="flex max-w-full overflow-x-auto rounded-full bg-[#dfe0dc] p-1">
          {segments.map(([p, label, short]) => (
            <button key={p} type="button" role="radio" aria-checked={current === p} onClick={() => choose(p)}
              className={`pill h-9 shrink-0 px-3.5 ${current === p ? "bg-panel font-medium text-ink shadow-[0_1px_2px_rgb(17_19_20/0.08)]" : "text-ink-2 hover:text-ink"}`}>
              <span className="hidden sm:inline">{label}</span><span className="sm:hidden">{short}</span>
            </button>
          ))}
        </div>
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
          className="pill h-9 border border-line-strong bg-panel text-ink-2 hover:text-ink sm:hidden">
          <SlidersHorizontal size={14} aria-hidden /> Szűrők{selected ? ` (${selected})` : ""}
        </button>
        {active && (
          <button type="button" onClick={() => { setCustom(false); onChange({}); }}
            className="pill h-9 text-ink-2 hover:bg-panel hover:text-ink">
            <RotateCcw size={13} aria-hidden /> {t.filters.reset}
          </button>
        )}
      </div>
      <div className={`${open ? "flex" : "hidden"} flex-wrap items-end gap-3 sm:flex`}>
        {current === "custom" && (
          <>
            <Select label={t.filters.from} value={value.fromMonth ?? ""} options={monthOptions} allLabel={t.filters.all}
              onChange={(v) => set({ fromMonth: v || undefined })} />
            <Select label={t.filters.to} value={value.toMonth ?? ""} options={monthOptions} allLabel={t.filters.all}
              onChange={(v) => set({ toMonth: v || undefined })} />
          </>
        )}
        <Select label={t.filters.customer} value={value.customerId ?? ""} allLabel={t.filters.all}
          options={customers.map((c) => ({ value: c.customer_id, label: c.name }))}
          onChange={(v) => set({ customerId: v || undefined })} />
        <Select label={t.filters.category} value={value.category ?? ""} allLabel={t.filters.all}
          options={categories.map((c) => ({ value: c, label: categoryLabel(c) }))}
          onChange={(v) => set({ category: v || undefined })} />
        <Select label={t.filters.market} value={value.country ?? ""} allLabel={t.filters.all}
          options={countries.map((c) => ({ value: c, label: t.countries[c] ?? c }))}
          onChange={(v) => set({ country: v || undefined })} />
      </div>
    </div>
  );
}
