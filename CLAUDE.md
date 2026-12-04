# CLAUDE.md – data-ai (Commercial & Revenue Intelligence)

> Állapot: **Phase 2 – „Valódi adaton is működjön”** (2026-12-04-től). A Phase 0 lezárva (2026-12-01), a Phase 1 (W01–W19) kész.
> 2026-12-04: kiegészítve az ADR 0022 (Hetzner) soraival, Ádám elfogadásával.
> Ez a változat a 2026-12-04-i audit (`docs/audit-2026-12-04.md`) R1 pontja szerint frissítve: a szöveg a repó valós állapotát írja le, ADR 0001–0022 alapján. **Jóváhagyta: Ádám, 2026-12-04.**
> Repó: `hrvt7/data-ai` (munkanév: ai-ba-workstation), Python-csomag: `cri`.
> Ezt a fájlt a Claude Code minden munkamenet elején beolvassa. Ha bármi ebben a fájlban ütközik egy kéréssel, állj meg és kérdezz.

---

## 1. A projekt célja

**Commercial & Revenue Intelligence** szolgáltatás közepes FMCG-gyártóknak (első piac: Ausztria, utána DACH és Magyarország).
Azt mutatjuk meg, hol szivárog el a bevétel és az árrés a listaártól a nettó-nettó árig, és havonta követjük, hogy az árazási és akciós döntések hoztak-e pénzt.

- **Szolgáltatások:** *Net Revenue Check* (egyszeri, 3 hetes diagnózis) → *Commercial Pulse* (havi követés, Core / Plus).
- **Szakmai felelős:** Fruzsina (RGM, Category Management). **Technikai felelős:** Ádám.
- **Ez a repó belső eszköz**, nem SaaS-termék. Ügyfél nem lép be a rendszerbe.
- A rendszer két feladata: (1) az elemzői munka determinisztikus, ellenőrizhető automatizálása, (2) Fruzsina fokozatos tanítása SQL-re és Pythonra (Learning Mode).

## 2. Architektúra

### Jelenlegi állapot: Phase 2

Ami létezik és használatban van (mindegyikhez ADR tartozik):

| Réteg | Hol | ADR |
|---|---|---|
| Motor: DuckDB-séma, Pandera-szerződések, betöltés, szimulátor, Learning Mode | `src/cri/` | 0001–0009 |
| Munkaterület ügyfelenként, feldolgozási pipeline, ügyfélformátum-hozzárendelés | `src/cri/workspace/` | 0011, 0013 |
| Metric Library: árlépcső, PVM, akcióértékelés, késve átvezetett áremelés, lehetőség-becslés | `src/cri/metrics/` | 0015 |
| Helyi, vékony HTTP-API (FastAPI, csak `127.0.0.1`, hitelesítés nélkül) | `src/cri/api/` | 0010 |
| Webes felület (Next.js), Vercelen demóadattal | `frontend/` | 0010, 0012, 0020 |
| PDF-riportok: Net Revenue Check (prémium, Chromium) és Commercial Pulse | `src/cri/report/` | 0014, 0016, 0018 |
| AI-értelmezés (Claude API), számellenőrzéssel és jóváhagyással | `src/cri/ai/` | 0017 |
| BI-átadás: Parquet → Metabase, Power BI | `src/cri/bi.py`, `src/cri/powerbi.py`, `tools/metabase/` | 0003, 0019 |
| Üzemeltetés: Hetzner-szerver (DE), csak VPN-en; minden szolgáltatás `127.0.0.1`-en, előttük Caddy | `tools/deploy/`, `docs/operations.md` | 0022 |

Az aktuális feladatlista: `docs/phase-2-plan.md`. A Phase 0 feladatai (T01–T14): `docs/phase-0-plan.md`.

**Phase 2 alatt funkciófagyasztás van:** új felület-, riport- vagy BI-funkció nem készül, amíg az első valódi ügyféladat végig nem ment a rendszeren. Kivétel csak Ádám kifejezett kérésére.

**Továbbra sem hozható létre kérés és ADR nélkül:** Supabase vagy más felhőadatbázis, hitelesítés és ügyfélportál, az API nyilvános hálózatra tétele, Claude API-hívás a `cri.ai` modulon kívül, más iparági modul.

### Adatfolyam (a teljes cél, rétegenként)

```
ügyfél Excel/CSV ─► hozzárendelés ─► raw séma ─► quality (Pandera) ─► core séma (csillagséma)
                                                      │                       │
                                                      ▼                       ▼
                                             hibalista (Markdown)   Metric Library (run_id)
                                                                              │
              ┌──────────────────────┬──────────────────────┬─────────────────┼──────────────────┐
              ▼                      ▼                      ▼                 ▼                  ▼
    Parquet → Metabase /     PDF-riport (DE, HU)    AI-értelmezés      FastAPI → Next.js   Learning Mode
    Power BI (csak megjelenít)  + jóváhagyás        (számellenőrzés)   (csak megjelenít)       notebook
```

- **Minden üzleti logika Pythonban/SQL-ben (DuckDB) él.** A Power BI, a Metabase, a FastAPI és a TypeScript-felület csak megjelenít vagy továbbít; DAX-ba, Metabase-kérdésbe, API-végpontba és TypeScriptbe nem kerül üzleti számítás.
- Projektenként egy `.duckdb` fájl. Két ügyfél adata soha nincs ugyanabban a fájlban.

### Mappatérkép

| Mappa | Tartalom |
|---|---|
| `src/cri/schema/ddl/` | `CREATE TABLE` táblánként (egy fájl = egy tábla) |
| `src/cri/schema/contracts.py` | Pandera-sémák és táblák közötti szabályok |
| `src/cri/quality/` | adatminőség-ellenőrzés és hibalista (Markdown) |
| `src/cri/simulator/` | Alpenkorn Foods adatgenerátor |
| `src/cri/learning/` | leckeellenőrző, notebook-generátor |
| `src/cri/db.py` | DuckDB-kapcsolat (read-only mód is) |
| `src/cri/load.py` | raw → core betöltés és dúsítás (listaár, EUR) |
| `src/cri/workspace/` | munkaterület, feltöltés, ügyfélformátum-hozzárendelés, feldolgozási pipeline |
| `src/cri/metrics/` | Metric Library (árlépcső, PVM, akció, szivárgás, lehetőség) |
| `src/cri/report/` | PDF-riportok: `premium/` (Net Revenue Check), `pulse/` (Commercial Pulse) |
| `src/cri/ai/` | AI-értelmezés: tények, Claude-hívás, számellenőrzés, jóváhagyás |
| `src/cri/api/` | helyi FastAPI |
| `src/cri/bi.py`, `src/cri/powerbi.py` | Parquet-export Metabase-hez és Power BI-hoz |
| `src/cri/cli.py` | a `cri` parancssor (lásd 9. pont) |
| `frontend/` | Next.js felület, saját `package-lock.json` |
| `tools/metabase/` | Metabase helyi telepítése (a letöltött fájlok nincsenek gitben) |
| `tools/deploy/` | szerver-üzemeltetés: Caddyfile, systemd-egységek, telepítő, mentés (titok nélkül) |
| `data/golden/` | kézzel számolt mini adatkészlet + várt eredmények (gitben) |
| `data/generated/` | szimulátor kimenete (NINCS gitben) |
| `learning/lessons/` | leckék (Markdown a forrás) |
| `tests/` | `unit/`, `golden/`, `property/`, `simulator/`, `lessons/` |
| `docs/` | magyar dokumentáció: `architecture.md`, `phase-2-plan.md` (aktuális feladatlista), `adr/` döntési feljegyzések |
| `.github/workflows/` | CI: ruff + pytest minden pushnál |

## 3. Technológiai szabályok

### Engedélyezett csomagok

- `core`: duckdb, pandas (3.x), pandera, sqlglot, plotly, openpyxl, numpy (ADR 0008), pyyaml (ADR 0009), reportlab (ADR 0014), playwright (ADR 0016), anthropic (ADR 0017)
- `api`: fastapi, uvicorn, python-multipart (ADR 0010)
- `learn`: jupyterlab
- `dev`: pytest, hypothesis, ruff, httpx
- Frontend (`frontend/package.json`): next, react, recharts, lucide-react, tailwindcss, vitest, valamint a betűcsomagok (ADR 0012, 0020)
- Környezet: **uv** + `uv.lock`, Python 3.13; Node 22 + `package-lock.json`.

**Új függőség csak ADR-rel** (`docs/adr/NNNN-*.md`), Ádám jóváhagyásával – Pythonban és a frontendben is. Kifejezetten tilos kérés nélkül: pyarrow, polars, LangChain/LlamaIndex vagy bármilyen agent-framework, ORM-ek, további webframeworkök, click/typer, feladatsor-rendszerek (Celery, Redis stb.).

### Kódszabályok

- Nyelv: **kód, változónév, táblanév, mezőnév, commit üzenet angolul; dokumentáció, leckék, felhasználói üzenetek magyarul.**
- `snake_case` mindenhol; táblanév-előtagok: `dim_`, `fact_`, `map_`, `gold_`.
- pandas 3-szintaxis: ne használj láncolt értékadást (`df[a][b] = …`), `inplace=True`-t, elavult API-t. Ha bizonytalan vagy, nézd meg a hivatalos dokumentációt, ne emlékezetből írj.
- Az SQL legyen olvasható: kulcsszavak nagybetűvel, CTE a beágyazott lekérdezés helyett.
- Minden függvénynek legyen típusannotációja és rövid docstringje (angolul).
- `ruff check` és `ruff format` hiba nélkül fusson.

## 4. Determinisztikus számítás – kötelező

1. **Minden szám kódból jön.** Riportba, leckébe, tesztbe nem írsz be kézzel számot, ha kód elő tudja állítani. Egyetlen kivétel: az aranyadatkészlet várt eredményei (`data/golden/expected/`), amelyeket Fruzsina kézzel ellenőriz.
2. **Ismételhetőség:** a szimulátor minden véletlen eleme egyetlen `numpy.random.Generator`-ból jön, fix seeddel. Azonos seed = bájtra azonos kimenet; ezt teszt ellenőrzi.
3. **Pénz:** összeg `DECIMAL(18,2)`, egységár `DECIMAL(18,4)` a DuckDB-ben. Kerekítés csak a végeredménynél, egy helyen, dokumentált szabállyal. Float-tal nem hasonlítunk pénzt egyenlőségre: tűréssel (`abs(a-b) <= 0.005`).
4. **Pénznem mindig explicit:** minden összeg mellett `currency` mező vagy `_eur` utótag.
5. **Visszakövethetőség:** minden számítási futás `run_id`-t kap (bemeneti fájlok hash-e, kódverzió, időbélyeg). Ma a feltöltés szintjén létezik (`cri.workspace.pipeline._run_id`, a szimulátornál a `manifest.json`); a teljes `gold_run` tábla a Phase 2 feladata.
6. **Nem találsz ki adatot.** Ha egy adat hiányzik, a kód hibát dob vagy egyértelműen jelöli, nem pótolja csendben.

### Kötelező adatkezelési szabályok (jóváhagyva 2026-12-01)

7. **Listaár ≠ számlázott ár.** A számlasor a tényleges `invoice_unit_price`-t hordozza; a `list_price` a `dim_price_list`-ből jön, a számlázás napján érvényes érték.
   - `gross_amount = invoice_unit_price × quantity_units`
   - `net_invoice_amount = gross_amount − on_invoice_discount`
   - A validált rétegben minden sor kap `list_price_eur`-t és `list_price_variance_eur = list_price_eur − invoice_unit_price_eur` eltérést. **Soha ne számold a bruttót listaárból.**
8. **Nyers és validált réteg külön.** `raw` séma: az import pontos másolata, megkötések nélkül, duplikációkkal, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). `core` séma: validált, kulcsokkal. Duplikációt az adatbázis nem utasít el íráskor; a minőségellenőrző ismeri fel és jelenti (teljes duplikátum, illetve azonos üzleti kulcs eltérő értékkel). Ami a `core`-ba kerül, azt dokumentált, naplózott szabály dönti el.
9. **Pénznem.** Az eredeti összeg és pénznem mindig megmarad. A validált rétegben minden összeg mellé `*_eur` érték kerül a `dim_fx_rate` rögzített havi árfolyamával, `fx_rate_used` és `fx_rate_source` mezővel. **Eltérő pénznemű összegeket közvetlenül nem adsz össze**: a kód ilyenkor hibát dob, és teszt ellenőrzi. Minden riportban szerepel a pénznem és az átváltás módszere.
10. **Negatív mennyiség.** `document_type ∈ {invoice, credit_note}`. Szabályos jóváírás: `credit_note`, negatív mennyiség és összeg, létező `reference_invoice_line_id`, nem haladja meg az eredeti mennyiséget. Hiba: negatív mennyiség `invoice` soron, hivatkozás nélküli jóváírás, az eredetinél nagyobb visszáru. A teszteknek mindkét irányt ellenőrizniük kell: szabályos jóváírás ≠ hiba, hibás negatív mennyiség = hiba.

## 5. Az AI jogosultságai és korlátai

### Claude Code mint fejlesztő (most)

**Szabad:** kódot, tesztet, dokumentációt, leckét írni a feladatlista (`docs/phase-2-plan.md`) aktuális feladatához; teszteket futtatni; a meglévő kódot refaktorálni, ha a tesztek zöldek maradnak; a meglévő rétegeket (API, felület, riport, AI) a feladathoz szükséges mértékben módosítani.

**Tilos:**
- Teszt várt értékét a kódhoz igazítani. Ha egy teszt elbukik, a kódot javítod, vagy jelzed, hogy a várt érték kérdéses – és megállsz.
- Az `data/golden/expected/` fájlokat módosítani Fruzsina jóváhagyása nélkül.
- Egyszerre több feladaton dolgozni, vagy a feladatlistán kívüli funkciót építeni.
- Új csomagot telepíteni (Python vagy npm) ADR nélkül; új réteget vagy szolgáltatást létrehozni (felhő, hitelesítés, feladatsor); külső LLM-et a `cri.ai` modulon kívülről hívni.
- A `CLAUDE.md`-t vagy elfogadott ADR-t véglegesíteni Ádám jóváhagyása nélkül (javaslatot írhatsz, külön commitban, jelölve).
- Valódi személyes vagy ügyféladatot a repóba tenni. Láncnevek: Retailer A–E (kitalált).
- Titkot (API-kulcs, jelszó, SharePoint-URL tokennel) a repóba írni.
- Fruzsina korábbi munkáltatóinak adatát, anyagát vagy ügyfelét bármilyen formában használni.

### A termékbeli AI (ADR 0017)

Ma egyetlen helyen él: `src/cri/ai/` – a Net Revenue Check értelmező szövege. Claude csak a riport kiszámolt, formázott tényeit kapja (`cri.ai.facts`), egy kötött sémájú eszközhívással válaszol, és a szöveg minden számát a `cri.ai.check` ellenőrzi; ismeretlen számot tartalmazó szöveg nem kerülhet riportba. Kulcs: `ANTHROPIC_API_KEY` (`.env`, nincs gitben); kulcs nélkül a riport AI-szöveg nélkül készül el.

Szabályok, amelyek minden későbbi bővítésre is vonatkoznak: a Claude **soha nem számol**; csak előre definiált eszközöket hívhat (pl. `run_quality_checks`, `run_sql` – SQLGlot-validált, read-only –, `compute_metric`); a szövegében szereplő minden számnak egy számított eredményből kell jönnie (automatikus számellenőrzés). Ügyfélnek semmi nem megy ki Fruzsina jóváhagyása nélkül, és minden AI-szöveg jelölve van (tervezet / jóváhagyta).

## 6. Tesztelési követelmények

- **Teszt nélkül nincs merge.** A CI (ruff + pytest, valamint a frontend lint, typecheck, vitest és build) zöld kell legyen a `main` ágon.
- Tesztszintek:
  - `tests/unit/` – függvényszintű tesztek, minden Pandera-szabályhoz egy jó és egy hibás minta.
  - `tests/golden/` – a kód eredménye egyezik a kézzel számolt várt eredménnyel.
  - `tests/property/` – Hypothesis: invariánsok (pl. nettó = bruttó − kedvezmény; árlista-időszakok nem fedik egymást; komponensek összege = teljes változás).
  - `tests/simulator/` – a `truths.json` minden állítása lekérdezéssel visszaellenőrizhető; a beoltott hibákat a minőségellenőrző pontosan megtalálja; azonos seed = azonos kimenet.
  - `tests/lessons/` – minden lecke referenciamegoldása átmegy az ellenőrzőn, a tipikus hibás válaszok elbuknak.
  - `tests/metrics/`, `tests/report/`, `tests/workspace/`, `tests/api/`, `tests/ai/`, `tests/frontend/` – a Metric Library, a riportok, a pipeline, az API, az AI-számellenőrzés és a demó-export tesztjei.
  - `frontend/src/**/*.test.ts(x)` – vitest: a felület csak megjelenít, a motor összesítőivel egyezik.
- **A szimulátorral végzett ellenőrzés nem helyettesíti a kézzel számolt várt eredményt.** Minden ügyfélnek kiadott fő szám (árlépcső, PVM, akcióértékelés, lehetőség-becslés) mögött legyen `data/golden/expected/` fájl, Fruzsina aláírásával.
- Statisztikai tesztnél (pl. akciós uplift) a tűrés legyen indokolva a teszt docstringjében.

### Mikor kész egy feladat (Definition of Done)

1. A feladatlistában megadott „Kész” feltételek teljesülnek.
2. Minden teszt zöld, ruff hiba nélkül.
3. Az érintett dokumentáció (magyarul) frissítve.
4. Kis, értelmes commitok, angol commit üzenettel.
5. Rövid összefoglaló Ádámnak: mi változott, hogyan teszteltük, mi maradt nyitva.

## 7. Learning Mode

Fruzsina tapasztalt üzleti elemző (RGM, Category Management, Power BI, QlikView), de **SQL-ben és Pythonban kezdő**. Az üzleti fogalmakat ismeri, a technikaiakat nem.

### Lecke szerkezete

```
learning/lessons/LNN_rovid_nev/
├─ lesson.md        # 1. Üzleti probléma  2. Technikai magyarázat  3. Kód  4. Gyakorlófeladat
├─ example.sql|py   # a leckében bemutatott, futtatható példa
├─ exercise.yaml    # feladat, adatkészlet, összevetési szabályok, lépcsőzetes tippek
├─ expected.csv     # előre ismert helyes eredmény (kézzel ellenőrizve)
└─ solution.sql|py  # referenciamegoldás
```

- A forrás mindig a Markdown; a notebookot a `cri learn build` generálja (nincs gitben).
- **Automatikus ellenőrzés:** `check("LNN", valasz)` vagy `cri learn check LNN fajl.sql`. Lépései: SQLGlot – csak egyetlen `SELECT`; read-only futás a lecke adatkészletén; összevetés az `expected.csv`-vel (oszlopnevek, sorszám, értékek 0,005 tűréssel); magyar visszajelzés; siker esetén `learning/progress.yaml` frissül.
- **Az ítélet mindig determinisztikus.** AI legfeljebb magyaráz, soha nem dönti el, hogy a válasz helyes-e.

### Magyarázási stílus (Beginner szint)

- Mindig az üzleti kérdésből indulj, és kösd Excel- vagy Power BI-analógiához (pl. `GROUP BY` = kimutatás sorcímkéje).
- Egy lecke = egy új fogalom. Soronként magyarázz.
- Ne használj magyarázat nélküli szakszót; az első előfordulásnál add meg a magyar és angol nevét.
- A tipp először irányt adjon, csak a harmadik szinten mutassa meg a megoldás részletét.
- Szintek: Beginner (részletes), Intermediate (rövid magyarázat, több önálló feladat), Advanced (csak feladat és ellenőrzés).

## 8. Munkamódszer

1. **Egyszerre egy feladat** a `docs/phase-2-plan.md` feladatlistájából, sorrendben. (A lezárt Phase 0 feladatai: `docs/phase-0-plan.md`.)
2. Munka előtt: olvasd el a feladat „Mit / Miért / Fájlok / Teszt / Kész” pontjait. Ha bármelyik nem egyértelmű, kérdezz, mielőtt kódolsz.
3. Először a teszt (vagy legalább a teszt váza), utána a kód.
4. Ha egy döntés a `CLAUDE.md`-t vagy egy ADR-t érinti, ne dönts egyedül: írd le a lehetőségeket és állj meg.
5. Amit nem tudsz biztosan (csomag API-ja, verzióspecifikus viselkedés), azt a hivatalos dokumentációban ellenőrizd, és ezt jelezd.

## 9. Hasznos parancsok

```bash
uv sync                               # környezet (core + dev)
uv sync --group api                   # + FastAPI (cri serve)
uv sync --group learn                 # + JupyterLab
uv run pytest                         # összes teszt (kb. 6 perc; a prémium PDF-hez Chromium kell)
uv run ruff check . && uv run ruff format --check .

uv run cri generate --seed 42 --with-defects        # Alpenkorn adat (data/generated/seed-42/)
uv run cri validate data/generated/seed-42/dirty    # adatminőségi hibalista
uv run cri report data/generated/seed-42/clean --client "Alpenkorn Foods" --out riport
uv run cri pulse  data/generated/seed-42/clean --client "Alpenkorn Foods" --month 2026-11 --out riport
uv run cri bi-export                                # Parquet a Metabase-hez (ADR 0019)
uv run cri powerbi-export data/generated/seed-42/clean
uv run cri frontend-demo                            # demó-JSON a felülethez
uv run --group api cri serve                        # helyi API: http://127.0.0.1:8000
uv run cri learn check L01 valasz.sql               # lecke ellenőrzése (hint, build is)

cd frontend && npm ci && npm run dev                # felület: http://localhost:3000
```

## 10. Kapcsolódó dokumentumok

- `docs/phase-2-plan.md` – az aktuális feladatlista (Phase 2)
- `docs/audit-2026-12-04.md` – audit és fejlesztési terv, a Phase 2 indoklása
- `docs/phase-0-plan.md` – a lezárt Phase 0 feladatlistája (T01–T14)
- `docs/phase-1-web-architecture.md` – a lezárt Phase 1 (W01–W19)
- `docs/metrics.md`, `docs/workspace.md`, `docs/report.md` – a Metric Library, a pipeline és a riportok leírása
- `docs/architecture.md` – rétegek, sémák, adatfolyam
- `docs/operations.md` – üzemeltetés a Hetzner-szerveren (ADR 0022)
- `docs/adr/` – döntési feljegyzések; új függőség vagy architekturális változás csak új ADR-rel
