import { LoadingState } from "@/components/ui/States";

/** Shown while a page reads live data from the engine (API mode), on loads and navigations. */
export default function Loading() {
  return (
    <div className="px-5 sm:px-8 lg:px-10">
      <LoadingState label="Adatok betöltése a Python-motorból…" />
    </div>
  );
}
