"""German and Hungarian strings of the premium report (W17).

Page titles are *action titles*: rule-based sentences filled with engine figures
(``cri.report.premium.html``). The AI interpretation (W18) may later propose others;
until then nothing here is AI-written.
"""

from __future__ import annotations

__all__ = ["PREMIUM"]

PREMIUM: dict[str, dict[str, str]] = {
    "de": {
        "brand": "Commercial & Revenue Intelligence",
        "title": "Net Revenue Check",
        "subtitle": (
            "Wo Umsatz und Marge zwischen Listenpreis und Net-Net verloren gehen – "
            "und wie viel davon zurückzugewinnen ist."
        ),
        "client": "Kunde",
        "period": "Analysezeitraum",
        "basis": "Datengrundlage",
        "basis_value": "{lines} Rechnungszeilen · {customers} Kunden · {skus} Artikel",
        "date": "Datum",
        "draft": "ENTWURF · NICHT FREIGEGEBEN",
        "approved": "FREIGEGEBEN · {name}",
        "synthetic": "SYNTHETISCHE DEMODATEN",
        "source": "Quelle: CRI-Engine · Rechnungszeilen {period} · EUR",
        "source_synthetic": " · synthetische Demodaten",
        # eyebrows
        "e_ai": "Bewertung",
        "t_ai": "Bewertung und Empfehlungen",
        "k_finding": "Befund",
        "k_action": "Empfehlung",
        "ai_draft": "KI-ENTWURF · FREIGABE AUSSTEHEND",
        "ai_approved": "KI-INTERPRETATION · FREIGEGEBEN VON {name}",
        "ai_check": "Zahlenprüfung: {n} Zahlen im Text, alle aus der Berechnung.",
        "ai_intro": (
            "Diese Bewertung hat eine KI aus den berechneten Ergebnissen formuliert; sie hat "
            "nichts selbst gerechnet. Jede Zahl wurde automatisch gegen die Berechnung geprüft."
        ),
        "m_titles_ai": (
            "Seitentitel und Erläuterungen hat eine KI aus den berechneten Ergebnissen "
            "formuliert; jede Zahl wurde automatisch geprüft. Status: {status}."
        ),
        "e_exec": "Management Summary",
        "e_waterfall": "Preistreppe",
        "e_customers": "Kundenprofitabilität",
        "e_band": "Preisstreuung",
        "e_promo": "Aktionsbewertung",
        "e_pass": "Weitergabe von Preiserhöhungen",
        "e_pvm": "Umsatzbrücke",
        "e_plan": "Maßnahmenplan",
        "e_focus": "Kundenprofil",
        "e_method": "Methodik",
        # exec
        "t_exec": "Jährlich {low}–{total} Deckungsbeitrag zurückzugewinnen – mit {n} Maßnahmen",
        "t_exec_none": "Keine messbare Umsatzleckage in den Daten",
        "k_hero": "Geschätzter zurückgewinnbarer Deckungsbeitrag pro Jahr",
        "hero_low": "Vorsichtige Schätzung (50 % Umsetzung): <b>{low}</b>",
        "hero_note": (
            "Das sind <b>{share}</b> des heutigen jährlichen Deckungsbeitrags. Die Schätzung "
            "folgt festen Regeln aus den berechneten Ergebnissen; Methodik auf Seite {page}."
        ),
        "k_levers": "Hebel nach geschätzter Jahreswirkung",
        "f_contribution": "des Listenumsatzes bleiben als Deckungsbeitrag",
        "f_worst": "DB-Marge von {name}",
        "f_promos": "Aktionen haben sich gelohnt",
        "f_leakage": "entgangener Umsatz durch verspätete Preiserhöhung",
        # levers
        "l_off_invoice_excess": "Nachträgliche Konditionen von {name}",
        "l_off_invoice_excess_d": (
            "auf das Niveau der Kanalkollegen: {benchmark} statt {rate} vom Nettoumsatz"
        ),
        "l_loss_making_promotions": "Verlustbringende Aktionstypen streichen",
        "l_loss_making_promotions_d": (
            "{count} Aktionen in {groups} Typen, zusammen mit negativem Zusatz-DB"
        ),
        "l_late_pass_through": "Preiserhöhungen ab dem ersten Tag weitergeben",
        "l_late_pass_through_d": "{customers} Kunden mit verspäteter Weitergabe",
        # waterfall
        "t_waterfall": "Von 100 € Listenumsatz bleiben {x} € Deckungsbeitrag",
        "t_waterfall_after": " – das meiste geht nach der Rechnung verloren",
        "w_list_revenue_eur": "Listenpreis",
        "w_price_deviation_eur": "Preisabw.",
        "w_gross_amount_eur": "Brutto",
        "w_on_invoice_discount_eur": "Rechn.-Rabatt",
        "w_net_invoice_eur": "Netto",
        "w_off_invoice_eur": "Konditionen",
        "w_net_net_eur": "Net-Net",
        "w_cogs_eur": "Herstellk.",
        "w_contribution_eur": "DB",
        "k_largest": "Größter kommerzieller Abzug",
        "largest_off": (
            "Nachträgliche Konditionen – mehr als Preisabweichung ({dev}) und Rechnungsrabatte "
            "({oid}) zusammen."
        ),
        "largest_other": "{name}: der größte der drei kommerziellen Abzüge.",
        "k_remains": "Was bleibt",
        "remains": "des Listenumsatzes als Deckungsbeitrag.",
        # customers
        "t_customers_negative": "{name} ist verlustbringend: DB-Marge {margin}",
        "t_customers_low": "Niedrigste DB-Marge: {name} mit {margin}",
        "t_customers_cause": " – wegen der Konditionen nach der Rechnung",
        "axis_net": "Nettoumsatz, gesamter Zeitraum",
        "axis_margin": "DB-Marge",
        "avg": "Ø {pct}",
        "bubble_note": "Blasengröße: nachträgliche Konditionen im Verhältnis zum Nettoumsatz.",
        "focus_card": (
            "DB-Marge, {contribution} Deckungsbeitrag. Rabattquote {discount}; nachträgliche "
            "Konditionen {rate} vom Nettoumsatz{bench}."
        ),
        "focus_bench": " (Kanalkollegen: {benchmark})",
        # band
        "t_band": "Für dasselbe Produkt ({sku}) zahlt {name} {low} je Stück, die anderen {lo}–{hi}",
        "k_band": "Net-Net-Preis je Stück",
        "band_note": (
            "Punkt: tatsächlich bezahlter Preis nach allen Rabatten und Konditionen; Strich: "
            "Listenpreis. Der Balken dazwischen ist die Erlösschmälerung."
        ),
        "k_band_why": "Warum wichtig",
        "band_why": (
            "Beim umsatzstärksten Artikel zahlt {name} effektiv {share} des Listenpreises. "
            "Gleiches Produkt, anderer Nettopreis – der Ausgangspunkt jeder Verhandlung."
        ),
        # promo
        "t_promo_cut": "Ab {depth} Rabatt hat sich keine einzige Aktion gelohnt",
        "t_promo_some": "{paid} von {count} Preisaktionen haben sich gelohnt",
        "promo_label": "{depth} Rabatt",
        "promo_sub": "{paid} / {count} gelohnt · {uplift}",
        "k_promo_curve": "Tiefer = mehr Volumen, schlechteres Ergebnis",
        "promo_curve": (
            "Der Median-Uplift steigt von {first} auf {last}, doch das Zusatzvolumen deckt den "
            "Preisnachlass nicht."
        ),
        "k_promo_effect": "Geschätzte Jahreswirkung",
        "promo_effect": (
            "wenn verlustbringende Aktionstypen entfallen (heutiger Verlust, auf ein Jahr "
            "gerechnet)."
        ),
        "promo_none": "In den Daten gibt es keine bewertbaren Preisaktionen.",
        # pass-through
        "t_pass": "Die Preiserhöhung kam bei {n} Kunden verspätet an – bis zu {max} Tage",
        "t_pass_none": "Alle Preiserhöhungen wurden ohne Verzögerung weitergegeben",
        "pass_days": "{n} Tage",
        "k_pass_total": "Entgangener Umsatz",
        "pass_total": (
            "In den Verzugstagen bezog der Kunde noch zum alten Preis; gerechnet mit seinem "
            "eigenen neuen Preis, ohne Aktionszeilen."
        ),
        "k_todo": "Maßnahme",
        "pass_todo": (
            "Kundenpreislisten zum Stichtag aktualisieren und in der ersten Fakturawoche prüfen."
        ),
        "pass_none": "In den Daten gibt es keine Listenpreiserhöhung.",
        # pvm
        "t_pvm_mix": "Der Rückgang ist ein Mix-, kein Preisproblem",
        "t_pvm_volume": "Der Rückgang kommt aus dem Volumen, nicht aus dem Preis",
        "t_pvm_price": "Die Veränderung des Nettoumsatzes kommt vor allem aus dem Preis",
        "t_pvm_generic": "Nettoumsatz {change} ({share}) zwischen den Zeiträumen",
        "c_base": "Basis",
        "c_current": "Aktuell",
        "c_price": "Preis",
        "c_volume": "Volumen",
        "c_mix": "Mix",
        "c_new": "Neu",
        "c_lost": "Verloren",
        "c_not_bridged": "Nicht zerlegbar",
        "k_pvm": "Veränderung des Nettoumsatzes",
        "pvm_comp": "{base} → {current}",
        "k_pvm_top": "Größte Veränderungen",
        "pvm_none": "Der Datenzeitraum reicht für keine Umsatzbrücke.",
        # plan
        "t_plan": "{n} Maßnahmen, nach Wirkung priorisiert",
        "plan_action": "Maßnahme",
        "plan_effect": "Wirkung / Jahr",
        "plan_owner": "Vorschlag: verantwortlich",
        "plan_when": "Vorschlag: bis",
        "plan_total": "Gesamt (vorsichtig: {low})",
        "a_off_invoice_excess": "Nachträgliche Konditionen von {name} neu verhandeln",
        "a_loss_making_promotions": (
            "Verlustbringende Aktionstypen streichen, tiefere Aktionen nur mit Vorabrechnung"
        ),
        "a_late_pass_through": "Preiserhöhungen zum Stichtag weitergeben, erste Woche prüfen",
        "o_off_invoice_excess": "Key Account Manager",
        "o_loss_making_promotions": "Vertriebsleitung",
        "o_late_pass_through": "Pricing / Vertriebsinnendienst",
        "w_off_invoice_excess": "nächstes Jahresgespräch",
        "w_loss_making_promotions": "sofort",
        "w_late_pass_through": "nächste Erhöhung",
        "plan_none": "Keine Maßnahme mit messbarer Wirkung.",
        # focus
        "t_focus": "{name}: die Punkte für das nächste Gespräch",
        "k_net": "Nettoumsatz",
        "k_margin": "DB-Marge",
        "k_discount": "Rabattquote",
        "k_off": "Nachträgl. Konditionen",
        "k_delay": "Verzug Preiserhöhung",
        "k_steps": "Preistreppe · gesamter Zeitraum",
        "k_points": "Verhandlungspunkte",
        "p_off": "<b>Konditionen:</b> {amount} im Zeitraum, {rate} vom Nettoumsatz{bench}.",
        "p_promo": (
            "<b>Aktionen:</b> {paid} / {count} haben sich gelohnt; Zusatz-DB gesamt {incremental}."
        ),
        "p_pass": "<b>Preiserhöhung:</b> {days} Tage Verzug, {eur} entgangener Umsatz.",
        "s_list_revenue_eur": "Listenpreis",
        "s_price_deviation_eur": "Preisabw.",
        "s_on_invoice_discount_eur": "Rechn.-Rabatt",
        "s_off_invoice_eur": "Konditionen",
        "s_cogs_eur": "Herstellk.",
        "s_contribution_eur": "DB",
        # method
        "t_method": "So entstehen die Zahlen",
        "m_calc": "Berechnung",
        "m_calc_t": (
            "Alle Zahlen stammen aus der deterministischen CRI-Engine (Python, DuckDB, "
            "centgenaue Dezimalrechnung). Ausgewertet werden nur validierte Daten; fehlerhafte "
            "Einzelzeilen bleiben in Quarantäne und werden unten ausgewiesen."
        ),
        "m_currency": "Währung",
        "m_currency_t": "EUR; Fremdwährungen mit dem festen Monatskurs ihres Rechnungsmonats.",
        "m_opp": "Schätzung der Hebel",
        "m_opp_off": (
            "<b>Konditionen:</b> Überschuss gegenüber dem Anteil der Kanalkollegen (ab 1 "
            "Prozentpunkt); ohne Kanalkollegen keine Schätzung."
        ),
        "m_opp_promo": (
            "<b>Aktionen:</b> Verlust der Aktionstypen (Mechanik × Tiefe) mit negativem Zusatz-DB."
        ),
        "m_opp_pass": "<b>Preiserhöhung:</b> entgangener Umsatz durch verspätete Weitergabe.",
        "m_opp_year": (
            "Werte des Zeitraums ({months} Monate) auf 12 Monate umgerechnet; vorsichtig: 50 % "
            "Umsetzung."
        ),
        "m_limits": "Grenzen",
        "m_limits_t": (
            "Die Hebel können sich überschneiden; die Summe ist eine Obergrenze, keine "
            "Prognose. Die Aktionsbewertung berücksichtigt weder Nachkaufdelle noch "
            "Kannibalisierung."
        ),
        "m_titles": "Seitentitel",
        "m_titles_t": "Die Seitentitel sind regelbasierte Aussagen aus den berechneten Zahlen.",
        "m_trace": "Nachvollziehbarkeit",
        "m_trace_t": "Lauf-ID {run_id} · Code {code}",
    },
    "hu": {
        "brand": "Commercial & Revenue Intelligence",
        "title": "Net Revenue Check",
        "subtitle": (
            "Hol szivárog el a bevétel és az árrés a listaártól a nettó-nettó árig, és "
            "mennyi nyerhető vissza belőle."
        ),
        "client": "Ügyfél",
        "period": "Elemzett időszak",
        "basis": "Adatalap",
        "basis_value": "{lines} számlasor · {customers} vevő · {skus} termék",
        "date": "Dátum",
        "draft": "TERVEZET · NINCS JÓVÁHAGYVA",
        "approved": "JÓVÁHAGYTA · {name}",
        "synthetic": "SZINTETIKUS DEMÓADAT",
        "source": "Forrás: CRI motor · számlasorok {period} · EUR",
        "source_synthetic": " · szintetikus demóadat",
        "e_ai": "Elemzői értékelés",
        "t_ai": "Elemzői értékelés és javaslatok",
        "k_finding": "Megállapítás",
        "k_action": "Javaslat",
        "ai_draft": "AI-TERVEZET · FRUZSINA JÓVÁHAGYÁSÁRA VÁR",
        "ai_approved": "AI-ÉRTELMEZÉS · JÓVÁHAGYTA: {name}",
        "ai_check": "Számellenőrzés: {n} szám a szövegben, mind a kiszámolt eredményekből.",
        "ai_intro": (
            "Az alábbi értékelést AI fogalmazta a kiszámolt eredményekből; saját számítást "
            "nem végzett. Minden számát automatikus ellenőrzés vetette össze a motor eredményeivel."
        ),
        "m_titles_ai": (
            "Az oldalcímeket és értelmezéseket AI fogalmazta a kiszámolt eredményekből; minden "
            "szám automatikus ellenőrzésen ment át. Állapot: {status}."
        ),
        "e_exec": "Vezetői összefoglaló",
        "e_waterfall": "Árlépcső",
        "e_customers": "Vevői profitabilitás",
        "e_band": "Árszóródás",
        "e_promo": "Akcióértékelés",
        "e_pass": "Áremelés-átvezetés",
        "e_pvm": "Árbevétel-híd",
        "e_plan": "Akcióterv",
        "e_focus": "Vevői adatlap",
        "e_method": "Módszertan",
        "t_exec": "Évente {low}–{total} fedezet nyerhető vissza, {n} beavatkozással",
        "t_exec_none": "Az adatban nincs mérhető bevételszivárgás",
        "k_hero": "Becsült visszanyerhető fedezet évente",
        "hero_low": "Óvatos becslés (50%-os megvalósulás): <b>{low}</b>",
        "hero_note": (
            "Ez a jelenlegi éves fedezet <b>{share}</b>-a. A becslés a motor kiszámolt "
            "eredményeiből, rögzített szabályokkal készült; módszertana a {page}. oldalon."
        ),
        "k_levers": "Beavatkozási pontok becsült éves hatás szerint",
        "f_contribution": "a listaáras árbevételből marad fedezetként",
        "f_worst": "{name} fedezeti hányada",
        "f_promos": "akció térült meg",
        "f_leakage": "elmaradt árbevétel a késve átvezetett áremelés miatt",
        "l_off_invoice_excess": "{name} számlán kívüli feltételei",
        "l_off_invoice_excess_d": (
            "a csatornatársak szintjére: {benchmark} a mostani {rate} helyett, a nettó árbevételből"
        ),
        "l_loss_making_promotions": "A veszteséges akciótípusok elhagyása",
        "l_loss_making_promotions_d": (
            "{count} akció, {groups} típusban, együtt negatív többletfedezettel"
        ),
        "l_late_pass_through": "Áremelés átvezetése az első naptól",
        "l_late_pass_through_d": "{customers} vevőnél késett az átvezetés",
        "t_waterfall": "100 € listaáras árbevételből {x} € fedezet marad",
        "t_waterfall_after": ", a legtöbb a számla után szivárog el",
        "w_list_revenue_eur": "Listaár",
        "w_price_deviation_eur": "Áreltérés",
        "w_gross_amount_eur": "Bruttó",
        "w_on_invoice_discount_eur": "Számlakedv.",
        "w_net_invoice_eur": "Nettó",
        "w_off_invoice_eur": "Számlán kívül",
        "w_net_net_eur": "Nettó-nettó",
        "w_cogs_eur": "Önköltség",
        "w_contribution_eur": "Fedezet",
        "k_largest": "A legnagyobb kereskedelmi levonás",
        "largest_off": (
            "Számlán kívüli feltételek: nagyobb, mint az áreltérés ({dev}) és a számlán adott "
            "kedvezmény ({oid}) együtt."
        ),
        "largest_other": "{name}: a három kereskedelmi levonás közül a legnagyobb.",
        "k_remains": "Ami a végén marad",
        "remains": "a listaáras árbevételből fedezet.",
        "t_customers_negative": "{name} veszteséges: fedezeti hányada {margin}",
        "t_customers_low": "A legalacsonyabb fedezeti hányad: {name}, {margin}",
        "t_customers_cause": ", a számla utáni feltételek miatt",
        "axis_net": "Nettó árbevétel, teljes időszak",
        "axis_margin": "Fedezeti hányad",
        "avg": "átlag {pct}",
        "bubble_note": "Buborékméret: számlán kívüli feltételek a nettó árbevétel arányában.",
        "focus_card": (
            "fedezeti hányad, {contribution} fedezet. Kedvezményráta {discount}; a számlán "
            "kívüli feltételek a nettó árbevétel {rate}-át viszik el{bench}."
        ),
        "focus_bench": " (csatornatársak: {benchmark})",
        "t_band": (
            "Ugyanazért a termékért ({sku}) {name} {low}-t fizet darabonként, a többiek {lo}–{hi}-t"
        ),
        "k_band": "Nettó-nettó egységár",
        "band_note": (
            "A pont a ténylegesen fizetett ár minden kedvezmény és számlán kívüli feltétel után; "
            "a vonás a listaár. A kettő közötti sáv a bevételcsökkenés."
        ),
        "k_band_why": "Miért fontos",
        "band_why": (
            "A legnagyobb árbevételű terméknél {name} ténylegesen a listaár {share}-át fizeti. "
            "Ugyanaz a termék, más nettó ár: ez a tárgyalás kiindulópontja."
        ),
        "t_promo_cut": "{depth} kedvezménytől egyetlen akció sem térült meg",
        "t_promo_some": "A százalékos akciókból {paid} / {count} térült meg",
        "promo_label": "{depth} kedvezmény",
        "promo_sub": "{paid} / {count} megtérült · {uplift}",
        "k_promo_curve": "Mélyebb akció = nagyobb volumen, rosszabb eredmény",
        "promo_curve": (
            "A medián volumennövekedés {first}-ről {last}-re nő, de a többletvolumen nem fedezi "
            "az árengedményt."
        ),
        "k_promo_effect": "Becsült éves hatás",
        "promo_effect": (
            "ha a veszteséges akciótípusok elmaradnak (a mostani veszteségük, éves szintre "
            "vetítve)."
        ),
        "promo_none": "Az adatban nincs értékelhető százalékos akció.",
        "t_pass": "Az áremelés {n} vevőnél késve jelent meg a számlákon, legfeljebb {max} nappal",
        "t_pass_none": "Minden listaár-emelés késés nélkül érvényesült",
        "pass_days": "{n} nap",
        "k_pass_total": "Elmaradt árbevétel",
        "pass_total": (
            "A késés napjai alatt a vevő még a régi áron kapta az árut; a vevő saját új árával "
            "számolva, az akciós tételek nélkül."
        ),
        "k_todo": "Teendő",
        "pass_todo": (
            "Vevői árlisták frissítése az emelés napjára, ellenőrzés az első számlázási héten."
        ),
        "pass_none": "Az adatban nincs listaár-emelés.",
        "t_pvm_mix": "A visszaesés mixprobléma, nem árprobléma",
        "t_pvm_volume": "A visszaesés a volumenből jön, nem az árból",
        "t_pvm_price": "A nettó árbevétel változását főleg az ár okozza",
        "t_pvm_generic": "A nettó árbevétel változása {change} ({share}) a két időszak között",
        "c_base": "Bázis",
        "c_current": "Tárgyidőszak",
        "c_price": "Ár",
        "c_volume": "Volumen",
        "c_mix": "Mix",
        "c_new": "Új",
        "c_lost": "Elveszett",
        "c_not_bridged": "Nem bontható",
        "k_pvm": "A nettó árbevétel változása",
        "pvm_comp": "{base} → {current}",
        "k_pvm_top": "A legnagyobb változások",
        "pvm_none": "Az adatidőszak nem elég az árbevétel-hídhoz.",
        "t_plan": "{n} lépés, becsült hatás szerint",
        "plan_action": "Beavatkozás",
        "plan_effect": "Hatás / év",
        "plan_owner": "Javasolt felelős",
        "plan_when": "Javasolt határidő",
        "plan_total": "Összesen (óvatos becslés: {low})",
        "a_off_invoice_excess": "{name} számlán kívüli feltételeinek újratárgyalása",
        "a_loss_making_promotions": (
            "A veszteséges akciótípusok elhagyása, mélyebb akció csak előzetes számítással"
        ),
        "a_late_pass_through": "Áremelés átvezetése az első napra, ellenőrzés az első héten",
        "o_off_invoice_excess": "Key Account vezető",
        "o_loss_making_promotions": "Kereskedelmi igazgató",
        "o_late_pass_through": "Pricing / értékesítési támogatás",
        "w_off_invoice_excess": "következő éves tárgyalás",
        "w_loss_making_promotions": "azonnal",
        "w_late_pass_through": "következő emelés",
        "plan_none": "Nincs mérhető hatású beavatkozás.",
        "t_focus": "{name}: a következő tárgyalás pontjai",
        "k_net": "Nettó árbevétel",
        "k_margin": "Fedezeti hányad",
        "k_discount": "Kedvezményráta",
        "k_off": "Számlán kívüli feltételek",
        "k_delay": "Áremelés késése",
        "k_steps": "Árlépcső · teljes időszak",
        "k_points": "Tárgyalási pontok",
        "p_off": (
            "<b>Számlán kívüli feltételek:</b> {amount} az időszakban, a nettó árbevétel "
            "{rate}-a{bench}."
        ),
        "p_promo": (
            "<b>Akciók:</b> {paid} / {count} térült meg, a többletfedezet összesen {incremental}."
        ),
        "p_pass": "<b>Áremelés:</b> {days} nap késés, {eur} elmaradt árbevétel.",
        "s_list_revenue_eur": "Listaár",
        "s_price_deviation_eur": "Áreltérés",
        "s_on_invoice_discount_eur": "Számlakedv.",
        "s_off_invoice_eur": "Számlán kívül",
        "s_cogs_eur": "Önköltség",
        "s_contribution_eur": "Fedezet",
        "t_method": "Hogyan készültek a számok",
        "m_calc": "Számítás",
        "m_calc_t": (
            "Minden szám a CRI determinisztikus motorjából jön (Python, DuckDB, centre pontos "
            "decimális számítás). Csak validált adat kerül elemzésre; a hibás tételsorok "
            "karanténba kerülnek, ezt lent kimutatjuk."
        ),
        "m_currency": "Pénznem",
        "m_currency_t": "EUR; a devizás számlák a számla hónapjának rögzített havi árfolyamával.",
        "m_opp": "A beavatkozási pontok becslése",
        "m_opp_off": (
            "<b>Számlán kívüli feltételek:</b> a csatornatársak arányán felüli rész (legalább 1 "
            "százalékpont); csatornatárs nélkül nincs becslés."
        ),
        "m_opp_promo": (
            "<b>Akciók:</b> a negatív többletfedezetű akciótípusok (mechanika × mélység) "
            "vesztesége."
        ),
        "m_opp_pass": "<b>Áremelés:</b> a késve átvezetett áremelés elmaradt árbevétele.",
        "m_opp_year": (
            "Az időszak ({months} hónap) értékei 12 hónapra vetítve; óvatos becslés: 50%-os "
            "megvalósulás."
        ),
        "m_limits": "Korlátok",
        "m_limits_t": (
            "A beavatkozási pontok átfedhetnek; az összeg felső becslés, nem előrejelzés. Az "
            "akcióértékelés nem számol az akció utáni visszaeséssel és a kannibalizációval."
        ),
        "m_titles": "Oldalcímek",
        "m_titles_t": (
            "Az oldalcímek a kiszámolt számokból, rögzített szabályokkal készült állítások."
        ),
        "m_trace": "Visszakövethetőség",
        "m_trace_t": "Futásazonosító {run_id} · kód {code}",
    },
}
