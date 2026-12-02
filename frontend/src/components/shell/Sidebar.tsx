"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Upload, X } from "lucide-react";
import { useState } from "react";

import { t } from "@/lib/i18n";
import { NAV, isActive } from "@/lib/nav";

export type SourceMode = "demo" | "api";

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2.5" aria-label={t.app.fullName}>
      <span aria-hidden className="grid h-9 w-9 place-items-center rounded-full bg-ink text-[12px] font-semibold tracking-[0.04em] text-lime">
        CRI
      </span>
      <span className="hidden text-[11px] leading-[1.15] text-muted xl:block">
        Commercial &amp;
        <br />
        Revenue Intelligence
      </span>
    </Link>
  );
}

function SourceChip({ mode }: { mode: SourceMode }) {
  return (
    <span className="pill h-8 border border-line-strong bg-panel/70 px-3 text-[12px] text-ink-2">
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${mode === "demo" ? "bg-warning" : "bg-positive"}`} />
      {mode === "demo" ? "Demó" : "Motor"}
    </span>
  );
}

/** Primary navigation: one row of pills; the current page is the black pill. */
function TopNav() {
  const pathname = usePathname();
  const items = NAV.flatMap((g) => g.items).filter((i) => i.href !== "/import");
  return (
    <nav aria-label="Fő navigáció" className="min-w-0 overflow-x-auto">
      <ul className="flex items-center gap-1 rounded-full bg-panel/80 p-1 shadow-[inset_0_0_0_1px_var(--color-line)]">
        {items.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`pill h-9 px-3.5 ${active ? "bg-ink text-white shadow-[0_6px_16px_-8px_rgb(17_19_20/0.6)]" : "text-ink-2 hover:bg-paper hover:text-ink"}`}
              >
                <Icon aria-hidden size={15} strokeWidth={1.7} className={active ? "text-lime" : "text-muted"} />
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function MobileNav({ onNavigate }: { onNavigate: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Fő navigáció" className="flex flex-col gap-6">
      {NAV.map((group) => (
        <div key={group.label}>
          <p className="eyebrow px-2 pb-2">{group.label}</p>
          <ul className="flex flex-col gap-1">
            {group.items.map(({ href, label, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center gap-3 rounded-full px-3 py-2.5 text-[14px] ${active ? "bg-ink text-white" : "text-ink-2 hover:bg-paper"}`}
                  >
                    <Icon aria-hidden size={16} strokeWidth={1.7} className={active ? "text-lime" : "text-muted"} />
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/** Application header: brand, page pills, data source and the import action. */
export function Sidebar({ mode }: { mode: SourceMode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <header className="flex items-center justify-between gap-4 px-4 pb-2 pt-4 sm:px-6 lg:px-8 lg:pt-6">
        <Brand />
        <div className="hidden min-w-0 flex-1 justify-center lg:flex">
          <TopNav />
        </div>
        <div className="flex items-center gap-2">
          <SourceChip mode={mode} />
          <Link href="/import" className="pill hidden h-9 bg-ink text-white hover:bg-ink/85 sm:inline-flex">
            <Upload aria-hidden size={15} strokeWidth={1.8} className="text-lime" />
            {t.nav.import}
          </Link>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="grid h-9 w-9 place-items-center rounded-full border border-line-strong bg-panel text-ink-2 lg:hidden"
            aria-label={t.app.menu}
            aria-expanded={open}
          >
            <Menu size={17} strokeWidth={1.7} />
          </button>
        </div>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
          <button type="button" aria-label={t.app.close} className="absolute inset-0 bg-ink/25 backdrop-blur-[2px]" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-2 left-2 flex w-[290px] flex-col gap-7 overflow-y-auto rounded-[28px] bg-panel p-5 shadow-[var(--shadow-sheet)]">
            <div className="flex items-center justify-between">
              <Brand />
              <button type="button" onClick={() => setOpen(false)} aria-label={t.app.close} className="grid h-9 w-9 place-items-center rounded-full bg-paper text-muted">
                <X size={17} />
              </button>
            </div>
            <MobileNav onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}
    </>
  );
}
