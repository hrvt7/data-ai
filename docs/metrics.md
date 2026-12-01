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
