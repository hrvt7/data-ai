"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { useState } from "react";

import { t } from "@/lib/i18n";
import { NAV, isActive } from "@/lib/nav";

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Fő navigáció" className="flex flex-col gap-6">
      {NAV.map((group) => (
        <div key={group.label}>
          <p className="eyebrow px-3 pb-2">{group.label}</p>
          <ul className="flex flex-col">
            {group.items.map(({ href, label, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={`group relative flex items-center gap-2.5 rounded-sm px-3 py-[7px] text-[13.5px] transition-colors ${
                      active
                        ? "bg-panel font-medium text-ink shadow-[inset_0_0_0_1px_var(--color-line)]"
                        : "text-ink-2 hover:bg-paper hover:text-ink"
                    }`}
                  >
                    {active && (
                      <span aria-hidden className="absolute inset-y-1.5 left-0 w-[2px] rounded-full bg-accent" />
                    )}
                    <Icon
                      aria-hidden
                      size={16}
                      strokeWidth={1.6}
                      className={active ? "text-accent" : "text-muted group-hover:text-ink-2"}
                    />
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

function Brand() {
  return (
    <Link href="/" className="flex items-baseline gap-2 px-3" aria-label={t.app.fullName}>
      <span className="font-serif text-[26px] leading-none tracking-tight text-ink">CRI</span>
      <span className="text-[10.5px] leading-tight text-muted">
        Commercial &amp;
        <br />
        Revenue Intelligence
      </span>
    </Link>
  );
}

export type SourceMode = "demo" | "api";

function Footer({ mode }: { mode: SourceMode }) {
  return (
    <div className="space-y-3 px-3 text-[12px] text-muted">
      <div className="border-t border-line pt-3">
        <p className="eyebrow mb-1">Adatforrás</p>
        <p className="text-ink">{mode === "demo" ? "Alpenkorn Foods" : "Python-motor (helyi API)"}</p>
        <p>{mode === "demo" ? t.app.demoBadge : "Valódi feltöltések"}</p>
      </div>
      <p className="flex items-center gap-2">
        <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${mode === "demo" ? "bg-warning" : "bg-positive"}`} />
        {mode === "demo" ? t.app.engineOffline : "A Python-motor API-ja összekötve"}
      </p>
    </div>
  );
}

export function Sidebar({ mode }: { mode: SourceMode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      {/* Desktop */}
      <aside className="sticky top-0 hidden h-dvh w-[236px] shrink-0 flex-col justify-between border-r border-line bg-canvas py-6 lg:flex">
        <div className="flex flex-col gap-8">
          <Brand />
          <NavList />
        </div>
        <Footer mode={mode} />
      </aside>

      {/* Mobile and tablet */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-canvas/95 px-4 py-3 backdrop-blur lg:hidden">
        <Brand />
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="rounded-sm border border-line px-2.5 py-1.5 text-ink-2"
          aria-label={t.app.menu}
          aria-expanded={open}
        >
          <Menu size={18} strokeWidth={1.6} />
        </button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
          <button
            type="button"
            aria-label={t.app.close}
            className="absolute inset-0 bg-ink/20"
            onClick={() => setOpen(false)}
          />
          <div className="absolute inset-y-0 left-0 flex w-[280px] flex-col justify-between overflow-y-auto border-r border-line bg-canvas py-5">
            <div className="flex flex-col gap-7">
              <div className="flex items-center justify-between pr-3">
                <Brand />
                <button type="button" onClick={() => setOpen(false)} aria-label={t.app.close} className="p-1 text-muted">
                  <X size={18} />
                </button>
              </div>
              <NavList onNavigate={() => setOpen(false)} />
            </div>
            <Footer mode={mode} />
          </div>
        </div>
      )}
    </>
  );
}
