"use client";

import { ChevronDown } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { DATE_FORMAT_LABELS, TABLE_LABELS, type MappingIssue } from "@/lib/mapping";
import type { ColumnRule, InspectResult, MappingSpec, SourceSummary, TableMapping, TargetColumn } from "@/types/cri";

const EMPTY = "";
const FIXED = "__fixed__";

const select =
  "h-9 min-w-0 rounded-full border border-line-strong bg-paper px-3 text-[12.5px] text-ink hover:border-ink-2/40";

/** Assign client files and columns to the CRI template; the engine applies it. */
export function MappingEditor({
  inspect,
  spec,
  onChange,
  issues,
}: {
  inspect: InspectResult;
  spec: MappingSpec;
  onChange: (next: MappingSpec) => void;
  issues: MappingIssue[];
}) {
  const sources = new Map(inspect.sources.map((s) => [s.source_id, s]));
  const tables = Object.entries(inspect.targets).sort(([, a], [, b]) => Number(b.required) - Number(a.required));

  const setTable = (table: string, entry: TableMapping | null) => {
    const next = { ...spec.tables };
    if (entry) next[table] = entry;
    else delete next[table];
    onChange({ ...spec, tables: next });
  };

  return (
    <div className="flex flex-col gap-2">
      {tables.map(([table, target]) => {
        const entry = spec.tables[table];
        const source = entry ? sources.get(entry.source) : undefined;
        const own = issues.filter((i) => i.table === table);
        const mapped = entry ? Object.keys(entry.columns).length : 0;
        return (
          <details key={table} className="group border border-line bg-panel" open={own.some((i) => i.level === "error")}>
            <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
              <ChevronDown size={15} className="text-muted transition-transform group-open:rotate-180" aria-hidden />
              <span className="text-[13.5px] font-medium text-ink">{TABLE_LABELS[table] ?? table}</span>
              <code className="text-[11.5px] text-muted">{table}</code>
              {target.required ? <span className="rounded-[6px] bg-paper px-2 py-0.5 text-[11.5px] font-semibold text-ink">kötelező</span> : <span className="rounded-[6px] bg-paper px-2 py-0.5 text-[11.5px] text-ink-2">opcionális</span>}
              <span className="ml-auto flex items-center gap-2 text-[12px] text-muted">
                {source ? `${source.source_id} · ${mapped}/${target.columns.length} mező` : "nincs forrás"}
                {own.some((i) => i.level === "error") ? <Badge tone="negative">hiba</Badge> : own.length ? <Badge tone="warning">figyelem</Badge> : entry ? <Badge tone="positive">rendben</Badge> : null}
              </span>
            </summary>
            <div className="flex flex-col gap-4 border-t border-line px-4 py-4">
              <div className="flex flex-wrap items-end gap-3">
                <label className="flex flex-col gap-1">
                  <span className="eyebrow">Forrás (fájl vagy munkalap)</span>
                  <select className={select} value={entry?.source ?? EMPTY}
                    onChange={(e) => setTable(table, e.target.value ? { source: e.target.value, columns: {}, date_format: entry?.date_format ?? "iso", decimal: entry?.decimal ?? "." } : null)}>
                    <option value={EMPTY}>(nincs)</option>
                    {inspect.sources.map((s) => <option key={s.source_id} value={s.source_id}>{s.source_id} ({s.row_count} sor)</option>)}
                  </select>
                </label>
                {entry && (
                  <>
                    <label className="flex flex-col gap-1">
                      <span className="eyebrow">Dátumformátum</span>
                      <select className={select} value={entry.date_format} onChange={(e) => setTable(table, { ...entry, date_format: e.target.value })}>
                        {inspect.date_formats.map((f) => <option key={f} value={f}>{DATE_FORMAT_LABELS[f] ?? f}</option>)}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="eyebrow">Tizedesjel</span>
                      <select className={select} value={entry.decimal} onChange={(e) => setTable(table, { ...entry, decimal: e.target.value as "." | "," })}>
                        <option value=".">pont (1234.56)</option>
                        <option value=",">vessző (1.234,56)</option>
                      </select>
                    </label>
                  </>
                )}
              </div>
              {own.length > 0 && (
                <ul className="flex flex-col gap-0.5 text-[12.5px]">
                  {own.map((i) => <li key={i.text} className={i.level === "error" ? "text-negative" : "text-warning"}>{i.text}</li>)}
                </ul>
              )}
              {entry && source && (
                <div className="grid grid-cols-1 gap-x-6 gap-y-2 md:grid-cols-2">
                  {target.columns.map((col) => (
                    <ColumnRow key={col.name} col={col} source={source} rule={entry.columns[col.name]}
                      onChange={(rule) => {
                        const columns = { ...entry.columns };
                        if (rule) columns[col.name] = rule;
                        else delete columns[col.name];
                        setTable(table, { ...entry, columns });
                      }} />
                  ))}
                </div>
              )}
            </div>
          </details>
        );
      })}
    </div>
  );
}

function ColumnRow({ col, source, rule, onChange }: {
  col: TargetColumn;
  source: SourceSummary;
  rule: ColumnRule | undefined;
  onChange: (rule: ColumnRule | null) => void;
}) {
  const mode = !rule ? EMPTY : "value" in rule ? FIXED : rule.from;
  const header = rule && "from" in rule ? rule.from : null;
  const values = header ? source.distinct[header] ?? [] : [];
  return (
    <div className="flex flex-col gap-1.5 border-b border-line pb-2">
      <div className="flex items-center gap-2">
        <code className={`w-44 shrink-0 truncate text-[12px] ${col.required ? "text-ink" : "text-muted"}`} title={`${col.name} (${col.type})`}>
          {col.name}{col.required && <span className="text-negative">*</span>}
        </code>
        <select className={`${select} flex-1`} value={mode} aria-label={`${col.name} forrása`}
          onChange={(e) => {
            const v = e.target.value;
            if (!v) onChange(null);
            else if (v === FIXED) onChange({ value: "" });
            else onChange({ from: v });
          }}>
          <option value={EMPTY}>(üres)</option>
          {source.headers.map((h) => <option key={h} value={h}>{h}</option>)}
          <option value={FIXED}>Fix érték…</option>
        </select>
      </div>
      {rule && "value" in rule && (
        <input className="ml-46 h-9 rounded-full border border-line-strong bg-paper px-3 text-[12.5px]" placeholder="minden sorban ez az érték"
          value={rule.value} onChange={(e) => onChange({ value: e.target.value })} aria-label={`${col.name} fix értéke`} />
      )}
      {header && values.length > 0 && !col.codes.length && (
        <p className="pl-46 truncate text-[11.5px] text-muted">pl. {values.slice(0, 4).filter(Boolean).join(" · ")}</p>
      )}
      {header && col.codes.length > 0 && (
        <div className="flex flex-wrap gap-2 pl-1 text-[12px]">
          {values.filter(Boolean).map((v) => {
            const mapped = rule && "from" in rule ? rule.map?.[v] ?? (col.codes.includes(v) ? v : "") : "";
            return (
              <label key={v} className="flex items-center gap-1.5">
                <span className="text-ink-2">„{v}” →</span>
                <select className={select} value={mapped} aria-label={`${col.name}: ${v}`}
                  onChange={(e) => {
                    const current = rule && "from" in rule ? rule : { from: header };
                    const map = { ...(current.map ?? {}) };
                    if (e.target.value && e.target.value !== v) map[v] = e.target.value;
                    else delete map[v];
                    onChange({ from: header, ...(Object.keys(map).length ? { map } : {}) });
                  }}>
                  <option value="">(változatlan)</option>
                  {col.codes.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </label>
            );
          })}
        </div>
      )}
    </div>
  );
}
