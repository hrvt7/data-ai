"use client";

import { ChevronDown, Loader2, Sparkles } from "lucide-react";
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

const input = "w-full rounded-[12px] border border-line-strong bg-panel px-3 py-2 text-[13.5px] leading-[1.55] text-ink focus:border-violet";
const rows = (text: string | undefined, min: number) => Math.max(min, Math.ceil((text ?? "").length / 88));

function Part({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="grid gap-1">
      <span className="text-[12px] font-semibold text-ink">{label}{hint && <span className="font-normal text-muted"> · {hint}</span>}</span>
      {children}
    </label>
  );
}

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

  const draft = () => run("Claude írja a tervezetet… (egy–két perc)", () => api.draftInterpretation(uploadId, lang));
  const save = (approve: boolean) =>
    content && run(approve ? "Ellenőrzés és jóváhagyás…" : "Ellenőrzés és mentés…", () =>
      api.saveInterpretation(uploadId, lang, content, approve ? approver : undefined));

  const setTitle = (key: string, value: string) => content && setContent({ ...content, titles: { ...content.titles, [key]: value } });
  const setNote = (key: string, value: string) => content && setContent({ ...content, notes: { ...content.notes, [key]: value } });
  const setExplanation = (key: string, value: string) => content && setContent({ ...content, explanations: { ...(content.explanations ?? {}), [key]: value } });
  const setFinding = (i: number, field: "title" | "finding" | "why" | "action", value: string) =>
    content && setContent({ ...content, findings: content.findings.map((f, n) => (n === i ? { ...f, [field]: value } : f)) });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        {(["hu", "de"] as const).map((l) => (
          <button key={l} type="button" onClick={() => chooseLang(l)}
            className={`h-9 rounded-full border px-3.5 text-[13px] ${lang === l ? "border-ink bg-ink text-white" : "border-line-strong bg-panel text-ink-2"}`}>
            {l === "hu" ? "Magyar" : "Deutsch"}
          </button>
        ))}
        {record && (record.status === "approved"
          ? <Badge tone="positive">Jóváhagyta: {record.approved_by}</Badge>
          : <span className="inline-flex h-7 items-center gap-1.5 rounded-[8px] bg-violet-soft px-2.5 text-[12px] font-medium text-violet"><Sparkles aria-hidden size={12} /><span>AI-tervezet</span></span>)}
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
          <p className="text-[13px] text-ink-2">Még nincs AI-értelmezés ehhez a feltöltéshez. Claude csak a kiszámolt eredményeket kapja meg, és minden számát automatikusan ellenőrizzük.</p>
          <button type="button" onClick={draft} className="pill h-10 bg-ink font-medium text-white hover:bg-[#3a362f]">
            <Sparkles size={14} aria-hidden className="text-lime" />AI-tervezet készítése
          </button>
        </div>
      )}

      {record && content && state === "ready" && (
        <>
          {record.dropped.length > 0 && (
            <p className="text-[12.5px] text-warning">{record.dropped.length} szövegrészt az ellenőrzés elvetett (ismeretlen szám): {record.dropped.join(", ")}.</p>
          )}
          <section className="flex flex-col gap-3">
            <div>
              <h3 className="text-[15px] font-semibold text-ink">Megállapítások és javaslatok</h3>
              <p className="text-[12.5px] text-ink-2">Pénzben a legnagyobb elöl. Mindegyiknél külön áll, mit mutat az adat, mi lehet mögötte, és mi a teendő.</p>
            </div>
            {content.findings.map((f, i) => (
              <article key={i} className="grid gap-3 rounded-[10px] border border-line bg-paper p-4 sm:grid-cols-[2rem_1fr]">
                <span aria-hidden className="num grid h-8 w-8 place-items-center rounded-full bg-violet-soft text-[13px] font-semibold text-violet">{i + 1}</span>
                <div className="grid gap-3">
                  <input aria-label={`Megállapítás ${i + 1} címe`} className={`${input} text-[15px] font-semibold`} value={f.title} onChange={(e) => setFinding(i, "title", e.target.value)} />
                  <Part label="Mit mutat az adat">
                    <textarea aria-label={`Megállapítás ${i + 1}`} className={input} rows={rows(f.finding, 2)} value={f.finding} onChange={(e) => setFinding(i, "finding", e.target.value)} />
                  </Part>
                  <Part label="Mi áll mögötte" hint="szakmai értelmezés, nem mért tény">
                    <textarea aria-label={`Magyarázat ${i + 1}`} className={input} rows={rows(f.why, 2)} value={f.why ?? ""} placeholder="(nincs magyarázat; új AI-tervezet kérésével készül)" onChange={(e) => setFinding(i, "why", e.target.value)} />
                  </Part>
                  <Part label="Teendő">
                    <textarea aria-label={`Javaslat ${i + 1}`} className={input} rows={rows(f.action, 2)} value={f.action} onChange={(e) => setFinding(i, "action", e.target.value)} />
                  </Part>
                </div>
              </article>
            ))}
          </section>
          <section className="flex flex-col gap-2">
            <div>
              <h3 className="text-[15px] font-semibold text-ink">Oldalanként: cím, rövid értelmezés, szakmai magyarázat</h3>
              <p className="text-[12.5px] text-ink-2">A cím és a rövid értelmezés a riportba kerül. A szakmai magyarázat csak itt látszik: hogyan olvasd az ábrát, mi okozza a mintát, mit ellenőrizz az ügyfélnél.</p>
            </div>
            {record.pages.map((key, n) => (
              <details key={key} open={n === 0} className="group rounded-[10px] border border-line bg-paper">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 text-[13.5px] font-medium text-ink">
                  <span className="min-w-0"><span className="text-ink-2">{PAGE_LABELS[key] ?? key}</span>{content.titles[key] && <span className="ml-2 font-normal text-ink">{content.titles[key]}</span>}</span>
                  <ChevronDown aria-hidden size={16} className="shrink-0 text-ink-2 transition-transform group-open:rotate-180" />
                </summary>
                <div className="grid gap-3 border-t border-line p-4">
                  <Part label="Oldalcím" hint="a riportban">
                    <input aria-label={`${PAGE_LABELS[key] ?? key} címe`} className={input} value={content.titles[key] ?? ""} placeholder="(szabályalapú cím marad)" onChange={(e) => setTitle(key, e.target.value)} />
                  </Part>
                  <Part label="Rövid értelmezés" hint="a riportban">
                    <textarea aria-label={`${PAGE_LABELS[key] ?? key} értelmezése`} className={input} rows={rows(content.notes[key], 2)} value={content.notes[key] ?? ""} placeholder="(nincs értelmezés)" onChange={(e) => setNote(key, e.target.value)} />
                  </Part>
                  <Part label="Szakmai magyarázat" hint="csak itt, az elemzőnek">
                    <textarea aria-label={`${PAGE_LABELS[key] ?? key} szakmai magyarázata`} className={input} rows={rows(content.explanations?.[key], 3)} value={content.explanations?.[key] ?? ""} placeholder="(nincs magyarázat; új AI-tervezet kérésével készül)" onChange={(e) => setExplanation(key, e.target.value)} />
                  </Part>
                </div>
              </details>
            ))}
          </section>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={() => save(false)} className="pill h-9 border border-line-strong bg-panel text-ink hover:border-ink">Mentés tervezetként</button>
            <button type="button" disabled={!approver.trim()} onClick={() => save(true)}
              className="pill h-9 bg-ink font-medium text-white hover:bg-[#3a362f] disabled:cursor-not-allowed disabled:opacity-40">
              Jóváhagyás{approver.trim() ? `: ${approver.trim()}` : " (add meg a nevet fent)"}
            </button>
            <button type="button" onClick={draft} className="pill h-9 text-ink-2 hover:text-ink">Új AI-tervezet</button>
          </div>
        </>
      )}
    </div>
  );
}
