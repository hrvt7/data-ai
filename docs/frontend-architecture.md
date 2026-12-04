# CRI webes felület – architektúra

> Állapot: Phase 1, W04 (API-bekötés kész). Kapcsolódó döntések: [ADR 0010](adr/0010-web-app-and-api.md), [ADR 0012](adr/0012-frontend-vercel-demo-adapter.md).

## Röviden

- **Hol:** `frontend/` – Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, Recharts, Lucide.
- **Mit mutat:** a Python-motor kimenetét. A felület **nem számol üzleti mutatót**.
- **Két üzemmód:**
  - **Demó** (alapértelmezés, Vercel): szintetikus Alpenkorn Foods adat, amelyet a valódi Python-pipeline állít elő. Minden oldal tetején „Szintetikus demóadat” sáv.
  - **Motor** (`NEXT_PUBLIC_CRI_API_URL` beállítva, helyben): a felület a Python-motor HTTP-API-jából olvas; a feltöltés a böngészőből valóban feldolgozódik. A sáv a megjelenített feltöltést mutatja.

## Rétegek

```
Python-motor (src/cri)                         frontend/
──────────────────────                         ─────────
simulator → workspace pipeline → quality       src/data/demo/*.json   (generált, gitben)
          → metrics.waterfall                        │
          → frontend_demo.export_demo  ──JSON──►     ▼
                                               src/lib/api/demo.ts     DataSource "demo"
cri.api (FastAPI) ◄──────── HTTP ──────────    src/lib/api/http.ts     DataSource "api" + engineClient
                                               src/lib/api/cube.ts     közös elemző metódusok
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
| „Megállapítások” szöveg, fő megállapítás, modulkártyák fő száma | Kiválasztás és idézés: a motor számai közül a legnagyobbat/legkisebbet választja ki (pl. a legrosszabb fedezetű vevő), és mondatba teszi. Új számot nem állít elő, és nem AI. Minden **összesítő** szám (visszanyerhető összeg emelőnként, az akciók összesített többletfedezete, a késve átvezetett áremelés teljes kiesése) a motor `headlines_view` nézetéből jön (`headlines.json`, API-ban a dataset `headlines` kulcsa); a teszt ellenőrzi, hogy egyezik a részletes nézetekkel és a szimulátor igazságaival. |

Mind a hat elemzési modul a Python Metric Library eredményét mutatja; ami új modulként jön, az addig „Nincs még összekötve” állapotban marad, amíg a motorban el nem készül.

## Oldalak

| Útvonal | Tartalom | Adat |
| --- | --- | --- |
| `/` | KPI-sáv, szűrők (időszak, vevő, kategória, piac), árbevétel- és fedezettrend, árlépcső, vevői profitabilitás, kategóriák, szivárgási jelek, eseménynapló | demó (motor) |
| `/customers`, `/customers/[id]` | vevőlista, vevői árlépcső, havi trend, kategóriák, felderített árszivárgás | demó / motor |
| `/products`, `/products/[sku]` | 48 SKU szűrhető táblája, árlépcső, termékadatok | demó (motor) |
| `/analysis`, `/analysis/[modul]` | 6 modul, mind a motorból: árlépcső, vevői és SKU-profitabilitás, PVM, akcióértékelés, bevételszivárgás (késve átvezetett áremelés) | demó / motor |
| `/import` | fájlválasztás (CSV/XLSX), méret- és fejlécellenőrzés, sablonfejléc letöltése, korábbi feldolgozások; motor módban feltöltés és feldolgozás | böngésző + demó / motor |
| `/quality[?upload=]` | megállapítások kategóriánként, súlyossággal, forrássorral (demó: a hibás demó-feltöltés 39 hibája) | demó / motor |
| `/reports` | riportkönyvtár, mi érhető el most | statikus |
| `/settings` | ügyfél, pénznem, nyelv, integrációk állapota | demó + környezeti változó |

## Motor üzemmód: a Python-API (W04)

Az API vékony réteg (`src/cri/api/`, FastAPI, `api` függőségi csoport): csak a meglévő motorfüggvényeket hívja, üzleti számítás nincs benne. A nézeteket a `cri.views` állítja elő – ugyanaz a kód, amely a demó-JSON-t is írja.

| Végpont | Mit csinál |
| --- | --- |
| `GET /api/health` | él-e, motorverzió |
| `GET /api/template` | a CRI-sablon táblái és oszlopai |
| `GET/POST /api/clients` | ügyfelek listája, új ügyfél |
| `POST /api/inspect[?client_id=]` | fájlok beolvasása tárolás nélkül: források, fejlécek, minták, javasolt hozzárendelés (ügyfél mentett hozzárendelése elsőbbséggel) |
| `GET /api/clients/{id}/mapping` | az ügyfél mentett hozzárendelése |
| `POST /api/clients/{id}/uploads` | fájlok feltöltése változatlanul (multipart `files`, opcionális `label` és `mapping` JSON; a hozzárendelést tárolás előtt ellenőrzi) |
| `GET /api/uploads[?client_id=]`, `GET /api/uploads/{id}` | feltöltések |
| `POST /api/uploads/{id}/process` | a pipeline futtatása: beolvasás → nyers réteg → minőség → validált réteg (szinkron) |
| `GET /api/uploads/{id}/events` | feldolgozási napló |
| `GET /api/uploads/{id}/quality` | minőségi eredmény (megállapítások forrássorral) |
| `GET /api/uploads/{id}/dataset` | árlépcső-kocka és profitabilitás; csak `ready` feltöltésre (különben 409, ADR 0011); egyszer számol, utána a feltöltés mappájából olvas |
| `GET /api/current` | a legújabb hibátlanul feldolgozott feltöltés – ezt mutatják az elemzési oldalak |

Hibák: ismeretlen azonosító 404, hibás kérés 400, magyar `detail` üzenettel. CORS: alapból `http://localhost:3000`; további cím a `CRI_ALLOWED_ORIGINS` (vesszővel elválasztva) változóval.

### Helyi futtatás motorral

```bash
# 1. terminál – a repó gyökeréből
uv sync --group api
uv run --group api cri serve            # http://127.0.0.1:8000, munkaterület: ./workspace

# 2. terminál
cd frontend
echo "NEXT_PUBLIC_CRI_API_URL=http://127.0.0.1:8000" > .env.local
npm run dev                             # http://localhost:3000
```

Ezután az Adatimport oldalon: fájlok kiválasztása → ügyfél (vagy új ügyfél) → ha a fájlok nem sablonformátumúak, a hozzárendelés-szerkesztő jelenik meg (javaslattal) → „Feltöltés és feldolgozás”. Hibátlan adatnál az Áttekintés azonnal a feltöltés eredményét mutatja; hibás adatnál a hibalista nyílik.

### Ami motor módban szándékosan üres

- A szimulátor-igazsággal való összevetés (csak a demóban van mihez mérni).

### Miért nem a Vercelen fut a motor

Az ügyféladat és a DuckDB-fájlok a motor mellett maradnak (Ádám vagy Fruzsina gépe, később saját szerver). A Vercel-telepítés a demót mutatja. Ha később a motor szerverre kerül, a Vercel-projektben a `NEXT_PUBLIC_CRI_API_URL` beállításával ugyanez a felület valódi adatot mutat; ehhez hitelesítés és HTTPS kell (külön döntés).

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

## Szerveres üzem (ADR 0021)

A felület és a motor egy HTTPS-címen fut, belépés mögött. Build: `NEXT_PUBLIC_CRI_API_URL=/` (a böngésző relatív `/api` hívásokat küld) és `CRI_API_INTERNAL_URL=http://127.0.0.1:8000` (a szerveroldali renderelés így éri el a motort). A fejléc ügyfélneve `Suspense` mögött töltődik, hogy a statikus oldalak (pl. 404) motor nélkül is előállíthatók legyenek.
