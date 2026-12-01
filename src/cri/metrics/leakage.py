"""Revenue leakage detection (Phase 1, W13): late pass-through of list price increases.

A list price increase (a new ``dim_price_list`` period with a higher price than the
previous one for the same SKU) should reach every customer from its effective date.
For each increase and each customer buying the SKU, using regular (non-promoted)
invoice lines in the invoice currency:

* **old price** – the customer's last regular invoice price before the increase;
* **first new-price invoice** – the first regular invoice on or after the increase
  date with a price above the old price;
* **late lines** – regular invoices from the increase date up to (not including) the
  first new-price invoice, still at a price not above the old price;
* **leakage** – Σ (customer's first new price − invoiced price) × units over the late
  lines, converted to EUR with each line's fixed monthly rate (``fx_rate_used``);
* **delay** – days from the increase date to the first new-price invoice.

The customer's own new price is used (not the list price), so customer discounts do
not count as leakage. When a customer still has not received the new price by the end
of the data, the case is reported as *not passed through* with its late lines, but no
leakage amount: the new price is unknown and is not estimated.

Promotions are excluded (their price is intentionally lower); credit notes too.
Money is ``Decimal`` (prices are read as text from DuckDB, never through float);
rounding to cents once, per finding.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

__all__ = ["late_pass_through", "leakage_by_customer"]

CENT = Decimal("0.01")

_INCREASES = """
WITH p AS (
    SELECT sku_id, valid_from, list_price_eur,
           lag(list_price_eur) OVER (PARTITION BY sku_id ORDER BY valid_from) AS previous
    FROM core.dim_price_list
)
SELECT sku_id, valid_from AS increase_date, previous AS old_list_eur, list_price_eur AS new_list_eur
FROM p WHERE previous IS NOT NULL AND list_price_eur > previous
ORDER BY increase_date, sku_id
"""

_LINES = """
SELECT customer_id, sku_id, invoice_date,
       CAST(invoice_unit_price AS VARCHAR) AS invoice_unit_price, currency, quantity_units,
       CAST(fx_rate_used AS VARCHAR) AS fx_rate_used, invoice_line_id
FROM core.fact_sell_in
WHERE document_type = 'invoice' AND promo_id IS NULL
ORDER BY customer_id, sku_id, invoice_date, invoice_line_id
"""


def late_pass_through(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """One row per list price increase × customer that bought the SKU before it.

    Columns: customer_id, sku_id, increase_date, currency, old_price, new_price,
    first_new_price_date, delay_days, late_lines, late_units, leakage_eur, status
    (``on_time``, ``late``, ``not_passed_through``).
    """
    increases = con.execute(_INCREASES).df()
    lines = con.execute(_LINES).df()
    if increases.empty or lines.empty:
        return pd.DataFrame(
            columns=[
                "customer_id", "sku_id", "increase_date", "currency", "old_price", "new_price",
                "first_new_price_date", "delay_days", "late_lines", "late_units", "leakage_eur",
                "status",
            ]
        )  # fmt: skip
    lines["invoice_date"] = pd.to_datetime(lines["invoice_date"]).dt.date
    by_pair = {key: group for key, group in lines.groupby(["customer_id", "sku_id"])}
    rows = []
    for inc in increases.itertuples(index=False):
        day = pd.Timestamp(inc.increase_date).date()
        for (customer_id, sku_id), pair in by_pair.items():
            if sku_id != inc.sku_id:
                continue
            before = pair[pair["invoice_date"] < day]
            after = pair[pair["invoice_date"] >= day]
            if before.empty or after.empty:
                continue  # no reference price, or no sales since the increase
            old = Decimal(before.iloc[-1]["invoice_unit_price"])
            raised = after[after["invoice_unit_price"].map(Decimal) > old]
            first_new = raised.iloc[0] if len(raised) else None
            end = first_new["invoice_date"] if first_new is not None else None
            late = after if end is None else after[after["invoice_date"] < end]
            late = late[late["invoice_unit_price"].map(Decimal) <= old]
            leakage = None
            if first_new is not None:
                new = Decimal(first_new["invoice_unit_price"])
                leakage = sum(
                    (
                        (new - Decimal(r.invoice_unit_price))
                        * int(r.quantity_units)
                        * Decimal(r.fx_rate_used)
                        for r in late.itertuples(index=False)
                    ),
                    Decimal(0),
                ).quantize(CENT, ROUND_HALF_UP)
            status = (
                "not_passed_through" if first_new is None else "late" if len(late) else "on_time"
            )
            rows.append(
                {
                    "customer_id": customer_id,
                    "sku_id": sku_id,
                    "increase_date": day,
                    "currency": before.iloc[-1]["currency"],
                    "old_price": old,
                    "new_price": Decimal(first_new["invoice_unit_price"])
                    if first_new is not None
                    else None,
                    "first_new_price_date": end,
                    "delay_days": (end - day).days if end is not None else None,
                    "late_lines": len(late),
                    "late_units": int(late["quantity_units"].sum()),
                    "leakage_eur": leakage,
                    "status": status,
                }
            )
    return (
        pd.DataFrame(rows)
        .sort_values(["customer_id", "increase_date", "sku_id"])
        .reset_index(drop=True)
    )


def leakage_by_customer(findings: pd.DataFrame) -> pd.DataFrame:
    """Per customer and increase date: first new-price invoice, delay, leakage, open cases."""
    out = []
    for (customer_id, day), group in findings.groupby(["customer_id", "increase_date"], sort=True):
        dates = [d for d in group["first_new_price_date"] if d is not None and not pd.isna(d)]
        first = min(dates) if dates else None
        known = [v for v in group["leakage_eur"] if v is not None and not pd.isna(v)]
        out.append(
            {
                "customer_id": customer_id,
                "increase_date": day,
                "sku_count": len(group),
                "first_new_price_date": first,
                "delay_days": (first - day).days if first is not None else None,
                "late_sku_count": int((group["status"] == "late").sum()),
                "not_passed_through_count": int((group["status"] == "not_passed_through").sum()),
                "late_lines": int(group["late_lines"].sum()),
                "leakage_eur": sum(known, Decimal(0)),
            }
        )
    return pd.DataFrame(out)
