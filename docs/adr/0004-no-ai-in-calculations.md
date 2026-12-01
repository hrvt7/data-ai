# ADR 0004 – Az AI nem számol: minden szám determinisztikus kódból jön

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

A szolgáltatás értéke az, hogy az ügyfél megbízhat a számokban. Egy nyelvi modell számolásban és adatfeldolgozásban tévedhet, és a tévedés nem visszakövethető. Olyan eszközök, amelyekben az LLM maga generál és futtat kódot (pl. PandasAI, DB-GPT), ezért nem felelnek meg.

## Döntés

**Minden számot determinisztikus, tesztelt kód állít elő** (Python, DuckDB SQL). A Claude szerepe később: feladatértelmezés, elemzési terv, előre definiált és validált eszközök hívása, értelmezés, tanítás. A Phase 0-ban a termékkódban nincs Claude API-hívás; a Claude csak fejlesztői segéd (Claude Code).

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| PandasAI | Az LLM Python-kódot generál és futtat. |
| DB-GPT | Teljes agent-platform, túlméretezett, ugyanaz a probléma. |
| Szabad text-to-SQL | Csak SQLGlot-validált, read-only lekérdezésként, és előnyben a tesztelt Metric Library-függvények. |

## Következmények

- A termékbeli AI szövegében szereplő minden számnak számított eredménytáblából kell jönnie; ezt később automatikus számellenőrző vizsgálja.
- A leckék ítélete is determinisztikus: az AI magyarázhat, de nem dönti el, hogy egy válasz helyes-e.
- Agent-framework (LangChain, LlamaIndex stb.) nem kerül a projektbe.
