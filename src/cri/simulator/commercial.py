"""Alpenkorn Foods commercial data (T07-T08): assortment, promotions, invoice lines,
credit notes and off-invoice terms.

**Demand.** For every customer, listed SKU and week the expected quantity is::

    base units x customer size x pack factor x pair noise
      x season(ISO week)
      x (effective list price / first list price) ** -price_elasticity
      x promo uplift

The promo uplift is ``1 + promo_uplift_per_depth x depth`` for price promotions
(``pct_off``, ``multibuy``) and ``display_uplift`` for a display without price cut.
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
   in cents, and the line references the promotion. A price promotion (depth > 0)
   carries no further on-invoice discount; a display keeps the regular discount.
5. ``gross = price x quantity``; ``on_invoice_discount = gross x pct`` (cents);
   ``net = gross - discount``.

**Credit notes** (ADR 0007/D) are returns of whole cases of an earlier invoice line,
at its price and discount rate, on the next working day 7-28 days later (never after
the period end or the SKU's delisting).

**Off-invoice terms** per customer and calendar year (clipped to the period): annual
bonus, payment discount and marketing support as a share of net invoice value
(credit notes included), a listing fee for each SKU listed during the period and a
display fee per display promotion.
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
    PROMO_PROFILES,
    TRADE_TERMS,
    SimulatorConfig,
)

__all__ = [
    "OFF_INVOICE_COLUMNS",
    "PROMO_COLUMNS",
    "SELL_IN_COLUMNS",
    "SellIn",
    "add_credit_notes",
    "draw_assortment",
    "generate_off_invoice",
    "generate_promos",
    "generate_sell_in",
    "price_periods",
]

CENT = Decimal("0.01")
PRICE_PLACES = Decimal("0.0001")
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
PROMO_COLUMNS: tuple[str, ...] = (
    "promo_id",
    "customer_id",
    "sku_id",
    "start_date",
    "end_date",
    "mechanic",
    "depth_pct",
    "funding_per_unit_eur",
)
OFF_INVOICE_COLUMNS: tuple[str, ...] = (
    "off_invoice_id",
    "customer_id",
    "term_type",
    "period_start",
    "period_end",
    "amount",
    "currency",
    "allocation_basis",
    "sku_id",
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


def _holidays(dims: dict[str, pd.DataFrame]) -> set[date]:
    cal = dims["dim_calendar"]
    return set(cal.loc[cal["is_public_holiday_at"].astype(bool), "date_key"])


def _working_days(dims: dict[str, pd.DataFrame]) -> list[date]:
    holidays = _holidays(dims)
    return sorted(
        d for d in dims["dim_calendar"]["date_key"] if d.weekday() < 5 and d not in holidays
    )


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


def _in_lifetime(product: pd.Series, first: date, last: date) -> bool:
    delist = product["delist_date"]
    return first >= product["launch_date"] and (delist is None or last <= delist)


# ----------------------------------------------------------------------------- assortment


def draw_assortment(
    config: SimulatorConfig, dims: dict[str, pd.DataFrame], rng: np.random.Generator
) -> pd.DataFrame:
    """Which SKUs each customer lists, with the pair's base demand per week."""
    products = dims["dim_product"].set_index("sku_id")
    sku_ids = list(products.index)
    demand_by_category = {d.category: d for d in CATEGORY_DEMAND}
    pack_index = {
        (category.category, pack.size_g): pos
        for category in CATEGORIES
        for pos, pack in enumerate(category.packs)
    }
    listed = rng.random((len(CUSTOMER_TERMS), len(sku_ids)))
    noise = rng.lognormal(0.0, config.demand_noise_sigma, (len(CUSTOMER_TERMS), len(sku_ids)))
    rows = []
    for ci, terms in enumerate(CUSTOMER_TERMS):
        for si, sku_id in enumerate(sku_ids):
            if listed[ci, si] >= terms.assortment_share:
                continue
            product = products.loc[sku_id]
            pack = pack_index[(product["category"], product["pack_size_g"])]
            rows.append(
                {
                    "customer_id": terms.customer_id,
                    "sku_id": sku_id,
                    "base_units": demand_by_category[product["category"]].base_units_per_week
                    * terms.size
                    * config.pack_velocity[pack]
                    * float(noise[ci, si]),
                }
            )
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- promotions


def generate_promos(
    config: SimulatorConfig,
    dims: dict[str, pd.DataFrame],
    assortment: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """One-week promotions (Monday-Sunday) per retailer and listed SKU.

    The number per pair is Poisson(``promos_per_sku_per_year`` x years); weeks are
    drawn at random inside the SKU's lifetime, at least ``promo_min_gap_weeks`` apart.
    ``funding_per_unit_eur`` = depth x list price on the first promotion day.
    """
    products = dims["dim_product"].set_index("sku_id")
    prices = dims["dim_price_list"]
    years = config.weeks / 52
    rows = []
    for profile in PROMO_PROFILES:
        weights = np.array([m[2] for m in profile.mechanics])
        weights = weights / weights.sum()
        skus = assortment.loc[assortment["customer_id"] == profile.customer_id, "sku_id"]
        for sku_id in skus:
            product = products.loc[sku_id]
            candidates = [
                week
                for week in range(1, config.weeks + 1)
                if _in_lifetime(
                    product, config.week_start(week), config.week_start(week) + timedelta(days=6)
                )
            ]
            wanted = int(rng.poisson(profile.promos_per_sku_per_year * years))
            chosen: list[int] = []
            for week in rng.permutation(candidates).tolist():
                if len(chosen) >= wanted:
                    break
                if all(abs(week - other) >= config.promo_min_gap_weeks for other in chosen):
                    chosen.append(week)
            sku_prices = prices[prices["sku_id"] == sku_id]
            for week in sorted(chosen):
                mechanic, depth, _ = profile.mechanics[int(rng.choice(len(weights), p=weights))]
                start = config.week_start(week)
                list_price = sku_prices.loc[
                    (sku_prices["valid_from"] <= start)
                    & (sku_prices["valid_to"].isna() | (sku_prices["valid_to"] >= start)),
                    "list_price_eur",
                ].item()
                rows.append(
                    {
                        "customer_id": profile.customer_id,
                        "sku_id": sku_id,
                        "start_date": start,
                        "end_date": start + timedelta(days=6),
                        "mechanic": mechanic,
                        "depth_pct": Decimal(depth).quantize(PRICE_PLACES),
                        "funding_per_unit_eur": (list_price * Decimal(depth)).quantize(
                            PRICE_PLACES, ROUND_HALF_UP
                        ),
                    }
                )
    promos = pd.DataFrame(rows, columns=list(PROMO_COLUMNS[1:]), dtype=object)
    promos = promos.sort_values(["start_date", "customer_id", "sku_id"]).reset_index(drop=True)
    promos.insert(0, "promo_id", [f"PR-{n:05d}" for n in range(1, len(promos) + 1)])
    return promos


def _promo_index(
    promos: pd.DataFrame | None,
) -> dict[tuple[str, str], list[tuple[date, date, str, str, Decimal]]]:
    index: dict[tuple[str, str], list[tuple[date, date, str, str, Decimal]]] = {}
    if promos is not None:
        for row in promos.itertuples(index=False):
            index.setdefault((row.customer_id, row.sku_id), []).append(
                (row.start_date, row.end_date, row.promo_id, row.mechanic, row.depth_pct)
            )
    return index


# ----------------------------------------------------------------------------- invoices


def generate_sell_in(
    config: SimulatorConfig,
    dims: dict[str, pd.DataFrame],
    assortment: pd.DataFrame,
    rng: np.random.Generator,
    promos: pd.DataFrame | None = None,
) -> SellIn:
    """Simulate weekly orders of the listed SKUs and turn them into invoice lines."""
    products = dims["dim_product"].set_index("sku_id")
    customers = {spec.customer_id: spec for spec in CUSTOMERS}
    terms_by_customer = {t.customer_id: t for t in CUSTOMER_TERMS}
    demand_by_category = {d.category: d for d in CATEGORY_DEMAND}
    holidays = _holidays(dims)
    fx = {
        (row.currency, row.month): row.eur_per_unit
        for row in dims["dim_fx_rate"].itertuples(index=False)
    }
    first_price = (
        dims["dim_price_list"].sort_values("valid_from").groupby("sku_id")["list_price_eur"].first()
    )
    promo_index = _promo_index(promos)
    steps_cache: dict[int, dict[str, list[tuple[date, Decimal]]]] = {}

    rows = []
    for pair in assortment.itertuples(index=False):
        terms = terms_by_customer[pair.customer_id]
        customer = customers[pair.customer_id]
        delay = terms.pass_through_delay_weeks
        if delay not in steps_cache:
            steps_cache[delay] = price_periods(dims["dim_price_list"], delay)
        steps = steps_cache[delay][pair.sku_id]
        product = products.loc[pair.sku_id]
        category = demand_by_category[product["category"]]
        discount = Decimal(terms.price_discount_pct)
        for week in range(1, config.weeks + 1):
            day = _order_date(config.week_start(week), terms.order_weekday, holidays)
            if not _in_lifetime(product, day, day):
                continue
            step = _step_at(steps, day)
            if step is None:  # pragma: no cover - the lifetime check guards this
                raise ValueError(f"No list price for {pair.sku_id} on {day}")
            effective_from, list_price = step
            regular_eur = _cents(list_price * (1 - discount))
            price = regular_eur
            if customer.invoice_currency != "EUR":
                set_month = max(effective_from, config.start_date).replace(day=1)
                rate = fx.get((customer.invoice_currency, set_month))
                if rate is None:
                    raise ValueError(f"No {customer.invoice_currency} rate for {set_month}")
                price = _cents(price / rate)
            promo = None
            for start, end, promo_id, mechanic, depth in promo_index.get(
                (pair.customer_id, pair.sku_id), []
            ):
                if start <= day <= end:
                    promo = (promo_id, mechanic, depth)
            uplift = 1.0
            discount_pct = Decimal(terms.on_invoice_discount_pct)
            if promo is not None:
                _, mechanic, depth = promo
                if depth > 0:
                    price = _cents(price * (1 - depth))
                    discount_pct = Decimal(0)
                uplift = (
                    config.display_uplift
                    if mechanic == "display"
                    else 1 + config.promo_uplift_per_depth * float(depth)
                )
            iso_week = day.isocalendar().week
            season = 1 + category.season_amplitude * math.cos(
                2 * math.pi * (iso_week - category.season_peak_week) / 52
            )
            price_effect = float(list_price / first_price[pair.sku_id]) ** -config.price_elasticity
            rows.append(
                {
                    "customer_id": pair.customer_id,
                    "sku_id": pair.sku_id,
                    "week_start": config.week_start(week),
                    "order_date": day,
                    "currency": customer.invoice_currency,
                    "effective_list_price_eur": list_price,
                    "regular_price_eur": regular_eur,
                    "invoice_unit_price": price,
                    "promo_id": promo[0] if promo else None,
                    "on_invoice_discount_pct": discount_pct,
                    "case_size": category.case_size,
                    "expected_units": pair.base_units * season * price_effect * uplift,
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
                "invoice_unit_price": row.invoice_unit_price.quantize(PRICE_PLACES),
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
        assortment=assortment,
    )


# ----------------------------------------------------------------------------- credit notes


def add_credit_notes(
    config: SimulatorConfig,
    dims: dict[str, pd.DataFrame],
    lines: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Append regular credit notes (returns of whole cases) to the invoice lines."""
    case = {d.category: d.case_size for d in CATEGORY_DEMAND}
    case_by_sku = dims["dim_product"].set_index("sku_id")["category"].map(case)
    on_invoice = {t.customer_id: Decimal(t.on_invoice_discount_pct) for t in CUSTOMER_TERMS}
    working = _working_days(dims)
    delist_by_sku = dims["dim_product"].set_index("sku_id")["delist_date"].to_dict()
    selected = lines[rng.random(len(lines)) < config.credit_note_rate]
    low, high = config.credit_note_delay_days
    delays = rng.integers(low, high + 1, size=len(selected)).tolist()
    returned = rng.random(len(selected)).tolist()
    credits = []
    for row, delay, share in zip(selected.itertuples(index=False), delays, returned, strict=True):
        size = int(case_by_sku[row.sku_id])
        returned_cases = 1 + int(share * (row.quantity_units // size))  # 1..all cases
        returned_cases = min(returned_cases, row.quantity_units // size)
        target = row.invoice_date + timedelta(days=delay)
        day = next((d for d in working if d >= target), None)
        delist = delist_by_sku[row.sku_id]
        if day is None or (delist is not None and day > delist):
            continue  # after the period or after delisting: no credit note
        quantity = -returned_cases * size
        gross = _cents(row.invoice_unit_price * quantity)
        rate = Decimal(0) if row.on_invoice_discount == 0 else on_invoice[row.customer_id]
        discount = -_cents(-gross * rate)
        credits.append(
            {
                "reference_invoice_line_id": row.invoice_line_id,
                "invoice_date": day,
                "customer_id": row.customer_id,
                "sku_id": row.sku_id,
                "quantity_units": quantity,
                "invoice_unit_price": row.invoice_unit_price,
                "gross_amount": gross,
                "on_invoice_discount": discount,
                "net_invoice_amount": gross - discount,
                "currency": row.currency,
            }
        )
    if not credits:
        return lines
    frame = pd.DataFrame(credits, dtype=object)
    frame = frame.sort_values(["invoice_date", "customer_id", "reference_invoice_line_id"])
    frame = frame.reset_index(drop=True)
    first_id = int(lines["invoice_line_id"].max()) + 1
    frame["invoice_line_id"] = range(first_id, first_id + len(frame))
    frame["invoice_id"] = [f"CN-{config.first_credit_note_number + n}" for n in range(len(frame))]
    frame["document_type"] = "credit_note"
    frame["promo_id"] = None
    combined = pd.concat([lines, frame[list(SELL_IN_COLUMNS)]], ignore_index=True)
    return combined.astype(object)


# ----------------------------------------------------------------------------- off-invoice


def year_periods(config: SimulatorConfig) -> list[tuple[date, date]]:
    """Calendar years clipped to the simulation period (the yearly terms periods)."""
    periods = []
    for year in range(config.start_date.year, config.end_date.year + 1):
        periods.append(
            (max(date(year, 1, 1), config.start_date), min(date(year, 12, 31), config.end_date))
        )
    return periods


def generate_off_invoice(
    config: SimulatorConfig,
    dims: dict[str, pd.DataFrame],
    lines: pd.DataFrame,
    assortment: pd.DataFrame,
    promos: pd.DataFrame | None,
) -> pd.DataFrame:
    """Yearly terms, listing fees and display fees. Amounts are in the customer's
    currency and positive (a cost for the manufacturer)."""
    currency = {c.customer_id: c.invoice_currency for c in CUSTOMERS}
    products = dims["dim_product"].set_index("sku_id")
    rows = []
    for terms in TRADE_TERMS:
        customer_lines = lines[lines["customer_id"] == terms.customer_id]
        for start, end in year_periods(config):
            in_period = customer_lines[
                (customer_lines["invoice_date"] >= start) & (customer_lines["invoice_date"] <= end)
            ]
            net = sum(in_period["net_invoice_amount"], Decimal(0))
            for term_type, pct in (
                ("annual_bonus", terms.annual_bonus_pct),
                ("payment_discount", terms.payment_discount_pct),
                ("marketing_support", terms.marketing_support_pct),
            ):
                if Decimal(pct) == 0:
                    continue
                rows.append(
                    {
                        "customer_id": terms.customer_id,
                        "term_type": term_type,
                        "period_start": start,
                        "period_end": end,
                        "amount": _cents(net * Decimal(pct)),
                        "currency": currency[terms.customer_id],
                        "allocation_basis": "net_invoice",
                        "sku_id": None,
                    }
                )
        if Decimal(terms.listing_fee) > 0:
            listed = assortment.loc[assortment["customer_id"] == terms.customer_id, "sku_id"]
            for sku_id in listed:
                launch = products.loc[sku_id, "launch_date"]
                if launch >= config.start_date:
                    rows.append(
                        {
                            "customer_id": terms.customer_id,
                            "term_type": "listing_fee",
                            "period_start": launch,
                            "period_end": launch + timedelta(days=6),
                            "amount": Decimal(terms.listing_fee),
                            "currency": currency[terms.customer_id],
                            "allocation_basis": "sku_specific",
                            "sku_id": sku_id,
                        }
                    )
    if promos is not None:
        for promo in promos[promos["mechanic"] == "display"].itertuples(index=False):
            rows.append(
                {
                    "customer_id": promo.customer_id,
                    "term_type": "marketing_support",
                    "period_start": promo.start_date,
                    "period_end": promo.end_date,
                    "amount": Decimal(config.display_fee),
                    "currency": currency[promo.customer_id],
                    "allocation_basis": "sku_specific",
                    "sku_id": promo.sku_id,
                }
            )
    frame = pd.DataFrame(rows, columns=list(OFF_INVOICE_COLUMNS[1:]), dtype=object)
    frame = frame.sort_values(
        ["period_start", "customer_id", "term_type", "sku_id"], kind="stable", na_position="first"
    ).reset_index(drop=True)
    frame.insert(0, "off_invoice_id", [f"OI-{n:05d}" for n in range(1, len(frame) + 1)])
    return frame
