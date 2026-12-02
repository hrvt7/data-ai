# Architektúra

> Állapot: Phase 0. A dokumentum a célarchitektúrát írja le, és jelöli, mi készült el.
> Kapcsolódó döntések: [ADR 0001–0009](adr/README.md).

## Cél egy mondatban

Egy elemző (Fruzsina) egy ügyfél ERP-exportjából determinisztikusan, visszakövethetően előállítja az árlépcsőt, a PVM-hidat, a vevői és SKU-profitabilitást és az akciók értékelését, majd ezt Power BI-ban és PDF-ben adja át – és közben tanulja az ehhez szükséges SQL-t és Pythont.

## Rétegek

| Réteg | Hol él | Feladat | Állapot |
| --- | --- | --- | --- |
| Ingest | `src/cri/ingest/` (később) | Excel/CSV beolvasása változtatás nélkül, forrásmezőkkel | Phase 1 (P1-01) |
| Raw | DuckDB `raw` séma | Az import pontos másolata, megkötések nélkül, duplikációkkal (ADR 0007/B) | T03 |
| Quality | `src/cri/schema/contracts.py`, `src/cri/quality/` | Pandera-szabályok, magyar nyelvű hibalista | T04 |
| Core | DuckDB `core` séma | Validált csillagséma kulcsokkal, `list_price_eur` és `*_eur` értékekkel | T03 (séma); a szimulátor saját adatát betölti (T06–T08); ügyféladat: Phase 1 (P1-02) |
| Metric Library | `src/cri/metrics/` (később) | Tesztelt számítások → `gold_*` táblák, `run_id`-val; első elem az árlépcső | Phase 1 (P1-03–P1-05) |
| Export | Parquet / CSV + `control_totals.csv` | Átadás a Power BI-nak (ADR 0003) | T13 próba előkészítve (`cri powerbi-export`); Phase 1 (P1-06) |
| BI (Metabase) | Parquet + `catalog.sql`, `workspace/bi/current/` | Önkiszolgáló elemzés böngészőben, Macen is (ADR 0019) | Kész: automatikus frissítés hibátlan feltöltés után, `cri bi-export`, `tools/metabase/` |
| Riport | PDF | Vezetői riport ugyanazokból a gold táblákból | Phase 1 |
| Learning Mode | `src/cri/learning/`, `learning/lessons/` | Leckék, determinisztikus ellenőrző, notebookok | T10–T12 (L01–L03) |
| Szimulátor | `src/cri/simulator/` | Alpenkorn Foods tesztadat beépített igazságokkal és szándékos hibákkal | T06–T09 |

## Adatfolyam

```
ügyfél Excel/CSV ─► ingest ─► raw séma ─► quality (Pandera) ─► core séma (csillagséma)
                                               │                       │
                                               ▼                       ▼
                                      hibalista (Markdown)   Metric Library (gold táblák, run_id)
                                                                       │
                                        ┌──────────────────────────────┼────────────────────┐
                                        ▼                              ▼                    ▼
                          Parquet → SharePoint → Power BI         PDF-riport     Learning Mode notebook
```

A Phase 0-ban az „ügyfél Excel/CSV” helyén az Alpenkorn Foods szimulátor kimenete áll.

## Az adatmodell röviden

Részletes mezőszótár: `docs/data-model.md` (T03).

- **Dimenziók:** `dim_calendar`, `dim_product`, `dim_customer`, `dim_price_list`, `dim_fx_rate`, valamint a `map_retailer_sku` megfeleltető tábla.
- **Ténytáblák:** `fact_sell_in` (számlasor), `fact_off_invoice`, `fact_promo`, `fact_sell_out`, `fact_cogs`.
- **Kötelező szabályok (ADR 0007):**
  - `gross_amount = invoice_unit_price × quantity_units` – nem listaárból;
  - `net_invoice_amount = gross_amount − on_invoice_discount`;
  - eredeti összeg és pénznem mindig megmarad, mellette `*_eur` rögzített havi árfolyammal;
  - `document_type ∈ {invoice, credit_note}`; a szabályos jóváírás nem hiba.

## Elkülönítés és biztonság

- Projektenként (ügyfélenként) egy `.duckdb` fájl; két ügyfél adata soha nincs egy fájlban.
- Adatbázisfájl, generált adat és titok nem kerül gitbe (`.gitignore`).
- A repóban csak kitalált adat van (Alpenkorn Foods, Retailer A–E).
- Az ügyfél adata az ügyfél SharePoint-tenantjában marad (ADR 0003).

## Ami szándékosan nincs

Webes felület, API, Supabase, SaaS-réteg, Claude API a termékkódban, agent-framework. Ezek bevezetése új ADR-t és külön jóváhagyást igényel.
