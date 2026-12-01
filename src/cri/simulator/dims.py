"""Alpenkorn Foods dimensions (T06): calendar, products, customers, list prices,
exchange rates and COGS.

Values are Python objects (``date``, ``Decimal``, ``int``, ``str``, ``None``) so that
money never passes through float once it is rounded. :mod:`cri.simulator.output`
turns them into the text files a client would deliver.

Random draws happen in a fixed order from one generator, always for every SKU (even
when a draw is not used), so changing one parameter does not shift unrelated values.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

from cri.simulator.config import CATEGORIES, CUSTOMERS, SimulatorConfig

__all__ = [
    "DIMENSION_TABLES",
    "austrian_public_holidays",
    "build_calendar",
    "easter_sunday",
    "generate_dimensions",
]

DIMENSION_TABLES: tuple[str, ...] = (
    "dim_calendar",
    "dim_product",
    "dim_customer",
    "dim_price_list",
    "dim_fx_rate",
    "fact_cogs",
)
CENT = Decimal("0.01")
PRICE_PLACES = Decimal("0.0001")  # DECIMAL(18,4)
FX_PLACES = Decimal("0.000001")  # DECIMAL(18,6)
MIN_LIST_PRICE = Decimal("0.10")
ONE_DAY = timedelta(days=1)


def _round(value: float | Decimal, places: Decimal) -> Decimal:
    """Round half up to the given places; floats go through their shortest repr."""
    return Decimal(str(value)).quantize(places, ROUND_HALF_UP)


# ----------------------------------------------------------------------------- calendar


def easter_sunday(year: int) -> date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm, Meeus/Jones/Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day + 1)


def austrian_public_holidays(year: int) -> frozenset[date]:
    """The 13 nationwide statutory public holidays in Austria."""
    easter = easter_sunday(year)
    fixed = [(1, 1), (1, 6), (5, 1), (8, 15), (10, 26), (11, 1), (12, 8), (12, 25), (12, 26)]
    movable = [1, 39, 50, 60]  # Easter Monday, Ascension, Whit Monday, Corpus Christi
    return frozenset(
        [date(year, m, d) for m, d in fixed] + [easter + timedelta(days=n) for n in movable]
    )


def _calendar(config: SimulatorConfig) -> pd.DataFrame:
    """One row per day of the simulation period."""
    return build_calendar(config.start_date, config.end_date)


def build_calendar(first: date, last: date) -> pd.DataFrame:
    """``dim_calendar`` rows for every day from ``first`` to ``last`` (Austrian holidays)."""
    holidays: set[date] = set()
    for year in range(first.year, last.year + 1):
        holidays |= austrian_public_holidays(year)
    rows = []
    day = first
    while day <= last:
        iso = day.isocalendar()
        rows.append(
            {
                "date_key": day,
                "iso_year": iso.year,
                "iso_week": iso.week,
                "week_start": day - timedelta(days=day.weekday()),
                "month": day.month,
                "quarter": (day.month - 1) // 3 + 1,
                "year": day.year,
                "is_public_holiday_at": day in holidays,
            }
        )
        day += ONE_DAY
    return pd.DataFrame(rows, dtype=object)


# ----------------------------------------------------------------------------- products


def _ean13(index: int) -> str:
    """Valid EAN-13 in the restricted-circulation range 200..., so it is never real."""
    body = f"200{index:09d}"
    total = sum(int(ch) * (3 if pos % 2 else 1) for pos, ch in enumerate(body))
    return body + str((10 - total % 10) % 10)


def _periods(
    start: date, end: date | None, values: list[tuple[date, Decimal]]
) -> list[tuple[date, date | None, Decimal]]:
    """Consecutive, non-overlapping validity periods from ``start`` to ``end``.

    ``values`` is a list of (effective date, value) sorted by date; the first value is
    valid from ``start``. A change on or before ``start`` or after ``end`` is ignored.
    """
    effective = [(start, values[0][1])]
    for when, value in values[1:]:
        if when <= start or (end is not None and when > end):
            continue
        if when > effective[-1][0]:
            effective.append((when, value))
        else:  # same effective date: the later value wins
            effective[-1] = (when, value)
    result = []
    for pos, (valid_from, value) in enumerate(effective):
        valid_to = effective[pos + 1][0] - ONE_DAY if pos + 1 < len(effective) else end
        result.append((valid_from, valid_to, value))
    return result


def generate_dimensions(
    config: SimulatorConfig, rng: np.random.Generator | None = None
) -> dict[str, pd.DataFrame]:
    """Generate all dimension tables of one run, keyed by table name.

    ``rng`` is the run's single generator; when omitted, a fresh one is created from
    the seed (the dimensions are always drawn first, so the result is the same).
    """
    rng = config.rng() if rng is None else rng
    specs = [
        (category, segment, pack)
        for category in CATEGORIES
        for segment in category.segments
        for pack in category.packs
    ]
    n = len(specs)

    # Fixed draw order: every draw is made for every SKU.
    order = rng.permutation(n)
    late = set(order[: config.late_launch_skus].tolist())
    delisted = set(
        order[config.late_launch_skus : config.late_launch_skus + config.delisted_skus].tolist()
    )
    launch_span = (config.start_date - config.first_launch).days
    launch_offsets = rng.integers(0, launch_span, size=n)
    noise = rng.uniform(-config.price_noise, config.price_noise, size=n)
    increases = rng.uniform(config.price_increase_min, config.price_increase_max, size=n)
    cogs_ratios = rng.uniform(config.cogs_ratio_min, config.cogs_ratio_max, size=n)
    cogs_inflation = rng.uniform(config.cogs_inflation_min, config.cogs_inflation_max, size=n)

    increase_date = config.week_start(config.price_increase_week)
    products, prices, cogs = [], [], []
    for i, (category, segment, pack) in enumerate(specs):
        sku_id = f"SKU{i + 1:03d}"
        if i in late:
            launch = config.week_start(config.late_launch_week)
        else:
            launch = config.first_launch + timedelta(days=int(launch_offsets[i]))
        delist = config.week_start(config.delist_week) - ONE_DAY if i in delisted else None
        products.append(
            {
                "sku_id": sku_id,
                "ean": _ean13(i + 1),
                "sku_name": f"{category.name} {segment.name} {pack.label}",
                "brand": config.brand,
                "category": category.category,
                "segment": segment.segment,
                "pack_size_g": pack.size_g,
                "pack_type": pack.pack_type,
                "price_tier": segment.price_tier,
                "launch_date": launch,
                "delist_date": delist,
            }
        )

        raw_price = (
            float(category.list_price_eur_per_kg)
            * pack.size_g
            / 1000
            * config.tier_multiplier[segment.price_tier]
            * (pack.size_g / 500) ** -config.size_price_elasticity
            * (1 + float(noise[i]))
        )
        first_price = max(_round(round(raw_price, 6), CENT), MIN_LIST_PRICE)
        new_price = _round(first_price * (1 + _round(increases[i], PRICE_PLACES)), CENT)
        for valid_from, valid_to, value in _periods(
            launch, delist, [(launch, first_price), (increase_date, new_price)]
        ):
            prices.append(
                {
                    "sku_id": sku_id,
                    "valid_from": valid_from,
                    "valid_to": valid_to,
                    "list_price_eur": value.quantize(PRICE_PLACES),
                }
            )

        first_cogs = _round(first_price * _round(cogs_ratios[i], PRICE_PLACES), PRICE_PLACES)
        new_cogs = _round(first_cogs * (1 + _round(cogs_inflation[i], PRICE_PLACES)), PRICE_PLACES)
        for valid_from, valid_to, value in _periods(
            launch, delist, [(launch, first_cogs), (config.cogs_change_date, new_cogs)]
        ):
            cogs.append(
                {
                    "sku_id": sku_id,
                    "valid_from": valid_from,
                    "valid_to": valid_to,
                    "cogs_per_unit_eur": value,
                }
            )

    # Fixed monthly rates: EUR is always 1, CHF follows a random walk.
    months = pd.date_range(
        config.start_date.replace(day=1), config.end_date.replace(day=1), freq="MS"
    ).date.tolist()
    shocks = rng.normal(0.0, config.chf_monthly_volatility, size=len(months))
    fx = [
        {
            "currency": "EUR",
            "month": month,
            "eur_per_unit": Decimal(1).quantize(FX_PLACES),
            "fx_rate_source": "fixed: base currency",
        }
        for month in months
    ]
    rate = config.chf_eur_start
    for pos, month in enumerate(months):
        if pos > 0:
            rate *= 1 + float(shocks[pos])
        fx.append(
            {
                "currency": "CHF",
                "month": month,
                "eur_per_unit": _round(round(rate, 9), FX_PLACES),
                "fx_rate_source": config.fx_rate_source,
            }
        )

    customers = [vars(spec).copy() for spec in CUSTOMERS]
    return {
        "dim_calendar": _calendar(config),
        "dim_product": pd.DataFrame(products, dtype=object),
        "dim_customer": pd.DataFrame(customers, dtype=object),
        "dim_price_list": pd.DataFrame(prices, dtype=object),
        "dim_fx_rate": pd.DataFrame(fx, dtype=object),
        "fact_cogs": pd.DataFrame(cogs, dtype=object),
    }
