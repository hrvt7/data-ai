# Metric Library – módszertan

> A számítások a `src/cri/metrics/` modulban élnek; a felület és az API csak megjeleníti őket. Minden pénzösszeg `Decimal`, kerekítés egyszer, a végeredménynél.

## Árlépcső és profitabilitás (W03)

Lásd a `cri.metrics.waterfall` modul leírását: listaáras árbevétel → áreltérés → bruttó → számlán szereplő kedvezmény → nettó → számlán kívüli feltételek (arányos felosztás, centre pontosan) → nettó-nettó → önköltség → fedezet. Szemcsézettség: vevő × termék × hónap.

## Ár–volumen–mix (W11, `cri.metrics.pvm`)

**Kérdés:** a nettó árbevétel két időszak közötti változásából mennyi az ár, a volumen és az összetétel (mix) hatása?

**Tétel:** vevő × termék (alapértelmezés; így a vevők közötti eltolódás is mix), vagy csak termék. **Egységár:** nettó árbevétel / mennyiség, időszakonként.

| Komponens | Képlet | Mire való |
| --- | --- | --- |
| Árhatás | Σ Q1ᵢ (P1ᵢ − P0ᵢ) | mennyit hozott az áremelés, illetve vitt el az árengedmény |
| Volumenhatás | (Q1ᵀ − Q0ᵀ) × P̄0 | több vagy kevesebb darab, régi átlagáron |
| Mixhatás | Σ (Q1ᵢ − Q1ᵀ·s0ᵢ) × P0ᵢ | drágább vagy olcsóbb tételek felé tolódott az eladás |
| Új tételek | az új tételek árbevétele | listázás |
| Megszűnt tételek | − a megszűnt tételek bázisárbevétele | kivezetés |
| Nem bontható | árbevétel-változás nulla vagy negatív mennyiségnél | csak visszárus tétel: nincs egységár |

Ahol Q0, P0 az alapidőszak, Q1, P1 az összevetett időszak; ᵀ a mindkét időszakban pozitív mennyiségű („folyamatos”) tételek összege; s0ᵢ = Q0ᵢ / Q0ᵀ; P̄0 = Σ Q0ᵢP0ᵢ / Q0ᵀ.

**Garancia:** ár + volumen + mix pontosan a folyamatos tételek változása, így a hat komponens összege a teljes változás. Kerekítés: komponensenként centre; a néhány cent különbség a legnagyobb abszolút értékű komponensé, hogy a riportban az összeg centre egyezzen.

**Szabványos összevetések** (`cri.views.pvm_presets`), ha az adat lefedi őket: utolsó 12 hónap az előző 12-höz; utolsó 3 hónap az egy évvel korábbihoz; utolsó hónap az egy évvel korábbihoz; utolsó hónap az előzőhöz.

**Tesztek** (`tests/metrics/test_pvm.py`): Hypothesis – a komponensek összege bármilyen adaton centre a teljes változás; tiszta ár-, volumen- és mixváltozás csak a saját komponensében jelenik meg; új, megszűnt és csak visszárus tétel külön sorban; az aranyadaton a teljes változás egyezik a kézzel ellenőrzött nettó árbevétellel; a szimulátor 2026-os áremelése 2–8%-os pozitív árhatásként jelenik meg (indoklás a teszt leírásában).

**Ismert korlátok:** a mennyiség darab, a kiszerelések közötti váltás mixként jelenik meg (ez szándékos: a 750 g-os granoláról a szeletre váltás valódi összetétel-változás). Árfolyamhatás nincs külön: minden összeg EUR-ban, a havi rögzített árfolyammal (ADR 0007).

## Akcióértékelés (W12, `cri.metrics.promo`)

**Kérdés:** megérte-e az akció a pluszvolumen és az árengedmény után?

**Alapvonal:** ugyanannak a vevőnek ugyanabból a termékből a ±28 napon belüli, nem akciós számlasorai (jóváírás nélkül). Alapvonal-mennyiség = ezek átlagos rendelt mennyisége; alapár = nettó árbevételük / mennyiségük. Ez megegyezik a szimulátor `promo_uplift_20pct_median` igazságának definíciójával. Alapvonal nélküli akció „nem értékelhető”.

| Mérőszám | Képlet |
| --- | --- |
| Uplift | akciós mennyiség / alapvonal-mennyiség |
| Ráfordítás | akciós mennyiség × (alapár − akciós nettó ár) + akcióhoz kötött díj |
| Akciós díj | a vevő és a termék SKU-specifikus marketingtámogatása (`marketing_support`), amelynek időszaka az akción belül van – a kihelyezési díj |
| Akciós fedezet | akciós nettó árbevétel − önköltség − díj |
| Alapvonal-fedezet | alapvonal-mennyiség × (alapár − önköltség/db az akció napján) |
| Többletfedezet | akciós fedezet − alapvonal-fedezet |
| ROI | többletfedezet / ráfordítás (ha a ráfordítás pozitív) |

**Ítélet:** megtérült, ha a többletfedezet pozitív (szabály, nem AI).

**Példa az aranyadaton (PR1, C01 × S03, 20%-os akció):** akciós sor 300 db, 720,00 € nettó; alapvonal a 03-02-i (200 db, 570,00 €) és a 04-06-i (180 db, 513,00 €) sor: 190 db, 2,85 €/db. Ráfordítás 300 × (2,85 − 2,40) = 135,00 €; akciós fedezet 720 − 300 × 1,60 = 240,00 €; alapvonal-fedezet 190 × (2,85 − 1,60) = 237,50 €; többletfedezet 2,50 € – éppen megtérült. *Fruzsina ellenőrzésére vár.*

**Tesztek** (`tests/metrics/test_promo.py`): az aranyadaton pandasos, független újraszámolással egyezik; a szimulátoron a 20%-os akciók medián upliftje egyezik az igazsággal (0,0001-es tűréssel, indoklás a tesztben); a mélyebb kedvezmény nagyobb upliftet ad; a kihelyezési díj minden display akcióhoz hozzárendelődik; önköltség nélkül az értékelés megáll.

**Ismert korlátok:** az akció utáni visszaesés (előrevásárlás) és a többi termék kannibalizációja még nincs benne; a sell-out (kasszaadat) alapú értékelés későbbi lépés.

## Bevételszivárgás: késve átvezetett áremelés (W13, `cri.metrics.leakage`)

**Kérdés:** megkapta-e minden vevő a listaár-emelést időben, és mennyi bevétel veszett el a késésen?

**Áremelés:** a `dim_price_list` egy termékénél az előzőnél magasabb új árperiódus; a kezdőnapja az emelés napja.

Vevő × termék szinten, a nem akciós számlasorokon, a számla pénznemében:

| Fogalom | Definíció |
| --- | --- |
| Régi ár | a vevő utolsó számlaára az emelés előtt |
| Első új árú számla | az első, a régi árnál magasabb árú számla az emelés napjától |
| Késő sorok | az emelés napjától az első új árú számláig, még legfeljebb régi áron |
| Kiesés | Σ (a vevő saját első új ára − számlázott ár) × mennyiség a késő sorokon, EUR-ra váltva a sor rögzített havi árfolyamával |
| Késés | napok az emelés napjától az első új árú számláig |
| Nem átvezetve | ha az adat végéig nincs magasabb árú számla: a késő sorok látszanak, összeg nincs (az új ár ismeretlen, nem becsüljük) |

A vevő *saját* új árához mérünk, így a vevői kedvezmény nem számít szivárgásnak. Akciós sorok (szándékosan alacsonyabb ár) és jóváírások kimaradnak. Vevőszinten az első új árú számla a termékek közül a legkorábbi.

**Tesztek** (`tests/metrics/test_leakage.py`): a szimulátor minden EUR-vevőjénél az első új árú számla dátuma és a kiesés összege pontosan egyezik a beültetett igazsággal (amit a motor nem lát, csak az adatot); minimális adaton a négy eset (időben, késve, nem átvezetve, CHF-sor árfolyammal); árcsökkenés nem emelés; az aranyadat S01-emelése (C01, C02 időben; C03 CHF-en nem átvezetve) a CSV-ből indokolva.

**Ismert korlát:** egyedi vevői árváltozás (nem listaár-emelés) nem jelenik meg; a szerződéses árak és megállapodások összevetése későbbi lépés.

## Lehetőség-becslés: mennyi nyerhető vissza (W16, `cri.metrics.opportunity`, ADR 0015)

A Net Revenue Check fő száma: mennyi fedezet nyerhető vissza évente. A motor három, már kiszámolt eredményből becsül; külső adatot és feltételezett piaci árat nem használ.

| Beavatkozási pont | Szabály | Hatókör |
| --- | --- | --- |
| Számlán kívüli többlet | (vevő számlán kívüli feltételei) − (csatornatársak aránya × vevő nettó árbevétele), ha pozitív és az eltérés legalább 1 százalékpont (`MATERIALITY_RATE`) | vevő |
| Veszteséges akciótípusok | ha egy mechanika × mélység csoport értékelhető akcióinak többletfedezete összesen negatív, a veszteség összege | mechanika × mélység |
| Késve átvezetett áremelés | a W13 szerinti elmaradt árbevétel | vevő |

- **Csatornatárs:** ugyanabban a csatornában lévő többi vevő együtt (Σ számlán kívüli / Σ nettó árbevétel). Ha a vevőnek nincs csatornatársa, **nincs becslés** (`not_estimated`), kitalált viszonyítási alap helyett.
- **Éves szint:** minden érték a teljes adatidőszakra számolva, majd `12 / hónapok száma` szorzóval évesítve. Óvatos becslés: 50%-os megvalósulás (`REALIZATION_LOW`).
- **Arány:** az éves összeg az éves fedezet arányában (`share_of_contribution`).
- **Korlát:** a beavatkozási pontok átfedhetnek (egy vevő akciói és számlán kívüli feltételei), ezért az összeg felső becslés, nem előrejelzés. Két vevős csatornában a viszonyítás egyetlen társhoz történik; ezt a riport kimondja.

Ellenőrzés (`tests/metrics/test_opportunity.py`): kézzel számolt esetek (csatornatárs-arány, küszöb, csak a veszteséges csoportok, társ nélkül nincs becslés); a szimulátorban Retailer D többlete messze a legnagyobb (a beoltott „gazdag feltételcsomag” igazság); az áremelés-tétel egyezik a beoltott szivárgással; a tételek összege = összesen, óvatos = fele.
