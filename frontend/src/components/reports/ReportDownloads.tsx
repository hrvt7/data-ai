"use client";

import { FileDown } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { AiInterpretationPanel } from "@/components/reports/AiInterpretationPanel";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { getEngineClient } from "@/lib/api";
import type { UploadDetail } from "@/types/cri";

const LANGS = [
  { lang: "de", label: "Deutsch", note: "ügyfélnek" },
  { lang: "hu", label: "Magyar", note: "ellenőrzéshez" },
] as const;

const REPORTS = [
  { kind: "premium", title: "Net Revenue Check", desc: "Fekvő riport a vezetőségnek: visszanyerhető összeg, akciócímek, akcióterv." },
  { kind: "detail", title: "Részletes melléklet", desc: "A teljes táblák: árlépcső, vevők, PVM, akciók, árszivárgás." },
  { kind: "pulse", title: "Commercial Pulse", desc: "Havi követés: a hónap az előző év azonos hónapjához, figyelendő pontok." },
] as const;

const DEMO_FILES = {
  premium: { de: "/demo/net-revenue-check-demo_de.pdf", hu: "/demo/net-revenue-check-demo_hu.pdf" },
  detail: { de: "/demo/net-revenue-check-demo-detail_de.pdf", hu: "/demo/net-revenue-check-demo-detail_hu.pdf" },
  pulse: { de: "/demo/commercial-pulse-demo_de.pdf", hu: "/demo/commercial-pulse-demo_hu.pdf" },
};

/** One report: what it is, the client-language PDF as the primary action, Hungarian as the check copy. */
function ReportCard({ title, desc, hrefs, extra }: {
  title: string;
  desc: string;
  hrefs: Record<"de" | "hu", string>;
  extra?: ReactNode;
}) {
  return (
    <li className="flex flex-col justify-between gap-5 rounded-[var(--radius-md)] border border-line bg-panel p-5">
      <div>
        <p className="text-[15px] font-semibold text-ink">{title}</p>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-2">{desc}</p>
        {extra}
      </div>
      <div className="flex flex-wrap gap-2">
        {LANGS.map((l, i) => (
          <a key={l.lang} href={hrefs[l.lang]} download
            className={`pill h-10 ${i === 0 ? "bg-ink text-white hover:bg-accent" : "border border-line-strong bg-panel text-ink hover:border-ink"}`}>
            <FileDown size={15} aria-hidden /> {l.label} PDF <span className={`text-[12px] ${i === 0 ? "text-white/70" : "text-ink-2"}`}>· {l.note}</span>
          </a>
        ))}
      </div>
    </li>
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
      <div className="flex flex-col gap-4">
        <p className="flex flex-wrap items-center gap-2 text-[13px] text-ink-2">
          <Badge tone="warning">Szintetikus demó</Badge> Az Alpenkorn Foods kitalált adataiból készült tervezetek. Valódi ügyfél riportjához a helyi motor kell.
        </p>
        <ul className="grid grid-cols-1 gap-3 lg:grid-cols-3">
          {REPORTS.map((r) => <ReportCard key={r.kind} title={r.title} desc={r.desc} hrefs={DEMO_FILES[r.kind]} />)}
        </ul>
        <div className="rounded-[var(--radius-md)] border border-dashed border-line-strong p-5">
          <p className="text-[15px] font-semibold text-ink">AI-értelmezés</p>
          <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-2">
            A motorral érhető el: a Claude a riport számaiból oldalankénti magyarázatot ír. Minden számát a motor eredményeivel ellenőrizzük, és tervezet marad, amíg Fruzsina jóvá nem hagyja; csak jóváhagyva kerül a fekvő riportba.
          </p>
        </div>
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
            className="h-9 w-52 rounded-full border border-line-strong bg-panel px-3.5 text-[13px] text-ink [@media(pointer:coarse)]:h-11"
          />
        </label>
      </div>
      <ul className="grid grid-cols-1 gap-3 lg:grid-cols-3">
        {REPORTS.map((r) => (
          <ReportCard key={r.kind} title={r.title} desc={r.desc}
            hrefs={{
              de: r.kind === "pulse" ? api.pulseUrl(uploadId, "de", month, approved) : api.reportUrl(uploadId, "de", approved, r.kind),
              hu: r.kind === "pulse" ? api.pulseUrl(uploadId, "hu", month, approved) : api.reportUrl(uploadId, "hu", approved, r.kind),
            }}
            extra={r.kind === "pulse" ? (
              <label className="mt-3 flex flex-wrap items-center gap-2 text-[12.5px] text-ink-2">
                Hónap
                <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} aria-label="Commercial Pulse hónapja"
                  className="h-9 rounded-full border border-line-strong bg-panel px-3 text-[13px] text-ink" />
                {month ? null : <span>üresen: a legutolsó hónap</span>}
              </label>
            ) : undefined}
          />
        ))}
      </ul>
      <div>{approved ? <Badge tone="positive">Jóváhagyott: {approved}</Badge> : <Badge tone="negative">Tervezet</Badge>}</div>
      <p className="text-[12.5px] text-ink-2">
        Ügyfélnek csak Fruzsina jóváhagyásával mehet ki. A riport minden száma a motorból jön; a letöltést a feltöltés naplója rögzíti. Ha van AI-értelmezés, a fekvő riport tartalmazza, tervezetként vagy jóváhagyottként jelölve.
      </p>
      <div className="mt-2 border-t border-line pt-4">
        <p className="mb-3 text-[14px] font-medium text-ink">AI-értelmezés</p>
        <AiInterpretationPanel uploadId={uploadId} approver={approved} />
      </div>
    </div>
  );
}
