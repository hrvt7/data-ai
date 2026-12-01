# ADR 0003 – Parquet-átadás a Power BI felé, üzleti logika nélkül a DAX-ban

- **Állapot:** Elfogadva, a T13 próbának kell igazolnia
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

Az ügyfél-dashboard Power BI-ban készül. A DuckDB-hez létezik Power Query-konnektor, de a Power BI Service-ben on-premises gateway kell hozzá, ami csak bekapcsolt gépen működik, és ez a funkció kísérleti. A számítási logikának (árlépcső, PVM, akcióértékelés) egy helyen, tesztelve kell élnie.

## Döntés

A Python/DuckDB réteg a kész „gold” táblákat **Parquet-fájlként** adja át az ügyfél SharePoint-mappájába, egy `control_totals.csv`-vel együtt. A Power BI szemantikai modell ezeket olvassa; **a DAX csak egyszerű összesítést és arányt számol**, üzleti logikát nem. A Power BI-riport PBIP-formátumban, gitben él.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| DuckDB Power Query-konnektor | Egyedi ODBC-driver és konnektor kell; a Service-ben gateway kell; kísérleti. Fejlesztéshez helyben használható. |
| MotherDuck | Plusz szolgáltató és költség, a Service-hez ott is gateway kell. |
| Fabric Lakehouse | Licencköltség; csak ha az ügyfélnek már van. |

## Következmények

- Nyitott kérdés: a SharePoint-mappából olvasott Parquet ütemezett frissítése gateway nélkül. **Ezt a T13 próba igazolja vagy cáfolja**; cáfolat esetén új ADR kell.
- Minden kiküldés előtt automatikus egyeztetés: a Power BI összegei = `control_totals.csv`.
- A Power BI Desktop csak Windowson fut; a riportszerkesztéshez Windows-környezet kell.
