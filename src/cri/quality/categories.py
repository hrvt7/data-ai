"""Quality finding categories for the user interface (Phase 1, W02).

Every rule of :mod:`cri.quality.rules` belongs to exactly one category, so the Data
Quality page can show the problems the way an analyst thinks about them: missing
values, duplicates, currency, missing cost, references, prices and amounts, periods,
formats. A test makes sure no rule is left without a category.
"""

from __future__ import annotations

__all__ = ["CATEGORIES", "SEVERITY", "category_of"]

# category id -> (Hungarian label, rule ids)
CATEGORIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "missing": ("Hiányzó érték", ("REQUIRED",)),
    "duplicate": ("Duplikáció", ("DUP_FULL", "DUP_KEY")),
    "currency": (
        "Pénznem és árfolyam",
        ("SI_CURRENCY_MISMATCH", "SI_NO_FX_RATE", "FX_MONTH", "FX_EUR_NOT_ONE"),
    ),
    "cost": ("Hiányzó önköltség", ("SI_NO_COGS",)),
    "reference": (
        "Hivatkozás és jóváírás",
        (
            "FK",
            "SI_CREDIT_NO_REFERENCE",
            "SI_CREDIT_BAD_REFERENCE",
            "SI_CREDIT_EXCEEDS_ORIGINAL",
            "SI_INVOICE_WITH_REFERENCE",
            "OI_SKU_REQUIRED",
        ),
    ),
    "suspicious": (
        "Gyanús érték vagy összeg",
        (
            "SI_GROSS",
            "SI_NET",
            "SI_DISCOUNT",
            "SI_INVOICE_NOT_POSITIVE",
            "SI_CREDIT_NOT_NEGATIVE",
            "SI_NO_LIST_PRICE",
            "POSITIVE",
            "NON_NEGATIVE",
            "PROMO_DEPTH",
        ),
    ),
    "period": ("Érvényességi időszak", ("PERIOD_ORDER", "PERIOD_OVERLAP")),
    "format": (
        "Hibás formátum vagy kód",
        ("FMT_INT", "FMT_DECIMAL", "FMT_DATE", "FMT_BOOL", "FMT_CODE", "ENUM"),
    ),
}
# How badly a category damages the numbers if it went unnoticed (for sorting and
# colour in the interface; every finding still stops core loading, ADR 0011):
# high = amounts would be wrong or double-counted; medium = a record cannot be placed
# correctly in time or is incomplete; low = a value cannot be read as typed.
SEVERITY: dict[str, str] = {
    "duplicate": "high",
    "currency": "high",
    "cost": "high",
    "reference": "high",
    "suspicious": "high",
    "period": "medium",
    "missing": "medium",
    "format": "low",
}
_BY_RULE = {rule: cat for cat, (_, rules) in CATEGORIES.items() for rule in rules}


def category_of(rule_id: str) -> str:
    """Category id of a rule; raises KeyError for an unknown rule."""
    return _BY_RULE[rule_id]
