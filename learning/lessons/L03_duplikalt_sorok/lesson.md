# L03 – Duplikált számlasorok: számlálás és szűrés csoportokra

> Szint: kezdő · Adatkészlet: piszkos ERP-export (`golden_dirty`) · Új fogalom: `COUNT` és `HAVING`

## 1. Üzleti probléma

Az ügyfél ERP-rendszeréből érkezett egy Excel-export (`data/golden/erp_export_dirty.xlsx`). Mielőtt bármit kiszámolnánk belőle, meg kell nézni, **megbízható-e**. Az egyik leggyakoribb hiba a **duplikáció**: ugyanaz a számlasor kétszer kerül az exportba. Ilyenkor az árbevétel túl magasnak látszik, és minden elemzés rossz lesz.

A kérdés: **mely számlasor-azonosítók szerepelnek egynél többször az exportban, és hányszor?**

Az adat ezért most a **nyers rétegből** (*raw layer*) jön. Ide az export pontos másolata kerül, hibákkal együtt, ellenőrzés nélkül. A validált rétegbe (`core`) hibás adat nem kerülhet, ott a táblák üresek maradnak. A nyers táblákra a `raw.` előtaggal hivatkozol, például `raw.fact_sell_in`. A nyers rétegben minden érték szöveg, pontosan úgy, ahogy az exportban állt.

Excelben ezt egy kimutatással csinálnád: sorcímke a számlasor-azonosító, érték a „Darab”, majd egy **értékszűrő**: „Darab nagyobb mint 1”.

## 2. Technikai magyarázat

**Számlálás** (*counting*): a `COUNT(*)` megszámolja a sorokat. `GROUP BY`-jal csoportonként számol, ahogy a `SUM` az L01-ben csoportonként összegzett. Ez a kimutatás „Darab” értéke.

**Szűrés csoportokra** (*filtering groups*): a `HAVING feltétel` az összesítés **után** szűr, a csoportokra. A `WHERE` (L02) az összesítés **előtt**, az egyes sorokra szűr. Ezért:

- `WHERE quantity_units > 100` – csak a 100 darabnál nagyobb számlasorok kerülnek a csoportokba;
- `HAVING COUNT(*) > 1` – csak azok a csoportok maradnak, amelyekben egynél több sor van.

Az összesítő függvényt (`COUNT`, `SUM`) `WHERE`-ben nem használhatod, mert a `WHERE` idején még nincs meg a csoport. Ha mégis megpróbálod, a DuckDB hibát ad. Ez az egyik leggyakoribb kezdő hiba.

A lekérdezés részeinek sorrendje mindig ez: `SELECT … FROM … WHERE … GROUP BY … HAVING … ORDER BY …`.

## 3. Kód

A példa megszámolja, hány sor jött az exportban vevőnként:

```sql
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM raw.fact_sell_in
GROUP BY customer_id
ORDER BY customer_id
```

Soronként:

1. `customer_id,` – a sorcímke: a vevő.
2. `COUNT(*) AS row_count` – az érték: hány sor tartozik a vevőhöz.
3. `FROM raw.fact_sell_in` – a nyers exportból (a `raw.` előtag a nyers réteg).
4. `GROUP BY customer_id` – vevőnként.
5. `ORDER BY customer_id` – vevő szerint rendezve.

Vesd össze az L01 első lekérdezésével, amely a tiszta adatot mutatta: ugyanannyi sora van-e most minden vevőnek?

## 4. Gyakorlófeladat

**Feladat:** keresd meg a nyers exportban (`raw.fact_sell_in`) azokat a **számlasor-azonosítókat** (`invoice_line_id`), amelyek **egynél többször** szerepelnek.

Az eredmény két oszlopból álljon, pontosan ezekkel a nevekkel:

- `invoice_line_id` – a számlasor azonosítója;
- `row_count` – hányszor szerepel az exportban.

A sorok sorrendje nem számít. Ha elakadsz: `hint("L03", 1)`.

Ha megvan, nézd meg a duplikált sorokat egyenként (`SELECT * FROM raw.fact_sell_in WHERE invoice_line_id = '…'`). Mindkét duplikáció egyforma? Az egyik pontos másolat, a másiknál a mennyiség is eltér. Ezt a különbséget a minőségellenőrzés is külön jelzi (`DUP_FULL` és `DUP_KEY`).
