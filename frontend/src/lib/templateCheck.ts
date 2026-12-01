/**
 * Browser-side *format* pre-check of a selected CRI template file.
 *
 * It only compares a CSV header with the column list of the CRI template
 * (`template.json`, exported from `cri.workspace.template`). It is not validation:
 * types, keys, money rules and the 31 Pandera rules run in the Python engine only.
 */
import type { UploadTemplate } from "@/types/cri";

export const MAX_FILE_BYTES = 200 * 1024 * 1024; // same limit as cri.workspace.catalog

export type PrecheckStatus = "ok" | "warning" | "error" | "unchecked";

export interface PrecheckResult {
  table: string | null;
  status: PrecheckStatus;
  messages: string[];
  missing: string[];
  unexpected: string[];
}

export function tableFromFileName(name: string): string | null {
  const stem = name.replace(/\.[^.]+$/, "").toLowerCase();
  return stem || null;
}

export function fileKind(name: string): "csv" | "xlsx" | null {
  const lower = name.toLowerCase();
  if (lower.endsWith(".csv")) return "csv";
  if (lower.endsWith(".xlsx")) return "xlsx";
  return null;
}

/** Splits the first CSV line; handles `,` or `;` separators and quoted names. */
export function parseHeader(firstLine: string): string[] {
  const line = firstLine.replace(/^﻿/, "").replace(/\r$/, "");
  const sep = (line.match(/;/g)?.length ?? 0) > (line.match(/,/g)?.length ?? 0) ? ";" : ",";
  return line.split(sep).map((c) => c.trim().replace(/^"(.*)"$/, "$1").trim());
}

export function precheckCsv(fileName: string, firstLine: string, template: UploadTemplate): PrecheckResult {
  const table = tableFromFileName(fileName);
  const expected = table ? template.columns[table] : undefined;
  if (!table || !expected) {
    return {
      table,
      status: "error",
      messages: [
        `A fájlnév nem CRI-sablontábla. Elvárt nevek: ${[...template.required, ...template.optional].map((t) => `${t}.csv`).join(", ")}.`,
      ],
      missing: [],
      unexpected: [],
    };
  }
  const header = parseHeader(firstLine);
  const missing = expected.filter((c) => !header.includes(c));
  const unexpected = header.filter((c) => c && !expected.includes(c));
  const messages: string[] = [];
  if (missing.length) messages.push(`Hiányzó oszlop: ${missing.join(", ")}.`);
  if (unexpected.length) messages.push(`Nem sablon szerinti oszlop: ${unexpected.join(", ")}.`);
  if (!missing.length && !unexpected.length) messages.push("A fejléc megfelel a CRI-sablonnak.");
  return {
    table,
    status: missing.length ? "error" : unexpected.length ? "warning" : "ok",
    messages,
    missing,
    unexpected,
  };
}

export function missingRequiredTables(tables: (string | null)[], template: UploadTemplate): string[] {
  const present = new Set(tables);
  return template.required.filter((t) => !present.has(t));
}

export function headerCsv(table: string, template: UploadTemplate): string {
  return `${(template.columns[table] ?? []).join(",")}\n`;
}
