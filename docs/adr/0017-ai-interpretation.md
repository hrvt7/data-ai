# ADR 0017 – AI-értelmezés a Net Revenue Checkben (Claude, számellenőrzéssel)

- **Állapot:** Elfogadva (Ádám, 2026-12-02)
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A CLAUDE.md 5. pontja szerint a termékbeli AI szerepe az eredmények értelmezése; soha nem számol, és a szövegében szereplő minden számnak egy kiszámolt eredményből kell jönnie. Ügyfélnek semmi nem megy ki Fruzsina jóváhagyása nélkül. Ádám 2026-12-02-én jóváhagyta a Claude API-hívást a termékkódban, a látványtervben bemutatott formában.

## Döntés

1. **Új függőség:** `anthropic` (hivatalos Python SDK). A kulcs az `ANTHROPIC_API_KEY` környezeti változóból vagy a munkakönyvtár `.env` fájljából jön; a `.env` nincs gitben. A modell alapból `claude-sonnet-5-5`, a `CRI_AI_MODEL` változóval felülírható.
2. **Bemenet:** Claude csak a riport kiszámolt, már formázott tényeit kapja meg (`cri.ai.facts`): nyers számlasort, ügyfélnevet a vevőlistán kívül vagy más adatot nem.
3. **Kimenet:** egyetlen eszközhívás (tool) kötött sémával: oldalcímek, oldalankénti 2–3 mondatos értelmezés, 3–5 megállapítás és javaslat.
4. **Számellenőrzés** (`cri.ai.check`): a szöveg minden száma a tények egyik száma kell legyen; ugyanaz az olvasó dolgozza fel a tényeket és a szöveget, német és magyar formátumban, a nevek kitakarásával. Ha a tervezetben ismeretlen szám van, a modell egyszer visszakapja a hibalistával; ami ezután is hibás, az kimarad.
5. **Jóváhagyás** (`cri.ai.store`): a tervezet a feltöltés mellé kerül (`interpretation_<nyelv>.json`). Fruzsina a felületen átírhatja és jóváhagyhatja. Minden mentésnél újra lefut a számellenőrzés, mert kézzel sem kerülhet be ki nem számolt szám. A riport nyomtatás előtt még egyszer ellenőriz.
6. **Jelölés:** a prémium riportban minden AI-szöveg jelölve van: „AI-tervezet · Fruzsina jóváhagyására vár”, illetve „AI-értelmezés · jóváhagyta: …”. Jóváhagyott AI-szöveg nélkül a riport a szabályalapú címeket használja.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Szabad szöveges válasz, utólagos feldolgozással | Törékeny; a kötött séma ellenőrizhető. |
| Az AI számolhat, és mi ellenőrizzük | Ellentmond az ADR 0004-nek; egy számolt szám már nem visszakövethető. |
| Ügynök-keretrendszer (LangChain stb.) | A CLAUDE.md tiltja; egy hívás és egy séma elég. |

## Következmények

- Pozitív: tanácsadói minőségű szöveg, amelynek minden száma ellenőrzötten a motorból jön.
- Negatív: hívásonként költség (nagyságrendileg néhány tíz cent) és hálózati függés; kulcs nélkül az API 503-at ad, a riport AI-szöveg nélkül készül el.
- A számellenőrzés csak számokat ellenőriz, állításokat nem: az értelmezés helyességét Fruzsina hagyja jóvá.
- Teendő: Ádám frissíti a CLAUDE.md-t (a Claude API-hívás engedélyezett ebben a modulban).

## Kiegészítés (2026-12-04): szakmai magyarázatok

Ádám kérésére az AI-értelmezés részletesebb és szakmaibb lett:

- Oldalanként új `explanations` szöveg (4–6 mondat): mit mér az ábra, milyen kereskedelmi mechanizmus okozza a mintát, mit jelent a fedezetre, és mit kell az ügyfél saját adataiban ellenőrizni. Ez csak a webes felületen látszik, a PDF-be nem kerül (a riport elrendezése változatlan).
- Megállapításonként új `why` rész: a valószínű ok, értelmezésként megfogalmazva, a kizárandó alternatív magyarázattal.
- Az új szövegrészekre ugyanaz a számellenőrzés vonatkozik (tervezetnél és mentésnél is); a hibás rész kiesik, illetve a mentés elutasításra kerül.
- A korábban mentett tervezetek érvényesek maradnak (a két új rész opcionális).

## Kiegészítés (2026-12-04): nevek kitakarása az AI-hívás előtt

Az AI-értelmezéshez a riport számai az Anthropic API-ra mennek, amely az EU-n kívül is feldolgozhat adatot. Ezért:

- A vevő- és terméknevek alapértelmezésben **kódként** (`N001`, `N002`, …) hagyják el a gépet; a válaszban a motor helyben írja vissza a valódi neveket (`cri.ai.interpret.mask_names`, `unmask`). Kikapcsolás: `CRI_AI_MASK_NAMES=0`.
- Az ügyfél (a gyártó) neve nem része a küldött adatnak.
- A számok (árbevétel, fedezet, kedvezmények) továbbra is elmennek: ezek nélkül nincs értelmezés. **Az ügyfélszerződésbe ezért adatfeldolgozói pont kell** (az AI-szolgáltató megnevezésével), vagy az ügyfélnél az AI-értelmezést nem használjuk; a riport enélkül is teljes (szabályalapú címekkel).
