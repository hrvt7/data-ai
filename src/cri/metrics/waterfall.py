"""Price waterfall and customer profitability (Phase 1, W03): the first Metric Library
calculations. Everything is computed here in Python/DuckDB; the frontend only shows it.

Grain: **customer × SKU × month**, in EUR, from the core layer (invoices and credit
notes together, so returns reduce every step). Steps per row:

    list_revenue_eur       = Σ list_price_eur × quantity_units
  − price_deviation_eur    = list_revenue_eur − gross_amount_eur
                             (promotion, customer price, late pass-through, exchange rate);
                             promo_deviation_eur is the part on promoted lines
  = gross_amount_eur       = Σ gross_amount_eur
  − on_invoice_discount_eur
  = net_invoice_eur        = Σ net_invoice_amount_eur
  − off_invoice_eur        = off-invoice terms allocated to the row (see below)
  = net_net_eur
  − cogs_eur               = Σ quantity_units × COGS per unit on the invoice date
  = contribution_eur

**Off-invoice allocation.** Each term (in EUR, ``amount_eur``) is spread over the
customer's rows whose invoice dates fall inside the term's period, in proportion to
``net_invoice`` (net invoice EUR) or ``units`` (quantity); a ``sku_specific`` term only
over that SKU's rows, by net invoice EUR. Shares are rounded to cents once, and the
rounding remainder goes to the row with the largest share, so the allocated cents add
up exactly to the term. A term with nothing to allocate to (no sales in its period)
is reported in :func:`unallocated_off_invoice`, never dropped.

Money is summed as DECIMAL in DuckDB and allocated with Python ``Decimal``; rounding
happens once, at the allocation (CLAUDE.md 4.3).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

__all__ = [
    "MEASURES",
    "customer_profitability",
    "price_waterfall",
    "split_amount",
    "unallocated_off_invoice",
]

CENT = Decimal("0.01")
MEASURES: tuple[str, ...] = (
    "units",
    "list_revenue_eur",
    "price_deviation_eur",
    "promo_deviation_eur",
    "gross_amount_eur",
    "on_invoice_discount_eur",
    "net_invoice_eur",
    "off_invoice_eur",
    "net_net_eur",
    "cogs_eur",
    "contribution_eur",
)

_LINES = """
SELECT
    s.customer_id,
    s.sku_id,
    strftime(s.invoice_date, '%Y-%m') AS month,
    sum(s.quantity_units) AS units,
    sum(s.list_price_eur * s.quantity_units) AS list_revenue_eur,
    sum(s.list_price_eur * s.quantity_units) - sum(s.gross_amount_eur) AS price_deviation_eur,
    coalesce(sum(s.list_price_eur * s.quantity_units - s.gross_amount_eur)
        FILTER (WHERE s.promo_id IS NOT NULL), 0) AS promo_deviation_eur,
    sum(s.gross_amount_eur) AS gross_amount_eur,
    sum(s.on_invoice_discount_eur) AS on_invoice_discount_eur,
    sum(s.net_invoice_amount_eur) AS net_invoice_eur,
    sum(s.quantity_units * c.cogs_per_unit_eur) AS cogs_eur,
    count(*) FILTER (WHERE c.sku_id IS NULL) AS missing_cogs
FROM core.fact_sell_in AS s
LEFT JOIN core.fact_cogs AS c
    ON c.sku_id = s.sku_id
    AND s.invoice_date BETWEEN c.valid_from AND coalesce(c.valid_to, DATE '9999-12-31')
GROUP BY ALL
"""

_ALLOCATION_BASE = """
SELECT
    s.customer_id, s.sku_id, strftime(s.invoice_date, '%Y-%m') AS month,
    s.invoice_date, s.quantity_units, s.net_invoice_amount_eur
FROM core.fact_sell_in AS s
"""


def split_amount(amount: Decimal, weights: dict[tuple, Decimal]) -> dict[tuple, Decimal]:
    """Split ``amount`` in proportion to positive ``weights``, in cents, exactly.

    Each share is rounded half up to cents; the remainder goes to the largest weight
    (ties: the largest key), so the shares always add up to ``amount``.
    """
    positive = {k: w for k, w in weights.items() if w > 0}
    total = sum(positive.values(), Decimal(0))
    if total <= 0:
        raise ValueError("Nothing to split over: no positive weight.")
    shares = {k: (amount * w / total).quantize(CENT, ROUND_HALF_UP) for k, w in positive.items()}
    largest = max(positive.items(), key=lambda kv: (kv[1], kv[0]))[0]
    shares[largest] += amount - sum(shares.values(), Decimal(0))
    return shares


def _allocate(con: duckdb.DuckDBPyConnection) -> tuple[dict[tuple, Decimal], list[dict]]:
    """Allocated off-invoice EUR per (customer, sku, month) and the unallocated terms."""
    terms = con.execute(
        """
        SELECT off_invoice_id, customer_id, term_type, period_start, period_end,
               amount_eur, allocation_basis, sku_id
        FROM core.fact_off_invoice ORDER BY off_invoice_id
        """
    ).fetchall()
    base = con.execute(_ALLOCATION_BASE).df()
    allocated: dict[tuple, Decimal] = {}
    unallocated = []
    for term_id, customer, term_type, start, end, amount, basis, sku in terms:
        amount = Decimal(amount)
        rows = base[
            (base["customer_id"] == customer)
            & (base["invoice_date"].dt.date >= start)
            & (base["invoice_date"].dt.date <= end)
        ]
        if basis == "sku_specific":
            rows = rows[rows["sku_id"] == sku]
        weight_column = "quantity_units" if basis == "units" else "net_invoice_amount_eur"
        weights = (
            rows.groupby(["customer_id", "sku_id", "month"])[weight_column]
            .sum()
            .map(lambda v: Decimal(str(v)))
        )
        weights = weights[weights > 0]
        if amount == 0:
            continue
        if weights.empty:
            unallocated.append(
                {
                    "off_invoice_id": term_id,
                    "customer_id": customer,
                    "term_type": term_type,
                    "amount_eur": amount,
                    "reason": "Nincs pozitív árbevétel a feltétel időszakában.",
                }
            )
            continue
        shares = split_amount(amount, weights.to_dict())
        for key, share in shares.items():
            allocated[key] = allocated.get(key, Decimal(0)) + share
    return allocated, unallocated


def price_waterfall(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """The waterfall at customer × SKU × month grain (money as ``Decimal``).

    Raises ``ValueError`` if an invoice line has no COGS: missing data is never filled
    (CLAUDE.md 4.6); the quality check should have stopped such data before core.
    """
    lines = con.execute(_LINES).df()
    if (lines["missing_cogs"] > 0).any():
        raise ValueError("Invoice lines without COGS: the waterfall cannot be calculated.")
    lines = lines.drop(columns="missing_cogs")
    allocated, _ = _allocate(con)
    money = [
        m
        for m in MEASURES
        if m.endswith("_eur") and m not in ("off_invoice_eur", "net_net_eur", "contribution_eur")
    ]
    for column in money:
        lines[column] = lines[column].map(lambda v: Decimal(str(v)).quantize(CENT))
    lines["units"] = lines["units"].astype("int64")
    keys = list(zip(lines["customer_id"], lines["sku_id"], lines["month"], strict=True))
    lines["off_invoice_eur"] = [allocated.get(k, Decimal(0)).quantize(CENT) for k in keys]
    lines["net_net_eur"] = lines["net_invoice_eur"] - lines["off_invoice_eur"]
    lines["contribution_eur"] = lines["net_net_eur"] - lines["cogs_eur"]
    return (
        lines[["customer_id", "sku_id", "month", *MEASURES]]
        .sort_values(["customer_id", "sku_id", "month"])
        .reset_index(drop=True)
    )


def unallocated_off_invoice(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Off-invoice terms that could not be allocated (no sales in their period)."""
    return pd.DataFrame(
        _allocate(con)[1],
        columns=["off_invoice_id", "customer_id", "term_type", "amount_eur", "reason"],
    )


def customer_profitability(
    waterfall: pd.DataFrame, by: tuple[str, ...] = ("customer_id",)
) -> pd.DataFrame:
    """Waterfall summed by ``by`` (e.g. customer, or customer and month) with ratios:
    net price per unit, discount rate (price deviation + on-invoice discount, as a share
    of list revenue) and contribution margin (contribution / net invoice)."""
    columns = list(by)
    summed = waterfall.groupby(columns, sort=True)[list(MEASURES)].sum().reset_index()

    def ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
        return pd.Series(
            [
                (Decimal(n) / Decimal(d)).quantize(Decimal("0.0001"), ROUND_HALF_UP) if d else None
                for n, d in zip(numerator, denominator, strict=True)
            ],
            index=numerator.index,
            dtype=object,
        )

    summed["net_price_per_unit_eur"] = ratio(summed["net_invoice_eur"], summed["units"])
    summed["discount_rate"] = ratio(
        summed["price_deviation_eur"] + summed["on_invoice_discount_eur"],
        summed["list_revenue_eur"],
    )
    summed["contribution_margin"] = ratio(summed["contribution_eur"], summed["net_invoice_eur"])
    return summed
