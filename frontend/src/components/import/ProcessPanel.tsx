"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { CircleCheck, Loader2, PlugZap, ShieldAlert, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { MappingEditor } from "@/components/import/MappingEditor";
import { Select } from "@/components/ui/Select";
import { getEngineClient } from "@/lib/api";
import { EngineError } from "@/lib/api/http";
import { hasBlockingIssues, mappingIssues } from "@/lib/mapping";
import type { Client, InspectResult, MappingSpec, UploadDetail } from "@/types/cri";

const NEW = "__new__";

type Step = { kind: "idle" } | { kind: "busy"; message: string } | { kind: "done"; upload: UploadDetail } | { kind: "error"; message: string };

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
            <p className="font-medium text-ink">Feldolgozás a Python-motorral: nincs összekötve</p>
            <p className="text-muted">
              Ez a telepítés demóadattal fut; a fájlok nem hagyják el a böngészőt. Valódi feldolgozáshoz futtasd a felületet helyben a motor API-jával (docs/frontend-architecture.md).
            </p>
          </div>
        </div>
        <button type="button" disabled title="A Python-motor API-ja nincs összekötve"
          className="shrink-0 cursor-not-allowed rounded-sm border border-line-strong bg-canvas px-3 py-1.5 text-[13px] text-faint">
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
        setStep({ kind: "busy", message: "Ügyfél létrehozása…" });
        const created = await api.createClient({ name: newName.trim(), country: newCountry.trim() || undefined });
        target = created.client_id;
        setClients((prev) => [...(prev ?? []), created]);
        setClientId(target);
      }
      setStep({ kind: "busy", message: `${files.length} fájl feltöltése…` });
      const upload = await api.upload(target, files, label.trim() || undefined, mappingMode ? spec : null);
      setStep({ kind: "busy", message: "Feldolgozás a Python-motorban (beolvasás, minőség, validált réteg)…" });
      const processed = await api.process(upload.upload_id);
      setStep({ kind: "done", upload: processed });
      router.refresh();
    } catch (e) {
      setStep({ kind: "error", message: e instanceof EngineError || e instanceof Error ? e.message : String(e) });
    }
  }

  return (
    <div className="mt-6 flex flex-col gap-4 border border-line bg-panel p-4">
      <div className="flex flex-wrap items-end gap-3">
        <Select label="Ügyfél" value={clientId} onChange={setClientId}
          options={[...(clients ?? []).map((c) => ({ value: c.client_id, label: `${c.name} (${c.client_id})` })), { value: NEW, label: "+ Új ügyfél" }]} />
        {clientId === NEW && (
          <>
            <label className="flex flex-col gap-1">
              <span className="eyebrow">Új ügyfél neve</span>
              <input value={newName} onChange={(e) => setNewName(e.target.value)} className="h-8 w-52 rounded-sm border border-line-strong bg-paper px-2 text-[13px]" />
            </label>
            <label className="flex flex-col gap-1">
              <span className="eyebrow">Ország</span>
              <input value={newCountry} maxLength={2} onChange={(e) => setNewCountry(e.target.value.toUpperCase())} className="h-8 w-16 rounded-sm border border-line-strong bg-paper px-2 text-[13px] uppercase" />
            </label>
          </>
        )}
        <label className="flex flex-col gap-1">
          <span className="eyebrow">Megnevezés (opcionális)</span>
          <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="pl. 2026. november ERP-export" className="h-8 w-64 rounded-sm border border-line-strong bg-paper px-2 text-[13px] placeholder:text-faint" />
        </label>
        <button type="button" onClick={run} disabled={blocked}
          className="ml-auto h-8 rounded-sm border border-ink bg-ink px-3 text-[13px] font-medium text-paper hover:bg-ink-2 disabled:cursor-not-allowed disabled:border-line-strong disabled:bg-canvas disabled:text-faint">
          Feltöltés és feldolgozás
        </button>
      </div>
      {inspectError && <p role="alert" className="text-[12.5px] text-negative">{inspectError}</p>}
      {!result && !inspectError && files.length > 0 && <p className="text-[12.5px] text-muted">A fájlok beolvasása a motorban…</p>}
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
  if (step.kind === "busy")
    return (
      <p role="status" className="flex items-center gap-2 text-[13px] text-ink-2">
        <Loader2 size={15} className="animate-spin text-accent" aria-hidden /> {step.message}
      </p>
    );
  if (step.kind === "error")
    return (
      <p role="alert" className="flex items-start gap-2 text-[13px] text-negative">
        <TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden /> {step.message}
      </p>
    );
  const u = step.upload;
  if (u.status === "ready")
    return (
      <p className="flex items-start gap-2 text-[13px] text-ink">
        <CircleCheck size={15} className="mt-0.5 shrink-0 text-positive" aria-hidden />
        <span>{u.upload_id}: hibátlan, a validált rétegbe töltve. <Link href="/" className="text-accent hover:underline">Áttekintés megnyitása →</Link></span>
      </p>
    );
  if (u.status === "quality_failed")
    return (
      <p className="flex items-start gap-2 text-[13px] text-ink">
        <ShieldAlert size={15} className="mt-0.5 shrink-0 text-warning" aria-hidden />
        <span>{u.upload_id}: {u.message}. Az adat nem került elemzésre (ADR 0011). <Link href={`/quality?upload=${u.upload_id}`} className="text-accent hover:underline">Hibalista →</Link></span>
      </p>
    );
  return (
    <p role="alert" className="flex items-start gap-2 text-[13px] text-negative">
      <TriangleAlert size={15} className="mt-0.5 shrink-0" aria-hidden /> {u.upload_id}: {u.message}
    </p>
  );
}
