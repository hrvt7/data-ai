"""Tests for the data contracts (T04).

Input is always raw-layer data: every business value is text, exactly as an ERP
export delivers it. A valid sample dataset must produce no findings; each
mutation must produce exactly the expected findings (rule, table, source row) -
no more, no less. ADR 0007 rules have their own explicit tests, including the
"not an error" direction (regular credit note, invoice price below list price).
"""

from collections.abc import Callable

import duckdb
import pandas as pd
import pytest

from cri import db
from cri.quality.report import QualityReport
from cri.schema.contracts import RULES, validate_database, validate_frames
from samples import Frames, valid_frames


def findings_set(report: QualityReport) -> set[tuple[str, str, int]]:
    return {(f.rule_id, f.table, f.source_row) for f in report.findings}


# ---------------------------------------------------------------------------- mutation helpers


def set_value(table: str, row: int, **values: str) -> Callable[[Frames], None]:
    """Change fields of the row whose source_row is ``row``."""

    def apply(frames: Frames) -> None:
        df = frames[table]
        mask = df["source_row"] == row
        assert mask.sum() == 1, f"{table} row {row} not found"
        for column, value in values.items():
            df.loc[mask, column] = value

    return apply


def append(table: str, **values: str) -> Callable[[Frames], None]:
    """Append a row (missing fields empty) with the next source_row."""

    def apply(frames: Frames) -> None:
        df = frames[table]
        new = {c: "" for c in df.columns if c not in ("source_file", "source_row")}
        new.update(values)
        new["source_file"] = f"{table}.csv"
        new["source_row"] = int(df["source_row"].max()) + 1
        frames[table] = pd.concat([df, pd.DataFrame([new])], ignore_index=True)

    return apply


def copy_row(table: str, row: int, **changes: str) -> Callable[[Frames], None]:
    """Append a copy of an existing row, optionally changed."""

    def apply(frames: Frames) -> None:
        df = frames[table]
        new = df.loc[df["source_row"] == row].iloc[0].to_dict()
        new.update(changes)
        new["source_row"] = int(df["source_row"].max()) + 1
        frames[table] = pd.concat([df, pd.DataFrame([new])], ignore_index=True)

    return apply


def drop(table: str, row: int) -> Callable[[Frames], None]:
    def apply(frames: Frames) -> None:
        df = frames[table]
        frames[table] = df.loc[df["source_row"] != row].reset_index(drop=True)

    return apply


def run(*mutations: Callable[[Frames], None]) -> QualityReport:
    frames = valid_frames()
    for mutation in mutations:
        mutation(frames)
    return validate_frames(frames)


# ---------------------------------------------------------------------------- valid data


def test_valid_sample_has_no_findings() -> None:
    report = run()
    assert report.findings == [], report.to_markdown()


def test_regular_credit_note_is_not_an_error() -> None:
    """ADR 0007/D: negative quantity on a referenced credit note is accepted."""
    report = run()
    credit_rows = [f for f in report.findings if f.table == "fact_sell_in" and f.source_row == 3]
    assert credit_rows == []


def test_two_credit_notes_within_original_quantity_are_not_an_error() -> None:
    report = run(copy_row("fact_sell_in", 3, invoice_line_id="5", invoice_id="CN-2"))
    assert report.findings == [], report.to_markdown()


def test_invoice_price_below_list_price_is_not_an_error() -> None:
    """ADR 0007/A: line 1 is invoiced at 3.80 against a 4.00 list price."""
    assert run().findings == []


def test_chf_invoice_with_rate_is_not_an_error() -> None:
    assert run().findings == []


# ---------------------------------------------------------------------------- invalid data

S = "fact_sell_in"

CASES: dict[str, tuple[list[Callable[[Frames], None]], set[tuple[str, str, int]]]] = {
    # --- format and required fields (raw text -> types)
    "required field empty": ([set_value(S, 2, customer_id="")], {("REQUIRED", S, 2)}),
    "integer with decimals": ([set_value(S, 2, quantity_units="50.5")], {("FMT_INT", S, 2)}),
    "decimal with comma": (
        [set_value(S, 2, gross_amount="1.234,50")],
        {("FMT_DECIMAL", S, 2)},
    ),
    "non-ISO date": ([set_value(S, 2, invoice_date="02.03.2026")], {("FMT_DATE", S, 2)}),
    "boolean not true/false": (
        [set_value("fact_sell_out", 1, promo_flag="yes")],
        {("FMT_BOOL", "fact_sell_out", 1)},
    ),
    "lowercase currency": ([set_value(S, 2, currency="eur")], {("FMT_CODE", S, 2)}),
    "lowercase country": (
        [set_value("dim_customer", 1, country="at")],
        {("FMT_CODE", "dim_customer", 1)},
    ),
    # --- code values
    "unknown document type": ([set_value(S, 2, document_type="order")], {("ENUM", S, 2)}),
    "unknown channel": (
        [set_value("dim_customer", 1, channel="online")],
        {("ENUM", "dim_customer", 1)},
    ),
    "unknown price tier": (
        [set_value("dim_product", 1, price_tier="luxury")],
        {("ENUM", "dim_product", 1)},
    ),
    "unknown promo mechanic": (
        [set_value("fact_promo", 1, mechanic="lottery")],
        {("ENUM", "fact_promo", 1)},
    ),
    "unknown off-invoice term": (
        [set_value("fact_off_invoice", 1, term_type="gift")],
        {("ENUM", "fact_off_invoice", 1)},
    ),
    # --- ADR 0007/A: amounts
    "gross not price x quantity": (
        [set_value(S, 2, gross_amount="121.00", net_invoice_amount="121.00")],
        {("SI_GROSS", S, 2)},
    ),
    "net not gross minus discount": (
        [set_value(S, 2, net_invoice_amount="119.00")],
        {("SI_NET", S, 2)},
    ),
    "discount larger than gross": (
        [set_value(S, 2, on_invoice_discount="130.00", net_invoice_amount="-10.00")],
        {("SI_DISCOUNT", S, 2)},
    ),
    "discount with wrong sign": (
        [set_value(S, 2, on_invoice_discount="-5.00", net_invoice_amount="125.00")],
        {("SI_DISCOUNT", S, 2)},
    ),
    "zero invoice price": (
        [
            set_value(
                S, 2, invoice_unit_price="0.0000", gross_amount="0.00", net_invoice_amount="0.00"
            )
        ],
        {("POSITIVE", S, 2)},
    ),
    # --- ADR 0007/D: negative quantities and credit notes
    "negative quantity on invoice": (
        [
            set_value(
                S, 2, quantity_units="-50", gross_amount="-120.00", net_invoice_amount="-120.00"
            )
        ],
        {("SI_INVOICE_NOT_POSITIVE", S, 2)},
    ),
    "credit note with positive quantity": (
        [
            set_value(
                S,
                3,
                quantity_units="10",
                gross_amount="38.00",
                on_invoice_discount="3.80",
                net_invoice_amount="34.20",
            )
        ],
        {("SI_CREDIT_NOT_NEGATIVE", S, 3)},
    ),
    "credit note without reference": (
        [set_value(S, 3, reference_invoice_line_id="")],
        {("SI_CREDIT_NO_REFERENCE", S, 3)},
    ),
    "invoice with reference": (
        [set_value(S, 2, reference_invoice_line_id="1")],
        {("SI_INVOICE_WITH_REFERENCE", S, 2)},
    ),
    "credit note references missing line": (
        [set_value(S, 3, reference_invoice_line_id="99")],
        {("SI_CREDIT_BAD_REFERENCE", S, 3)},
    ),
    "credit note references a credit note": (
        [copy_row(S, 3, invoice_line_id="5", reference_invoice_line_id="3")],
        {("SI_CREDIT_BAD_REFERENCE", S, 5)},
    ),
    "credit note larger than original": (
        [
            set_value(
                S,
                3,
                quantity_units="-150",
                gross_amount="-570.00",
                on_invoice_discount="-57.00",
                net_invoice_amount="-513.00",
            )
        ],
        {("SI_CREDIT_EXCEEDS_ORIGINAL", S, 3)},
    ),
    "two credit notes together larger than original": (
        [
            set_value(
                S,
                3,
                quantity_units="-60",
                gross_amount="-228.00",
                on_invoice_discount="-22.80",
                net_invoice_amount="-205.20",
            ),
            copy_row(S, 3, invoice_line_id="5", invoice_id="CN-2"),
        ],
        {("SI_CREDIT_EXCEEDS_ORIGINAL", S, 3), ("SI_CREDIT_EXCEEDS_ORIGINAL", S, 5)},
    ),
    # --- ADR 0007/B: duplicates are detected, not rejected
    "full duplicate invoice line": (
        [copy_row(S, 2)],
        {("DUP_FULL", S, 2), ("DUP_FULL", S, 5)},
    ),
    "same invoice line id, different values": (
        [copy_row(S, 2, quantity_units="60", gross_amount="144.00", net_invoice_amount="144.00")],
        {("DUP_KEY", S, 2), ("DUP_KEY", S, 5)},
    ),
    "duplicate sku in product master": (
        [copy_row("dim_product", 1, sku_name="Granola Classic 500g NEW")],
        {("DUP_KEY", "dim_product", 1), ("DUP_KEY", "dim_product", 3)},
    ),
    # --- ADR 0007/C: currency
    "invoice currency differs from customer currency": (
        [set_value(S, 4, currency="EUR")],
        {("SI_CURRENCY_MISMATCH", S, 4)},
    ),
    "no fx rate for invoice month": (
        [drop("dim_fx_rate", 2)],
        {("SI_NO_FX_RATE", S, 4)},
    ),
    "fx month not first day": (
        [set_value("dim_fx_rate", 2, month="2026-03-15")],
        {("FX_MONTH", "dim_fx_rate", 2), ("SI_NO_FX_RATE", S, 4)},
    ),
    "eur rate not 1": (
        [set_value("dim_fx_rate", 1, eur_per_unit="0.990000")],
        {("FX_EUR_NOT_ONE", "dim_fx_rate", 1)},
    ),
    "non-positive fx rate": (
        [set_value("dim_fx_rate", 2, eur_per_unit="0")],
        {("POSITIVE", "dim_fx_rate", 2)},
    ),
    # --- references between tables
    "unknown customer": ([set_value(S, 2, customer_id="C99")], {("FK", S, 2)}),
    "unknown sku": ([set_value(S, 2, sku_id="S99")], {("FK", S, 2)}),
    "unknown promotion": ([set_value(S, 2, promo_id="P9")], {("FK", S, 2)}),
    "unmapped retailer sku in sell-out": (
        [set_value("fact_sell_out", 1, retailer_sku_code="RA-999")],
        {("FK", "fact_sell_out", 1)},
    ),
    "mapping to unknown sku": (
        [set_value("map_retailer_sku", 1, sku_id="S99")],
        {("FK", "map_retailer_sku", 1)},
    ),
    # --- price list and COGS periods
    "no list price on invoice date": (
        [drop("dim_price_list", 3)],
        {("SI_NO_LIST_PRICE", S, 2), ("SI_NO_LIST_PRICE", S, 4)},
    ),
    "overlapping list price periods": (
        [
            append(
                "dim_price_list",
                sku_id="S01",
                valid_from="2026-06-01",
                valid_to="2026-08-31",
                list_price_eur="4.1000",
            )
        ],
        {("PERIOD_OVERLAP", "dim_price_list", r) for r in (1, 2, 4)},
    ),
    "price list ends before it starts": (
        [set_value("dim_price_list", 1, valid_to="2025-12-31")],
        {
            ("PERIOD_ORDER", "dim_price_list", 1),
            ("SI_NO_LIST_PRICE", S, 1),
            ("SI_NO_LIST_PRICE", S, 3),
        },
    ),
    "negative list price": (
        [set_value("dim_price_list", 1, list_price_eur="-4.0000")],
        {("POSITIVE", "dim_price_list", 1)},
    ),
    "no cogs on invoice date": (
        [drop("fact_cogs", 2)],
        {("SI_NO_COGS", S, 2), ("SI_NO_COGS", S, 4)},
    ),
    "overlapping cogs periods": (
        [
            append(
                "fact_cogs",
                sku_id="S01",
                valid_from="2026-06-01",
                valid_to="",
                cogs_per_unit_eur="2.2000",
            )
        ],
        {("PERIOD_OVERLAP", "fact_cogs", 1), ("PERIOD_OVERLAP", "fact_cogs", 3)},
    ),
    # --- other tables
    "pack size zero": (
        [set_value("dim_product", 1, pack_size_g="0")],
        {("POSITIVE", "dim_product", 1)},
    ),
    "delisted before launch": (
        [set_value("dim_product", 1, delist_date="2023-12-31")],
        {("PERIOD_ORDER", "dim_product", 1)},
    ),
    "promo depth above 60 percent": (
        [set_value("fact_promo", 1, depth_pct="0.7000")],
        {("PROMO_DEPTH", "fact_promo", 1)},
    ),
    "promo ends before start": (
        [set_value("fact_promo", 1, end_date="2026-03-01")],
        {("PERIOD_ORDER", "fact_promo", 1)},
    ),
    "sku-specific term without sku": (
        [set_value("fact_off_invoice", 1, allocation_basis="sku_specific")],
        {("OI_SKU_REQUIRED", "fact_off_invoice", 1)},
    ),
    "negative off-invoice amount": (
        [set_value("fact_off_invoice", 1, amount="-1000.00")],
        {("NON_NEGATIVE", "fact_off_invoice", 1)},
    ),
    "negative sell-out units": (
        [set_value("fact_sell_out", 1, units_sold="-30", sales_value_eur="0.00")],
        {("NON_NEGATIVE", "fact_sell_out", 1)},
    ),
}


@pytest.mark.parametrize(("mutations", "expected"), CASES.values(), ids=CASES)
def test_invalid_data_is_reported_exactly(
    mutations: list[Callable[[Frames], None]], expected: set[tuple[str, str, int]]
) -> None:
    report = run(*mutations)
    assert findings_set(report) == expected, report.to_markdown()


# ---------------------------------------------------------------------------- rules and report


def test_every_finding_rule_is_registered_with_hungarian_message() -> None:
    used = {rule for _, expected in CASES.values() for rule, _, _ in expected}
    assert used <= set(RULES)
    for rule in RULES.values():
        assert rule.message_hu.strip(), rule.rule_id


def test_findings_carry_source_file_column_and_value() -> None:
    report = run(set_value(S, 2, quantity_units="50.5"))
    (finding,) = report.findings
    assert finding.source_file == "fact_sell_in.csv"
    assert finding.column == "quantity_units"
    assert finding.value == "50.5"


def test_markdown_report_is_readable() -> None:
    report = run(set_value(S, 2, quantity_units="50.5"), copy_row(S, 1))
    markdown = report.to_markdown()
    assert markdown.startswith("# Adatminőségi jelentés")
    assert "FMT_INT" in markdown and "DUP_FULL" in markdown
    assert RULES["FMT_INT"].message_hu in markdown
    assert "fact_sell_in.csv:2" in markdown


def test_markdown_report_without_findings() -> None:
    markdown = run().to_markdown()
    assert "Nem találtunk hibát." in markdown


def test_validate_database_reads_raw_layer() -> None:
    """Raw tables in DuckDB are validated the same way as frames."""
    con: duckdb.DuckDBPyConnection = db.create_database(None)
    frames = valid_frames()
    copy_row(S, 2)(frames)  # one full duplicate, kept by the raw layer
    for table, df in frames.items():
        data = df.assign(file_sha256="abc", ingested_at=pd.Timestamp("2026-12-01 10:00"))
        data = data.replace({"": None})
        con.register("incoming", data)
        con.execute(f"INSERT INTO raw.{table} BY NAME SELECT * FROM incoming")
        con.unregister("incoming")
    report = validate_database(con)
    assert findings_set(report) == {("DUP_FULL", S, 2), ("DUP_FULL", S, 5)}


@pytest.mark.parametrize(
    ("price", "gross", "reported"),
    [
        ("0.7150", "0.72", False),  # exact difference 0.005: both roundings are valid
        ("0.7150", "0.71", False),
        ("237.6050", "237.60", False),
        ("0.7150", "0.73", True),  # 0.015 off
        ("0.7149", "0.72", True),  # 0.0051 off
    ],
)
def test_gross_tolerance_boundary(price: str, gross: str, reported: bool) -> None:
    """Regression (found by Hypothesis): a half-cent difference must not be a finding,
    even though 0.72 - 0.715 is 0.0050000000000000044 in floating point."""
    report = run(
        set_value(
            S,
            2,
            quantity_units="1",
            invoice_unit_price=price,
            gross_amount=gross,
            net_invoice_amount=gross,
        )
    )
    assert (("SI_GROSS", S, 2) in findings_set(report)) is reported
