# ADR 0012 – A webes felület a `frontend/` mappában, Vercelre önállóan telepíthetően, adatforrás-adapterrel

- **Állapot:** Javasolt (Ádám jóváhagyására vár)
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)
- **Részben felváltja:** ADR 0010 (a mappanév és az API időzítése)

## Kontextus

Az ADR 0010 a felületet a `web/` mappába, a FastAPI-t vele együtt tervezte. Ádám későbbi feladatleírása („Build the CRI Web Application Frontend”) ezt pontosította:
a felület a `frontend/` mappába kerül, önállóan Vercelre telepíthető, és **backend-keretrendszert (FastAPI vagy más) nem vezethetünk be automatikusan** – előbb fel kell mérni, mi létezik, és dokumentálni a javasolt integrációt.
A Python-motor (DuckDB-fájlok, uv-környezet) nem futtatható a Vercel Next.js-futtatókörnyezetében, és nem is akarjuk oda telepíteni.

## Döntés

1. **Felület:** Next.js (App Router, 16.x) + React + TypeScript + Tailwind + Recharts + Lucide a `frontend/` mappában, saját `package-lock.json`-nel. Vercel: *Root Directory* = `frontend`, preset Next.js, alapértelmezett build és install.
2. **Adatforrás-adapter:** az oldalak csak a `DataSource` interfészen keresztül kapnak adatot (`frontend/src/lib/api/`). Ma egyetlen megvalósítás van: `demo`.
3. **Demóadat:** a `uv run cri frontend-demo --out frontend/src/data/demo` parancs a **valódi** Python-pipeline-t és a `cri.metrics.waterfall` számítást futtatja a szintetikus Alpenkorn adaton, és JSON-t ír. A JSON gitben van (a Vercel-build nem futtat Pythont); a `tests/frontend/test_demo_export.py` bájtra egyezést követel a friss exporttal.
4. **Üzleti logika TypeScriptben nincs.** A demóadapter csak összead (a motor additív mértékeit a szűrőkhöz) és a három megjelenítési hányadost osztja el a motor definíciójával; ezt vitest ellenőrzi a motor összesítőivel szemben. Ahol a motorban nincs számítás (PVM, akcióértékelés, szivárgásfelderítés), a felület „Nincs még összekötve” állapotot mutat, helyettesítő számot nem.
5. **API:** a Python-motor HTTP-API-ja nem készült el az első felülettel; a W04-ben, az ADR 0010 szerint megvalósult (`src/cri/api/`, `cri serve`). A javasolt integráció (lásd `docs/frontend-architecture.md`): külön futó, vékony Python-API (az ADR 0010 szerinti FastAPI, `api` függőségi csoport), amelyet a felület `NEXT_PUBLIC_CRI_API_URL` alapján egy második `DataSource`-megvalósítással (`api`) ér el. Bevezetése új jóváhagyást igényel.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| A FastAPI most, a felülettel együtt | A feladatleírás kifejezetten tiltja az automatikus bevezetést. |
| Demószámok kézzel vagy TypeScriptben generálva | Hamis eredmény lenne; ütközik a CLAUDE.md 4.1 pontjával és az ADR 0004-gyel. |
| A demóadat build közben, Pythonnal | A Vercel-build Python nélkül fut; a gitben tartott, teszttel őrzött JSON egyszerűbb és ellenőrizhető. |

## Következmények

- Pozitív: a felület ma is telepíthető és használható; az API később egy fájl (adapter) hozzáadásával köthető be, komponenscsere nélkül.
- Negatív / kockázat: amíg nincs API, a feltöltés nem dolgozható fel a böngészőből (a felület ezt jelzi). A demó-JSON ~360 KB.
- Teendő: Ádám frissíti a `CLAUDE.md`-t (webes felület engedélyezve a `frontend/` mappában); a CI-be Node-feladat került.
