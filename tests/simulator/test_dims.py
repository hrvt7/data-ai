"""Simulator dimensions (T06): structure, business rules, contracts, reproducibility."""

import re
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cri.schema.contracts import validate_frames
from cri.simulator.config import CATEGORIES, CUSTOMERS, SimulatorConfig
from cri.simulator.dims import (
    DIMENSION_TABLES,
    austrian_public_holidays,
    easter_sunday,
    generate_dimensions,
)
from cri.simulator.output import to_raw_frames

CONFIG = SimulatorConfig()
DIMS = generate_dimensions(CONFIG)
ONE_DAY = timedelta(days=1)


# ----------------------------------------------------------------------------- configuration


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"start_date": date(2024, 12, 3)}, "Monday"),
        ({"weeks": 1}, "weeks"),
        ({"price_increase_week": 1}, "price_increase_week"),
        ({"price_increase_week": 105}, "price_increase_week"),
        ({"delist_week": 200}, "delist_week"),
        ({"first_launch": date(2025, 1, 1)}, "first_launch"),
        ({"late_launch_skus": 40, "delisted_skus": 9}, "too many"),
        ({"price_increase_min": 0.1, "price_increase_max": 0.05}, "price increase"),
        ({"cogs_ratio_max": 1.2}, "COGS"),
    ],
)
def test_invalid_config_is_rejected(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        SimulatorConfig(**changes)


def test_period_is_whole_weeks() -> None:
    assert CONFIG.end_date.weekday() == 6
    assert (CONFIG.end_date - CONFIG.start_date).days + 1 == 7 * CONFIG.weeks


# ----------------------------------------------------------------------------- shape


def test_all_tables_are_generated() -> None:
    assert set(DIMS) == set(DIMENSION_TABLES)


def test_row_counts_follow_the_configuration() -> None:
    expected_skus = sum(len(c.segments) * len(c.packs) for c in CATEGORIES)
    assert expected_skus == 48  # the plan asks for 48 SKUs
    assert len(DIMS["dim_product"]) == expected_skus
    assert DIMS["dim_product"]["sku_id"].is_unique
    assert len(DIMS["dim_customer"]) == len(CUSTOMERS) == 8
    assert len(DIMS["dim_calendar"]) == 7 * CONFIG.weeks


def test_customers_are_invented_and_only_the_swiss_one_pays_in_chf() -> None:
    customers = DIMS["dim_customer"].set_index("customer_id")
    retailers = {f"Retailer {letter}" for letter in "ABCDE"}
    assert retailers <= set(customers["customer_name"])
    assert set(customers.loc[customers["invoice_currency"] == "CHF", "country"]) == {"CH"}
    assert set(customers["invoice_currency"]) == {"EUR", "CHF"}


def test_ean_codes_are_valid_and_never_real() -> None:
    for ean in DIMS["dim_product"]["ean"]:
        assert len(ean) == 13
        assert ean.startswith("200")  # GS1 restricted circulation: no real product
        digits = [int(ch) for ch in ean]
        assert sum(d * (3 if pos % 2 else 1) for pos, d in enumerate(digits)) % 10 == 0


# ----------------------------------------------------------------------------- calendar


@pytest.mark.parametrize(
    ("year", "easter"),
    [(2019, date(2019, 4, 21)), (2024, date(2024, 3, 31)), (2025, date(2025, 4, 20)),
     (2026, date(2026, 4, 5)), (2027, date(2027, 3, 28))],
)  # fmt: skip
def test_easter_sunday(year: int, easter: date) -> None:
    assert easter_sunday(year) == easter


def test_austrian_movable_holidays_2025() -> None:
    holidays = austrian_public_holidays(2025)
    assert len(holidays) == 13
    for day in (date(2025, 4, 21), date(2025, 5, 29), date(2025, 6, 9), date(2025, 6, 19)):
        assert day in holidays  # Easter Monday, Ascension, Whit Monday, Corpus Christi


def test_calendar_is_contiguous_and_consistent() -> None:
    cal = DIMS["dim_calendar"]
    days = list(cal["date_key"])
    assert days[0] == CONFIG.start_date
    assert days[-1] == CONFIG.end_date
    assert all(b - a == ONE_DAY for a, b in pairwise(days))
    for row in cal.itertuples():
        iso = row.date_key.isocalendar()
        assert (row.iso_year, row.iso_week) == (iso.year, iso.week)
        assert row.week_start.weekday() == 0
        assert 0 <= (row.date_key - row.week_start).days < 7
        assert row.quarter == (row.month - 1) // 3 + 1


def test_calendar_marks_exactly_the_public_holidays() -> None:
    cal = DIMS["dim_calendar"]
    expected = {
        day
        for year in (2024, 2025, 2026)
        for day in austrian_public_holidays(year)
        if CONFIG.start_date <= day <= CONFIG.end_date
    }
    assert set(cal.loc[cal["is_public_holiday_at"].astype(bool), "date_key"]) == expected
    assert date(2025, 12, 25) in expected


# ----------------------------------------------------------------------------- products, prices


def _periods(frame: pd.DataFrame) -> dict[str, list[tuple[date, date | None, Decimal]]]:
    result: dict[str, list[tuple[date, date | None, Decimal]]] = {}
    value_column = frame.columns[-1]
    for row in frame.sort_values(["sku_id", "valid_from"]).itertuples(index=False):
        result.setdefault(row.sku_id, []).append(
            (row.valid_from, row.valid_to, getattr(row, value_column))
        )
    return result


def _assert_periods_partition_lifetime(dims: dict[str, pd.DataFrame], table: str) -> None:
    """Periods of each SKU are consecutive, never overlap and cover launch to delisting."""
    products = dims["dim_product"].set_index("sku_id")
    periods = _periods(dims[table])
    assert set(periods) == set(products.index)
    for sku, rows in periods.items():
        assert rows[0][0] == products.loc[sku, "launch_date"]
        assert rows[-1][1] == products.loc[sku, "delist_date"]
        for (_, end, _), (start, _, _) in pairwise(rows):
            assert end is not None
            assert start == end + ONE_DAY  # no gap, no overlap
        for start, end, value in rows:
            assert end is None or end >= start
            assert value > 0


def test_price_list_and_cogs_cover_each_sku_lifetime() -> None:
    _assert_periods_partition_lifetime(DIMS, "dim_price_list")
    _assert_periods_partition_lifetime(DIMS, "fact_cogs")


def test_late_launches_and_delistings() -> None:
    products = DIMS["dim_product"]
    late = products[products["launch_date"] >= CONFIG.start_date]
    delisted = products[products["delist_date"].notna()]
    assert len(late) == CONFIG.late_launch_skus
    assert set(late["launch_date"]) == {CONFIG.week_start(CONFIG.late_launch_week)}
    assert len(delisted) == CONFIG.delisted_skus
    assert set(delisted["delist_date"]) == {CONFIG.week_start(CONFIG.delist_week) - ONE_DAY}
    assert not set(late["sku_id"]) & set(delisted["sku_id"])
    early = products[products["launch_date"] < CONFIG.start_date]
    assert (early["launch_date"] >= CONFIG.first_launch).all()


def test_price_increase_in_week_60_for_every_active_sku() -> None:
    increase_date = CONFIG.week_start(CONFIG.price_increase_week)
    assert increase_date == date(2026, 1, 19)
    for sku, rows in _periods(DIMS["dim_price_list"]).items():
        assert len(rows) == 2, sku  # nobody is delisted before week 60 in this config
        (_, old_end, old), (new_start, _, new) = rows
        assert new_start == increase_date
        assert old_end == increase_date - ONE_DAY
        # Prices are rounded to the cent, so the rate can deviate by half a cent.
        low = old * Decimal(1 + CONFIG.price_increase_min) - Decimal("0.005")
        high = old * Decimal(1 + CONFIG.price_increase_max) + Decimal("0.005")
        assert low <= new <= high, sku


def test_list_prices_are_whole_cents_and_tiers_are_ordered() -> None:
    prices = DIMS["dim_price_list"]
    assert all(p == p.quantize(Decimal("0.01")) for p in prices["list_price_eur"])
    first = prices.drop_duplicates("sku_id").merge(DIMS["dim_product"], on="sku_id")
    per_kg = first["list_price_eur"].astype(float) / first["pack_size_g"] * 1000
    by_tier = per_kg.groupby(first["price_tier"]).median()
    assert by_tier["value"] < by_tier["core"] < by_tier["premium"]


def test_cogs_is_below_list_price_on_every_day() -> None:
    prices = DIMS["dim_price_list"]
    cogs = DIMS["fact_cogs"]
    days = sorted({*prices["valid_from"], *cogs["valid_from"]})
    for sku, price_rows in _periods(prices).items():
        cogs_rows = _periods(cogs)[sku]
        for day in days:
            price = [v for s, e, v in price_rows if s <= day and (e is None or day <= e)]
            cost = [v for s, e, v in cogs_rows if s <= day and (e is None or day <= e)]
            if price and cost:
                assert cost[0] < price[0], (sku, day)


# ----------------------------------------------------------------------------- exchange rates


def test_fx_rate_for_every_currency_and_month() -> None:
    fx = DIMS["dim_fx_rate"]
    months, month = [], CONFIG.start_date.replace(day=1)
    while month <= CONFIG.end_date:
        months.append(month)
        month = (month + timedelta(days=32)).replace(day=1)
    assert len(months) == 24
    for currency in ("EUR", "CHF"):
        assert sorted(fx.loc[fx["currency"] == currency, "month"]) == months
    assert set(fx.loc[fx["currency"] == "EUR", "eur_per_unit"]) == {Decimal(1)}
    chf = fx.loc[fx["currency"] == "CHF", "eur_per_unit"].astype(float)
    assert chf.between(0.9, 1.2).all()  # a plausible range for EUR per CHF


# ----------------------------------------------------------------------------- contracts


@pytest.mark.parametrize("seed", [0, 1, 42, 2026])
def test_dimensions_pass_all_contracts(seed: int) -> None:
    report = validate_frames(to_raw_frames(generate_dimensions(SimulatorConfig(seed=seed))))
    assert report.findings == [], report.to_markdown()


@settings(max_examples=40, deadline=None)
@given(seed=st.integers(0, 2**32 - 1), increase_week=st.integers(2, 104))
def test_price_periods_never_overlap(seed: int, increase_week: int) -> None:
    """For any seed and any increase week, price and COGS periods partition each lifetime."""
    dims = generate_dimensions(SimulatorConfig(seed=seed, price_increase_week=increase_week))
    _assert_periods_partition_lifetime(dims, "dim_price_list")
    _assert_periods_partition_lifetime(dims, "fact_cogs")


# ----------------------------------------------------------------------------- reproducibility


def test_same_seed_gives_identical_tables() -> None:
    again = generate_dimensions(SimulatorConfig())
    for table in DIMENSION_TABLES:
        pd.testing.assert_frame_equal(DIMS[table], again[table])


def test_different_seed_gives_different_prices() -> None:
    other = generate_dimensions(SimulatorConfig(seed=7))
    assert list(other["dim_price_list"]["list_price_eur"]) != list(
        DIMS["dim_price_list"]["list_price_eur"]
    )


def test_documented_row_counts_match_the_generator() -> None:
    """docs/simulator.md quotes row counts for seed 42; they must come from the code."""
    from cri.simulator.run import simulate

    doc = (Path(__file__).resolve().parents[2] / "docs" / "simulator.md").read_text("utf-8")
    documented = dict(re.findall(r"^\| `(\w+)` \| (\d+) \|", doc, flags=re.MULTILINE))
    tables = simulate(CONFIG).tables
    assert set(DIMENSION_TABLES) <= set(documented)
    for table, count in documented.items():
        assert int(count) == len(tables[table]), table
