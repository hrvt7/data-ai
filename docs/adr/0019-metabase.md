# ADR 0019 – Metabase önkiszolgáló elemzéshez, Parquet-táblákon

- **Állapot:** Elfogadva (Ádám, 2026-12-02: „mehet a metabase”)
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A Power BI (ADR 0003) csak Windowson fut, Ádám és Fruzsina Macen dolgozik. Kellett egy nyílt forráskódú, böngészőben futó BI-eszköz, amelyben a kiszámolt táblákat saját kérdésekkel és diagramokkal lehet nézni. A választás a Metabase lett: AGPL-licencű, egyetlen Java-fájlként fut, és van hivatalos (MotherDuck által karbantartott) DuckDB-drivere.

Akadály: a motor DuckDB 2.0-t használ, a Metabase DuckDB-drivere (1.5.6.0) DuckDB 1.5-öt, amely 2.0-s adatbázisfájlt nem tud megnyitni.

## Döntés

1. **A motor Parquet-táblákat ír** (`src/cri/bi.py`): `dim_customer`, `dim_product`, `gold_price_waterfall`, `gold_promotions`, `gold_late_pass_through`, `gold_opportunity`, mellé `catalog.sql` (nézetek a Parquet-fájlokra, magyar leírással). A pénzösszegek `DECIMAL(18,4)` típusúak. Az írás átmeneti fájlba, majd atomi átnevezéssel történik.
2. **Mikor frissül:** minden hibátlan feltöltés után automatikusan a feltöltés `bi/` mappájába, majd a munkaterület `bi/current/` mappájába. Ha ez nem sikerül, a feltöltés akkor is kész, a naplóba figyelmeztetés kerül. Kézzel: `uv run cri bi-export [--upload up-…]`.
3. **Verziófüggetlen híd:** a Metabase egy külön, kicsi `catalog.duckdb`-t olvas, amelyet a `catalog.sql`-ből a driverrel egyező, rögzített DuckDB 1.5.6 épít (`uv run --no-project --with duckdb==1.5.6`). Ez csak nézeteket tartalmaz, az adat a Parquet-fájlokban van. Új függőség nem kerül a projektbe.
4. **Telepítés a repón kívülre:** a `tools/metabase/setup.sh` a `tools/metabase/.local/` mappába tölti le a Java 21 JRE-t (Adoptium), a Metabase 0.63.17-et és a drivert (verziók: `tools/metabase/versions.env`). A `start.sh` csak a 127.0.0.1:3001 címen indítja el; a `configure.py` az API-n létrehozza az admin felhasználót (jelszó: `.local/admin.txt`, 600-as jogosultság), csak olvasásra felveszi a katalógust, és készít egy induló dashboardot.
5. **A Metabase csak megjelenít.** A kérdések kizárólag a motor által kiszámolt mezőket összegzik vagy listázzák; üzleti képlet nem kerülhet Metabase-be (ugyanaz a szabály, mint a DAX-ra).

## Következmények

- Macen és Linuxon is működik, Docker nélkül.
- A Metabase saját adatbázisa és az ügyféladatból készült Parquet-fájlok nincsenek gitben (`/workspace/`, `tools/metabase/.local/`).
- Ha a driver új DuckDB-verzióra vált, a `versions.env` két értékét együtt kell frissíteni.
- Szerverre költözéskor (Phase 2) a Metabase-t bejelentkezés mögé kell tenni; most csak a helyi gépről érhető el.
