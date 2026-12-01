# T13 – Power BI–Parquet próba (spike)

> Állapot: **előkészítve, futtatásra vár.** Futtatja: Ádám vagy Fruzsina, Windows-gépen, Power BI Desktoppal és Power BI Service-hozzáféréssel. Az eredményt e dokumentum végén kell kitölteni.

## Mit akarunk eldönteni?

Az ADR 0003 szerint a Power BI Parquet-fájlokat olvas egy SharePoint-mappából, és a Power BI Service-ben ütemezetten, **gateway nélkül** frissül. Ez a terv legnagyobb ellenőrizetlen feltételezése. Ha nem működik, minden ügyfélnél gatewayt kellene üzemeltetni, vagy más tárolót választani.

**Ismert kockázat (a próba előtti kutatás alapján):** a Microsoft dokumentációja szerint a Power Query Parquet-csatlakozója hivatalosan csak helyi fájlt, Azure Blob Storage-ot és Azure Data Lake Storage Gen2-t támogat. Más forrásból (például SharePointból) kis fájlok a `Binary.Buffer` függvénnyel olvashatók, de nagy fájlnál a hiba: „Parquet.Document cannot be used with streamed binary values”. A SharePoint Online forrás a Service-ben gateway nélkül frissíthető, ha a lekérdezés a `SharePoint.Files` függvénnyel, rögzített webhelycímmel indul (nem `Web.Contents`-szel, és nem dinamikus címmel). Források a dokumentum végén.

Ezért a próba **két változatot** tesztel, ugyanazon az adaton:

| Változat | Fájl a SharePointban | Olvasás Power Queryben | Mit kockáztat |
| --- | --- | --- | --- |
| **A** (az ADR 0003 szerint) | Parquet | `SharePoint.Files` + `Parquet.Document(Binary.Buffer(...))` | Hivatalosan nem támogatott út; nagy fájlnál memória- vagy streamhiba. |
| **B** (tartalék) | CSV (UTF-8, ISO-dátum, tizedespont) | `SharePoint.Files` + `Csv.Document` + explicit típusok | Támogatott, de nagyobb fájl, és a típusokat a szkriptnek kell megadnia. |

A **C** változat (Parquet Azure Data Lake Storage Gen2-ben) hivatalosan támogatott, de Azure-előfizetés kell hozzá. Csak akkor próbáljuk, ha az A elbukik, és a B nem elég jó.

## Előkészítés (a repóban, bármelyik gépen)

```bash
uv run cri generate --seed 42                                   # szimulált adat
uv run cri powerbi-export data/generated/seed-42/clean --out data/generated/powerbi-spike
```

A `data/generated/powerbi-spike/` mappában:

| Mappa / fájl | Tartalom |
| --- | --- |
| `parquet/` | `dim_calendar`, `dim_product`, `dim_customer`, `fact_sell_in` Parquetben (pontos DECIMAL- és DATE-típusokkal) |
| `csv/` | ugyanez CSV-ben |
| `m/` | Power Query-szkriptek táblánként és változatonként (`<tábla>_parquet.pq`, `<tábla>_csv.pq`), minden oszlop típusával |
| `control_totals.csv` | a kontrollösszegek, amelyeket a Power BI-riportnak pontosan vissza kell adnia |

A kontrollösszegeket a DuckDB számolja (`src/cri/powerbi.py`, `CONTROL_TOTALS`). Egy teszt ellenőrzi, hogy a Parquet- és a CSV-fájlokból újraszámolva centre pontosan ugyanezek jönnek ki.

## A próba lépései (Windows, Power BI Desktop)

1. **SharePoint.** Hozz létre egy dokumentumtárban egy `cri-powerbi-spike` mappát, és töltsd fel bele a `parquet/` és a `csv/` mappa fájljait (8 fájl).
2. **Power BI Desktop → Új jelentés → Adatok lekérése → Üres lekérdezés.** A Speciális szerkesztőbe másold be az `m/dim_calendar_parquet.pq` tartalmát. Írd át a `SiteUrl`-t a webhely gyökércímére (például `https://ceg.sharepoint.com/sites/Elemzes`). Nevezd el a lekérdezést `dim_calendar`-nak. Ugyanígy a másik három táblával (`*_parquet.pq`).
3. **Hitelesítés:** ha kéri, „Szervezeti fiók”, a webhely gyökérszintjén.
4. **Ellenőrizd a típusokat** a Power Query-szerkesztőben: a pénzösszegek „Fix tizedes szám” (`Currency.Type`), a dátumok dátum típusúak. Ha egy pénzoszlop hibás értékeket mutat (például ezerszeres értéket vagy hibát), az a Parquet DECIMAL-típus olvasási hibája: jegyezd fel.
5. **Modell:** kapcsolatok `fact_sell_in[invoice_date] → dim_calendar[date_key]`, `fact_sell_in[customer_id] → dim_customer[customer_id]`, `fact_sell_in[sku_id] → dim_product[sku_id]` (sok-az-egyhez, egyirányú szűrés).
6. **Mértékek** – csak összegzés, üzleti logika nélkül (ADR 0003):
   ```
   Nettó árbevétel EUR = SUM ( fact_sell_in[net_invoice_amount_eur] )
   Bruttó árbevétel EUR = SUM ( fact_sell_in[gross_amount_eur] )
   Mennyiség = SUM ( fact_sell_in[quantity_units] )
   Sorok száma = COUNTROWS ( fact_sell_in )
   ```
7. **Riport:** négy kártya a négy mértékkel, és három mátrix: nettó árbevétel vevőnként (`customer_name`), naptári évenként (`year`) és kategóriánként (`category`).
8. **Összevetés:** minden számnak egyeznie kell a `control_totals.csv` megfelelő sorával, centre pontosan.
9. **Mentés PBIP-ként:** Fájl → Mentés másként → Power BI-projekt (`.pbip`), a repó `powerbi/spike/` mappájába. A helyi beállítások és a gyorsítótár nincsenek gitben (`.gitignore`).
10. **Közzététel** a Power BI Service-ben egy munkaterületre. A szemantikai modell beállításaiban: Adatforrás hitelesítő adatai → SharePoint → OAuth2. **Ütemezett frissítés**: naponta egyszer, és egy kézi „Frissítés most”.
11. **Siker:** a frissítés **gateway nélkül** lefut, és a kártyák utána is a kontrollösszegeket mutatják.
12. **B változat:** ugyanez a `*_csv.pq` szkriptekkel, egy másik jelentésben (vagy a lekérdezések cseréjével). Így összehasonlítható a két út.
13. **(Ajánlott) terhelési próba:** egy valódi ügyfél több évnyi adata tízszer ennyi sor is lehet. Ha az A változat működik, tölts fel egy nagyobb `fact_sell_in.parquet`-t (például más seeddel generált adatot többször egymás után, vagy kérj tőlem egy nagyobb exportot), és nézd meg, előjön-e a „streamed binary values” hiba.

## Döntési szabály

| Eredmény | Döntés |
| --- | --- |
| A működik: frissítés gateway nélkül, a számok egyeznek, nagyobb fájllal is | Az ADR 0003 marad; a próba igazolta. |
| A csak kis fájllal működik, B igen | **Új ADR:** CSV a SharePointban (a Parquet csak belső formátum marad), vagy C változat. |
| Egyik sem frissül gateway nélkül | **Új ADR:** C változat (ADLS Gen2) vagy gateway, költséggel és üzemeltetéssel együtt mérlegelve. |

Az elfogadott ADR 0003-at nem írjuk át: ha a döntés változik, új ADR készül, és a 0003 állapota „Felváltva” lesz (`docs/adr/README.md`).

## Eredmény (a próba után kitöltendő)

| Kérdés | A (Parquet) | B (CSV) |
| --- | --- | --- |
| Betölt a Desktopban? | | |
| Típusok helyesek (pénz, dátum)? | | |
| Kontrollösszegek centre egyeznek? | | |
| Ütemezett frissítés gateway nélkül sikeres? | | |
| Hibaüzenet (ha volt) | | |
| Nagyobb fájl (méret, eredmény) | | |

Dátum, ki futtatta, Power BI Desktop-verzió:

Döntés és ADR-hivatkozás:

## Források

- Microsoft Learn – Power Query Parquet connector, Limitations and considerations: <https://learn.microsoft.com/en-us/power-query/connectors/parquet>
- Microsoft Fabric Community – SharePoint Online forrás gateway nélkül: <https://community.fabric.microsoft.com/t5/Service/Using-a-data-source-in-SharePoint-without-configuring-the-On/m-p/3438582>
- Microsoft Fabric Community – dinamikus forrás (`Web.Contents` paraméterrel) nem frissíthető a Service-ben: <https://community.fabric.microsoft.com/t5/Service/Web-Contents-with-dynamic-file-URL/m-p/931074>
