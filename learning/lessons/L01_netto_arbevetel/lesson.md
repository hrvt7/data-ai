# L01 – Nettó árbevétel: összegzés csoportonként

> Szint: kezdő · Adatkészlet: aranyadat (`golden`, 12 számlasor) · Új fogalom: `SUM` és `GROUP BY`

## 1. Üzleti probléma

A pénzügy azt kérdezi: **mennyi volt a nettó számlázott árbevétel márciusban és áprilisban?**

A nettó számlázott árbevétel (*net invoice amount*) a számlasorok bruttó értéke, csökkentve a számlán szereplő kedvezménnyel. A jóváírások (*credit note*, például visszáru) negatív összeggel szerepelnek, és **csökkentik** az árbevételt. Ezért nem elég csak a számlákat összeadni.

Van egy csapda is. Az egyik vevő, a svájci exportvevő, **CHF-ben** fizet, a többiek EUR-ban. 100 CHF és 100 EUR összege nem „200 valami”, hanem hibás szám. A szabályunk ezért az, hogy **eltérő pénznemű összegeket soha nem adunk össze közvetlenül** (CLAUDE.md 9. pont). Vagy pénznemenként összegzünk, vagy előbb mindent EUR-ra váltunk.

Excelben ezt egy **kimutatással** (*pivot table*) oldanád meg: a pénznem a sorcímke, a nettó összeg az érték, „Összeg” függvénnyel. Power BI-ban egy mátrix vizualizáció, sorban a pénznemmel. SQL-ben ugyanezt a `GROUP BY` csinálja.

## 2. Technikai magyarázat

**Lekérdezés** (*query*): kérdés az adatbázisnak, amely mindig egy táblázatot ad vissza. A legegyszerűbb lekérdezés két részből áll:

- `SELECT` – mely oszlopokat kérem (Excelben: mely oszlopokat teszem a kimutatásba);
- `FROM` – melyik táblából (Excelben: melyik munkalapról).

Az összes számlasor tehát így kérhető le: `SELECT * FROM fact_sell_in`. A `*` azt jelenti, hogy „minden oszlop”.

**Összesítő függvény** (*aggregate function*): sok sorból egy értéket csinál. A `SUM(oszlop)` összead, ugyanúgy, mint Excelben a `SZUM`.

**Csoportosítás** (*grouping*): a `GROUP BY oszlop` azt mondja meg, hogy az összesítés csoportonként történjen, nem az egész táblára. Ez a kimutatás **sorcímkéje**. Ahány különböző érték van a `GROUP BY` oszlopában, annyi sora lesz az eredménynek.

**Oszlopnév** (*alias*): az `AS` után adhatsz nevet egy számolt oszlopnak, például `SUM(net_invoice_amount) AS net_invoice_amount`. Enélkül az oszlop neve maga a képlet lenne.

Egy szabály, amit érdemes rögtön megjegyezni: ami a `SELECT`-ben szerepel, az **vagy** a `GROUP BY`-ban van (ez a sorcímke), **vagy** összesítő függvényen belül (ez az érték). Ha valamelyik kimarad, a DuckDB hibát ad.

A táblák a `core` sémában vannak. A leckékben ezt nem kell kiírni: `fact_sell_in` elég, nem kell `core.fact_sell_in`. A számlasor fontos mezői:

| Mező | Jelentése |
| --- | --- |
| `customer_id` | vevő azonosítója |
| `document_type` | `invoice` (számla) vagy `credit_note` (jóváírás) |
| `net_invoice_amount` | nettó összeg a számla saját pénznemében |
| `currency` | a számla pénzneme (EUR vagy CHF) |
| `net_invoice_amount_eur` | ugyanez EUR-ban, a hónap rögzített árfolyamával |

## 3. Kód

Először nézzük meg a nyers számlasorokat. Ez még nem összegez, csak mutat:

```sql
SELECT invoice_line_id, document_type, customer_id, net_invoice_amount, currency
FROM fact_sell_in
ORDER BY invoice_line_id
```

Az `ORDER BY` a sorok sorrendjét adja meg (Excelben: rendezés). Figyeld meg a jóváírási sort: negatív az összege.

Most a példa: **nettó árbevétel vevőnként, EUR-ban.** Itt szabad összeadni, mert az `_eur` oszlop már egységesen EUR-ban van.

```sql
SELECT
    customer_id,
    SUM(net_invoice_amount_eur) AS net_invoice_amount_eur
FROM fact_sell_in
GROUP BY customer_id
ORDER BY customer_id
```

Soronként:

1. `SELECT customer_id,` – a sorcímke: a vevő.
2. `SUM(net_invoice_amount_eur) AS net_invoice_amount_eur` – az érték: a nettó EUR-összeg, a jóváírásokkal együtt (azok negatívak, így levonódnak). Az oszlop neve `net_invoice_amount_eur` lesz.
3. `FROM fact_sell_in` – a számlasorok táblájából.
4. `GROUP BY customer_id` – vevőnként összegezzen.
5. `ORDER BY customer_id` – vevő szerint rendezve mutassa.

Ellenőrizd magad: a C01 vevőnél a jóváírás csökkenti az összeget. Hasonlítsd össze az első lekérdezés soraival.

## 4. Gyakorlófeladat

**Feladat:** add meg a **nettó számlázott árbevételt eredeti pénznemenként**, a jóváírásokkal együtt.

Az eredmény két oszlopból álljon, pontosan ezekkel a nevekkel:

- `currency` – a pénznem;
- `net_invoice_amount` – a nettó összeg az eredeti pénznemben.

Minden pénznemnek egy sora legyen. A sorok sorrendje nem számít.

Ha elakadsz, kérj tippet: `hint("L01", 1)`. A harmadik tipp már szinte a megoldás.
