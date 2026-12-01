import Link from "next/link";

export default function NotFound() {
  return (
    <div className="px-5 py-16 sm:px-8 lg:px-10">
      <p className="eyebrow">404</p>
      <h1 className="mt-2 font-serif text-[30px] text-ink">Ez az oldal nem található</h1>
      <p className="mt-3 max-w-md text-[14px] text-ink-2">A keresett vevő, termék vagy elemzés nem létezik ebben az adatkészletben.</p>
      <Link href="/" className="mt-6 inline-block text-[13px] text-accent hover:underline">Vissza az áttekintéshez</Link>
    </div>
  );
}
