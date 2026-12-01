"""Shared raw-layer sample data for contract tests (T04).

Every business value is text, exactly as an ERP export delivers it. The sample is
valid: it contains a regular credit note, an invoice price below the list price
and a CHF invoice, none of which is an error (ADR 0007).
"""

import pandas as pd

Frames = dict[str, pd.DataFrame]

VALID_ROWS: dict[str, list[dict[str, str]]] = {
    "dim_product": [
        {
            "sku_id": "S01",
            "ean": "9000000000017",
            "sku_name": "Granola Classic 500g",
            "brand": "Alpenkorn",
            "category": "granola",
            "segment": "classic",
            "pack_size_g": "500",
            "pack_type": "bag",
            "price_tier": "core",
            "launch_date": "2024-01-01",
            "delist_date": "",
        },
        {
            "sku_id": "S02",
            "ean": "",
            "sku_name": "Oat Bar 6x30g",
            "brand": "Alpenkorn",
            "category": "cereal_bar",
            "segment": "oat",
            "pack_size_g": "180",
            "pack_type": "multipack",
            "price_tier": "value",
            "launch_date": "2024-01-01",
            "delist_date": "",
        },
    ],
    "dim_customer": [
        {
            "customer_id": "C01",
            "customer_name": "Retailer A",
            "retailer_group": "Retailer A",
            "channel": "grocery",
            "country": "AT",
            "invoice_currency": "EUR",
        },
        {
            "customer_id": "C09",
            "customer_name": "Export Customer CH",
            "retailer_group": "Export Customer CH",
            "channel": "export",
            "country": "CH",
            "invoice_currency": "CHF",
        },
    ],
    "dim_price_list": [
        {
            "sku_id": "S01",
            "valid_from": "2026-01-01",
            "valid_to": "2026-06-30",
            "list_price_eur": "4.0000",
        },
        {"sku_id": "S01", "valid_from": "2026-07-01", "valid_to": "", "list_price_eur": "4.2000"},
        {"sku_id": "S02", "valid_from": "2026-01-01", "valid_to": "", "list_price_eur": "2.4000"},
    ],
    "dim_fx_rate": [
        {
            "currency": "EUR",
            "month": "2026-03-01",
            "eur_per_unit": "1.000000",
            "fx_rate_source": "fixed: base currency",
        },
        {
            "currency": "CHF",
            "month": "2026-03-01",
            "eur_per_unit": "1.050000",
            "fx_rate_source": "simulated monthly rate",
        },
    ],
    "map_retailer_sku": [
        {"customer_id": "C01", "retailer_sku_code": "RA-100", "sku_id": "S01"},
    ],
    "fact_promo": [
        {
            "promo_id": "P1",
            "customer_id": "C01",
            "sku_id": "S01",
            "start_date": "2026-03-02",
            "end_date": "2026-03-08",
            "mechanic": "pct_off",
            "depth_pct": "0.2000",
            "funding_per_unit_eur": "0.1000",
        },
    ],
    "fact_sell_in": [
        # 1: invoice line on promotion, invoice price below list price (4.00) - not an error
        {
            "invoice_line_id": "1",
            "invoice_id": "INV-1",
            "document_type": "invoice",
            "reference_invoice_line_id": "",
            "invoice_date": "2026-03-02",
            "customer_id": "C01",
            "sku_id": "S01",
            "quantity_units": "100",
            "invoice_unit_price": "3.8000",
            "gross_amount": "380.00",
            "on_invoice_discount": "38.00",
            "net_invoice_amount": "342.00",
            "currency": "EUR",
            "promo_id": "P1",
        },
        # 2: plain invoice line at list price
        {
            "invoice_line_id": "2",
            "invoice_id": "INV-1",
            "document_type": "invoice",
            "reference_invoice_line_id": "",
            "invoice_date": "2026-03-02",
            "customer_id": "C01",
            "sku_id": "S02",
            "quantity_units": "50",
            "invoice_unit_price": "2.4000",
            "gross_amount": "120.00",
            "on_invoice_discount": "0.00",
            "net_invoice_amount": "120.00",
            "currency": "EUR",
            "promo_id": "",
        },
        # 3: regular credit note for 10 of the 100 units of line 1 - not an error
        {
            "invoice_line_id": "3",
            "invoice_id": "CN-1",
            "document_type": "credit_note",
            "reference_invoice_line_id": "1",
            "invoice_date": "2026-03-05",
            "customer_id": "C01",
            "sku_id": "S01",
            "quantity_units": "-10",
            "invoice_unit_price": "3.8000",
            "gross_amount": "-38.00",
            "on_invoice_discount": "-3.80",
            "net_invoice_amount": "-34.20",
            "currency": "EUR",
            "promo_id": "",
        },
        # 4: CHF invoice for the Swiss export customer
        {
            "invoice_line_id": "4",
            "invoice_id": "INV-2",
            "document_type": "invoice",
            "reference_invoice_line_id": "",
            "invoice_date": "2026-03-05",
            "customer_id": "C09",
            "sku_id": "S02",
            "quantity_units": "20",
            "invoice_unit_price": "2.5000",
            "gross_amount": "50.00",
            "on_invoice_discount": "0.00",
            "net_invoice_amount": "50.00",
            "currency": "CHF",
            "promo_id": "",
        },
    ],
    "fact_off_invoice": [
        {
            "off_invoice_id": "OI1",
            "customer_id": "C01",
            "term_type": "annual_bonus",
            "period_start": "2026-01-01",
            "period_end": "2026-12-31",
            "amount": "1000.00",
            "currency": "EUR",
            "allocation_basis": "net_invoice",
            "sku_id": "",
        },
    ],
    "fact_sell_out": [
        {
            "customer_id": "C01",
            "retailer_sku_code": "RA-100",
            "week_start": "2026-03-02",
            "units_sold": "30",
            "sales_value_eur": "114.00",
            "avg_shelf_price_eur": "3.8000",
            "promo_flag": "true",
        },
    ],
    "fact_cogs": [
        {
            "sku_id": "S01",
            "valid_from": "2026-01-01",
            "valid_to": "",
            "cogs_per_unit_eur": "2.1000",
        },
        {
            "sku_id": "S02",
            "valid_from": "2026-01-01",
            "valid_to": "",
            "cogs_per_unit_eur": "1.3000",
        },
    ],
}


def valid_frames() -> Frames:
    """The valid sample as raw text frames, with source_file / source_row lineage."""
    frames: Frames = {}
    for table, rows in VALID_ROWS.items():
        df = pd.DataFrame(rows, dtype="str")
        df["source_file"] = f"{table}.csv"
        df["source_row"] = range(1, len(df) + 1)
        frames[table] = df
    return frames
