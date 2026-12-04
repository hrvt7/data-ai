import Link from "next/link";

import type { Tone } from "@/components/ui/Badge";
import { StatusText } from "@/components/ui/StatusText";
import { bytes, dateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { UploadStatus, UploadSummary } from "@/types/cri";

const tone: Record<UploadStatus, Tone> = { uploaded: "neutral", processing: "accent", ready: "positive", quality_failed: "warning", failed: "negative" };

export function UploadHistory({ uploads }: { uploads: UploadSummary[] }) {
  return (
    <ul className="flex flex-col">
      {uploads.map((u) => (
        <li key={u.upload_id} className="grid grid-cols-1 gap-2 border-b border-line py-3 sm:grid-cols-[1fr_auto] sm:items-center">
          <div className="min-w-0">
            <p className="flex flex-wrap items-center gap-2 text-[13px] font-medium text-ink">
              {u.label ?? u.upload_id} <StatusText tone={tone[u.status]}>{t.status[u.status]}</StatusText>
            </p>
            <p className="num text-[12px] text-ink-2">
              {u.upload_id} · {u.file_count} fájl · {bytes(u.size_bytes)} · {dateTime(u.created_at)}
            </p>
          </div>
          <div className="text-[12.5px] text-ink-2">
            {u.status === "quality_failed" ? (
              <Link href={`/quality?upload=${u.upload_id}`} className="pill h-9 border border-line-strong font-medium text-ink hover:border-ink">{u.finding_count} hiba megnyitása</Link>
            ) : u.status === "ready" ? (
              <Link href="/clients" className="pill h-9 border border-line-strong font-medium text-ink hover:border-ink">Megnyitás az Ügyfeleknél</Link>
            ) : (
              u.message
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
