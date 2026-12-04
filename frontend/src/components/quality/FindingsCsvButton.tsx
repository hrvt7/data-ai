"use client";

import { Download } from "lucide-react";

import type { QualityFinding } from "@/types/cri";

const COLUMNS: [keyof QualityFinding, string][] = [
  ["source_file", "Forrásfájl"],
  ["source_row", "Sor"],
  ["table", "Tábla"],
  ["category_label", "Hibakategória"],
  ["severity", "Súlyosság"],
  ["column", "Mező"],
  ["value", "Érték"],
  ["reason", "Mi a hiba"],
  ["rule_id", "Szabály"],
];

const cell = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;

/** The full error list as a CSV for the client's IT (Excel-friendly: semicolons, BOM). */
export function FindingsCsvButton({ findings, uploadId }: { findings: QualityFinding[]; uploadId: string }) {
  function download() {
    const lines = [COLUMNS.map(([, label]) => cell(label)).join(";"), ...findings.map((f) => COLUMNS.map(([key]) => cell(f[key])).join(";"))];
    const url = URL.createObjectURL(new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `hibalista_${uploadId}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }
  return (
    <button type="button" onClick={download} className="pill h-11 shrink-0 justify-center border border-white/25 font-medium text-white hover:bg-white/10">
      <Download aria-hidden size={15} /> Hibalista letöltése (CSV)
    </button>
  );
}
