# ADR 0007 – Adatkezelési alapszabályok: listaár, nyers réteg, pénznem, jóváírás

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina (a Phase 0 terv jóváhagyásakor előírt kötelező pontosítások)

## Kontextus

A Phase 0 terv első változata négy ponton egyszerűsített, ami valós ERP-adaton hibás eredményt adna: a bruttó összeget listaárból számolta, a duplikációt már íráskor elutasította volna, nem rögzítette a pénznemkezelést, és a negatív mennyiséget automatikusan hibának tekintette.

## Döntés

**A) Listaár ≠ számlázott ár.** A számlasor a tényleges `invoice_unit_price`-t hordozza; a `list_price` a `dim_price_list`-ből jön, a számlázás napján érvényes érték.
`gross_amount = invoice_unit_price × quantity_units`, `net_invoice_amount = gross_amount − on_invoice_discount`. A validált rétegben minden sor kap `list_price`-t és `list_price − invoice_unit_price` eltérést.

**B) Nyers és validált réteg.** `raw` séma: az import pontos másolata, megkötések nélkül, duplikációkkal, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). `core` séma: validált csillagséma kulcsokkal. A duplikációt a minőségellenőrző ismeri fel és jelenti (teljes duplikátum; azonos üzleti kulcs eltérő értékkel); hogy mi kerül a `core`-ba, azt dokumentált, naplózott szabály dönti el.

**C) Pénznem.** Az eredeti összeg és pénznem mindig megmarad. A validált rétegben minden összeg mellé `*_eur` érték kerül a `dim_fx_rate` rögzített havi árfolyamával, `fx_rate_used` és `fx_rate_source` mezővel. Eltérő pénznemű összegek közvetlen összeadását a kód hibával megakadályozza. Minden riport feltünteti a pénznemet és az átváltás módszerét.

**D) Negatív mennyiség.** `document_type ∈ {invoice, credit_note}`. Szabályos jóváírás: `credit_note`, negatív mennyiség és összeg, létező `reference_invoice_line_id`, nem haladja meg az eredeti mennyiséget. Hiba: negatív mennyiség `invoice` soron; hivatkozás nélküli jóváírás; az eredetinél nagyobb visszáru.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Bruttó listaárból | Elrejti a listaártól eltérő számlaárakat, amelyek az árlépcső egyik keresett szivárgása. |
| Egyedi kulcs a raw rétegben | Az import elbukna a duplikátumon, és nem tudnánk mérni az ERP-export minőségét. |
| Mindent EUR-ban tárolni | Az eredeti összeg elveszne, az átváltás nem lenne visszakövethető. |
| Negatív mennyiség = mindig hiba | A szabályos jóváírások hamis hibajelzést adnának. |

## Következmények

- T03: két séma (`raw`, `core`); a `fact_sell_in` mezői: `document_type`, `reference_invoice_line_id`, `invoice_unit_price`.
- T04: Pandera-szabályok mind a négy pontra, jó és hibás mintával; külön teszt arra, hogy a szabályos jóváírás nem hiba.
- T06–T09: a szimulátor listaártól eltérő számlaárakat, szabályos jóváírásokat, hibás negatív mennyiségeket, duplikációkat és CHF-es számlákat is generál, pontos listával.
- Bármely számítás, amely pénznemeket keverne átváltás nélkül, hibát dob.
