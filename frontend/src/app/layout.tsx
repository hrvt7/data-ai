import type { Metadata } from "next";
import { Suspense } from "react";

import { Sidebar } from "@/components/shell/Sidebar";
import { SourceNotice } from "@/components/ui/SourceNotice";
import { LoadingState } from "@/components/ui/States";
import { engineConnection } from "@/lib/api";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "CRI – Commercial & Revenue Intelligence", template: "%s · CRI" },
  description: "Commercial & Revenue Intelligence FMCG-gyártóknak: árszivárgás, profitabilitás, adatminőség.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="hu">
      {/* Browser extensions (e.g. Kapture) add classes to <body>; that is not an app error. */}
      <body className="bg-canvas text-ink" suppressHydrationWarning>
        <div className="flex min-h-dvh flex-col lg:flex-row">
          <Sidebar mode={engineConnection().configured ? "api" : "demo"} />
          <main className="min-w-0 flex-1 bg-paper">
            {/* With the engine API, pages read live data at request time and stream in here. */}
            <Suspense fallback={<div className="px-5 sm:px-8 lg:px-10"><LoadingState /></div>}>
              <SourceNotice />
              {children}
            </Suspense>
          </main>
        </div>
      </body>
    </html>
  );
}
