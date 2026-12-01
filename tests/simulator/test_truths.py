"""Simulator T08: promotion calendar, credit notes, off-invoice terms, sell-out and
``truths.json``. Every truth must be reproducible by its own query on the core schema.
"""

import json
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.schema.contracts import validate_database
from cri.simulator.commercial import year_periods
from cri.simulator.config import (
    CATEGORY_DEMAND,
    CUSTOMERS,
    PROMO_PROFILES,
    RETAIL_MARKUP,
    TRADE_TERMS,
    SimulatorConfig,
)
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

CONFIG = SimulatorConfig()
SIM = simulate(CONFIG)
T = SIM.tables
LINES = T["fact_sell_in"]
INVOICES = LINES[LINES["document_type"] == "invoice"]
CREDITS = LINES[LINES["document_type"] == "credit_note"]
PROMOS = T["fact_promo"]
CHANNEL = {c.customer_id: c.channel for c in CUSTOMERS}
CENT = Decimal("0.01")


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("full") / "run"
    write_run(T, CONFIG, out, SIM.truths)
    return out


# ----------------------------------------------------------------------------- truths


@pytest.mark.parametrize("truth", SIM.truths, ids=[t["id"] for t in SIM.truths])
def test_every_truth_is_reproduced_by_its_query(truth: dict, run_dir: Path) -> None:
    con = db.connect(run_dir / DATABASE_NAME, read_only=True)
    try:
        result = con.execute(truth["query"]).fetchone()[0]
    finally:
        con.close()
    if isinstance(truth["value"], str):
        assert result == truth["value"]
    else:
        assert abs(float(result) - float(truth["value"])) <= truth["tolerance"] + 1e-12


def test_truths_file_matches_the_run(run_dir: Path) -> None:
    written = json.loads((run_dir / "truths.json").read_text("utf-8"))
    assert written == {"seed": CONFIG.seed, "truths": SIM.truths}
    manifest = json.loads((run_dir / "manifest.json").read_text("utf-8"))
    assert "truths.json" in manifest["files"]
    ids = [t["id"] for t in SIM.truths]
    assert len(ids) == len(set(ids))
    for truth in SIM.truths:
        assert truth["claim"].strip() and truth["query"].upper().startswith(("SELECT", "WITH"))


def test_full_run_passes_all_contracts(run_dir: Path) -> None:
    con = db.connect(run_dir / DATABASE_NAME, read_only=True)
    try:
        report = validate_database(con)
        assert report.findings == [], report.to_markdown()
        for table in ("fact_promo", "fact_off_invoice", "map_retailer_sku", "fact_sell_out"):
            raw = con.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
            core = con.execute(f"SELECT count(*) FROM core.{table}").fetchone()[0]
            assert raw == core == len(T[table]) > 0, table
    finally:
        con.close()


@pytest.mark.parametrize("seed", [0, 1, 7])
def test_retailer_d_has_negative_contribution_for_other_seeds_too(seed: int) -> None:
    """The negative-contribution customer is a designed truth, not a lucky seed."""
    truths = {t["id"]: t["value"] for t in simulate(SimulatorConfig(seed=seed)).truths}
    assert truths["negative_contribution_customers"] == "C04"
    others = [v for k, v in truths.items() if k.startswith("contribution_margin_C0")]
    assert sum(v < 0 for v in others) == 1


def test_measured_promo_uplift_is_close_to_the_parameter() -> None:
    """Median ratio of a 20 % promo week to the surrounding regular weeks. The model
    value is 1 + 5 x 0.2 = 2.0; the measurement also contains Poisson noise, season and
    the price increase inside the +-4-week window. With ~400 promotions the median is
    stable to a few per cent; a 15 % band only fails if the model is wrong."""
    value = next(t["value"] for t in SIM.truths if t["id"] == "promo_uplift_20pct_median")
    expected = 1 + CONFIG.promo_uplift_per_depth * 0.2
    assert abs(value - expected) <= 0.15 * expected


# ----------------------------------------------------------------------------- promotions


def test_promotions_follow_the_retailer_profiles() -> None:
    profiles = {p.customer_id: p for p in PROMO_PROFILES}
    products = T["dim_product"].set_index("sku_id")
    listed = set(SIM.sell_in.assortment.itertuples(index=False, name=None))
    assert set(PROMOS["customer_id"]) == set(profiles)
    assert PROMOS["promo_id"].is_unique
    for row in PROMOS.itertuples(index=False):
        allowed = {(m, Decimal(d)) for m, d, _ in profiles[row.customer_id].mechanics}
        assert (row.mechanic, row.depth_pct) in allowed
        assert (row.customer_id, row.sku_id) in {(c, s) for c, s, _ in listed}
        assert row.start_date.weekday() == 0
        assert row.end_date == row.start_date + timedelta(days=6)
        assert row.start_date >= products.loc[row.sku_id, "launch_date"]
        delist = products.loc[row.sku_id, "delist_date"]
        assert delist is None or row.end_date <= delist


def test_promotions_of_a_pair_are_spaced_out() -> None:
    gap = timedelta(weeks=CONFIG.promo_min_gap_weeks)
    for _, group in PROMOS.groupby(["customer_id", "sku_id"]):
        starts = sorted(group["start_date"])
        assert all(b - a >= gap for a, b in pairwise(starts))


def test_promo_funding_is_depth_times_list_price() -> None:
    prices = T["dim_price_list"]
    for row in PROMOS.itertuples(index=False):
        sku = prices[prices["sku_id"] == row.sku_id]
        list_price = sku.loc[
            (sku["valid_from"] <= row.start_date)
            & (sku["valid_to"].isna() | (sku["valid_to"] >= row.start_date)),
            "list_price_eur",
        ].item()
        expected = (list_price * row.depth_pct).quantize(Decimal("0.0001"), ROUND_HALF_UP)
        assert row.funding_per_unit_eur == expected


def test_display_lines_keep_the_regular_price_and_discount() -> None:
    display = set(PROMOS.loc[PROMOS["mechanic"] == "display", "promo_id"])
    demand = SIM.sell_in.demand
    rows = demand[demand["promo_id"].isin(display)]
    assert len(rows) > 0
    assert (rows["invoice_unit_price"] == rows["regular_price_eur"]).all()
    assert (rows["on_invoice_discount_pct"] > 0).all()


# ----------------------------------------------------------------------------- credit notes


def test_credit_notes_are_regular_returns() -> None:
    originals = INVOICES.set_index("invoice_line_id")
    products = T["dim_product"].set_index("sku_id")
    cal = T["dim_calendar"]
    holidays = set(cal.loc[cal["is_public_holiday_at"].astype(bool), "date_key"])
    case = {d.category: d.case_size for d in CATEGORY_DEMAND}
    assert 0.005 <= len(CREDITS) / len(INVOICES) <= 0.015  # about credit_note_rate
    assert CREDITS["reference_invoice_line_id"].is_unique
    assert (CREDITS["invoice_line_id"] > INVOICES["invoice_line_id"].max()).all()
    for row in CREDITS.itertuples(index=False):
        original = originals.loc[row.reference_invoice_line_id]
        assert (original["customer_id"], original["sku_id"]) == (row.customer_id, row.sku_id)
        assert row.invoice_unit_price == original["invoice_unit_price"]
        assert row.currency == original["currency"]
        assert 0 < -row.quantity_units <= original["quantity_units"]
        assert row.quantity_units % case[products.loc[row.sku_id, "category"]] == 0
        delay = (row.invoice_date - original["invoice_date"]).days
        low, high = CONFIG.credit_note_delay_days
        assert low <= delay <= high + 4  # next working day after the drawn delay
        assert row.invoice_date.weekday() < 5 and row.invoice_date not in holidays
        assert row.gross_amount == row.invoice_unit_price * row.quantity_units
        assert row.gross_amount <= row.on_invoice_discount <= 0
        assert row.net_invoice_amount == row.gross_amount - row.on_invoice_discount
        assert row.promo_id is None


# ----------------------------------------------------------------------------- off-invoice


def test_percentage_terms_are_share_of_net_invoice_per_year() -> None:
    oi = T["fact_off_invoice"]
    for terms in TRADE_TERMS:
        own = LINES[LINES["customer_id"] == terms.customer_id]
        for start, end in year_periods(CONFIG):
            net = sum(
                own.loc[
                    (own["invoice_date"] >= start) & (own["invoice_date"] <= end),
                    "net_invoice_amount",
                ],
                Decimal(0),
            )
            for term_type, pct in (
                ("annual_bonus", terms.annual_bonus_pct),
                ("payment_discount", terms.payment_discount_pct),
            ):
                rows = oi[
                    (oi["customer_id"] == terms.customer_id)
                    & (oi["term_type"] == term_type)
                    & (oi["period_start"] == start)
                ]
                if Decimal(pct) == 0:
                    assert rows.empty
                else:
                    assert rows["amount"].item() == cents(net * Decimal(pct))
                    assert rows["period_end"].item() == end


def test_listing_and_display_fees() -> None:
    oi = T["fact_off_invoice"]
    products = T["dim_product"].set_index("sku_id")
    listing = oi[oi["term_type"] == "listing_fee"]
    fee = {t.customer_id: Decimal(t.listing_fee) for t in TRADE_TERMS}
    expected = {
        (c, s)
        for c, s, _ in SIM.sell_in.assortment.itertuples(index=False, name=None)
        if products.loc[s, "launch_date"] >= CONFIG.start_date and fee[c] > 0
    }
    assert set(zip(listing["customer_id"], listing["sku_id"], strict=True)) == expected
    assert all(row.amount == fee[row.customer_id] for row in listing.itertuples())
    display_fees = oi[(oi["term_type"] == "marketing_support") & oi["sku_id"].notna()]
    assert len(display_fees) == (PROMOS["mechanic"] == "display").sum()
    assert (display_fees["amount"] == Decimal(CONFIG.display_fee)).all()


# ----------------------------------------------------------------------------- sell-out


def test_only_retailers_report_sell_out_with_their_own_codes() -> None:
    mapping = T["map_retailer_sku"]
    sell_out = T["fact_sell_out"]
    retailers = {c for c, ch in CHANNEL.items() if ch in RETAIL_MARKUP}
    assert set(sell_out["customer_id"]) == set(mapping["customer_id"]) == retailers
    assert not mapping.duplicated(["customer_id", "retailer_sku_code"]).any()
    assert not mapping.duplicated(["customer_id", "sku_id"]).any()
    letter = {c.customer_id: c.customer_name[-1] for c in CUSTOMERS}  # "Retailer A" -> "A"
    for row in mapping.itertuples(index=False):
        assert row.retailer_sku_code[0] == letter[row.customer_id]
        assert row.retailer_sku_code[1:].isdigit() and len(row.retailer_sku_code) == 7
        assert row.retailer_sku_code != row.sku_id  # never our own code
    assert not sell_out.duplicated(["customer_id", "retailer_sku_code", "week_start"]).any()


def test_shelf_prices_and_sales_values() -> None:
    sell_out = T["fact_sell_out"]
    for row in sell_out.itertuples(index=False):
        if row.units_sold == 0:
            assert row.avg_shelf_price_eur is None
            assert row.sales_value_eur == 0
            continue
        assert row.sales_value_eur == (row.avg_shelf_price_eur * row.units_sold).quantize(CENT)
        if not row.promo_flag:
            assert row.avg_shelf_price_eur.quantize(CENT) % Decimal("0.1") == Decimal("0.09")


def test_promo_flag_marks_exactly_the_promotion_weeks() -> None:
    mapping = T["map_retailer_sku"].set_index(["customer_id", "retailer_sku_code"])["sku_id"]
    sell_out = T["fact_sell_out"]
    sku = [
        mapping[(c, r)]
        for c, r in zip(sell_out["customer_id"], sell_out["retailer_sku_code"], strict=True)
    ]
    flagged = set(
        zip(
            sell_out.loc[sell_out["promo_flag"], "customer_id"],
            pd.Series(sku, index=sell_out.index)[sell_out["promo_flag"]],
            sell_out.loc[sell_out["promo_flag"], "week_start"],
            strict=True,
        )
    )
    promoted = {
        (r.customer_id, r.sku_id, r.start_date)
        for r in PROMOS.itertuples(index=False)
        if r.start_date <= CONFIG.end_date
    }
    assert flagged == promoted


# ----------------------------------------------------------------------------- reproducibility


def test_same_seed_gives_byte_identical_full_run(run_dir: Path, tmp_path: Path) -> None:
    again = simulate(CONFIG)
    manifest = write_run(again.tables, CONFIG, tmp_path / "again", again.truths)
    assert manifest.read_bytes() == (run_dir / "manifest.json").read_bytes()


def test_documented_terms_promo_rates_and_truth_count_match_the_code() -> None:
    """docs/simulator.md quotes TRADE_TERMS, PROMO_PROFILES and the number of truths."""
    import re

    doc = (Path(__file__).resolve().parents[2] / "docs" / "simulator.md").read_text("utf-8")
    names = {c.customer_name: c.customer_id for c in CUSTOMERS}

    def pct(text: str) -> Decimal:
        return Decimal(0) if text == "–" else Decimal(text.rstrip("%").replace(",", ".")) / 100

    five = re.findall(
        r"^\| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$", doc, re.M
    )
    terms = {names[r[0]]: r[1:] for r in five if r[0] in names}
    assert set(terms) == {t.customer_id for t in TRADE_TERMS}
    for t in TRADE_TERMS:
        bonus, payment, marketing, fee = terms[t.customer_id]
        assert pct(bonus) == Decimal(t.annual_bonus_pct)
        assert pct(payment) == Decimal(t.payment_discount_pct)
        assert pct(marketing) == Decimal(t.marketing_support_pct)
        assert Decimal(0 if fee == "–" else fee) == Decimal(t.listing_fee)

    three = re.findall(r"^\| ([^|]+?) \| ([\d,]+) \| ([^|]+?) \|$", doc, re.M)
    rates = {names[r[0]]: Decimal(r[1].replace(",", ".")) for r in three if r[0] in names}
    assert rates == {p.customer_id: Decimal(str(p.promos_per_sku_per_year)) for p in PROMO_PROFILES}

    assert f"Seed 42-vel {len(SIM.truths)} állítás van" in doc
