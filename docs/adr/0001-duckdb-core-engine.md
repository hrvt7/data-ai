# ADR 0001 – DuckDB a számítómotor, projektenként egy adatbázisfájl

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

Az ügyfelek (közepes FMCG-gyártók) adatmennyisége jellemzően néhány százezer, legfeljebb néhány millió számlasor. Kell egy SQL-motor, amely helyben fut, nem igényel szervert, olvas CSV-t, Excelből betöltött táblát és Parquetet, és két ügyfél adatát fizikailag is elválasztja. A Python-csomag 2.0.1-es verziója MIT licenc alatt érhető el, és a Phase 0 próbafuttatásában együttműködött a pandas 3-mal és a Panderával.

## Döntés

Minden számítás DuckDB-ben (SQL) vagy pandasban fut. **Projektenként (ügyfélenként és elemzésenként) egy `.duckdb` fájl**, két sémával: `raw` (az import pontos másolata) és `core` (validált csillagséma), lásd ADR 0007. A Parquet-exportot a DuckDB saját `COPY … (FORMAT parquet)` utasítása végzi.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| PostgreSQL / Supabase | Szerver kell hozzá; a Phase 0–1 helyi, egyfős elemzői munka. Később a webes réteg metaadataihoz jöhet, az elemzési adathoz nem. |
| Csak pandas | Az SQL-t Fruzsinának tanulnia kell, és a nagyobb összesítések SQL-ben olvashatóbbak és gyorsabbak. |
| Polars | Második dataframe-API egy kezdő felhasználónak; KKV-adatmennyiségnél nincs rá szükség. |
| Databricks / Spark | Költséges és túlméretezett; a Free Edition kereskedelmi célra nem használható. |

## Következmények

- Pozitív: nincs szerver, a fájl másolható és archiválható; az ügyféladatok elkülönítése fájlszinten adott.
- Negatív: egy fájlt egyszerre csak egy író folyamat használhat; párhuzamos írásra nincs szükség, de a kódnak ezt tiszteletben kell tartania.
- A `.duckdb` fájlok nem kerülnek gitbe (`.gitignore`).
