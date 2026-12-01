# L02 – Listaár és számlaár: szűrés és számolt oszlop

> Szint: kezdő · Adatkészlet: aranyadat (`golden`) · Új fogalom: `WHERE` és számolt oszlop

## 1. Üzleti probléma

Az árlista szerint egy termék ennyibe kerül, de a számlán gyakran kevesebb áll. A különbség az **árszivárgás** (*price leakage*) első lépcsője: pénz, ami még a számla kiállítása előtt elfolyik. Az ügyfél kérdése: **melyik számlasoron számláztunk a listaár alatt, és mennyit veszítettünk rajta?**

A szivárgásnak többféle oka lehet. Akció, egyedi vevői ár vagy egy áremelés, amelyet a vevőnél késve vezettek át. Mindhármat megtalálod az aranyadatban. Az ok kiderítése a következő lépés; most csak azt kell megtalálni, **hol** és **mennyi**.

Excelben ezt két lépésben csinálnád: egy segédoszlopban kiszámolnád az eltérést (`=listaár − számlaár`), aztán **szűrnél** azokra a sorokra, ahol az eltérés nagyobb nullánál. SQL-ben a segédoszlop a **számolt oszlop**, a szűrő a `WHERE`.

## 2. Technikai magyarázat

**Számolt oszlop** (*calculated column*): a `SELECT` után nemcsak meglévő oszlopot írhatsz, hanem képletet is, ugyanúgy, mint egy Excel-cellába. Például `list_price_eur - invoice_unit_price_eur AS price_gap_eur`. A képlet minden sorra külön kiszámolódik; az `AS` adja a nevét, ahogy az L01-ben.

**Szűrés** (*filtering*): a `WHERE feltétel` csak azokat a sorokat tartja meg, amelyekre a feltétel igaz. Ez az Excel szűrője vagy a Power BI szűrőpanelje. Feltételek:

- összehasonlítás: `=`, `<>` (nem egyenlő), `<`, `>`, `<=`, `>=`;
- szöveg idézőjelek között: `customer_id = 'C01'`;
- több feltétel `AND`-del (mindkettő igaz) vagy `OR`-ral (legalább az egyik igaz).

A `WHERE` az összegzés **előtt** szűr: csak a megmaradt sorok kerülnek a `SELECT`-be.

**Melyik árat hasonlítsd?** A listaár mindig EUR-ban van (`list_price_eur`). A számlaár a számla saját pénznemében van (`invoice_unit_price`), és mellette EUR-ban is (`invoice_unit_price_eur`, a hónap rögzített árfolyamával). Csak azonos pénznemű árakat szabad összehasonlítani, ezért itt az `_eur` oszlop kell.

**Jóváírás:** egy jóváírás nem eladás, hanem visszáru. Árszivárgásnál csak a számlákat (`document_type = 'invoice'`) nézzük.

## 3. Kód

A példa a C01 vevő számlasorait mutatja, és kiszámolja a nettó egységárat:

```sql
SELECT
    invoice_line_id,
    quantity_units,
    net_invoice_amount_eur,
    net_invoice_amount_eur / quantity_units AS net_unit_price_eur
FROM fact_sell_in
WHERE customer_id = 'C01'
ORDER BY invoice_line_id
```

Soronként:

1. `invoice_line_id, quantity_units, net_invoice_amount_eur,` – meglévő oszlopok.
2. `net_invoice_amount_eur / quantity_units AS net_unit_price_eur` – számolt oszlop: a nettó érték osztva a mennyiséggel, vagyis mennyit kaptunk ténylegesen egy darabért.
3. `FROM fact_sell_in` – a számlasorokból.
4. `WHERE customer_id = 'C01'` – csak a C01 vevő sorai.
5. `ORDER BY invoice_line_id` – sorszám szerint.

Nézd meg a jóváírási sort is: a mennyiség és az érték is negatív, így a nettó egységár pozitív marad.

## 4. Gyakorlófeladat

**Feladat:** keresd meg azokat a **számlasorokat** (jóváírás nélkül), ahol az EUR-ban számolt számlaár **kisebb** a listaárnál.

Az eredmény négy oszlopból álljon, pontosan ezekkel a nevekkel:

- `invoice_line_id` – a számlasor azonosítója;
- `customer_id` – a vevő;
- `price_gap_eur` – egységnyi eltérés: listaár − számlaár (EUR);
- `price_gap_total_eur` – a sor teljes eltérése: egységnyi eltérés × mennyiség (EUR).

A sorok sorrendje nem számít. Ha elakadsz: `hint("L02", 1)`.
