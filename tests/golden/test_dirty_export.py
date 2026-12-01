"""The dirty ERP export (T12) is the golden invoice lines plus exactly the two
documented defects (data/golden/DIRTY_EXPORT.md)."""

from decimal import Decimal
from pathlib import Path

import pandas as pd

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"


def test_dirty_export_is_golden_plus_two_documented_defects() -> None:
    clean = pd.read_csv(GOLDEN / "fact_sell_in.csv", dtype=str, keep_default_na=False)
    dirty = pd.read_excel(
        GOLDEN / "erp_export_dirty.xlsx", sheet_name="fact_sell_in", dtype=str,
        keep_default_na=False,
    )  # fmt: skip
    assert list(dirty.columns) == list(clean.columns)
    assert len(dirty) == len(clean) + 2
    pd.testing.assert_frame_equal(dirty.iloc[: len(clean)].reset_index(drop=True), clean)

    exact_copy = dirty.iloc[len(clean)]
    assert exact_copy.tolist() == clean[clean["invoice_line_id"] == "5"].iloc[0].tolist()

    variant = dirty.iloc[len(clean) + 1]
    original = clean[clean["invoice_line_id"] == "9"].iloc[0]
    changed = [c for c in clean.columns if variant[c] != original[c]]
    assert changed == [
        "quantity_units",
        "gross_amount",
        "on_invoice_discount",
        "net_invoice_amount",
    ]
    quantity = int(variant["quantity_units"])
    gross = Decimal(variant["invoice_unit_price"]) * quantity
    rate = Decimal(original["on_invoice_discount"]) / Decimal(original["gross_amount"])
    assert (quantity, Decimal(variant["gross_amount"])) == (18, gross)
    assert Decimal(variant["on_invoice_discount"]) == (gross * rate).quantize(Decimal("0.01"))
    assert Decimal(variant["net_invoice_amount"]) == gross - Decimal(variant["on_invoice_discount"])
