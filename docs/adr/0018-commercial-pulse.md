# ADR 0018 – Commercial Pulse: havi követő riport

- **Állapot:** Elfogadva (Ádám, 2026-12-02)
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A *Commercial Pulse* a Net Revenue Check utáni havi előfizetéses szolgáltatás. Azt mutatja meg, mit hoztak az előző hónap árazási és akciós döntései. Ádám kérte a folytatást („Folytasd”); a riport formájáról nem rendelkezett, ezért a döntés itt rögzül.

## Döntés

1. **Egy hónap a fókuszban** (alapból a legutolsó, `month=ÉÉÉÉ-HH`). Az összevetés az előző év azonos hónapjával történik, mert az szezonálisan összevethető; ha ez nincs az adatban, az előző hónappal.
2. **Tartalom, 7 oldal:**
   - borító;
   - a hónap: mutatótábla a tárgyhónapra, az előző hónapra és az előző év azonos hónapjára, plusz 13 havi trend;
   - árbevétel-híd (PVM) az összevetett hónaphoz;
   - vevők a változással;
   - a hónapban indult akciók és a legnagyobb veszteségűek;
   - figyelendő pontok;
   - módszertan.
3. **Csak meglévő motorszámítás**, a hónapra szűrve: árlépcső, PVM, akcióértékelés (az akció az indulása hónapjában számít), áremelés-átvezetés (a hónap végén még nyitott esetek).
4. **Figyelendő szabály:** negatív fedezeti hányad, vagy legalább 2 százalékpontos romlás az összevetett hónaphoz képest (`WATCH_MARGIN_DROP`). Ide kerülnek még a hónap végén nyitott áremelések és a veszteséges akciók is.
5. **Megjelenés és technika:** a prémium riportéval azonos (ADR 0016: HTML, Chromium), tervezet- és jóváhagyásjelöléssel. Az oldalcímek szabályalapúak; az AI-értelmezés (ADR 0017) egyelőre csak a Net Revenue Checkben van.

## Következmények

- `cri pulse`, `GET /api/uploads/{id}/pulse?lang=&month=`, letöltés a Riportok oldalon, demó-PDF.
- Havi szolgáltatásnál a havi adatfeltöltés a következő lépés: ma minden feltöltés teljes állomány, a riport a feltöltés legutolsó hónapját mutatja.
