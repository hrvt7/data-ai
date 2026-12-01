"""Tests for currency-safe sums (ADR 0007/C): amounts in different currencies
must never be added up directly."""

from decimal import Decimal

import pandas as pd
import pytest

from cri.money import MixedCurrencyError, sum_by_currency, total


def _frame(amounts: list[str], currencies: list[str | None]) -> pd.DataFrame:
    return pd.DataFrame({"amount": [Decimal(a) for a in amounts], "currency": currencies})


def test_total_of_single_currency() -> None:
    df = _frame(["342.00", "120.00", "-34.20"], ["EUR", "EUR", "EUR"])
    assert total(df, "amount", "currency") == (Decimal("427.80"), "EUR")


def test_total_refuses_mixed_currencies() -> None:
    df = _frame(["342.00", "50.00"], ["EUR", "CHF"])
    with pytest.raises(MixedCurrencyError, match="CHF"):
        total(df, "amount", "currency")


def test_total_refuses_missing_currency() -> None:
    df = _frame(["342.00", "50.00"], ["EUR", None])
    with pytest.raises(MixedCurrencyError):
        total(df, "amount", "currency")


def test_total_of_empty_frame_needs_explicit_currency() -> None:
    df = _frame([], [])
    with pytest.raises(MixedCurrencyError):
        total(df, "amount", "currency")
    assert total(df, "amount", "currency", empty_currency="EUR") == (Decimal("0"), "EUR")


def test_sum_by_currency_keeps_currencies_apart() -> None:
    df = _frame(["342.00", "120.00", "50.00"], ["EUR", "EUR", "CHF"])
    assert sum_by_currency(df, "amount", "currency") == {
        "CHF": Decimal("50.00"),
        "EUR": Decimal("462.00"),
    }


def test_total_is_exact_decimal_not_float() -> None:
    df = _frame(["0.10", "0.20"], ["EUR", "EUR"])
    amount, _ = total(df, "amount", "currency")
    assert amount == Decimal("0.30")
