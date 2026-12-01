"""Alpenkorn Foods retailer sell-out (T08): weekly EPOS data with the retailers' own
article codes.

Only retailers (grocery, discount, drugstore channels) report sell-out. Each retailer
codes our SKUs with its own article number; ``map_retailer_sku`` links them back.

**Units.** Consumers buy what drives the retailer's orders: ``units_sold ~
Poisson(expected units)`` of the same customer x SKU x week as the sell-in demand, so
over time sell-out and sell-in agree, week by week they do not.

**Shelf price.** Regular shelf price = customer price (EUR) x retail markup of the
channel x (1 + VAT), rounded up to a price ending in 9 cents. A price promotion
lowers it by its depth (in cents); a display does not change it. A week without
sales has no average price (empty), and the sales value is zero.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

from cri.simulator.config import CUSTOMERS, RETAIL_MARKUP, SimulatorConfig

__all__ = ["MAP_COLUMNS", "SELL_OUT_COLUMNS", "generate_sell_out", "retailer_codes", "shelf_price"]

CENT = Decimal("0.01")
DIME = Decimal("0.1")
MAP_COLUMNS: tuple[str, ...] = ("customer_id", "retailer_sku_code", "sku_id")
SELL_OUT_COLUMNS: tuple[str, ...] = (
    "customer_id",
    "retailer_sku_code",
    "week_start",
    "units_sold",
    "sales_value_eur",
    "avg_shelf_price_eur",
    "promo_flag",
)


def shelf_price(customer_price_eur: Decimal, markup: float, vat_rate: Decimal) -> Decimal:
    """Regular consumer price incl. VAT, rounded up to the next price ending in .x9."""
    gross = customer_price_eur * Decimal(str(markup)) * (1 + vat_rate)
    return (gross + CENT).quantize(DIME, ROUND_CEILING) - CENT


def retailer_codes(assortment: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """``map_retailer_sku``: a unique 6-digit article number per retailer and SKU."""
    channel = {c.customer_id: c.channel for c in CUSTOMERS}
    names = {c.customer_id: c.customer_name for c in CUSTOMERS}
    rows = []
    for customer_id in sorted(set(assortment["customer_id"])):
        if channel[customer_id] not in RETAIL_MARKUP:
            continue
        skus = assortment.loc[assortment["customer_id"] == customer_id, "sku_id"].tolist()
        numbers = rng.choice(900_000, size=len(skus), replace=False) + 100_000
        prefix = names[customer_id][-1]  # "Retailer A" -> "A"
        rows.extend(
            {
                "customer_id": customer_id,
                "retailer_sku_code": f"{prefix}{number}",
                "sku_id": sku_id,
            }
            for sku_id, number in zip(skus, numbers.tolist(), strict=True)
        )
    return pd.DataFrame(rows, columns=list(MAP_COLUMNS), dtype=object)


def generate_sell_out(
    config: SimulatorConfig,
    demand: pd.DataFrame,
    mapping: pd.DataFrame,
    promos: pd.DataFrame | None,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Weekly sell-out rows for every mapped retailer x SKU x active week."""
    channel = {c.customer_id: c.channel for c in CUSTOMERS}
    code = {(r.customer_id, r.sku_id): r.retailer_sku_code for r in mapping.itertuples()}
    depth: dict[str, tuple[str, Decimal]] = {}
    if promos is not None:
        depth = {r.promo_id: (r.mechanic, r.depth_pct) for r in promos.itertuples(index=False)}
    vat = Decimal(config.vat_rate)
    rows = demand[demand["customer_id"].map(channel).isin(RETAIL_MARKUP)]
    rows = rows.sort_values(["customer_id", "sku_id", "week_start"])
    units = rng.poisson(rows["expected_units"].to_numpy(dtype=float))
    result = []
    for row, sold in zip(rows.itertuples(index=False), units.tolist(), strict=True):
        price = shelf_price(row.regular_price_eur, RETAIL_MARKUP[channel[row.customer_id]], vat)
        promoted = isinstance(row.promo_id, str)
        if promoted:
            mechanic, cut = depth[row.promo_id]
            if mechanic != "display":
                price = (price * (1 - cut)).quantize(CENT, ROUND_HALF_UP)
        result.append(
            {
                "customer_id": row.customer_id,
                "retailer_sku_code": code[(row.customer_id, row.sku_id)],
                "week_start": row.week_start,
                "units_sold": sold,
                "sales_value_eur": (price * sold).quantize(CENT),
                "avg_shelf_price_eur": price.quantize(Decimal("0.0001")) if sold else None,
                "promo_flag": promoted,
            }
        )
    return pd.DataFrame(result, columns=list(SELL_OUT_COLUMNS), dtype=object)
