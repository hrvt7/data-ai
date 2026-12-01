# ADR 0002 – pandas 3.x a Python-adatkezeléshez és a tanuláshoz

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

A Python-rétegben dataframe-könyvtár kell az Excel/CSV-beolvasáshoz, a Pandera-validációhoz és a leckékhez. A T01 idején az aktuális verzió a pandas 3.1.2. A legtöbb online tananyag még pandas 2-szintaxist mutat, amely több ponton (láncolt értékadás, szöveges adattípus) másképp viselkedik.

## Döntés

**pandas 3.x** a kódban és a leckékben is. A nehezebb összesítések DuckDB-ben futnak (ADR 0001); a pandas a betöltés, a tisztítás és a validáció eszköze.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| pandas 2.x | Rövidebb támogatási idő; később kényszerű átállás, a leckéket újra kellene írni. |
| Polars | Lásd ADR 0001. |

## Következmények

- A `CLAUDE.md` tiltja az elavult mintákat (láncolt értékadás, `inplace=True`).
- A leckéknél, ha külső anyagra hivatkozunk, jelezni kell, ha az pandas 2-re íródott.
- A füstteszt ellenőrzi, hogy a telepített pandas főverziója 3.
