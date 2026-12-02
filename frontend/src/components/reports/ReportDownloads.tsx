"use client";

import { FileDown } from "lucide-react";
import { useEffect, useState } from "react";

import { AiInterpretationPanel } from "@/components/reports/AiInterpretationPanel";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { getEngineClient } from "@/lib/api";
import type { UploadDetail } from "@/types/cri";

const LANGS = [
  { lang: "de", label: "Deutsch (ügyfélnek)" },
  { lang: "hu", label: "Magyar (ellenőrzéshez)" },
] as const;

const KINDS = [
  { kind: "premium", label: "Riport (fekvő)" },
  { kind: "detail", label: "Részletes melléklet" },
] as const;

const DEMO_FILES = {
  premium: { de: "/demo/net-revenue-check-demo_de.pdf", hu: "/demo/net-revenue-check-demo_hu.pdf" },
  detail: { de: "/demo/net-revenue-check-demo-detail_de.pdf", hu: "/demo/net-revenue-check-demo-detail_hu.pdf" },
  pulse: { de: "/demo/commercial-pulse-demo_de.pdf", hu: "/demo/commercial-pulse-demo_hu.pdf" },
};

function DownloadRow({ label, links }: { label: string; links: { href: string; label: string }[] }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="w-40 text-[13px] font-medium text-ink">{label}</span>
      {links.map((l) => <DownloadLink key={l.href} href={l.href} label={l.label} />)}
    </div>
  );
}

function DownloadLink({ href, label }: { href: string; label: string }) {
  return (
    <a
      href={href}
      download
      className="inline-flex h-8 items-center gap-1.5 rounded-sm border border-line-strong bg-panel px-2.5 text-[13px] font-medium text-ink hover:border-accent hover:text-accent"
    >
      <FileDown size={14} aria-hidden />
      PDF · {label}
    </a>
  );
}

/**
 * Net Revenue Check PDF downloads. With the engine: any ready upload, as a draft or
 * with the approver's name (the engine writes the PDF and logs it). Without the
 * engine: the synthetic demo report the engine exported.
 */
export function ReportDownloads({ engineConfigured }: { engineConfigured: boolean }) {
  const [uploads, setUploads] = useState<UploadDetail[] | null>(null);
  const [uploadId, setUploadId] = useState("");
  const [approver, setApprover] = useState("");
  const [month, setMonth] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const api = getEngineClient();
    if (!api) return;
    api
      .uploads()
      .then((list) => {
        const ready = list.filter((u) => u.status === "ready");
        setUploads(ready);
        setUploadId(ready[0]?.upload_id ?? "");
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  if (!engineConfigured) {
    return (
      <div className="flex flex-col gap-2">
        {KINDS.map((k) => (
          <DownloadRow key={k.kind} label={k.label} links={LANGS.map((l) => ({ href: DEMO_FILES[k.kind][l.lang], label: l.label }))} />
        ))}
        <DownloadRow label="Commercial Pulse (havi)" links={LANGS.map((l) => ({ href: DEMO_FILES.pulse[l.lang], label: l.label }))} />
        <div><Badge tone="warning">Szintetikus demó</Badge></div>
        <p className="text-[12px] text-muted">
          Az Alpenkorn Foods szimulátor kitalált adataiból, a Python-motorral készült tervezet. Valódi ügyfél riportjához a helyi motor kell.
        </p>
      </div>
    );
  }

  const api = getEngineClient();
  if (error) return <p className="text-[13px] text-negative">{error}</p>;
  if (uploads === null) return <p className="text-[13px] text-muted">Feltöltések betöltése…</p>;
  if (!uploads.length || !api) {
    return <p className="text-[13px] text-ink-2">Még nincs hibátlanul feldolgozott feltöltés; riport csak „kész” állapotú adatból készül.</p>;
  }
  const approved = approver.trim();
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-3">
        <Select
          label="Feltöltés"
          value={uploadId}
          onChange={setUploadId}
          options={uploads.map((u) => ({ value: u.upload_id, label: `${u.client_name} · ${u.label ?? u.upload_id}` }))}
        />
        <label className="flex min-w-0 flex-col gap-1">
          <span className="eyebrow">Jóváhagyta</span>
          <input
            value={approver}
            onChange={(e) => setApprover(e.target.value)}
            placeholder="üresen: tervezet"
            className="h-8 w-48 rounded-sm border border-line-strong bg-panel px-2 text-[13px] text-ink"
          />
        </label>
      </div>
      {KINDS.map((k) => (
        <DownloadRow key={k.kind} label={k.label} links={LANGS.map((l) => ({ href: api.reportUrl(uploadId, l.lang, approved, k.kind), label: l.label }))} />
      ))}
      <div className="flex flex-wrap items-center gap-2">
        <DownloadRow label="Commercial Pulse (havi)" links={LANGS.map((l) => ({ href: api.pulseUrl(uploadId, l.lang, month, approved), label: l.label }))} />
        <label className="flex items-center gap-1.5 text-[12px] text-muted">
          hónap
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} aria-label="Commercial Pulse hónapja"
            className="h-8 rounded-sm border border-line-strong bg-panel px-2 text-[13px] text-ink" />
        </label>
        <span className="text-[12px] text-muted">{month ? "" : "üresen: a legutolsó hónap"}</span>
      </div>
      <div>{approved ? <Badge tone="positive">Jóváhagyott: {approved}</Badge> : <Badge tone="negative">Tervezet</Badge>}</div>
      <p className="text-[12px] text-muted">
        Ügyfélnek csak Fruzsina jóváhagyásával mehet ki. A riport minden száma a motorból jön; a letöltést a feltöltés naplója rögzíti. Ha van AI-értelmezés, a fekvő riport tartalmazza, tervezetként vagy jóváhagyottként jelölve.
      </p>
      <div className="mt-2 border-t border-line pt-4">
        <p className="mb-3 text-[14px] font-medium text-ink">AI-értelmezés</p>
        <AiInterpretationPanel uploadId={uploadId} approver={approved} />
      </div>
    </div>
  );
}
