"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowUpRight, Check, FolderOpen, Plus } from "lucide-react";
import { useState } from "react";

import { StatusText } from "@/components/ui/StatusText";
import type { Tone } from "@/components/ui/Badge";
import { selectUpload } from "@/lib/api/http";
import { dateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { UploadStatus } from "@/types/cri";

export interface FolderAudit {
  upload_id: string;
  label: string | null;
  status: UploadStatus;
  created_at: string;
  finding_count: number | null;
}

export interface ClientFolder {
  id: string;
  name: string;
  country: string | null;
  audits: FolderAudit[];
}

const TONE: Record<UploadStatus, Tone> = { uploaded: "neutral", processing: "accent", ready: "positive", quality_failed: "warning", failed: "negative" };

/** One folder per client; inside, the audits made for it. Opening an audit shows it everywhere. */
export function ClientFolders({ folders, currentUploadId, selectable }: { folders: ClientFolder[]; currentUploadId: string | null; selectable: boolean }) {
  const router = useRouter();
  const currentFolder = folders.find((f) => f.audits.some((a) => a.upload_id === currentUploadId))?.id ?? folders[0]?.id ?? null;
  const [openId, setOpenId] = useState<string | null>(currentFolder);
  const open = folders.find((f) => f.id === openId) ?? null;

  function show(uploadId: string) {
    if (selectable) selectUpload(uploadId);
    router.push("/");
    router.refresh();
  }

  return (
    <div className="flex flex-col gap-6">
      <ul className="grid grid-cols-1 gap-x-4 gap-y-7 pt-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {folders.map((f) => {
          const ready = f.audits.filter((a) => a.status === "ready").length;
          const active = f.id === openId;
          const last = f.audits[0];
          return (
            <li key={f.id}>
              <button type="button" onClick={() => setOpenId(f.id)} aria-pressed={active}
                className={`folder ${active ? "folder-active" : ""} lift w-full text-left`}>
                <span aria-hidden className="folder-tab" />
                <span className="folder-body flex min-h-[148px] flex-col justify-between gap-5 p-5">
                  <span className="flex items-start justify-between gap-3">
                    <span className="min-w-0">
                      <span className="block truncate font-[family-name:var(--font-display)] text-[19px] font-bold tracking-[-0.02em]">{f.name}</span>
                      <span className="folder-sub mt-0.5 block text-[12.5px]">{f.country ? `Ország: ${f.country}` : "\u00a0"}</span>
                    </span>
                    <FolderOpen aria-hidden size={18} strokeWidth={1.6} className="folder-sub mt-1 shrink-0" />
                  </span>
                  <span className="flex items-end justify-between gap-3">
                    <span className="num text-[13px]">
                      <span className="font-semibold">{f.audits.length}</span> audit
                      <span className="folder-sub"> · {ready} elemezhető{f.audits.length - ready > 0 ? `, ${f.audits.length - ready} javítandó` : ""}</span>
                    </span>
                    <span className="folder-sub num text-[12px]">{last ? dateTime(last.created_at) : "még nincs adat"}</span>
                  </span>
                </span>
              </button>
            </li>
          );
        })}
        <li className="pt-3">
          <Link href="/import" className="flex min-h-[148px] flex-col items-center justify-center gap-2 rounded-[10px] border border-dashed border-line-strong text-[13px] text-ink-2 hover:border-ink hover:text-ink">
            <Plus aria-hidden size={18} /> Új ügyfél
          </Link>
        </li>
      </ul>

      {open && (
        <section aria-label={`${open.name}: auditok`} className="card p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-[16px] font-semibold text-ink">{open.name}: auditok</h2>
              <p className="mt-0.5 text-[13px] text-ink-2">A legújabb elöl. A megnyitott audit adatai látszanak minden oldalon.</p>
            </div>
            <Link href="/import" className="pill h-9 border border-line-strong font-medium text-ink hover:border-ink"><Plus aria-hidden size={15} /> Új audit</Link>
          </div>
          {open.audits.length === 0 ? (
            <p className="mt-5 text-[13px] text-ink-2">Ehhez az ügyfélhez még nincs feltöltés. <Link href="/import" className="text-accent hover:underline">Adatimport →</Link></p>
          ) : (
            <ul className="mt-4 flex flex-col">
              {open.audits.map((a) => {
                const current = a.upload_id === currentUploadId;
                return (
                  <li key={a.upload_id} className="grid grid-cols-1 gap-2 border-t border-line py-3.5 sm:grid-cols-[1fr_auto] sm:items-center">
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[14px] font-medium text-ink">
                        {a.label ?? a.upload_id}
                        <StatusText tone={TONE[a.status]}>{t.status[a.status]}</StatusText>
                      </p>
                      <p className="num mt-0.5 text-[12.5px] text-ink-2">Feltöltve: {dateTime(a.created_at)} · azonosító: {a.upload_id}</p>
                    </div>
                    {a.status === "ready" ? (
                      current ? (
                        <span className="inline-flex h-9 items-center gap-1.5 justify-self-start rounded-full bg-lime px-3.5 text-[13px] font-medium text-ink sm:justify-self-end"><Check aria-hidden size={15} /> Megnyitva</span>
                      ) : (
                        <button type="button" onClick={() => show(a.upload_id)} className="pill h-9 justify-self-start bg-ink font-medium text-white hover:bg-[#3a362f] sm:justify-self-end">Megnyitás <ArrowUpRight aria-hidden size={15} /></button>
                      )
                    ) : a.status === "quality_failed" ? (
                      <Link href={`/quality?upload=${a.upload_id}`} className="pill h-9 justify-self-start border border-line-strong font-medium text-ink hover:border-ink sm:justify-self-end">{a.finding_count} hiba megnyitása</Link>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
