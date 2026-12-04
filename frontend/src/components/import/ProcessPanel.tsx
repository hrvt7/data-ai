"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { CircleCheck, PlugZap, ShieldAlert, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { MappingEditor } from "@/components/import/MappingEditor";
import { type Phase, ProcessingTile } from "@/components/import/ProcessingTile";
import { Select } from "@/components/ui/Select";
import { getEngineClient } from "@/lib/api";
import { EngineError, selectUpload } from "@/lib/api/http";
import { hasBlockingIssues, mappingIssues } from "@/lib/mapping";
import type { Client, InspectResult, MappingSpec, UploadDetail } from "@/types/cri";

const NEW = "__new__";
/** Processing often takes under a second; keep the tile up long enough to read. */
const MIN_PROCESS_MS = 1400;
/** After the result is shown, move on to where the data is. */
const REDIRECT_MS = 1600;

type Step = { kind: "idle" } | { kind: "busy"; phase: Phase; message: string } | { kind: "done"; upload: UploadDetail } | { kind: "error"; message: string };

/** Sends the selected files to the Python engine and runs the real pipeline. */
export function ProcessPanel({
  files,
  errors,
  missing,
  engineConfigured,
}: {
  files: File[];
  errors: number;
  missing: string[];
  engineConfigured: boolean;
}) {
  const router = useRouter();
  const [clients, setClients] = useState<Client[] | null>(null);
  const [clientId, setClientId] = useState("");
  const [newName, setNewName] = useState("");
  const [newCountry, setNewCountry] = useState("AT");
  const [label, setLabel] = useState("");
  const [step, setStep] = useState<Step>({ kind: "idle" });
  const [inspected, setInspected] = useState<{ key: string; result: InspectResult } | null>(null);
  const [spec, setSpec] = useState<MappingSpec | null>(null);
  const [inspectError, setInspectError] = useState<string | null>(null);
  const statusRef = useRef<HTMLDivElement>(null);

  // Bring the status into view as soon as work starts (the form can be long).
  useEffect(() => {
    if (step.kind !== "idle") statusRef.current?.scrollIntoView?.({ behavior: "smooth", block: "center" });
  }, [step.kind]);

  // When the engine is done, open the result: the overview, or the list of data errors.
  useEffect(() => {
    if (step.kind !== "done") return;
    const u = step.upload;
    const target = u.status === "ready" ? "/" : u.status === "quality_failed" ? `/quality?upload=${u.upload_id}` : null;
    if (!target) return;
    const timer = setTimeout(() => router.push(target), REDIRECT_MS);
    return () => clearTimeout(timer);
  }, [step, router]);

  const filesKey = files.map((f) => `${f.name}:${f.size}:${f.lastModified}`).join("|");
  const inspectClient = clientId && clientId !== NEW ? clientId : undefined;

  useEffect(() => {
    const api = getEngineClient();
    if (!api) return;
    api
      .clients()
      .then((list) => {
        setClients(list);
        setClientId(list[0]?.client_id ?? NEW);
      })
      .catch((e: unknown) => setStep({ kind: "error", message: e instanceof Error ? e.message : String(e) }));
  }, []);

  // Read the selected files in the engine: template or client format (with a suggested mapping).
  useEffect(() => {
    const api = getEngineClient();
    if (!api || !files.length) return;
    let current = true;
    const key = `${filesKey}#${inspectClient ?? ""}`;
    api
      .inspect(files, inspectClient)
      .then((result) => {
        if (!current) return;
        setInspected({ key, result });
        setSpec(result.template ? null : result.suggestion);
        setInspectError(null);
      })
      .catch((e: unknown) => current && setInspectError(e instanceof Error ? e.message : String(e)));
    return () => {
      current = false;
    };
    // filesKey stands for the file list
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filesKey, inspectClient]);

  if (!engineConfigured) {
    return (
      <div className="mt-6 flex flex-col gap-3 border border-line bg-panel p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <PlugZap size={18} className="mt-0.5 shrink-0 text-warning" aria-hidden />
          <div className="text-[13px]">
            <p className="font-medium text-ink">A feldolgozás most nem érhető el</p>
            <p className="text-muted">
              A fájlok formáját ellenőrizzük; a feldolgozás a motor csatlakoztatása után indítható.
            </p>
          </div>
        </div>
        <button type="button" disabled title="Az elemzőmotor nincs csatlakoztatva"
          className="shrink-0 cursor-not-allowed rounded-full border border-line-strong bg-canvas px-3 py-1.5 text-[13px] text-faint">
          Feldolgozás indítása
        </button>
      </div>
    );
  }

  const result = inspected?.key === `${filesKey}#${inspectClient ?? ""}` ? inspected.result : undefined;
  const mappingMode = Boolean(result && !result.template && spec);
  const issues = mappingMode && result && spec ? mappingIssues(spec, result) : [];
  const formatBlocked = mappingMode ? hasBlockingIssues(issues) : errors > 0 || missing.length > 0;
  const blocked = formatBlocked || !result || files.length === 0 || step.kind === "busy" || (clientId === NEW && !newName.trim());

  async function run() {
    const api = getEngineClient();
    if (!api) return;
    try {
      let target = clientId;
      if (target === NEW) {
        setStep({ kind: "busy", phase: "client", message: newName.trim() });
        const created = await api.createClient({ name: newName.trim(), country: newCountry.trim() || undefined });
        target = created.client_id;
        setClients((prev) => [...(prev ?? []), created]);
        setClientId(target);
      }
      setStep({ kind: "busy", phase: "upload", message: `${files.length} fájl` });
      const upload = await api.upload(target, files, label.trim() || undefined, mappingMode ? spec : null);
      setStep({ kind: "busy", phase: "process", message: `${files.length} fájl, ${upload.upload_id}` });
      const [processed] = await Promise.all([
        api.process(upload.upload_id),
        new Promise((resolve) => setTimeout(resolve, MIN_PROCESS_MS)),
      ]);
      if (processed.status === "ready") selectUpload(processed.upload_id);
      setStep({ kind: "done", upload: processed });
      router.refresh();
    } catch (e) {
      setStep({ kind: "error", message: e instanceof EngineError || e instanceof Error ? e.message : String(e) });
    }
  }

  const working = step.kind === "busy" || (step.kind === "done" && step.upload.status !== "failed");
  if (working)
    return (
      <div ref={statusRef} className="mt-6 flex flex-col gap-3">
        <Result step={step} />
      </div>
    );

  return (
    <div ref={statusRef} className="mt-6 flex flex-col gap-4 rounded-[10px] border border-line bg-panel p-4">
      <div className="flex flex-wrap items-end gap-3">
        <Select label="Ügyfél" value={clientId} onChange={setClientId}
          options={[...(clients ?? []).map((c) => ({ value: c.client_id, label: `${c.name} (${c.client_id})` })), { value: NEW, label: "+ Új ügyfél" }]} />
        {clientId === NEW && (
          <>
            <label className="flex flex-col gap-1">
              <span className="eyebrow">Új ügyfél neve</span>
              <input value={newName} onChange={(e) => setNewName(e.target.value)} className="h-9 w-52 rounded-full border border-line-strong bg-paper px-3 text-[13px]" />
            </label>
            <label className="flex flex-col gap-1">
              <span className="eyebrow">Ország</span>
              <input value={newCountry} maxLength={2} onChange={(e) => setNewCountry(e.target.value.toUpperCase())} className="h-9 w-16 rounded-full border border-line-strong bg-paper px-3 text-[13px] uppercase" />
            </label>
          </>
        )}
        <label className="flex flex-col gap-1">
          <span className="eyebrow">Megnevezés (opcionális)</span>
          <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="pl. 2026. november ERP-export" className="h-9 w-64 rounded-full border border-line-strong bg-paper px-3 text-[13px] placeholder:text-faint" />
        </label>
        <button type="button" onClick={run} disabled={blocked}
          className="ml-auto h-9 rounded-full border border-ink bg-ink px-3 text-[13px] font-medium text-paper hover:bg-ink-2 disabled:cursor-not-allowed disabled:border-line-strong disabled:bg-canvas disabled:text-faint">
          Feltöltés és feldolgozás
        </button>
      </div>
      {inspectError && <p role="alert" className="text-[12.5px] text-negative">{inspectError}</p>}
      {!result && !inspectError && files.length > 0 && <p className="text-[12.5px] text-muted">A fájlok beolvasása…</p>}
      {mappingMode && result && spec && (
        <div className="flex flex-col gap-3">
          <div className="text-[13px]">
            <p className="font-medium text-ink">Ügyfélformátum → CRI-sablon</p>
            <p className="text-muted">
              {result.from_saved ? "Az ügyfél mentett hozzárendelését töltöttük be; ellenőrizd." : "Javaslat a fejlécek alapján (magyar, német, angol nevek); ellenőrizd és egészítsd ki."}{" "}
              A hozzárendelés csak oszlopot nevez át, dátumot és tizedesjelet egységesít, kódot fordít – értéket nem talál ki. Feldolgozáskor mentjük az ügyfélhez.
            </p>
          </div>
          <MappingEditor inspect={result} spec={spec} onChange={setSpec} issues={issues} />
        </div>
      )}
      {!mappingMode && result && (errors > 0 || missing.length > 0) && (
        <p className="text-[12.5px] text-muted">Előbb javítsd a hibás fájlokat és pótold a kötelező táblákat.</p>
      )}
      <Result step={step} />
    </div>
  );
}

function Result({ step }: { step: Step }) {
  if (step.kind === "idle") return null;
  if (step.kind === "busy") return <ProcessingTile phase={step.phase} detail={step.message} />;
  if (step.kind === "error")
    return (
      <p role="alert" className="flex items-start gap-2 text-[13px] text-negative">
        <TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden /> {step.message}
      </p>
    );
  const u = step.upload;
  if (u.status === "ready")
    return (
      <div className="flex flex-col gap-3">
      <ProcessingTile phase="ready" detail={u.upload_id} />
      <p className="flex items-start gap-2 text-[13px] text-ink">
        <CircleCheck size={15} className="mt-0.5 shrink-0 text-positive" aria-hidden />
        <span>{u.upload_id}: hibátlan, elemezhető. Megnyitjuk az áttekintést… <Link href="/" className="text-accent hover:underline">Áttekintés megnyitása →</Link></span>
      </p>
      </div>
    );
  if (u.status === "quality_failed")
    return (
      <div className="flex flex-col gap-3">
      <ProcessingTile phase="attention" detail={u.upload_id} />
      <p className="flex items-start gap-2 text-[13px] text-ink">
        <ShieldAlert size={15} className="mt-0.5 shrink-0 text-warning" aria-hidden />
        <span>{u.upload_id}: {u.message}. Az adat nem került elemzésre. Megnyitjuk a hibalistát… <Link href={`/quality?upload=${u.upload_id}`} className="text-accent hover:underline">Hibalista megnyitása →</Link></span>
      </p>
      </div>
    );
  return (
    <p role="alert" className="flex items-start gap-2 text-[13px] text-negative">
      <TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden /> {u.upload_id}: {u.message}
    </p>
  );
}
