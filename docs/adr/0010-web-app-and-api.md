# ADR 0010 – Helyi webalkalmazás (Next.js) és vékony API (FastAPI) a Python-motor előtt

- **Állapot:** Javasolt – Ádám jóváhagyására vár
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

Ádám a Phase 1-re böngészőből használható CRI-kezelőfelületet kért: ügyfelek, feltöltés, valódi Python-feldolgozás, adatminőség, elemzések, riportok. A `CLAUDE.md` eddig tiltotta a webes felületet, az API-t és a webframeworköket, ha nincs rá kérés. A számításoknak a meglévő, tesztelt Python + DuckDB motorban kell maradniuk (ADR 0001, 0004).

## Döntés

- **Felület:** Next.js + React + TypeScript + Tailwind a `web/` mappában, saját `package-lock.json`-nel. A böngésző csak a Next.js szerverével beszél, amely a `/api/*` hívásokat a helyi Python-API-nak továbbítja.
- **API:** FastAPI a `src/cri/api/` mappában, egy új `api` függőségi csoportban (`fastapi`, `uvicorn`, `python-multipart`; tesztekhez `httpx`). Az API vékony réteg: kérést fogad, a meglévő motorfüggvényeket hívja, és JSON-t ad vissza. Üzleti számítás nincs benne, és a TypeScriptben sincs.
- **Működés:** helyi, egyfelhasználós, hitelesítés nélkül; az API csak a `127.0.0.1` címen figyel.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| A Next.js a `cri` parancsot futtatja alfolyamatként | Konzolkimenetet kellene értelmezni, nincs géppel ellenőrzött szerződés, a háttérfeladatok állapota nehezen követhető. |
| Streamlit vagy Dash (csak Python) | Gyors, de nem adja a kért prémium, egyedi felületet, és ügyfélkiszolgálásra később nehezen bővíthető. |
| Számítás TypeScriptben | Ütközik az ADR 0004-gyel: a számítás csak tesztelt Python-kódban lehet. |

## Következmények

- Pozitív: egy motor, két belépési pont (parancssor és web); az OpenAPI-sémából TypeScript-típusok generálhatók.
- Negatív / kockázat: két nyelv és két csomagkezelő (uv és npm); a CI-ben Node-feladat is kell.
- Mit kell ezért másképp csinálni: a `CLAUDE.md` 2., 3. és 5. pontját Ádámnak frissítenie kell (webes felület és API engedélyezve, a tiltólistáról lekerül a FastAPI és a Next.js). A Supabase, a hitelesítés és az ügyfélportál továbbra is tiltott.
