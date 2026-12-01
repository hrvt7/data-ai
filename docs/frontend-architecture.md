# CRI webes felület – architektúra

> Állapot: Phase 1, első felület. Kapcsolódó döntés: [ADR 0012](adr/0012-frontend-vercel-demo-adapter.md) (részben felváltja az ADR 0010-et).

## Röviden

- **Hol:** `frontend/` – Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, Recharts, Lucide.
- **Mit mutat:** a Python-motor kimenetét. A felület **nem számol üzleti mutatót**.
- **Adat ma:** szintetikus Alpenkorn Foods demóadat, amelyet a valódi Python-pipeline állít elő. Minden oldal tetején „Szintetikus demóadat” sáv jelzi.
- **Python-motor API:** még nincs. A felület ezt mindenhol kimondja („Nincs összekötve”).

## Rétegek

```
Python-motor (src/cri)                         frontend/
──────────────────────                         ─────────
simulator → workspace pipeline → quality       src/data/demo/*.json   (generált, gitben)
          → metrics.waterfall                        │
          → frontend_demo.export_demo  ──JSON──►     ▼
                                               src/lib/api/demo.ts     DataSource "demo"
                                               src/lib/api/index.ts    getDataSource()
                                                     │
                                               src/app/**/page.tsx     oldalak (szerverkomponens)
                                               src/components/**       megjelenítés (kliens, ahol szűrő van)
```

A demóadat frissítése: `uv run cri frontend-demo --out frontend/src/data/demo`. A `tests/frontend/test_demo_export.py` elbukik, ha a gitben lévő JSON eltér a friss exporttól.

## A „nincs üzleti logika TypeScriptben” szabály pontosan

| Mit csinál a TypeScript | Miért megengedett |
| --- | --- |
| A motor additív mértékeit (`cube.json`: hónap × vevő × kategória) összeadja a szűrőkhöz | Összegzés, nem új definíció; vitest ellenőrzi, hogy a teljes összeg egyezik a motor `waterfall_total.json`-jával. |
| Három megjelenítési hányados (nettó ár/db, kedvezményráta, fedezeti hányad) a szűrt összegekből | Pontosan a `customer_profitability` definíciója; vitest ellenőrzi, hogy a szűretlen eredmény egyezik a motoréval. API mellett a motor adja. |
| Árlépcső-diagram oszloppozíciói, „a listaár %-ában” oszlop | Megjelenítés. |
| CSV-fejléc ellenőrzése feltöltéskor | Formai előellenőrzés; a 31 szabályos validáció csak a motorban fut. |
| „Megfigyelések” szöveg | Szabályalapú mondat a motor számaiból (pl. melyik levonás a legnagyobb); új számot nem állít elő, és nem AI. |

Ami **nincs** a felületen: PVM, akcióértékelés, szivárgásfelderítés számítása – ezek „Nincs még összekötve” állapotban vannak, amíg a Python Metric Library el nem készíti őket.

## Oldalak

| Útvonal | Tartalom | Adat |
| --- | --- | --- |
| `/` | KPI-sáv, szűrők (időszak, vevő, kategória, piac), árbevétel- és fedezettrend, árlépcső, vevői profitabilitás, kategóriák, szivárgási jelek, eseménynapló | demó (motor) |
| `/customers`, `/customers/[id]` | vevőlista, vevői árlépcső, havi trend, kategóriák, ismert szivárgás | demó (motor) |
| `/products`, `/products/[sku]` | 48 SKU szűrhető táblája, árlépcső, termékadatok | demó (motor) |
| `/analysis`, `/analysis/[modul]` | 6 modul: árlépcső, vevői és SKU-profitabilitás (elérhető), bevételszivárgás (részben), PVM és akcióértékelés (nincs összekötve) | demó / nincs |
| `/import` | fájlválasztás (CSV/XLSX), méret- és fejlécellenőrzés, sablonfejléc letöltése, korábbi feldolgozások; a feldolgozás gombja letiltva | böngésző + demó |
| `/quality` | a hibás demó-feltöltés 39 megállapítása kategóriánként, súlyossággal, forrássorral | demó (motor) |
| `/reports` | riportkönyvtár, mi érhető el most | statikus |
| `/settings` | ügyfél, pénznem, nyelv, integrációk állapota | demó + környezeti változó |

## Javasolt integráció a Python-motorral (nincs megvalósítva)

Mi létezik ma: a motor Python-függvényként (`cri.workspace.pipeline.process_upload`, `cri.metrics.waterfall`) és parancssorból (`cri`) érhető el. HTTP-felület nincs.

Javaslat (új jóváhagyás után):

1. Vékony Python-API az ADR 0010 szerint (`src/cri/api/`, `api` függőségi csoport), amely csak a meglévő függvényeket hívja. Végpontok: `GET /clients`, `POST /clients/{id}/uploads` (multipart), `POST /uploads/{id}/process`, `GET /uploads/{id}` (állapot), `GET /uploads/{id}/quality`, `GET /uploads/{id}/waterfall?…`, `GET /uploads/{id}/customer-profitability`.
2. Az API az ügyféladatok mellett fut (Ádám vagy Fruzsina gépén, vagy saját szerveren), **nem a Vercelen**.
3. A felületen egy új fájl: `src/lib/api/http.ts`, amely ugyanazt a `DataSource` interfészt valósítja meg; a `getDataSource()` a `NEXT_PUBLIC_CRI_API_URL` megléte alapján választ. Komponenst nem kell cserélni.
4. Ügyféladat esetén a Vercel-telepítést jelszóval/SSO-val kell védeni; ügyfél nem lép be (CLAUDE.md 1.).

## Nyelv

Minden felületi szöveg a `src/lib/i18n/hu.ts` szótárban vagy az oldalakon magyarul van. Német: `de.ts` ugyanazzal a szerkezettel, a `messages("de")` már visszaesik a magyarra, ha a fordítás hiányzik. Szám- és dátumformátum: `src/lib/format.ts` (`hu-HU`).

## Helyi futtatás

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
npm test             # vitest
npm run lint
npm run typecheck    # next typegen + tsc
npm run build        # éles build
```

## Vercel

1. Vercel → *Add New Project* → a `hrvt7/data-ai` repó importálása.
2. **Root Directory:** `frontend`. **Framework Preset:** Next.js. Build és install parancs: alapértelmezett.
3. Környezeti változó egyelőre nem kell. A `NEXT_PUBLIC_CRI_API_URL` csak az API elkészülte után kap értéket.
4. Deploy. Minden push új előnézetet ad; a `main` ág a production.
