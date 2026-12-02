"use client";

import { PlugZap } from "lucide-react";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="px-5 py-16 sm:px-8 lg:px-10">
      <PlugZap size={22} className="text-warning" aria-hidden />
      <h1 className="mt-3 text-[28px] font-medium tracking-[-0.03em] text-ink">Az adatok most nem érhetők el</h1>
      <p className="mt-3 max-w-lg text-[14px] text-ink-2">{error.message || "Ismeretlen hiba."}</p>
      <p className="mt-1 max-w-lg text-[13px] text-ink-2">Ellenőrizd, hogy fut-e az elemzőmotor, majd próbáld újra.</p>
      <button type="button" onClick={reset} className="pill mt-6 h-11 bg-ink font-medium text-white">
        Újrapróbálás
      </button>
    </div>
  );
}
