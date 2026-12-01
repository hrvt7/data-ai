"""Property-based tests for the amount rules of fact_sell_in (ADR 0007/A).

For any consistent invoice or credit-note line built from price, quantity and
discount, the contracts report nothing; a gross amount is reported as SI_GROSS
exactly when it differs from price x quantity by more than the 0.005 tolerance.
"""

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from cri.schema.contracts import validate_frames
from samples import valid_frames

CENT = Decimal("0.01")

prices = st.decimals(min_value="0.0100", max_value="999.9999", places=4)
quantities = st.integers(min_value=1, max_value=5000)
discount_shares = st.decimals(min_value="0", max_value="1", places=2)


def _line(price: Decimal, quantity: int, share: Decimal, credit: bool) -> dict[str, str]:
    signed_qty = -quantity if credit else quantity
    gross = (price * signed_qty).quantize(CENT, ROUND_HALF_UP)
    discount = (gross * share).quantize(CENT, ROUND_HALF_UP)
    return {
        "quantity_units": str(signed_qty),
        "invoice_unit_price": str(price),
        "gross_amount": str(gross),
        "on_invoice_discount": str(discount),
        "net_invoice_amount": str(gross - discount),
    }


def _frames_with_line(line: dict[str, str], credit: bool) -> dict[str, pd.DataFrame]:
    frames = valid_frames()
    df = frames["fact_sell_in"]
    # Line 1 gets a large quantity so any generated credit note stays within it.
    big = {
        "quantity_units": "10000",
        "invoice_unit_price": "3.8000",
        "gross_amount": "38000.00",
        "on_invoice_discount": "0.00",
        "net_invoice_amount": "38000.00",
    }
    for column, value in big.items():
        df.loc[df["source_row"] == 1, column] = value
    target = 3 if credit else 2
    for column, value in line.items():
        df.loc[df["source_row"] == target, column] = value
    return frames


@settings(max_examples=60, deadline=None)
@given(price=prices, quantity=quantities, share=discount_shares, credit=st.booleans())
def test_consistent_lines_are_never_reported(
    price: Decimal, quantity: int, share: Decimal, credit: bool
) -> None:
    if credit:
        quantity = min(quantity, 10000)
    frames = _frames_with_line(_line(price, quantity, share, credit), credit)
    assert validate_frames(frames).findings == []


@settings(max_examples=60, deadline=None)
@given(
    price=prices,
    quantity=quantities,
    shift_cents=st.integers(min_value=0, max_value=10_000).map(lambda c: Decimal(c) * CENT),
    sign=st.sampled_from([1, -1]),
)
def test_gross_is_reported_exactly_when_outside_tolerance(
    price: Decimal, quantity: int, shift_cents: Decimal, sign: int
) -> None:
    """SI_GROSS fires if and only if |gross - price x quantity| > 0.005.

    Shifting the rounded gross by one cent can stay within tolerance when the exact
    product ends in a half cent (237.605 -> 237.60 and 237.61 are both valid
    roundings), so the expectation is computed from the exact product.
    """
    line = _line(price, quantity, Decimal("0"), credit=False)
    wrong_gross = Decimal(line["gross_amount"]) + sign * shift_cents
    line.update(gross_amount=str(wrong_gross), net_invoice_amount=str(wrong_gross))
    report = validate_frames(_frames_with_line(line, credit=False))
    reported = ("SI_GROSS", 2) in {(f.rule_id, f.source_row) for f in report.findings}
    assert reported == (abs(wrong_gross - price * quantity) > Decimal("0.005"))
