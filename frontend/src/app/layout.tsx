import type { Metadata } from "next";
import { Suspense } from "react";

import { Sidebar } from "@/components/shell/Sidebar";
import { SourceNotice } from "@/components/ui/SourceNotice";
import { LoadingState } from "@/components/ui/States";
import { ClientChip, ClientChipFallback } from "@/components/shell/ClientChip";
import { engineConnection } from "@/lib/api";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "CRI – Commercial & Revenue Intelligence", template: "%s · CRI" },
  description: "Commercial & Revenue Intelligence FMCG-gyártóknak: árszivárgás, profitabilitás, adatminőség.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  const demo = !engineConnection().configured;
  return (
    <html lang="hu">
      {/* Browser extensions (e.g. Kapture) add classes to <body>; that is not an app error. */}
      <body className="text-ink" suppressHydrationWarning>
        <div className="p-0 sm:p-2.5 lg:p-3.5">
          <div className="sheet min-h-[calc(100dvh-1.75rem)] overflow-hidden max-sm:rounded-none">
            <Sidebar client={<Suspense fallback={<ClientChipFallback />}><ClientChip demo={demo} /></Suspense>} />
            <main className="min-w-0 max-sm:pb-24">
              {/* With the engine API, pages read live data at request time and stream in here. */}
              <Suspense fallback={<div className="px-5 sm:px-8 lg:px-10"><LoadingState /></div>}>
                <SourceNotice />
                {children}
              </Suspense>
            </main>
          </div>
        </div>
      </body>
    </html>
  );
}
