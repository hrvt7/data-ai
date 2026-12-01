# ADR 0011 – Munkaterület ügyfelenként és ideiglenes feldolgozási szabály

- **Állapot:** Elfogadva (Ádám, 2026-12-01); Fruzsinát tájékoztatni kell a feldolgozási szabályról
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina (jóváhagyás), Claude Code (javaslat)

## Kontextus

A webalkalmazás (ADR 0010) valódi ügyfélfájlokat fogad. A `CLAUDE.md` 8. pontja szerint ami a `core`-ba kerül, azt dokumentált, naplózott szabály dönti el; hibás rekordot automatikusan nem törölhetünk. A részletes javítási szabályokról még nincs döntés.

## Döntés

- **Munkaterület:** a `workspace/` mappa (nincs gitben). Ügyfelenként `workspace/clients/<ügyfél>/`, azon belül feltöltésenként `uploads/<feltöltés>/`: az eredeti fájlok változatlanul, és a feltöltésből épült saját `cri.duckdb` (`raw`, `core`, `gold`). Egy feltöltés egy teljes adatállomány, így minden feldolgozás önállóan visszakövethető és megismételhető. A metaadatok (ügyfelek, feltöltések, feladatok, napló) a `workspace/catalog.duckdb` fájlban vannak. Két ügyfél adata soha nincs közös adatbázisban (ADR 0001).
- **Támogatott formátum az első körben:** a CRI-sablon – táblánként egy CSV a mi oszlopneveinkkel, vagy egy Excel-munkafüzet táblánkénti munkalapokkal. Más szerkezetű fájlt a rendszer érthető hibával utasít el; az oszlop-megfeleltetés későbbi feladat.
- **Ideiglenes feldolgozási szabály:** minden feltöltés a `raw` rétegbe kerül, és minőségellenőrzés fut rajta. **Ha van minőségi hiba, az adat nem kerül a `core`-ba, és elemzés sem fut rajta**; a hibák soronként, okkal együtt megtekinthetők, és semmi nem törlődik. Ha nincs hiba, az adat a `core`-ba kerül, és az elkészült elemzések futtathatók. Minden lépés a feldolgozási naplóba kerül.
- **Párhuzamosság:** ügyfelenként egyszerre egy feldolgozási feladat fut; olvasás csak csak-olvasható kapcsolattal történik.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| A hibás sorok kihagyása, a többi betöltése | Szakmai döntés (melyik hiba javítható, melyik nem); Fruzsina nélkül nem hozható meg. |
| Egy közös adatbázis minden ügyfélnek | Ütközik az ADR 0001-gyel és az ügyféladatok elkülönítésével. |

## Következmények

- Pozitív: soha nem kerül hibás adat elemzésbe, és semmi nem vész el.
- Negatív: egyetlen hibás sor is megállítja az elemzést, amíg a javítási szabályokról nincs döntés.
- Mit kell ezért másképp csinálni: a részletes betöltési szabályok új ADR-ben jönnek, Fruzsinával egyeztetve.
