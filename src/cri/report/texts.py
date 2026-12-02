"""German and Hungarian text and number formatting for the Net Revenue Check report.

Display rounding lives here, in one place (CLAUDE.md 4.3, ADR 0014): money to whole
euros, shares to one decimal, both half up. Negative numbers use the typographic
minus sign. Nothing here computes a business figure.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

__all__ = ["LANGUAGES", "Texts", "texts"]

LANGUAGES: tuple[str, ...] = ("de", "hu")

MINUS = "−"
NBSP = "\u00a0"

_MONTHS = {
    "de": ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
    "hu": ("jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.",
           "nov.", "dec."),
}  # fmt: skip

_STRINGS: dict[str, dict[str, str]] = {
    "de": {
        "report_title": "Net Revenue Check",
        "report_subtitle": "Wo Umsatz und Marge zwischen Listenpreis und Net-Net verloren gehen",
        "client": "Kunde",
        "period": "Analysezeitraum",
        "dataset": "Datenstand",
        "report_date": "Berichtsdatum",
        "currency_line": "Alle Beträge in EUR, umgerechnet mit festen Monatskursen.",
        "draft": "ENTWURF – nicht freigegeben",
        "draft_note": "Entwurf zur internen Prüfung. Versand an den Kunden erst nach Freigabe.",
        "approved": "Freigegeben von {name}",
        "prepared_by": "Commercial & Revenue Intelligence",
        "page": "Seite {n}",
        "contents": "Inhalt",
        # sections
        "s_summary": "Zusammenfassung",
        "s_waterfall": "Preistreppe",
        "s_customers": "Kundenprofitabilität",
        "s_pvm": "Umsatzbrücke: Preis, Volumen, Mix",
        "s_promo": "Aktionsbewertung",
        "s_pass": "Weitergabe von Listenpreiserhöhungen",
        "s_method": "Daten und Methode",
        # summary
        "kpi_list": "Listenumsatz",
        "kpi_netnet": "Net-Net-Umsatz",
        "kpi_contribution": "Deckungsbeitrag",
        "kpi_gap": "Erlösschmälerung bis Net-Net",
        "kpi_of_list": "{pct} des Listenumsatzes",
        "kpi_margin": "{pct} vom Nettoumsatz",
        "findings": "Wichtigste Befunde",
        "f_gap": (
            "Vom Listenumsatz ({list}) bleiben nach allen Preisabweichungen, Rechnungsrabatten "
            "und nachträglichen Konditionen {netnet} als Net-Net-Umsatz. Die Differenz von "
            "{amount} entspricht {share} des Listenumsatzes; davon sind {off_invoice} "
            "nachträgliche Konditionen ({off_invoice_share} des Nettoumsatzes)."
        ),
        "f_margin_low": (
            "{customer} hat mit {margin} die niedrigste Deckungsbeitragsmarge "
            "(gesamt: {total_margin}); die Rabattquote liegt dort bei {discount_rate}."
        ),
        "f_margin_negative": (
            "{customer} ist mit einer Deckungsbeitragsmarge von {margin} verlustbringend "
            "(Deckungsbeitrag {contribution}; gesamt: {total_margin}). Die Rabattquote liegt "
            "dort bei {discount_rate}."
        ),
        "f_pass_through": (
            "Listenpreiserhöhungen kamen bei {customer_count} Kunden verspätet an: "
            "{leakage} entgangener Umsatz, längste Verzögerung {max_delay} Tage."
        ),
        "f_pass_through_open": (
            " {open_count} Fälle sind bis Datenende nicht weitergegeben (ohne Betrag)."
        ),
        "f_pass_through_none": (
            "Alle {increase_count} Listenpreiserhöhungen wurden ohne Verzögerung weitergegeben."
        ),
        "f_promotions": (
            "{paid_off_count} von {evaluable_count} bewerteten Aktionen haben sich gelohnt. "
            "Zusätzlicher Deckungsbeitrag insgesamt: {incremental} bei einer Investition von "
            "{investment} und Gebühren von {fee}."
        ),
        "f_pvm": (
            "{preset}: Nettoumsatz {change} ({change_share}). Größter Treiber: {driver} "
            "mit {driver_amount}."
        ),
        # waterfall
        "waterfall_intro": (
            "Gesamter Zeitraum, alle Kunden, in EUR. Gutschriften (Retouren) mindern jede "
            "Stufe. Nachträgliche Konditionen sind anteilig auf die Rechnungszeilen ihres "
            "Zeitraums verteilt."
        ),
        "col_step": "Stufe",
        "col_amount": "Betrag",
        "col_of_list": "vom Listenumsatz",
        "col_of_base": "von der Basis",
        "list_revenue_eur": "Listenumsatz",
        "price_deviation_eur": "Preisabweichung (Aktionen, Kundenpreise)",
        "gross_amount_eur": "Bruttoumsatz (fakturiert)",
        "on_invoice_discount_eur": "Rechnungsrabatte",
        "net_invoice_eur": "Nettoumsatz",
        "off_invoice_eur": "Nachträgliche Konditionen",
        "net_net_eur": "Net-Net-Umsatz",
        "cogs_eur": "Herstellkosten",
        "contribution_eur": "Deckungsbeitrag",
        "short_list_revenue_eur": "Listenumsatz",
        "short_price_deviation_eur": "Preisabw.",
        "short_gross_amount_eur": "Brutto",
        "short_on_invoice_discount_eur": "Rechn.-Rabatt",
        "short_net_invoice_eur": "Netto",
        "short_off_invoice_eur": "Konditionen",
        "short_net_net_eur": "Net-Net",
        "short_cogs_eur": "Herstellk.",
        "short_contribution_eur": "DB",
        # customers
        "customers_intro": (
            "Gesamter Zeitraum, sortiert nach Nettoumsatz. Rabattquote = (Preisabweichung + "
            "Rechnungsrabatte) / Listenumsatz; Konditionsquote = nachträgliche Konditionen / "
            "Nettoumsatz; DB-Marge = Deckungsbeitrag / Nettoumsatz."
        ),
        "col_customer": "Kunde",
        "col_channel": "Kanal",
        "col_net_invoice": "Nettoumsatz",
        "col_discount_rate": "Rabattquote",
        "col_off_invoice_rate": "Konditionsquote",
        "col_contribution": "Deckungsbeitrag",
        "col_margin": "DB-Marge",
        "total": "Gesamt",
        "ch_grocery": "LEH",
        "ch_discount": "Diskont",
        "ch_drugstore": "Drogerie",
        "ch_wholesale": "Großhandel",
        "ch_export": "Export",
        "margin_chart": "DB-Marge je Kunde",
        # pvm
        "pvm_intro": (
            "Veränderung des Nettoumsatzes zwischen {base} und {current}, zerlegt je Kunde × "
            "Artikel in Preis-, Volumen- und Mixeffekt; neue und verlorene Artikel getrennt."
        ),
        "pvm_none": (
            "Für eine Umsatzbrücke reicht der Datenzeitraum nicht aus (mindestens zwei "
            "vergleichbare Zeiträume nötig)."
        ),
        "p_last12_vs_prev12": "Letzte 12 Monate gegenüber den 12 Monaten davor",
        "p_last3_vs_ly": "Letzte 3 Monate gegenüber Vorjahr",
        "p_last1_vs_ly": "Letzter Monat gegenüber Vorjahresmonat",
        "p_last1_vs_prev1": "Letzter Monat gegenüber Vormonat",
        "c_base": "Basis",
        "c_current": "Aktuell",
        "c_price": "Preis",
        "c_volume": "Volumen",
        "c_mix": "Mix",
        "c_new": "Neu",
        "c_lost": "Verloren",
        "c_not_bridged": "Nicht zerlegbar",
        "pvm_top": "Größte Veränderungen je Kunde × Artikel",
        "col_item": "Kunde · Artikel",
        "col_change": "Veränderung",
        "col_other": "Neu/Verl./Rest",
        # promotions
        "promo_intro": (
            "Basislinie: reguläre Bestellungen desselben Kunden und Artikels im Abstand von "
            "±28 Tagen. Eine Aktion lohnt sich, wenn ihr zusätzlicher Deckungsbeitrag nach "
            "Preisinvestition und Platzierungsgebühr positiv ist."
        ),
        "promo_none": "Im Datenbestand sind keine Aktionen mit fakturierten Aktionszeilen.",
        "col_mechanic": "Mechanik",
        "col_count": "Aktionen",
        "col_paid_off": "gelohnt",
        "col_uplift": "Uplift (Median)",
        "col_investment": "Preisinvestition",
        "col_fee": "Gebühren",
        "col_incremental": "Zus. DB",
        "m_pct_off": "Preisnachlass {depth}",
        "m_multibuy": "Mehrkauf {depth}",
        "m_display": "Zweitplatzierung",
        "promo_limits": (
            "Nicht berücksichtigt: Nachkaufdelle (Vorratskäufe) und Kannibalisierung anderer "
            "Artikel; das Ergebnis ist daher eher eine Obergrenze."
        ),
        # pass-through
        "pass_intro": (
            "Für jede Listenpreiserhöhung: ab wann der Kunde den neuen Preis tatsächlich "
            "bezahlt hat. Entgangener Umsatz = (erster neuer Kundenpreis − fakturierter Preis) × "
            "Menge auf den verspäteten Zeilen; Aktionen und Gutschriften ausgenommen."
        ),
        "pass_none": "Im Datenbestand gibt es keine Listenpreiserhöhung.",
        "col_increase": "Erhöhung ab",
        "col_skus": "Artikel",
        "col_late": "verspätet",
        "col_open": "offen",
        "col_delay": "Verzögerung",
        "col_leakage": "Entgangen",
        "days": "{n} Tage",
        "pass_open_note": (
            "„Offen“: bis zum Datenende noch kein neuer Preis; der Betrag wird nicht geschätzt."
        ),
        # method
        "m_scope": "Datengrundlage",
        "m_scope_text": (
            "Zeitraum {first} – {last}; {invoice_lines} Rechnungszeilen und {credit_lines} "
            "Gutschriftzeilen; {customers} Kunden, {skus} Artikel. Ausgewertet wird nur die "
            "validierte Datenschicht (core): Daten mit Qualitätsbefunden werden nicht geladen."
        ),
        "m_currency": "Währung und Umrechnung",
        "m_currency_text": (
            "Originalbeträge und Originalwährung bleiben erhalten. Für die Auswertung wird "
            "jede Zeile mit dem festen Monatskurs ihres Rechnungsmonats in EUR umgerechnet; "
            "Beträge verschiedener Währungen werden nie direkt addiert."
        ),
        "m_currency_row": "{currency}: {lines} Zeilen, Kursquelle: {source}",
        "m_rounding": "Rundung",
        "m_rounding_text": (
            "Gerechnet wird ungerundet (Dezimal, centgenau). Im Bericht sind Beträge auf ganze "
            "Euro und Quoten auf eine Nachkommastelle kaufmännisch gerundet; Summen einzelner "
            "Zeilen können daher um wenige Euro von der ausgewiesenen Summe abweichen."
        ),
        "m_unallocated": (
            "{count} nachträgliche Konditionen ({amount}) konnten keinem Umsatz zugeordnet "
            "werden (kein Umsatz in ihrem Zeitraum) und sind in der Preistreppe nicht enthalten."
        ),
        "m_ai": "Berechnung",
        "m_ai_text": (
            "Alle Zahlen stammen aus der deterministischen Python/DuckDB-Berechnung. Die Befunde "
            "sind regelbasierte Formulierungen dieser Zahlen; KI rechnet und bewertet nicht."
        ),
        "m_trace": "Nachvollziehbarkeit",
        "m_trace_text": "Lauf-ID: {run_id} · Codeversion: {code_version}",
        "m_trace_none": "nicht angegeben",
        "m_glossary": "Begriffe",
    },
    "hu": {
        "report_title": "Net Revenue Check",
        "report_subtitle": "Hol szivárog el a bevétel és az árrés a listaártól a nettó-nettó árig",
        "client": "Ügyfél",
        "period": "Elemzett időszak",
        "dataset": "Adatállomány",
        "report_date": "A riport dátuma",
        "currency_line": "Minden összeg EUR-ban, rögzített havi árfolyammal átváltva.",
        "draft": "TERVEZET – nincs jóváhagyva",
        "draft_note": "Belső ellenőrzésre szánt tervezet. Ügyfélnek csak jóváhagyás után küldhető.",
        "approved": "Jóváhagyta: {name}",
        "prepared_by": "Commercial & Revenue Intelligence",
        "page": "{n}. oldal",
        "contents": "Tartalom",
        "s_summary": "Összefoglaló",
        "s_waterfall": "Árlépcső",
        "s_customers": "Vevői profitabilitás",
        "s_pvm": "Árbevétel-híd: ár, volumen, mix",
        "s_promo": "Akcióértékelés",
        "s_pass": "Listaár-emelések átvezetése",
        "s_method": "Adatok és módszertan",
        "kpi_list": "Listaáras árbevétel",
        "kpi_netnet": "Nettó-nettó árbevétel",
        "kpi_contribution": "Fedezet",
        "kpi_gap": "Különbség a nettó-nettóig",
        "kpi_of_list": "a listaáras árbevétel {pct}-a",
        "kpi_margin": "a nettó árbevétel {pct}-a",
        "findings": "Legfontosabb megállapítások",
        "f_gap": (
            "A listaáras árbevételből ({list}) az áreltérések, a számlán adott kedvezmények és "
            "a számlán kívüli feltételek után {netnet} marad nettó-nettó árbevételként. A "
            "{amount} különbség a listaáras árbevétel {share}-a; ebből {off_invoice} számlán "
            "kívüli feltétel (a nettó árbevétel {off_invoice_share}-a)."
        ),
        "f_margin_low": (
            "A legalacsonyabb fedezeti hányad: {customer}, {margin} (összesen: {total_margin}); "
            "itt a kedvezményráta {discount_rate}."
        ),
        "f_margin_negative": (
            "{customer} veszteséges: a fedezeti hányad {margin} (fedezet {contribution}; "
            "összesen: {total_margin}). Itt a kedvezményráta {discount_rate}."
        ),
        "f_pass_through": (
            "A listaár-emelések {customer_count} vevőnél késve érvényesültek: {leakage} "
            "elmaradt árbevétel, a leghosszabb késés {max_delay} nap."
        ),
        "f_pass_through_open": (
            " {open_count} esetben az adat végéig sem érvényesült az új ár (összeg nélkül)."
        ),
        "f_pass_through_none": (
            "Mind a(z) {increase_count} listaár-emelés késés nélkül érvényesült."
        ),
        "f_promotions": (
            "A(z) {evaluable_count} értékelhető akcióból {paid_off_count} térült meg. A "
            "többletfedezet összesen {incremental}, {investment} árengedmény-befektetés és "
            "{fee} díj mellett."
        ),
        "f_pvm": (
            "{preset}: a nettó árbevétel változása {change} ({change_share}). A legnagyobb "
            "tényező: {driver}, {driver_amount}."
        ),
        "waterfall_intro": (
            "Teljes időszak, minden vevő, EUR. A jóváírások (visszáru) minden lépcsőt "
            "csökkentenek. A számlán kívüli feltételeket a motor az időszakuk számlasoraira "
            "arányosan osztja fel."
        ),
        "col_step": "Lépcső",
        "col_amount": "Összeg",
        "col_of_list": "a listaár %-ában",
        "col_of_base": "a bázis %-ában",
        "list_revenue_eur": "Listaáras árbevétel",
        "price_deviation_eur": "Áreltérés (akció, vevői ár)",
        "gross_amount_eur": "Bruttó számlázott árbevétel",
        "on_invoice_discount_eur": "Számlán adott kedvezmény",
        "net_invoice_eur": "Nettó árbevétel",
        "off_invoice_eur": "Számlán kívüli feltételek",
        "net_net_eur": "Nettó-nettó árbevétel",
        "cogs_eur": "Önköltség",
        "contribution_eur": "Fedezet",
        "short_list_revenue_eur": "Listaár",
        "short_price_deviation_eur": "Áreltérés",
        "short_gross_amount_eur": "Bruttó",
        "short_on_invoice_discount_eur": "Számlakedv.",
        "short_net_invoice_eur": "Nettó",
        "short_off_invoice_eur": "Számlán kívül",
        "short_net_net_eur": "Nettó-nettó",
        "short_cogs_eur": "Önköltség",
        "short_contribution_eur": "Fedezet",
        "customers_intro": (
            "Teljes időszak, nettó árbevétel szerint rendezve. Kedvezményráta = (áreltérés + "
            "számlán adott kedvezmény) / listaáras árbevétel; számlán kívüli ráta = számlán "
            "kívüli feltételek / nettó árbevétel; fedezeti hányad = fedezet / nettó árbevétel."
        ),
        "col_customer": "Vevő",
        "col_channel": "Csatorna",
        "col_net_invoice": "Nettó árbevétel",
        "col_discount_rate": "Kedv.-ráta",
        "col_off_invoice_rate": "Számlán kívül",
        "col_contribution": "Fedezet",
        "col_margin": "Fedezeti hányad",
        "total": "Összesen",
        "ch_grocery": "Élelmiszer",
        "ch_discount": "Diszkont",
        "ch_drugstore": "Drogéria",
        "ch_wholesale": "Nagyker",
        "ch_export": "Export",
        "margin_chart": "Fedezeti hányad vevőnként",
        "pvm_intro": (
            "A nettó árbevétel változása {base} és {current} között, vevő × termék szinten ár-, "
            "volumen- és mixhatásra bontva; az új és elveszett termékek külön."
        ),
        "pvm_none": (
            "Az adatidőszak nem elég az árbevétel-hídhoz (legalább két összevethető időszak kell)."
        ),
        "p_last12_vs_prev12": "Utolsó 12 hónap az előző 12 hónaphoz",
        "p_last3_vs_ly": "Utolsó 3 hónap az egy évvel korábbihoz",
        "p_last1_vs_ly": "Utolsó hónap az egy évvel korábbihoz",
        "p_last1_vs_prev1": "Utolsó hónap az előzőhöz",
        "c_base": "Bázis",
        "c_current": "Tárgyidőszak",
        "c_price": "Ár",
        "c_volume": "Volumen",
        "c_mix": "Mix",
        "c_new": "Új",
        "c_lost": "Elveszett",
        "c_not_bridged": "Nem bontható",
        "pvm_top": "A legnagyobb változások vevő × termék szerint",
        "col_item": "Vevő · termék",
        "col_change": "Változás",
        "col_other": "Új/elv./egyéb",
        "promo_intro": (
            "Alapvonal: ugyanannak a vevőnek ugyanarra a termékre leadott normál rendelései "
            "±28 napon belül. Az akció akkor térült meg, ha az árengedmény és a kihelyezési díj "
            "után a többletfedezete pozitív."
        ),
        "promo_none": "Az adatban nincs számlázott akciós tétel.",
        "col_mechanic": "Mechanika",
        "col_count": "Akció",
        "col_paid_off": "megtérült",
        "col_uplift": "Uplift (medián)",
        "col_investment": "Árengedmény",
        "col_fee": "Díjak",
        "col_incremental": "Többletfed.",
        "m_pct_off": "Százalékos kedvezmény {depth}",
        "m_multibuy": "Mennyiségi akció {depth}",
        "m_display": "Másodlagos kihelyezés",
        "promo_limits": (
            "Nem számol vele: az akció utáni visszaesés (készletre vásárlás) és más termékek "
            "kannibalizációja; az eredmény ezért inkább felső becslés."
        ),
        "pass_intro": (
            "Minden listaár-emelésnél: mikortól fizette ténylegesen a vevő az új árat. "
            "Elmaradt árbevétel = (a vevő első új ára − számlázott ár) × mennyiség a késő "
            "sorokon; az akciós sorok és a jóváírások nélkül."
        ),
        "pass_none": "Az adatban nincs listaár-emelés.",
        "col_increase": "Emelés napja",
        "col_skus": "Termék",
        "col_late": "késve",
        "col_open": "nyitott",
        "col_delay": "Késés",
        "col_leakage": "Elmaradt",
        "days": "{n} nap",
        "pass_open_note": (
            "„Nyitott”: az adat végéig sincs új ár; az összeget a motor nem becsüli."
        ),
        "m_scope": "Adatalap",
        "m_scope_text": (
            "Időszak: {first} – {last}; {invoice_lines} számlasor és {credit_lines} jóváírási "
            "sor; {customers} vevő, {skus} termék. Csak a validált réteg (core) adatait "
            "elemezzük: minőségi hibát tartalmazó adat nem töltődik be."
        ),
        "m_currency": "Pénznem és átváltás",
        "m_currency_text": (
            "Az eredeti összeg és pénznem megmarad. Az elemzéshez minden sort a számla "
            "hónapjának rögzített havi árfolyamával váltunk EUR-ra; eltérő pénznemű összegeket "
            "közvetlenül soha nem adunk össze."
        ),
        "m_currency_row": "{currency}: {lines} sor, árfolyamforrás: {source}",
        "m_rounding": "Kerekítés",
        "m_rounding_text": (
            "A számítás kerekítés nélkül, centre pontos decimális számokkal fut. A riportban "
            "az összegek egész euróra, az arányok egy tizedesre kerekítve (félig felfelé) "
            "szerepelnek, ezért a sorok összege néhány euróval eltérhet a kiírt végösszegtől."
        ),
        "m_unallocated": (
            "{count} számlán kívüli feltétel ({amount}) nem osztható fel, mert az időszakában "
            "nem volt árbevétel; ezek az árlépcsőben nem szerepelnek."
        ),
        "m_ai": "Számítás",
        "m_ai_text": (
            "Minden szám a determinisztikus Python/DuckDB-számításból jön. A megállapítások e "
            "számok szabályalapú megfogalmazásai; AI nem számol és nem értékel."
        ),
        "m_trace": "Visszakövethetőség",
        "m_trace_text": "Futásazonosító: {run_id} · kódverzió: {code_version}",
        "m_trace_none": "nincs megadva",
        "m_glossary": "Fogalmak",
    },
}


def _round(value: Decimal, places: int) -> Decimal:
    return Decimal(value).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)


class Texts:
    """Strings and number formats of one report language."""

    def __init__(self, lang: str) -> None:
        if lang not in LANGUAGES:
            raise ValueError(f"Unknown report language {lang!r}; expected one of {LANGUAGES}.")
        self.lang = lang
        self._s = _STRINGS[lang]
        self._group = "." if lang == "de" else NBSP

    def __call__(self, key: str, **values: object) -> str:
        """The string ``key`` with ``values`` filled in."""
        return self._s[key].format(**values) if values else self._s[key]

    def _digits(self, value: Decimal, places: int) -> str:
        rounded = _round(value, places)
        sign = MINUS if rounded < 0 else ""
        whole, _, frac = f"{abs(rounded):f}".partition(".")
        groups = []
        while whole:
            groups.insert(0, whole[-3:])
            whole = whole[:-3]
        text = self._group.join(groups) or "0"
        return sign + text + ("," + frac if places else "")

    def integer(self, value: int) -> str:
        """A count with thousands separators."""
        return self._digits(Decimal(value), 0)

    def money(self, value: Decimal, signed: bool = False) -> str:
        """EUR rounded to whole euros, e.g. ``1.234 €`` (de) or ``1 234 €`` (hu)."""
        text = self._digits(Decimal(value), 0)
        if signed and _round(Decimal(value), 0) > 0:
            text = "+" + text
        return f"{text}{NBSP}€"

    def money_m(self, value: Decimal) -> str:
        """EUR in millions with two decimals, for headline figures."""
        unit = "Mio. €" if self.lang == "de" else "M€"
        return f"{self._digits(Decimal(value) / Decimal(1_000_000), 2)}{NBSP}{unit}"

    def pct(self, value: Decimal | None, signed: bool = False) -> str:
        """A share (0.0648) as a percentage with one decimal; ``–`` when undefined."""
        if value is None:
            return "–"
        text = self._digits(Decimal(value) * 100, 1)
        if signed and _round(Decimal(value) * 100, 1) > 0:
            text = "+" + text
        return f"{text}{NBSP}%" if self.lang == "de" else f"{text}%"

    def factor(self, value: Decimal | None) -> str:
        """An uplift factor, e.g. ``×2,02``."""
        return "–" if value is None else f"×{self._digits(Decimal(value), 2)}"

    def month(self, month: str) -> str:
        """``2026-11`` as ``Nov 2026`` (de) or ``2026. nov.`` (hu)."""
        year, mon = month.split("-")
        name = _MONTHS[self.lang][int(mon) - 1]
        return f"{name} {year}" if self.lang == "de" else f"{year}. {name}"

    def period(self, first: str, last: str) -> str:
        """A month range."""
        return f"{self.month(first)} – {self.month(last)}"

    def date(self, iso: str) -> str:
        """``2026-01-19`` as ``19.01.2026`` (de) or ``2026. 01. 19.`` (hu)."""
        year, mon, day = iso[:10].split("-")
        return f"{day}.{mon}.{year}" if self.lang == "de" else f"{year}. {mon}. {day}."


def texts(lang: str) -> Texts:
    """The :class:`Texts` of ``lang`` (``de`` or ``hu``)."""
    return Texts(lang)
