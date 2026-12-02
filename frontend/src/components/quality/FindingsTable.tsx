"use client";

import { useMemo, useState } from "react";

import type { Tone } from "@/components/ui/Badge";
import { StatusText } from "@/components/ui/StatusText";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { Select } from "@/components/ui/Select";
import { EmptyState } from "@/components/ui/States";
import { t } from "@/lib/i18n";
import type { QualityCategory, QualityFinding, Severity } from "@/types/cri";

// Data quality is not a money loss: red stays for losses; high severity uses the warning colour.
export const severityTone: Record<Severity, Tone> = { high: "warning", medium: "neutral", low: "neutral" };
const severityOrder: Record<Severity, number> = { high: 0, medium: 1, low: 2 };

export function FindingsTable({ findings, categories }: { findings: QualityFinding[]; categories: QualityCategory[] }) {
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("");
  const [table, setTable] = useState("");
  const tables = [...new Set(findings.map((f) => f.table))].sort();
  const rows = useMemo(
    () =>
      findings
        .filter((f) => (!category || f.category === category) && (!severity || f.severity === severity) && (!table || f.table === table))
        .map((f, i) => ({ ...f, key: `${f.table}-${f.source_row}-${f.rule_id}-${i}` })),
    [findings, category, severity, table],
  );
  const columns: Column<(typeof rows)[number]>[] = [
    { key: "sev", header: "Súlyosság", render: (f) => <StatusText tone={severityTone[f.severity]}>{t.severity[f.severity]}</StatusText>,
      sortValue: (f) => severityOrder[f.severity] },
    { key: "cat", header: "Kategória", hideBelow: "sm", render: (f) => f.category_label, sortValue: (f) => f.category_label },
    { key: "loc", header: "Hely", render: (f) => <span className="num text-ink-2">{f.source_file}:{f.source_row}</span>,
      sortValue: (f) => `${f.source_file}-${String(f.source_row).padStart(8, "0")}` },
    { key: "col", header: "Mező / érték", hideBelow: "md",
      render: (f) => <span className="text-ink-2">{f.column ?? "–"}{f.value !== null && <> = <code className="text-ink">{f.value}</code></>}</span> },
    { key: "reason", header: "Indoklás", render: (f) => <span className="text-ink-2">{f.reason}</span>, className: "sm:min-w-[16rem]" },
    { key: "rule", header: "Szabály", hideBelow: "lg", render: (f) => <code className="text-[12px] text-ink-2">{f.rule_id}</code> },
  ];
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end gap-3">
        <Select label="Kategória" value={category} onChange={setCategory} allLabel={t.filters.all}
          options={categories.filter((c) => c.count > 0).map((c) => ({ value: c.id, label: `${c.label} (${c.count})` }))} />
        <Select label="Súlyosság" value={severity} onChange={setSeverity} allLabel={t.filters.all}
          options={(["high", "medium", "low"] as const).map((s) => ({ value: s, label: t.severity[s] }))} />
        <Select label="Tábla" value={table} onChange={setTable} allLabel={t.filters.all} options={tables.map((x) => ({ value: x, label: x }))} />
        <p className="num ml-auto self-center text-[12.5px] text-muted">{rows.length} / {findings.length} hiba</p>
      </div>
      {rows.length === 0 ? <EmptyState title="Nincs hiba a kiválasztott szűrőkkel." /> : (
        <DataTable rows={rows} columns={columns} rowKey={(f) => f.key} initialSort={{ key: "sev", dir: "asc" }} caption="Adatminőségi hibák" />
      )}
    </div>
  );
}
