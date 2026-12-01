# Piszkos ERP-export (`erp_export_dirty.xlsx`)

Az aranyadat számlasorai úgy, ahogy egy ügyfél ERP-rendszere Excelben küldhetné, két szándékos hibával. Az L03 lecke (duplikált számlasorok) és a `golden_dirty` lecke-adatkészlet használja. Minden cella szövegként van tárolva, pontosan a CSV-formátumban.

| Excel-sor (adatsor) | Tartalom |
| --- | --- |
| 1–12 | A `fact_sell_in.csv` 12 sora változatlanul. |
| 13 | Az 5-ös számlasor **pontos másolata** (teljes duplikáció → `DUP_FULL`). |
| 14 | A 9-es számlasor **újra**, de 180 helyett 18 darabbal és ehhez illő összegekkel: bruttó 54,00, kedvezmény 2,70, nettó 51,30 (azonos kulcs, eltérő érték → `DUP_KEY`). |

A várt eredmény (L03): az 5-ös és a 9-es azonosító szerepel kétszer. Ezt a `tests/lessons/test_lessons.py` a T04 minőségellenőrzés jelzéseivel is összeveti, a `tests/golden/test_dirty_export.py` pedig azt ellenőrzi, hogy a fájl pontosan a fenti tartalom.

**Fruzsina ellenőrizte (2026-12-01):** a 14. sor összegei (18 × 3,00 = 54,00; 5% kedvezmény = 2,70; nettó 51,30).
