"use client";

import { Download } from "lucide-react";

import { toCsv } from "@/lib/csv";

export function ExportButton({ fileName, headers, rows }: { fileName: string; headers: string[]; rows: (string | number | null)[][] }) {
  return (
    <button
      type="button"
      onClick={() => {
        const url = URL.createObjectURL(new Blob([toCsv(headers, rows)], { type: "text/csv;charset=utf-8" }));
        const a = document.createElement("a");
        a.href = url;
        a.download = fileName;
        a.click();
        URL.revokeObjectURL(url);
      }}
      className="inline-flex h-9 items-center gap-1.5 rounded-full border border-line-strong bg-panel px-3.5 text-[12.5px] text-ink-2 hover:border-ink-2/40 hover:text-ink"
    >
      <Download size={13} /> CSV export
    </button>
  );
}
