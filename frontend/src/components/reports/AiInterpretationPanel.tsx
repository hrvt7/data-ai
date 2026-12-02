"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { getEngineClient } from "@/lib/api";
import { EngineError } from "@/lib/api/http";
import type { Interpretation, InterpretationContent, NumberProblem, ReportLang } from "@/types/cri";

const PAGE_LABELS: Record<string, string> = {
  exec: "Vezetői összefoglaló",
  waterfall: "Árlépcső",
  customers: "Vevői profitabilitás",
  band: "Árszóródás",
  promo: "Akcióértékelés",
  pass: "Áremelés-átvezetés",
  pvm: "Árbevétel-híd",
  plan: "Akcióterv",
  focus: "Vevői adatlap",
};

const input = "w-full rounded-[12px] border border-line-strong bg-panel px-3 py-1.5 text-[13px] text-ink";

/**
 * AI interpretation of one ready upload (ADR 0017): draft with Claude, edit, approve.
 * The engine re-checks every number on save; nothing here computes or validates figures.
 */
export function AiInterpretationPanel({ uploadId, approver }: { uploadId: string; approver: string }) {
  const [lang, setLang] = useState<ReportLang>("hu");
  const key = `${uploadId}:${lang}`;
  const [loaded, setLoaded] = useState<{ key: string; record: Interpretation | null } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [content, setContent] = useState<InterpretationContent | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [problems, setProblems] = useState<NumberProblem[]>([]);

  useEffect(() => {
    const api = getEngineClient();
    if (!api || !uploadId) return;
    let current = true;
    api
      .interpretation(uploadId, lang)
      .then((record) => {
        if (!current) return;
        setLoaded({ key: `${uploadId}:${lang}`, record });
        setContent(record?.content ?? null);
      })
      .catch((e: unknown) => current && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      current = false;
    };
  }, [uploadId, lang]);

  const api = getEngineClient();
  if (!api) return null;
  const record = loaded?.key === key ? loaded.record : undefined;
  const state = busy ? "busy" : record === undefined ? "loading" : record === null ? "empty" : "ready";

  function chooseLang(next: ReportLang) {
    setLang(next);
    setError(null);
    setProblems([]);
  }

  async function run(message: string, action: () => Promise<Interpretation>) {
    setBusy(message);
    setError(null);
    setProblems([]);
    try {
      const next = await action();
      setLoaded({ key, record: next });
      setContent(next.content);
    } catch (e) {
      if (e instanceof EngineError && e.status === 422) {
        setProblems(((e.data as { problems?: NumberProblem[] }) ?? {}).problems ?? []);
      }
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  const draft = () => run("Claude írja a tervezetet… (fél–egy perc)", () => api.draftInterpretation(uploadId, lang));
  const save = (approve: boolean) =>
    content && run(approve ? "Ellenőrzés és jóváhagyás…" : "Ellenőrzés és mentés…", () =>
      api.saveInterpretation(uploadId, lang, content, approve ? approver : undefined));

  const setTitle = (key: string, value: string) => content && setContent({ ...content, titles: { ...content.titles, [key]: value } });
  const setNote = (key: string, value: string) => content && setContent({ ...content, notes: { ...content.notes, [key]: value } });
  const setFinding = (i: number, field: "title" | "finding" | "action", value: string) =>
    content && setContent({ ...content, findings: content.findings.map((f, n) => (n === i ? { ...f, [field]: value } : f)) });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        {(["hu", "de"] as const).map((l) => (
          <button key={l} type="button" onClick={() => chooseLang(l)}
            className={`h-9 rounded-full border px-3.5 text-[13px] ${lang === l ? "border-accent bg-accent-soft text-accent-ink" : "border-line-strong bg-panel text-ink-2"}`}>
            {l === "hu" ? "Magyar" : "Deutsch"}
          </button>
        ))}
        {record && (record.status === "approved"
          ? <Badge tone="positive">Jóváhagyta: {record.approved_by}</Badge>
          : <Badge tone="warning">AI-tervezet</Badge>)}
        {record && <span className="text-[12px] text-muted">{record.check.numbers} szám ellenőrizve · {record.model}</span>}
      </div>

      {state === "loading" && !error && <p className="text-[13px] text-muted">Betöltés…</p>}
      {busy && <p className="flex items-center gap-2 text-[13px] text-ink-2"><Loader2 size={14} className="animate-spin" />{busy}</p>}
      {error && <p className="text-[13px] text-negative">{error}</p>}
      {problems.length > 0 && (
        <ul className="list-disc pl-5 text-[12.5px] text-negative">
          {problems.map((p) => <li key={`${p.where}-${p.number}`}>{p.where}: a(z) {p.number} nem szerepel a kiszámolt eredmények között.</li>)}
        </ul>
      )}

      {state === "empty" && (
        <div className="flex flex-col items-start gap-2">
          <p className="text-[13px] text-ink-2">Még nincs AI-értelmezés ehhez a feltöltéshez. Claude csak a motor kiszámolt eredményeit kapja meg; minden számát automatikus ellenőrzés veti össze velük.</p>
          <button type="button" onClick={draft} className="inline-flex h-9 items-center gap-1.5 rounded-full bg-accent px-3 text-[13px] font-medium text-white hover:bg-accent-ink">
            <Sparkles size={14} aria-hidden />AI-tervezet készítése
          </button>
        </div>
      )}

      {record && content && state === "ready" && (
        <>
          {record.dropped.length > 0 && (
            <p className="text-[12.5px] text-warning">{record.dropped.length} szövegrészt az ellenőrzés elvetett (ismeretlen szám): {record.dropped.join(", ")}.</p>
          )}
          <section className="flex flex-col gap-3">
            <p className="eyebrow">Megállapítások és javaslatok</p>
            {content.findings.map((f, i) => (
              <div key={i} className="grid gap-1.5 border-l-2 border-accent pl-3">
                <input aria-label={`Megállapítás ${i + 1} címe`} className={`${input} font-medium`} value={f.title} onChange={(e) => setFinding(i, "title", e.target.value)} />
                <textarea aria-label={`Megállapítás ${i + 1}`} className={input} rows={3} value={f.finding} onChange={(e) => setFinding(i, "finding", e.target.value)} />
                <textarea aria-label={`Javaslat ${i + 1}`} className={input} rows={2} value={f.action} onChange={(e) => setFinding(i, "action", e.target.value)} />
              </div>
            ))}
          </section>
          <section className="flex flex-col gap-3">
            <p className="eyebrow">Oldalcímek és értelmezések</p>
            {record.pages.map((key) => (
              <div key={key} className="grid gap-1.5">
                <span className="text-[12px] font-medium text-ink-2">{PAGE_LABELS[key] ?? key}</span>
                <input aria-label={`${PAGE_LABELS[key] ?? key} címe`} className={input} value={content.titles[key] ?? ""} placeholder="(szabályalapú cím marad)" onChange={(e) => setTitle(key, e.target.value)} />
                <textarea aria-label={`${PAGE_LABELS[key] ?? key} értelmezése`} className={input} rows={2} value={content.notes[key] ?? ""} placeholder="(nincs értelmezés)" onChange={(e) => setNote(key, e.target.value)} />
              </div>
            ))}
          </section>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={() => save(false)} className="h-9 rounded-full border border-line-strong bg-panel px-3 text-[13px] text-ink hover:border-accent">Mentés tervezetként</button>
            <button type="button" disabled={!approver.trim()} onClick={() => save(true)}
              className="h-9 rounded-full bg-accent px-3 text-[13px] font-medium text-white hover:bg-accent-ink disabled:cursor-not-allowed disabled:opacity-40">
              Jóváhagyás{approver.trim() ? `: ${approver.trim()}` : " (add meg a nevet fent)"}
            </button>
            <button type="button" onClick={draft} className="h-9 rounded-full px-3 text-[13px] text-ink-2 hover:text-accent">Új AI-tervezet</button>
          </div>
        </>
      )}
    </div>
  );
}
