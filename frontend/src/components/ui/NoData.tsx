import Link from "next/link";

import { EmptyState } from "@/components/ui/States";

/** Shown when the engine has no processed (ready) upload yet. */
export function NoData() {
  return (
    <EmptyState title="Még nincs elemezhető adat.">
      Tölts fel adatot az <Link href="/import" className="text-accent hover:underline">Adatimport</Link> oldalon; a hibátlanul feldolgozott feltöltés eredménye itt jelenik meg.
    </EmptyState>
  );
}
