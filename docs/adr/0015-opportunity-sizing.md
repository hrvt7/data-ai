# ADR 0015 – Lehetőség-becslés a motorban (mennyi nyerhető vissza)

- **Állapot:** Elfogadva (Ádám, 2026-12-02); a szabályokat Fruzsina szakmailag átnézi
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Fruzsina (módszertani átnézés), Claude Code (javaslat)

## Kontextus

A prémium Net Revenue Check fő állítása: „évente X–Y € fedezet nyerhető vissza”. Ezt a számot nem írhatja AI és nem írhatjuk kézzel (CLAUDE.md 4.1, ADR 0004): a motornak kell kiszámolnia, dokumentált, tesztelt szabállyal.

## Döntés

1. Új metrika: `cri.metrics.opportunity.opportunity_sizing(con)`, három beavatkozási ponttal: számlán kívüli többlet a csatornatársakhoz mérve, veszteséges akciótípusok, késve átvezetett áremelés (`docs/metrics.md`).
2. Csak meglévő motoreredményekre épül (árlépcső, akcióértékelés, szivárgásfelderítés); új adatforrás nincs.
3. Viszonyítási alap nélkül nincs becslés; 1 százalékpont alatti eltérés nem számít többletnek.
4. Évesítés `12 / hónapok száma`; óvatos becslés 50%-os megvalósulással. Mindkét paraméter konstans a kódban, a riport módszertani oldala kiírja.
5. Az összeg felső becslés: az átfedéseket nem szűrjük ki, ezt a riport kimondja.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Iparági benchmark (külső adat) | Nincs megbízható, licencelhető forrás; ellenőrizhetetlen. |
| Teljes ügyfélkör átlaga mint viszonyítás | A csatornák feltételrendszere eltér (diszkont vs. export); torzítana. |
| Átfedések kiszűrése modellel | Feltételezéseken alapulna; a felső becslés kimondása átláthatóbb. |

## Következmények

- A riport fő száma visszakövethető: minden tételnél látszik a viszonyítás alapja.
- Kevés vevős csatornában a becslés egyetlen társon múlik; a küszöb a zajt szűri, de Fruzsina szakmai átnézése kell.
