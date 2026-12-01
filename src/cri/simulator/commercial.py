"""Alpenkorn Foods sell-in (T07): weekly demand model and invoice lines.

**Demand.** For every customer, listed SKU and week the expected quantity is::

    base units x customer size x pack factor x pair noise
      x season(ISO week)
      x (effective list price / first list price) ** -price_elasticity
      x (1 + promo_uplift_per_depth x promo depth)

Orders are whole cases: ``cases ~ Poisson(expected / case size)``, so the expected
number of units is exactly the formula above. A week with zero cases has no line.

**Invoice price** (ADR 0007/A: the invoice carries its own price, never the list):

1. *Effective list price.* A list price change takes effect for a customer
   ``pass_through_delay_weeks`` later (late pass-through). Until then the previous
   list price is invoiced, although the official list price has already changed.
   A SKU's first price (launch) applies immediately.
2. *Customer price* = effective list price x (1 - ``price_discount_pct``), in cents.
3. *Currency.* CHF customers pay a CHF price fixed when the customer price takes
   effect: customer price / EUR-per-CHF rate of that month (from the simulation
   start at the earliest), in cents. Its EUR value then moves with the exchange rate.
4. *Promotion.* On a promoted line the price is the customer price x (1 - depth),
   in cents, the promotion is referenced and no further on-invoice discount applies.
5. ``gross = price x quantity``; ``on_invoice_discount = gross x pct`` (cents);
   ``net = gross - discount``.

Credit notes, the promotion calendar and the off-invoice terms follow in T08.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

from cri.simulator.config import (
    CATEGORIES,
    CATEGORY_DEMAND,
    CUSTOMER_TERMS,
    CUSTOMERS,
    SimulatorConfig,
)

__all__ = ["SELL_IN_COLUMNS", "SellIn", "generate_sell_in", "price_periods"]

CENT = Decimal("0.01")
SELL_IN_COLUMNS: tuple[str, ...] = (
    "invoice_line_id",
    "invoice_id",
    "document_type",
    "reference_invoice_line_id",
    "invoice_date",
    "customer_id",
    "sku_id",
    "quantity_units",
    "invoice_unit_price",
    "gross_amount",
    "on_invoice_discount",
    "net_invoice_amount",
    "currency",
    "promo_id",
)


@dataclass(frozen=True)
class SellIn:
    """Result of the sell-in simulation.

    ``lines`` is ``fact_sell_in`` (raw business columns). ``demand`` has one row per
    customer x listed SKU x active week with the expected and the ordered units and
    the prices used: it is the ground truth the tests and ``truths.json`` check.
    """

    lines: pd.DataFrame
    demand: pd.DataFrame
    assortment: pd.DataFrame


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def price_periods(prices: pd.DataFrame, delay_weeks: int) -> dict[str, list[tuple[date, Decimal]]]:
    """List price steps per SKU as one customer experiences them.

    Returns (effective from, list price) sorted by date. Every change after the first
    price is shifted by ``delay_weeks`` (late pass-through).
    """
    result: dict[str, list[tuple[date, Decimal]]] = {}
    for row in prices.sort_values(["sku_id", "valid_from"]).itertuples(index=False):
        steps = result.setdefault(row.sku_id, [])
        shift = timedelta(weeks=delay_weeks) if steps else timedelta(0)
        steps.append((row.valid_from + shift, row.list_price_eur))
    return result


def _step_at(steps: list[tuple[date, Decimal]], day: date) -> tuple[date, Decimal] | None:
    """The step in force on ``day``, or None before the first one."""
    current = None
    for step in steps:
        if step[0] <= day:
            current = step
    return current


def _order_date(week_start: date, weekday: int, holidays: set[date]) -> date:
    """Order day of the week. A public holiday moves it to the next working day of the
    same week (Monday-Friday), or, if there is none, to the previous one."""
    working = [
        week_start + timedelta(days=n)
        for n in range(5)
        if week_start + timedelta(days=n) not in holidays
    ]
    later = [day for day in working if day.weekday() >= weekday]
    if later:
        return later[0]
    if working:
        return working[-1]
    raise ValueError(f"No working day in the week of {week_start}")  # pragma: no cover


def _active_promo(
    promos: dict[tuple[str, str], list[tuple[date, date, str, Decimal]]],
    customer_id: str,
    sku_id: str,
    day: date,
) -> tuple[str, Decimal] | None:
    for start, end, promo_id, depth in promos.get((customer_id, sku_id), []):
        if start <= day <= end:
            return promo_id, depth
    return None


def generate_sell_in(
    config: SimulatorConfig,
    dims: dict[str, pd.DataFrame],
    rng: np.random.Generator,
    promos: pd.DataFrame | None = None,
) -> SellIn:
    """Simulate weekly orders and turn them into invoice lines.

    ``promos`` has the ``fact_promo`` columns (dates as ``date``, depth as Decimal);
    without it no line is promoted.
    """
    products = dims["dim_product"].set_index("sku_id")
    sku_ids = list(products.index)
    customers = {spec.customer_id: spec for spec in CUSTOMERS}
    demand_by_category = {d.category: d for d in CATEGORY_DEMAND}
    pack_index = {
        (category.category, pack.size_g): pos
        for category in CATEGORIES
        for pos, pack in enumerate(category.packs)
    }
    cal = dims["dim_calendar"]
    holidays = set(cal.loc[cal["is_public_holiday_at"].astype(bool), "date_key"])
    fx = {
        (row.currency, row.month): row.eur_per_unit
        for row in dims["dim_fx_rate"].itertuples(index=False)
    }
    first_price = (
        dims["dim_price_list"].sort_values("valid_from").groupby("sku_id")["list_price_eur"].first()
    )
    promo_index: dict[tuple[str, str], list[tuple[date, date, str, Decimal]]] = {}
    if promos is not None:
        for row in promos.itertuples(index=False):
            promo_index.setdefault((row.customer_id, row.sku_id), []).append(
                (row.start_date, row.end_date, row.promo_id, row.depth_pct)
            )

    # Draws in fixed order: assortment, then pair noise, for every customer x SKU.
    listed = rng.random((len(CUSTOMER_TERMS), len(sku_ids)))
    noise = rng.lognormal(0.0, config.demand_noise_sigma, (len(CUSTOMER_TERMS), len(sku_ids)))

    assortment, rows = [], []
    for ci, terms in enumerate(CUSTOMER_TERMS):
        customer = customers[terms.customer_id]
        steps_by_sku = price_periods(dims["dim_price_list"], terms.pass_through_delay_weeks)
        discount = Decimal(terms.price_discount_pct)
        for si, sku_id in enumerate(sku_ids):
            if listed[ci, si] >= terms.assortment_share:
                continue
            assortment.append({"customer_id": terms.customer_id, "sku_id": sku_id})
            product = products.loc[sku_id]
            category = demand_by_category[product["category"]]
            base = (
                category.base_units_per_week
                * terms.size
                * config.pack_velocity[pack_index[(product["category"], product["pack_size_g"])]]
                * float(noise[ci, si])
            )
            for week in range(1, config.weeks + 1):
                day = _order_date(config.week_start(week), terms.order_weekday, holidays)
                if day < product["launch_date"] or (
                    product["delist_date"] is not None and day > product["delist_date"]
                ):
                    continue
                step = _step_at(steps_by_sku[sku_id], day)
                if step is None:  # pragma: no cover - launch date guards this
                    raise ValueError(f"No list price for {sku_id} on {day}")
                effective_from, list_price = step
                price = _cents(list_price * (1 - discount))
                if customer.invoice_currency != "EUR":
                    set_month = max(effective_from, config.start_date).replace(day=1)
                    rate = fx.get((customer.invoice_currency, set_month))
                    if rate is None:
                        raise ValueError(f"No {customer.invoice_currency} rate for {set_month}")
                    price = _cents(price / rate)
                promo = _active_promo(promo_index, terms.customer_id, sku_id, day)
                uplift = 1.0
                if promo is not None:
                    price = _cents(price * (1 - promo[1]))
                    uplift = 1 + config.promo_uplift_per_depth * float(promo[1])
                iso_week = day.isocalendar().week
                season = 1 + category.season_amplitude * math.cos(
                    2 * math.pi * (iso_week - category.season_peak_week) / 52
                )
                price_effect = float(list_price / first_price[sku_id]) ** -config.price_elasticity
                rows.append(
                    {
                        "customer_id": terms.customer_id,
                        "sku_id": sku_id,
                        "week_start": config.week_start(week),
                        "order_date": day,
                        "currency": customer.invoice_currency,
                        "effective_list_price_eur": list_price,
                        "invoice_unit_price": price,
                        "promo_id": promo[0] if promo else None,
                        "on_invoice_discount_pct": (
                            Decimal(0) if promo else Decimal(terms.on_invoice_discount_pct)
                        ),
                        "case_size": category.case_size,
                        "expected_units": base * season * price_effect * uplift,
                    }
                )

    demand = pd.DataFrame(rows, dtype=object)
    demand["expected_units"] = demand["expected_units"].astype(float)
    cases = rng.poisson(
        demand["expected_units"].to_numpy() / demand["case_size"].to_numpy(dtype=float)
    )
    demand["units"] = cases * demand["case_size"].to_numpy(dtype=int)

    ordered = demand[demand["units"] > 0].sort_values(["order_date", "customer_id", "sku_id"])
    lines = []
    invoice_numbers: dict[tuple[date, str], str] = {}
    for line_id, row in enumerate(ordered.itertuples(index=False), start=1):
        key = (row.order_date, row.customer_id)
        if key not in invoice_numbers:
            invoice_numbers[key] = f"INV-{config.first_invoice_number + len(invoice_numbers)}"
        quantity = int(row.units)
        gross = _cents(row.invoice_unit_price * quantity)
        discount = _cents(gross * row.on_invoice_discount_pct)
        lines.append(
            {
                "invoice_line_id": line_id,
                "invoice_id": invoice_numbers[key],
                "document_type": "invoice",
                "reference_invoice_line_id": None,
                "invoice_date": row.order_date,
                "customer_id": row.customer_id,
                "sku_id": row.sku_id,
                "quantity_units": quantity,
                "invoice_unit_price": row.invoice_unit_price.quantize(Decimal("0.0001")),
                "gross_amount": gross,
                "on_invoice_discount": discount,
                "net_invoice_amount": gross - discount,
                "currency": row.currency,
                "promo_id": None if pd.isna(row.promo_id) else row.promo_id,
            }
        )
    return SellIn(
        lines=pd.DataFrame(lines, columns=list(SELL_IN_COLUMNS), dtype=object),
        demand=demand.drop(columns=["case_size"]),
        assortment=pd.DataFrame(assortment),
    )
