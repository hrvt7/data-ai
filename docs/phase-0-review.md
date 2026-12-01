# Phase 0 – lezáró átnézés (T14)

> Készült: 2026-12-01. **A Phase 0 lezárva (2026-12-01).** Ádám lezárta a fázist, és közölte, hogy Fruzsina minden rá váró pontot jóváhagyott; a részletek a lap alján, a „Lezárás” részben.

## Mi készült el

| Feladat | Eredmény | Állapot |
| --- | --- | --- |
| T01 | Repó, uv-környezet, ruff, pytest, CI | kész |
| T02 | CLAUDE.md, ADR 0001–0007, architektúra, feladatlista | kész |
| T03 | DuckDB-séma: `raw` (szöveg, forrásmezőkkel) és `core` (kulcsok, megkötések) | kész |
| T04 | Pandera-szerződések, 31 szabály, magyar hibalista | kész |
| T05 | Aranyadatkészlet kézi számítással, független SQL-ellenőrzéssel | Fruzsina ellenőrzésére vár |
| T06 | Szimulátor: naptár, 48 SKU, 8 vevő, árlista, árfolyam, COGS | kész; ADR 0008 jóváhagyásra vár |
| T07 | Keresleti modell és számlasorok, árszabályokkal | kész |
| T08 | Akciók, jóváírások, feltételek, sell-out, `truths.json` | Fruzsina paraméter-átnézésére vár |
| T09 | Piszkos másolat hat hibafajtával, 100% találat, 0 téves riasztás | kész |
| T10 | Leckeellenőrző, `cri` parancssor | kész; ADR 0009 jóváhagyásra vár |
| T11 | Notebook-generátor, L01 | Fruzsina végigjátszására vár |
| T12 | L02, L03, piszkos ERP-export (Excel) | Fruzsina végigjátszására vár |
| T13 | Power BI-próba előkészítése (export, M-szkriptek, kontrollösszegek, útmutató) | a próba futtatására vár (Windows) |
| T14 | Lezáró átnézés, README, Phase 1 feladatlista | kész |

## Ellenőrzés a lezáráskor

- **Tiszta gépen** (friss klón a GitHubról, üres csomag-gyorsítótár): a README lépései szerint `uv sync`, adatgenerálás tiszta és piszkos változatban, adatminőség-ellenőrzés, notebookok generálása – mindez kb. 15 másodperc alatt lefutott. A `learn` csoport (JupyterLab) telepítése további néhány másodperc. Az uv telepítésével és a repó letöltésével együtt a 30 perces cél bőven teljesül.
- **Tesztek:** a friss klónban és a CI-ben is minden teszt zöld, a ruff hiba nélkül fut. A tesztek szintjei: `unit`, `golden`, `property` (Hypothesis), `simulator`, `lessons`.
- **Mutációs próbák** menet közben (szándékosan elrontott kóddal): a COGS-időszak átfedése, a késleltetett áremelés, a promóciós hatás, a túl nagy visszáru, a nem várt minőségi jelzés és a hibás lecke-megoldás esetén is elbukott a megfelelő teszt.

## Nyitott pontok a lezárás előtt (ma már mind rendezve, a T13-at kivéve)

| # | Teendő | Kinek | Hol |
| --- | --- | --- | --- |
| 1 | ADR 0008 (numpy) és ADR 0009 (PyYAML) jóváhagyása vagy elvetése | Ádám | `docs/adr/` |
| 2 | A CLAUDE.md két javítása: a 7. pontban `list_price_eur`, `invoice_unit_price_eur`, `list_price_variance_eur`; a 9. pontban a `cri validate` sora T04 helyett T06. A `cri` parancsok azóta mind elkészültek (T06–T13), ezt a „Tervezett, még NEM létezik” blokk is jelezheti. | Ádám | `CLAUDE.md` |
| 3 | Az aranyadat kézi ellenőrzése és aláírása | Fruzsina | `data/golden/CALCULATIONS.md` |
| 4 | A szimulátor paramétereinek szakmai átnézése (Retailer D feltételei, akciógyakoriság, árrések, multibuy) | Fruzsina | `docs/simulator.md` |
| 5 | Az L01–L03 leckék végigjátszása, visszajelzés | Fruzsina | `docs/learning.md` |
| 6 | A piszkos Excel-export 14. sorának ellenőrzése | Fruzsina | `data/golden/DIRTY_EXPORT.md` |
| 7 | A Power BI-próba futtatása és az eredménylap kitöltése | Ádám vagy Fruzsina | `docs/spikes/powerbi-parquet.md` |
| 8 | A Phase 1 feladatlista jóváhagyása | Ádám és Fruzsina | `docs/phase-1-plan.md` |

## Kockázatok

- **Parquet a SharePointban (ADR 0003).** A Microsoft szerint a Parquet-csatlakozó hivatalosan nem támogatja a SharePointot; kis fájlnál `Binary.Buffer`-rel működhet, nagynál nem. A T13 próba dönt; tartalék a CSV vagy az ADLS Gen2.
- **A leckéket még senki nem próbálta ki tanulóként.** A szöveg és a nehézség az L01 visszajelzése után változhat; a sablon emiatt Markdown, könnyen javítható.
- **A szimulátor realizmusa.** A paraméterek kitaláltak; amíg Fruzsina nem nézte át őket, a beépített igazságok csak technikailag helyesek, szakmailag nem igazoltak.

## Technikai adósság (a Phase 1 tervezi)

- Ügyféladat betöltése a nyers rétegbe még nincs (P1-01), és a nyersből a validált rétegbe töltés dokumentált szabályai sem (P1-02). A számlasorok dúsítása most a szimulátor kimenetében él (`src/cri/simulator/output.py`), a P1-02-ben közös modulba költözik.
- A notebook-segéd a leckeellenőrző belső szűrőfüggvényét használja (`_filter`); a P1-07 előtt nyilvános függvény lesz belőle.
- A teljes tesztfutás kb. 2 perc; ha tovább nő, a lassú szimulátortesztek külön jelölést kapnak.

## Lezárás (2026-12-01)

| # | Pont | Eredmény |
| --- | --- | --- |
| 1 | ADR 0008, ADR 0009 | Elfogadva (Ádám) |
| 2 | CLAUDE.md javításai | A frissítés külön pull requestben, Ádám átnézésére vár (a CLAUDE.md-t az AI nem módosítja egyedül) |
| 3 | Aranyadat kézi ellenőrzése | Fruzsina jóváhagyta; `data/golden/CALCULATIONS.md` kitöltve |
| 4 | Szimulátor-paraméterek | Fruzsina átnézte és elfogadta |
| 5 | L01–L03 végigjátszása | Fruzsina jóváhagyta |
| 6 | Piszkos Excel-export 14. sora | Fruzsina ellenőrizte |
| 7 | Power BI-próba (T13) | **Nyitva**: Windows-gép kell; átkerül a Phase 1-be. Amíg nincs eredmény, az ADR 0003 (Parquet → SharePoint) feltételes. |
| 8 | Phase 1 terv | Felváltotta a `docs/phase-1-web-architecture.md` (ADR 0010–0012, elfogadva) |

A jóváhagyásokat Ádám közölte 2026-12-01-én; Fruzsina jóváhagyását ő továbbította.
