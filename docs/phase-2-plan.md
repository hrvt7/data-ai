# Phase 2 – „Valódi adaton is működjön” – feladatlista

> Állapot: **jóváhagyva** (Ádám, 2026-12-04), Ádám indította 2026-12-04-én („indulj”). Indoklás: [`audit-2026-12-04.md`](audit-2026-12-04.md).
> Ez az egyetlen élő feladatlista. A korábbiak lezárva: [`phase-0-plan.md`](phase-0-plan.md) (T01–T14), [`phase-1-web-architecture.md`](phase-1-web-architecture.md) (W01–W19); a [`phase-1-plan.md`](phase-1-plan.md) feladatleírásai beépültek.

## Cél

Az első valódi ügyfél ERP-exportjából elkészüljön egy Net Revenue Check, amelynek minden fő száma mögött kézzel ellenőrzött várt eredmény áll. Addig **funkciófagyasztás**: új felület-, riport- vagy BI-funkció nem készül.

**Kész a Phase 2, ha:** egy valódi (anonimizálható) adatkészlet végigment a rendszeren, a riportot Fruzsina jóváhagyta, és az adatból tanult hibák szintetikus tesztként a repóban vannak.

## Szabályok

Ugyanazok, mint eddig (CLAUDE.md 8. pont): egyszerre egy feladat, sorrendben; teszt nélkül nincs merge; új függőség és szabályváltozás csak ADR-rel; a várt eredményeket Fruzsina kézzel ellenőrzi.

## Állapot

| Feladat | Cím | Felelős | Állapot |
| --- | --- | --- | --- |
| P2-01 | Rendrakás: CLAUDE.md, README, ADR-index, egy feladatlista | Claude Code, Ádám jóváhagy | **kész** (Ádám jóváhagyta, 2026-12-04) |
| P2-02 | Döntés: súlyossági szintek és karantén (ADR 0021) | Ádám, Fruzsina | **elfogadva** (Ádám); Fruzsina besorolás-átnézése hátravan |
| P2-03 | Karantén megvalósítása, lefedettség a riportban | Claude Code | **kész** (2026-12-04; eltérések: ADR 0021 megvalósítási megjegyzései) |
| P2-04 | Kézzel ellenőrzött várt eredmény a riport fő számaihoz | Claude Code + Fruzsina | – |
| P2-05 | Hiányos bemenet: riport COGS vagy off-invoice nélkül is | Claude Code | – |
| P2-06 | Adatkérő csomag (DE, HU), NDA- és AVV-sablon | Fruzsina + Claude Code | – |
| P2-07 | Első valódi adatfutás és a tanulságok tesztként | mindenki | – |
| P2-08 | Lehetőség-becslés megerősítése | Claude Code, Fruzsina módszertan | – |
| P2-09 | Akcióértékelés: utóakciós visszaesés, sell-out ha van | Claude Code, Fruzsina módszertan | – |
| P2-10 | `gold_run`: teljes visszakövethetőség | Claude Code | – |
| P2-11 | Üzemeltetés Hetzner-szerveren: döntés (ADR 0022) | Ádám, Claude Code javaslat | **kész** (Ádám elfogadta, 2026-12-04) |
| P2-12 | Hetzner-szerver előkészítése: leírás, telepítési fájlok | Claude Code, Ádám felállítja | fájlok kész; a szerver felállítása (Ádám) hátravan |

**A repón kívüli, párhuzamos kereskedelmi teendők** (nem Claude Code-feladat, de a Phase 2 sikere ezen múlik): árazás és ajánlatsablon; 2–3 design partner kiválasztása (Fruzsina korábbi munkáltatóinak ügyfelei kizárva); demóforgatókönyv a szintetikus Alpenkorn-riporttal.

---

## P2-01 – Rendrakás

- **Mit:** a `CLAUDE.md` a valós állapotra (Phase 2, engedélyezett rétegek ADR-hivatkozással, függőségek, parancsok, funkciófagyasztás); README-állapot és dokumentumtábla; ADR-index; ez a feladatlista; a régi tervek lezárásjelölése.
- **Miért:** a `CLAUDE.md` tiltotta azt, ami létezik (webes felület, FastAPI, Claude API, PDF, Metric Library) – minden AI-munkamenet ellentmondó szabályt kapott.
- **Fájlok:** `CLAUDE.md`, `README.md`, `docs/adr/README.md`, `docs/phase-2-plan.md`, `docs/phase-1-plan.md`, `docs/phase-1-web-architecture.md`.
- **Teszt:** `tests/unit/test_docs.py` (linkek, ADR-index, kötelező dokumentumok).
- **Kész:** Ádám átnézte és jóváhagyta a `CLAUDE.md` új szövegét.

## P2-02 – Döntés: súlyossági szintek és karantén

- **Mit:** [ADR 0021](adr/0021-quality-severity-and-quarantine.md) (javasolt): minden minőségi szabály kap súlyossági szintet (*blokkoló*, *karantén*, *figyelmeztetés*); karanténnál a hibás sor nem kerül a `core`-ba, naplózva; a riport lefedettségi arányt mutat.
- **Miért:** ma egyetlen hibás sor megállítja az elemzést (ADR 0011, ideiglenes szabály). Valódi ERP-exportban mindig van hiba.
- **Kész:** Ádám és Fruzsina elfogadta vagy módosította az ADR-t, és Fruzsina jóváhagyta a szabályonkénti besorolást.

## P2-03 – Karantén megvalósítása

- **Mit:** `cri.quality.rules.Rule` kap `severity` mezőt; a pipeline a karanténos sorokat kihagyja a `core`-ból és a `core.load_log` táblába naplózza; a feltöltés új állapota `ready_with_exclusions`; a riport módszertani oldala és fedőlapja kiírja a lefedettséget (sor és nettó árbevétel arányában), a felület is mutatja.
- **Fájlok:** `src/cri/quality/rules.py`, `src/cri/workspace/pipeline.py`, `src/cri/load.py`, `src/cri/schema/ddl/core/12_load_log.sql`, `src/cri/report/premium/`, `tests/workspace/test_pipeline.py`, `tests/unit/test_quarantine.py`, `docs/workspace.md`.
- **Teszt:**
  - a piszkos szimulátoradatból riport készül; a kizárt sorok halmaza pontosan a `defects.json` karanténos hibáinak sorai;
  - a tiszta adat `core` rétege bájtra ugyanaz, mint eddig;
  - blokkoló hiba esetén a feldolgozás továbbra is megáll;
  - a lefedettségi arányt kód számolja, és a riportban ugyanaz a szám szerepel.
- **Kész:** a fenti tesztek zöldek; a `docs/workspace.md` leírja a szabályt.

## P2-04 – Kézzel ellenőrzött várt eredmény a fő számokhoz

- **Mit:** az aranyadaton `data/golden/expected/price_waterfall.csv`, `promo_evaluation.csv`, `opportunity.csv` (a lehetőség-becsléshez esetleg kibővített aranyadat, hogy legyen csatornatárs); kézi számítás a `data/golden/CALCULATIONS.md`-ben.
- **Miért:** a riport fő számait ma csak a szimulátor igazolja, amelyet ugyanaz a folyamat írt, mint a metrikákat (körkörös ellenőrzés).
- **Fájlok:** `data/golden/expected/*.csv`, `data/golden/CALCULATIONS.md`, `tests/golden/test_metrics_golden.py`.
- **Teszt:** a motor eredménye centre egyezik a várt fájlokkal.
- **Kész:** Fruzsina kézzel ellenőrizte és aláírta (CLAUDE.md 5.: ezeket a fájlokat az AI nem módosítja jóváhagyás nélkül).

## P2-05 – Hiányos bemenet

- **Mit:** a riport elkészül COGS nélkül (a lépcső a nettó-nettó szintig fut, a fedezeti oldalak „nincs adat” jelöléssel), illetve számlán kívüli feltételek nélkül (a nettó-nettó lépcső „nem ismert” jelöléssel, a lehetőség-becslés off-invoice tétele kimarad). Semmit nem pótol (CLAUDE.md 4.6).
- **Miért:** az első ügyfélnél szinte biztosan hiányzik valami; a hiányos, de őszinte riport többet ér, mint a semmi.
- **Fájlok:** `src/cri/workspace/template.py`, `src/cri/metrics/`, `src/cri/report/premium/`, tesztek.
- **Teszt:** COGS és off-invoice nélküli szimulátoradatból riport készül; a hiányzó részek jelölve vannak; egyetlen kitalált szám sincs (az AI-számellenőrzés is átmegy).
- **Kész:** ADR (a COGS ma kötelező tábla), tesztek zöldek.

## P2-06 – Adatkérő csomag

- **Mit:** német és magyar nyelvű dokumentum: milyen táblákat kérünk, mezőnként mit jelent, milyen időszakra; exportrecept a leggyakoribb rendszerekhez (SAP, Microsoft Dynamics 365 Business Central, BMD); Excel-sablon a számlán kívüli feltételekhez; NDA- és adatfeldolgozási szerződés (AVV/DPA) sablon; rövid adatbiztonsági leírás.
- **Miért:** a valódi szűk keresztmetszet az adatbeszerzés; a számlán kívüli feltétel a pénzügyön, szétszórva él.
- **Fájlok:** `docs/client/datenanforderung_de.md`, `docs/client/adatkeres_hu.md`, a meglévő sablon (`cri.workspace.template.write_template_workbook`) kiegészítése.
- **Teszt:** a csomagban felsorolt mezők egyeznek a sablon oszlopaival (automatikus); a jogi szöveget jogász nézi át (nem kód).
- **Kész:** Fruzsina elfogadta, és elküldhető az első ügyfélnek.

## P2-07 – Első valódi adatfutás

- **Mit:** a design partner adatának feldolgozása, hibalista, riport; minden új adatprobléma szintetikus, anonimizált tesztesetként (az ügyféladat soha nem kerül a repóba – CLAUDE.md 5.).
- **Kész:** Fruzsina jóváhagyta a riportot; a tanulságok új feladatként ebbe a listába kerülnek.

## P2-08 – Lehetőség-becslés megerősítése

- **Mit:** legalább 3 csatornatárs nélkül nincs becslés; az átfedések kiszűrése dokumentált szabállyal; érzékenységi sáv (25/50/75% megvalósulás) a riportban egyetlen szám helyett.
- **Miért:** ez a riport fő eladási száma, és ma a leggyengébb pontja (audit K3).
- **Kész:** új ADR (felváltja az ADR 0015 érintett pontjait), Fruzsina módszertani jóváhagyása, a P2-04 várt eredményei frissítve.

## P2-09 – Akcióértékelés

- **Mit:** az akció utáni 2–4 hét visszaesése levonásra kerül (sell-in alapon is); ha van sell-out, az alapvonal és az uplift abból számol; a riport jelzi, melyik alapon készült az értékelés.
- **Miért:** sell-in alapon az uplift a betárolás miatt túlbecsült (audit K4).
- **Kész:** a szimulátor kap utóakciós visszaesést (új igazsággal), a motor visszaadja; Fruzsina módszertani jóváhagyása.

## P2-10 – `gold_run`

- **Mit:** a `phase-1-plan.md` P1-03 leírása szerint: `gold_run` tábla, minden gold eredmény `run_id`-t hordoz, a riport láblécében is szerepel.
- **Kész:** azonos bemenet és kód → azonos tartalmi lenyomat; bármely bemenet változása új `run_id`-t ad (teszt).

## P2-11 – Üzemeltetés Hetzner-szerveren (döntés)

- **Mit:** [ADR 0022](adr/0022-hetzner-hosting.md) javaslat: a motor, az API, a felület és a Metabase egy Hetzner-szerveren (EU, német adatközpont), ügyfélenként elkülönített munkaterülettel. Tárgyalja: bejelentkezés (ma nincs), HTTPS és nyilvános hálózat (a CLAUDE.md szerint csak ADR-rel), titkok kezelése (`ANTHROPIC_API_KEY`), titkosítás nyugalmi állapotban, mentés és visszaállítás, naplózás, adatfeldolgozási szerződés (AVV/DPA) – a P2-06-tal összhangban.
- **Miért:** a design partnerek valódi adatát nem lehet egy fejlesztői gépen tartani; az EU-s (német) adattárolás eladási érv a DACH-piacon.
- **Kész:** Ádám elfogadta az ADR-t. A megvalósítás (szerver, bejelentkezés, telepítés) külön feladat(ok), csak az elfogadás után; a funkciófagyasztás alól Ádám kifejezett kérése mentesít.

## P2-12 – Hetzner-szerver előkészítése

- **Mit:** az ADR 0022 következményei: [`docs/operations.md`](operations.md) (felállítás, újraindítás, telepítés és visszaállás, VPN-kulcsok, mentés és visszaállítási próba, ügyféladat törlése); `tools/deploy/` (Caddyfile, systemd-egységek, `deploy.sh`, `backup.sh`, `unlock.sh`, titok nélküli példa-beállítások).
- **Teszt:** `tests/unit/test_deploy.py` – az API alapértelmezett címe `127.0.0.1`; a szolgáltatások csak a `127.0.0.1`-en, a Caddy csak a VPN-címen figyel; minden szolgáltatás a titkosított kötethez kötött; a példafájlokban nincs titok; a szkriptek szintaktikailag helyesek.
- **Kész:** Ádám felállította a szervert a leírás szerint, a demóadat végigment rajta, egy mentés visszaállítási próbája sikerült; az eltérések visszavezetve a leírásba. Ez a P2-07 (első valódi adatfutás) előfeltétele.
