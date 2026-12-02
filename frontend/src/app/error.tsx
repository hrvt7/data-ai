"use client";

import { PlugZap } from "lucide-react";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="px-5 py-16 sm:px-8 lg:px-10">
      <PlugZap size={22} className="text-warning" aria-hidden />
      <h1 className="mt-3 font-serif text-[28px] text-ink">Az adatok most nem tölthetők be</h1>
      <p className="mt-3 max-w-lg text-[14px] text-ink-2">{error.message || "Ismeretlen hiba."}</p>
      <p className="mt-1 max-w-lg text-[13px] text-muted">
        Ha a felület a helyi Python-motorhoz kapcsolódik, indítsd el: <code>uv run --group api cri serve</code>
      </p>
      <button type="button" onClick={reset} className="mt-6 rounded-full border border-ink bg-ink px-3 py-1.5 text-[13px] text-paper">
        Újrapróbálás
      </button>
    </div>
  );
}
