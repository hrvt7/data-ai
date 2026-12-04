# ADR 0020 – A felület stílusa: Panxo-referencia, Mona Sans és Inter

- **Állapot:** Elfogadva (Ádám, 2026-12-04: „ilyen legyen az UI”, „használj prémiumabb színeket”)
- **Dátum:** 2026-12-04
- **Döntéshozók:** Ádám (jóváhagyás, referencia: Refero „Panxo” stílus és `DESIGN.md`), Claude Code (megvalósítás)

## Kontextus

A korábbi (lime-zöld, hideg szürke) felületet Ádám lecserélni kérte egy melegebb, prémiumabb hatású stílusra, és referenciát adott hozzá. A cél, hogy a váltás a tokenek szintjén történjen, a komponensek átírása nélkül.

## Döntés

1. **Színek:** meleg pergamen alap (`#f7f3eb`), közel fehér lap (`#fafafa`), fehér kártyák hajszálvékony kerettel, szén-fekete szöveg (`#1c1a17`). Képernyőnként egy sötét, átmenetes kártya. Meleg sárga (`#ffcf33`) = megtartott / aktuális (Ádám további referenciái alapján, a fekete mellé); narancs (`#ff6020`) = elszivárgás jelölése; lila = kizárólag AI által írt szöveg; piros = veszteség; borostyán = figyelmeztetés.
2. **Betűk:** címek és nagy számok Mona Sans 700, szűk betűközzel (24 px-től); minden más Inter. Új frontend-csomagok: `@fontsource-variable/mona-sans`, `@fontsource-variable/inter` (helyben kiszolgálva, külső betöltés nélkül). A Geist betű kikerül, a Geist Mono marad a kódszerű szövegekhez.
3. **Formák:** kártya 10 px, lap 20 px lekerekítés; gombok pirula alakúak; árnyék helyett 1 px-es gyűrű.
4. A tokenek neve nem változik (`--color-lime`, `--color-rust` stb.), csak az értékük: a komponensek kódja így érintetlen marad.

## Következmények

- A korábbi lime-zöld stílus megszűnik; a riportok (PDF) megjelenése ettől független, azt külön döntés érinti.
- Kontraszt: a másodlagos szöveg `#6b6a68` (a referencia `#7e7d7b` értéke fehéren nem éri el a 4,5:1 arányt).

## Kiegészítés (2026-12-04): Ügyfelek oldal

- Új `/clients` oldal: cégenként egy mappa-kártya, benne az auditok (feltöltések). A megnyitott audit azonosítóját a `cri_upload` süti tárolja; ennek adatai látszanak minden oldalon. Süti nélkül a legutóbbi hibátlan feltöltés látszik (mint eddig). Sikeres import után az új audit lesz a megnyitott.
