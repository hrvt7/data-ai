"""Registry of data-quality rules with Hungarian messages (T04).

Every finding refers to one of these rule ids. The message is what the analyst
reads in the quality report; the rule id is stable and used in tests.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """A data-quality rule: stable id and the Hungarian message shown in reports."""

    rule_id: str
    message_hu: str


_RULES: list[Rule] = [
    # --- reading raw text (format and required fields)
    Rule("REQUIRED", "Kötelező mező üres."),
    Rule("FMT_INT", "Nem egész szám (csak számjegyek, előtte esetleg mínuszjel)."),
    Rule("FMT_DECIMAL", "Nem szám: tizedesponttal, ezres elválasztó nélkül kell (pl. 1234.50)."),
    Rule("FMT_DATE", "Nem érvényes ÉÉÉÉ-HH-NN formátumú dátum."),
    Rule("FMT_BOOL", "Logikai érték csak true vagy false lehet."),
    Rule("FMT_CODE", "Hibás kód: pénznem 3, ország 2 nagybetű (pl. EUR, AT)."),
    Rule("ENUM", "Nem megengedett kódérték."),
    # --- duplicates (ADR 0007/B)
    Rule("DUP_FULL", "Teljesen azonos sor többször szerepel."),
    Rule("DUP_KEY", "Azonos kulcs eltérő értékekkel szerepel többször."),
    # --- references
    Rule("FK", "Nem létező tételre hivatkozik."),
    # --- general value rules
    Rule("POSITIVE", "Az értéknek nagyobbnak kell lennie nullánál."),
    Rule("NON_NEGATIVE", "Az érték nem lehet negatív."),
    Rule("PERIOD_ORDER", "Az időszak vége korábbi, mint a kezdete."),
    Rule("PERIOD_OVERLAP", "Ugyanarra a termékre egymást átfedő érvényességi időszakok."),
    # --- invoice lines (ADR 0007/A, C, D)
    Rule("SI_GROSS", "A bruttó összeg nem egyezik: számlázott egységár × mennyiség."),
    Rule("SI_NET", "A nettó összeg nem egyezik: bruttó − számlán szereplő kedvezmény."),
    Rule(
        "SI_DISCOUNT",
        "A kedvezmény előjele eltér a bruttóétól, vagy abszolút értéke nagyobb nála.",
    ),
    Rule("SI_INVOICE_NOT_POSITIVE", "Számlán (invoice) a mennyiségnek pozitívnak kell lennie."),
    Rule(
        "SI_CREDIT_NOT_NEGATIVE",
        "Jóváíráson (credit_note) a mennyiségnek negatívnak kell lennie.",
    ),
    Rule("SI_CREDIT_NO_REFERENCE", "A jóváírás nem hivatkozik eredeti számlasorra."),
    Rule("SI_INVOICE_WITH_REFERENCE", "Számla (invoice) nem hivatkozhat másik számlasorra."),
    Rule(
        "SI_CREDIT_BAD_REFERENCE",
        "A jóváírás nem létező vagy nem számla típusú sorra hivatkozik.",
    ),
    Rule(
        "SI_CREDIT_EXCEEDS_ORIGINAL",
        "Az eredeti számlasorra adott jóváírások összesen több darabot írnak jóvá, "
        "mint amennyit számláztak.",
    ),
    Rule(
        "SI_CURRENCY_MISMATCH",
        "A számla pénzneme eltér a vevő számlázási pénznemétől.",
    ),
    Rule("SI_NO_FX_RATE", "Nincs árfolyam a számla pénznemére és hónapjára."),
    Rule("SI_NO_LIST_PRICE", "Nincs érvényes listaár a termékre a számla napján."),
    Rule("SI_NO_COGS", "Nincs érvényes önköltség a termékre a számla napján."),
    # --- other tables
    Rule("FX_MONTH", "Az árfolyam hónapja nem a hónap első napja."),
    Rule("FX_EUR_NOT_ONE", "Az EUR árfolyama csak 1 lehet."),
    Rule("PROMO_DEPTH", "Az akció mélysége 0 és 0,6 (60%) között lehet."),
    Rule("OI_SKU_REQUIRED", "Termékre szóló (sku_specific) feltételnél a termék kötelező."),
]

RULES: dict[str, Rule] = {rule.rule_id: rule for rule in _RULES}
