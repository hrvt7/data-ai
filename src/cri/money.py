"""Currency-safe sums (ADR 0007/C).

Amounts in different currencies are never added up directly: convert to EUR first
(the core layer carries ``*_eur`` columns) or sum per currency.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd


class MixedCurrencyError(ValueError):
    """Raised when amounts with different or missing currencies would be summed."""


def _as_decimal(value: object) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def sum_by_currency(df: pd.DataFrame, amount_col: str, currency_col: str) -> dict[str, Decimal]:
    """Sum amounts separately for each currency; a missing currency is an error."""
    if df[currency_col].isna().any():
        raise MixedCurrencyError("Hiányzó pénznem: az összeg nem adható össze.")
    sums: dict[str, Decimal] = {}
    for currency, amount in zip(df[currency_col], df[amount_col], strict=True):
        sums[currency] = sums.get(currency, Decimal("0")) + _as_decimal(amount)
    return dict(sorted(sums.items()))


def total(
    df: pd.DataFrame,
    amount_col: str,
    currency_col: str,
    *,
    empty_currency: str | None = None,
) -> tuple[Decimal, str]:
    """Return (sum, currency) for amounts that all share one currency.

    Raises MixedCurrencyError for more than one currency, a missing currency, or an
    empty frame without an explicit ``empty_currency``.
    """
    sums = sum_by_currency(df, amount_col, currency_col)
    if not sums:
        if empty_currency is None:
            raise MixedCurrencyError("Üres adat: a pénznemet meg kell adni (empty_currency).")
        return Decimal("0"), empty_currency
    if len(sums) > 1:
        raise MixedCurrencyError(
            f"Eltérő pénznemek ({', '.join(sums)}): előbb EUR-ra kell váltani."
        )
    ((currency, amount),) = sums.items()
    return amount, currency
