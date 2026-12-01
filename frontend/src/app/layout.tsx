import type { Metadata } from "next";

import { Sidebar } from "@/components/shell/Sidebar";
import { DemoNotice } from "@/components/ui/DemoNotice";
import { getDataSource } from "@/lib/api";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "CRI – Commercial & Revenue Intelligence", template: "%s · CRI" },
  description: "Commercial & Revenue Intelligence FMCG-gyártóknak: árszivárgás, profitabilitás, adatminőség.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const source = getDataSource();
  const meta = await source.meta();
  return (
    <html lang="hu">
      <body className="bg-canvas text-ink">
        <div className="flex min-h-dvh flex-col lg:flex-row">
          <Sidebar />
          <main className="min-w-0 flex-1 bg-paper">
            {source.kind === "demo" && <DemoNotice meta={meta} />}
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
