"use client";

import { Download, FileSpreadsheet, FileText, PlugZap, Trash2, UploadCloud } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { Badge, type Tone } from "@/components/ui/Badge";
import { Section } from "@/components/ui/Section";
import { bytes } from "@/lib/format";
import {
  MAX_FILE_BYTES,
  fileKind,
  headerCsv,
  missingRequiredTables,
  precheckCsv,
  tableFromFileName,
  type PrecheckResult,
} from "@/lib/templateCheck";
import type { UploadTemplate } from "@/types/cri";

interface Selected {
  id: string;
  file: File;
  kind: "csv" | "xlsx" | null;
  check: PrecheckResult;
}

const statusTone: Record<PrecheckResult["status"], Tone> = { ok: "positive", warning: "warning", error: "negative", unchecked: "neutral" };
const statusLabel: Record<PrecheckResult["status"], string> = {
  ok: "Fejléc rendben",
  warning: "Figyelmeztetés",
  error: "Hibás",
  unchecked: "Előellenőrzés nélkül",
};

async function firstLine(file: File): Promise<string> {
  const text = await file.slice(0, 64 * 1024).text();
  return text.split("\n")[0] ?? "";
}

async function inspect(file: File, template: UploadTemplate): Promise<Selected> {
  const kind = fileKind(file.name);
  const id = `${file.name}-${file.size}-${file.lastModified}`;
  const base = { table: tableFromFileName(file.name), missing: [], unexpected: [] };
  if (!kind) return { id, file, kind, check: { ...base, status: "error", messages: ["Csak .csv vagy .xlsx fájl tölthető fel."] } };
  if (file.size === 0) return { id, file, kind, check: { ...base, status: "error", messages: ["A fájl üres."] } };
  if (file.size > MAX_FILE_BYTES) return { id, file, kind, check: { ...base, status: "error", messages: ["A fájl nagyobb 200 MB-nál."] } };
  if (kind === "xlsx") {
    return { id, file, kind, check: { ...base, table: null, status: "unchecked",
      messages: ["Excel-munkafüzet: a munkalapokat (táblánként egy) a Python-motor olvassa be; a böngésző nem ellenőrzi."] } };
  }
  return { id, file, kind, check: precheckCsv(file.name, await firstLine(file), template) };
}

export function ImportWorkbench({ template, engineConfigured }: { template: UploadTemplate; engineConfigured: boolean }) {
  const [files, setFiles] = useState<Selected[]>([]);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const add = useCallback(
    async (list: FileList | null) => {
      if (!list?.length) return;
      const inspected = await Promise.all([...list].map((f) => inspect(f, template)));
      setFiles((prev) => [...prev.filter((p) => !inspected.some((n) => n.file.name === p.file.name)), ...inspected]);
    },
    [template],
  );

  const hasXlsx = files.some((f) => f.kind === "xlsx");
  const missing = hasXlsx ? [] : missingRequiredTables(files.map((f) => f.check.table), template);
  const errors = files.filter((f) => f.check.status === "error").length;

  const downloadHeader = (table: string) => {
    const url = URL.createObjectURL(new Blob([headerCsv(table, template)], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${table}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex flex-col gap-10">
      <Section title="Fájlok kiválasztása" description="CRI-sablon: táblánként egy CSV (a fájlnév a tábla neve), vagy egy Excel-munkafüzet táblánként egy munkalappal.">
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); void add(e.dataTransfer.files); }}
          className={`flex flex-col items-center justify-center gap-3 border border-dashed px-6 py-10 text-center transition-colors ${
            dragging ? "border-accent bg-accent-soft/50" : "border-line-strong bg-panel"}`}
        >
          <UploadCloud size={26} strokeWidth={1.4} className="text-accent" aria-hidden />
          <p className="text-[14px] text-ink">Húzd ide a fájlokat, vagy</p>
          <button type="button" onClick={() => input.current?.click()}
            className="rounded-sm border border-ink bg-ink px-3 py-1.5 text-[13px] font-medium text-paper hover:bg-ink-2">
            Fájlok tallózása
          </button>
          <input ref={input} type="file" multiple accept=".csv,.xlsx" className="sr-only" aria-label="Fájlok tallózása"
            onChange={(e) => { void add(e.target.files); e.target.value = ""; }} />
          <p className="text-[12px] text-muted">.csv vagy .xlsx · legfeljebb 200 MB fájlonként</p>
        </div>
      </Section>

      {files.length > 0 && (
        <Section title="Kiválasztott fájlok" description="Böngészőben végzett formai előellenőrzés (fájltípus, méret, CSV-fejléc). A tartalmi validációt csak a Python-motor végzi."
          actions={<button type="button" onClick={() => setFiles([])} className="inline-flex items-center gap-1 text-[12.5px] text-muted hover:text-ink"><Trash2 size={13} /> Lista törlése</button>}>
          <ul className="flex flex-col">
            {files.map((f) => (
              <li key={f.id} className="grid grid-cols-[1.25rem_1fr_auto] gap-3 border-b border-line py-3">
                {f.kind === "xlsx" ? <FileSpreadsheet size={17} className="mt-0.5 text-muted" /> : <FileText size={17} className="mt-0.5 text-muted" />}
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-medium text-ink">{f.file.name}</p>
                  <p className="text-[12px] text-muted">{bytes(f.file.size)} · {f.check.table ? `tábla: ${f.check.table}` : f.kind === "xlsx" ? "munkafüzet" : "ismeretlen tábla"}</p>
                  <ul className="mt-1 text-[12.5px] text-ink-2">{f.check.messages.map((m) => <li key={m}>{m}</li>)}</ul>
                </div>
                <Badge tone={statusTone[f.check.status]}>{statusLabel[f.check.status]}</Badge>
              </li>
            ))}
          </ul>
          {missing.length > 0 && (
            <p className="mt-4 text-[13px] text-warning">Hiányzó kötelező tábla: {missing.join(", ")}.</p>
          )}
          <div className="mt-6 flex flex-col gap-3 border border-line bg-panel p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <PlugZap size={18} className="mt-0.5 shrink-0 text-warning" aria-hidden />
              <div className="text-[13px]">
                <p className="font-medium text-ink">Feldolgozás a Python-motorral: {engineConfigured ? "API beállítva, de a feltöltési végpont még nincs kész" : "nincs összekötve"}</p>
                <p className="text-muted">A fájlok nem hagyják el a böngészőt, és nem kerülnek feldolgozásra. Addig helyben: <code className="text-ink-2">uv run cri</code> munkaterület-pipeline (lásd docs/workspace.md).</p>
              </div>
            </div>
            <button type="button" disabled title="A Python-motor API-ja még nincs összekötve"
              className="shrink-0 cursor-not-allowed rounded-sm border border-line-strong bg-canvas px-3 py-1.5 text-[13px] text-faint">
              Feldolgozás indítása {errors > 0 ? `(${errors} hiba)` : ""}
            </button>
          </div>
        </Section>
      )}

      <Section title="CRI-sablon" description="Üres, helyes fejlécű CSV letöltése táblánként. Az oszloplista a Python-motor sablondefiníciójából jön.">
        <div className="grid grid-cols-1 gap-x-8 sm:grid-cols-2">
          {[...template.required.map((t) => [t, true] as const), ...template.optional.map((t) => [t, false] as const)].map(([table, required]) => (
            <div key={table} className="flex items-start justify-between gap-3 border-b border-line py-2.5">
              <div className="min-w-0">
                <p className="flex items-center gap-2 text-[13px] font-medium text-ink">
                  <code>{table}</code> {required ? <Badge tone="accent">kötelező</Badge> : <Badge>opcionális</Badge>}
                </p>
                <p className="mt-0.5 truncate text-[12px] text-muted" title={template.columns[table]?.join(", ")}>{template.columns[table]?.join(", ")}</p>
              </div>
              <button type="button" onClick={() => downloadHeader(table)} aria-label={`${table}.csv fejléc letöltése`}
                className="shrink-0 p-1 text-muted hover:text-accent"><Download size={15} /></button>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
