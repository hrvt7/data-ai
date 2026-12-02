import Link from "next/link";
import { Database } from "lucide-react";

import { getDataSource } from "@/lib/api";

/** Tells on every page where the numbers come from: synthetic demo or a real upload. */
export async function SourceNotice() {
  const source = getDataSource();
  const meta = await source.meta();
  // The header's "Demó" chip marks the built-in sample data; no banner on top of every page.
  if (source.kind === "demo") return null;
  const current = meta.uploads.find((u) => u.upload_id === meta.current_upload_id);
  return (
    <div role="note" className="px-4 pt-2 sm:px-6 lg:px-10">
      <p className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-full bg-accent-soft px-3.5 py-1.5 text-[12px] text-ink-2">
        <span className="inline-flex items-center gap-1.5 font-medium text-accent-ink">
          <Database size={13} strokeWidth={1.9} aria-hidden /> Adatforrás
        </span>
        <span className="text-muted">·</span>
        {current ? (
          <span>{meta.company} · {current.label ?? current.upload_id} ({current.upload_id})</span>
        ) : (
          <span>Még nincs hibátlanul feldolgozott feltöltés. <Link href="/import" className="font-medium text-ink underline-offset-2 hover:underline">Adatimport →</Link></span>
        )}
      </p>
    </div>
  );
}
