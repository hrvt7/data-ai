import Link from "next/link";

import { getDataSource } from "@/lib/api";

/** The client whose audit is on screen; links to the folders, where another audit can be opened. */
export async function ClientChip({ demo }: { demo: boolean }) {
  let client: string | null = null;
  try {
    const meta = await getDataSource().meta();
    client = meta.current_upload_id || meta.synthetic ? meta.company : null;
  } catch {
    client = null; // engine unreachable: pages show their own message
  }
  return (
    <Link href="/clients" title="Ügyfelek és auditok"
      className="pill h-9 max-w-[11rem] border border-line-strong bg-panel px-3 text-[12.5px] text-ink hover:border-ink sm:max-w-[16rem]">
      <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${demo ? "bg-warning" : client ? "bg-positive" : "bg-faint"}`} />
      <span className="truncate font-medium">{client ?? "Nincs megnyitott audit"}</span>
      {demo && <span className="shrink-0 text-ink-2">· minta</span>}
    </Link>
  );
}

/** Placeholder while the engine answers. */
export function ClientChipFallback() {
  return <span aria-hidden className="pill h-9 w-36 border border-line-strong bg-panel" />;
}
