"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { FileText, Layers3, LayoutGrid, Menu, Upload, X, Settings2, FolderClosed } from "lucide-react";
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

/** Whose data is on screen. Links to the client folders, where another audit can be opened. */
function SourceChip({ mode, client }: { mode: SourceMode; client: string | null }) {
  return (
    <Link href="/clients" title="Ügyfelek és auditok"
      className="pill h-9 max-w-[11rem] border border-line-strong bg-panel px-3 text-[12.5px] text-ink hover:border-ink sm:max-w-[16rem]">
      <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${mode === "demo" ? "bg-warning" : client ? "bg-positive" : "bg-faint"}`} />
      <span className="truncate font-medium">{client ?? "Nincs megnyitott audit"}</span>
      {mode === "demo" && <span className="shrink-0 text-ink-2">· minta</span>}
    </Link>
  );
}

/** Primary navigation: a segmented track; the current page is the white chip (black is kept for the import action). */
function TopNav() {
  const pathname = usePathname();
  const items = NAV.flatMap((g) => g.items).filter((i) => i.href !== "/import" && i.href !== "/settings");
  return (
    <nav aria-label="Fő navigáció" className="min-w-0 overflow-x-auto">
      <ul className="flex items-center gap-1 rounded-full bg-[#efede8] p-1">
        {items.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`pill h-9 px-3.5 ${active ? "bg-panel font-medium text-ink shadow-[0_1px_2px_rgb(17_19_20/0.08),0_4px_12px_-6px_rgb(17_19_20/0.25)]" : "text-ink-2 hover:bg-panel/60 hover:text-ink"}`}
              >
                <Icon aria-hidden size={15} strokeWidth={1.7} className={active ? "text-ink" : "text-ink-2"} />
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

/** Phone tab bar: the four places used most, plus the import action as the black button. */
function BottomNav() {
  const pathname = usePathname();
  const tabs = [
    { href: "/clients", label: t.nav.clients, icon: FolderClosed },
    { href: "/", label: t.nav.dashboard, icon: LayoutGrid },
    { href: "/analysis", label: t.nav.analysis, icon: Layers3 },
    { href: "/reports", label: t.nav.reports, icon: FileText },
  ];
  return (
    <nav aria-label="Alsó navigáció" className="fixed inset-x-3 bottom-3 z-30 sm:hidden">
      <ul className="flex items-center justify-between rounded-full bg-panel/95 p-1.5 shadow-[0_10px_30px_-10px_rgb(17_19_20/0.35),0_0_0_1px_var(--color-line)] backdrop-blur">
        {tabs.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <li key={href} className="flex-1">
              <Link href={href} aria-current={active ? "page" : undefined}
                className={`flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-full text-[12px] ${active ? "font-semibold text-ink" : "text-ink-2"}`}>
                <Icon aria-hidden size={19} strokeWidth={active ? 2 : 1.7} />
                {label}
              </Link>
            </li>
          );
        })}
        <li>
          <Link href="/import" aria-label={t.nav.import}
            className={`grid h-12 w-12 place-items-center rounded-full ${isActive(pathname, "/import") ? "bg-lime text-ink" : "bg-ink text-white"}`}>
            <Upload aria-hidden size={19} />
          </Link>
        </li>
      </ul>
    </nav>
  );
}

/** Application header: brand, page pills, data source and the import action. */
export function Sidebar({ mode, client = null }: { mode: SourceMode; client?: string | null }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <header className="flex items-center justify-between gap-4 px-4 pb-2 pt-4 sm:px-6 lg:px-8 lg:pt-6">
        <Brand />
        <div className="hidden min-w-0 flex-1 justify-center lg:flex">
          <TopNav />
        </div>
        <div className="flex items-center gap-2">
          <SourceChip mode={mode} client={client} />
          <Link href="/settings" aria-label={t.nav.settings} title={t.nav.settings}
            className="hidden h-9 w-9 place-items-center rounded-full border border-line-strong bg-panel text-ink-2 hover:border-ink hover:text-ink lg:grid">
            <Settings2 aria-hidden size={15} strokeWidth={1.7} />
          </Link>
          <Link href="/import" className="pill hidden h-9 bg-ink text-white hover:bg-ink/85 sm:inline-flex">
            <Upload aria-hidden size={15} strokeWidth={1.8} className="text-lime" />
            {t.nav.import}
          </Link>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="grid h-11 w-11 place-items-center rounded-full border border-line-strong bg-panel text-ink-2 lg:hidden"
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
      <BottomNav />
    </>
  );
}
