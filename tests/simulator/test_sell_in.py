"""Simulator sell-in (T07): invoice rules, price rules, demand model, contracts.

The price rule is re-derived here from the dimensions and the configuration, without
the simulator's helper functions, so a bug in the simulator cannot hide in the test.
"""

import math
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.schema.contracts import validate_database, validate_frames
from cri.simulator.config import CATEGORY_DEMAND, CUSTOMER_TERMS, CUSTOMERS, SimulatorConfig
from cri.simulator.output import DATABASE_NAME, to_raw_frames, write_run
from cri.simulator.run import Simulation, no_promos, simulate

CONFIG = SimulatorConfig()
SIM = simulate(CONFIG, no_promos())
ALL_LINES = SIM.tables["fact_sell_in"]
LINES = ALL_LINES[ALL_LINES["document_type"] == "invoice"]  # credit notes: test_truths.py
DEMAND = SIM.sell_in.demand
TERMS = {t.customer_id: t for t in CUSTOMER_TERMS}
CURRENCY = {c.customer_id: c.invoice_currency for c in CUSTOMERS}
CENT = Decimal("0.01")
PROMO_DEPTH = Decimal("0.2000")


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def synthetic_promos(sim: Simulation) -> pd.DataFrame:
    """One-week 20 % promotions for every SKU listed at C01 and C02 (T08 builds the real
    calendar). Weeks are spread over the period and avoid the price increase week."""
    rows = []
    listed = sim.sell_in.assortment
    products = sim.tables["dim_product"].set_index("sku_id")
    for customer_id in ("C01", "C02"):
        skus = listed.loc[listed["customer_id"] == customer_id, "sku_id"]
        for pos, sku_id in enumerate(skus):
            week = 35 + (pos * 7) % 60  # weeks 35-94: every SKU is launched by then
            start = CONFIG.week_start(week)
            if products.loc[sku_id, "delist_date"] is not None and week >= CONFIG.delist_week:
                week -= 20
                start = CONFIG.week_start(week)
            rows.append(
                {
                    "promo_id": f"P-{customer_id}-{sku_id}",
                    "customer_id": customer_id,
                    "sku_id": sku_id,
                    "start_date": start,
                    "end_date": start + timedelta(days=6),
                    "mechanic": "pct_off",
                    "depth_pct": PROMO_DEPTH,
                    "funding_per_unit_eur": Decimal("0.0000"),
                }
            )
    return pd.DataFrame(rows, dtype=object)


PROMOS = synthetic_promos(SIM)
PROMO_SIM = simulate(CONFIG, PROMOS)


# ----------------------------------------------------------------------------- size, contracts


def test_line_count_is_in_the_planned_range() -> None:
    assert 20_000 <= len(ALL_LINES) <= 30_000


@pytest.mark.parametrize("seed", [0, 7])
def test_other_seeds_also_give_20_to_30_thousand_lines(seed: int) -> None:
    lines = simulate(SimulatorConfig(seed=seed), no_promos()).tables["fact_sell_in"]
    assert 20_000 <= len(lines) <= 30_000


@pytest.mark.parametrize("sim", [SIM, PROMO_SIM], ids=["no_promo", "with_promo"])
def test_sell_in_passes_all_contracts(sim: Simulation) -> None:
    report = validate_frames(to_raw_frames(sim.tables))
    assert report.findings == [], report.to_markdown()


def test_dimensions_are_unchanged_by_the_sell_in() -> None:
    from cri.simulator.dims import generate_dimensions

    dims = generate_dimensions(CONFIG)
    for table, frame in dims.items():
        pd.testing.assert_frame_equal(SIM.tables[table], frame)


# ----------------------------------------------------------------------------- invoice amounts


def test_gross_is_quantity_times_invoice_price_on_every_line() -> None:
    for row in LINES.itertuples(index=False):
        assert row.gross_amount == row.invoice_unit_price * row.quantity_units
        assert row.net_invoice_amount == row.gross_amount - row.on_invoice_discount


def test_on_invoice_discount_follows_customer_terms() -> None:
    lines = PROMO_SIM.tables["fact_sell_in"]
    for row in lines[lines["document_type"] == "invoice"].itertuples(index=False):
        if row.promo_id is None:
            pct = Decimal(TERMS[row.customer_id].on_invoice_discount_pct)
            assert row.on_invoice_discount == cents(row.gross_amount * pct)
        else:
            assert row.on_invoice_discount == 0  # promo funding is in the price already


def test_invoices_have_positive_quantities_and_come_first() -> None:
    assert LINES["reference_invoice_line_id"].isna().all()
    assert (LINES["quantity_units"] > 0).all()
    assert LINES["invoice_line_id"].tolist() == list(range(1, len(LINES) + 1))


def test_orders_are_whole_cases() -> None:
    case = {d.category: d.case_size for d in CATEGORY_DEMAND}
    category = SIM.tables["dim_product"].set_index("sku_id")["category"]
    sizes = LINES["sku_id"].map(category).map(case)
    assert (LINES["quantity_units"] % sizes == 0).all()


def test_one_invoice_per_customer_and_day_and_currency_of_customer() -> None:
    per_invoice = LINES.groupby("invoice_id")[["customer_id", "invoice_date"]].nunique()
    assert (per_invoice == 1).all().all()
    per_order = LINES.groupby(["customer_id", "invoice_date"])["invoice_id"].nunique()
    assert (per_order == 1).all()
    assert (LINES["currency"] == LINES["customer_id"].map(CURRENCY)).all()


def test_no_orders_on_public_holidays_weekends_or_outside_the_lifetime() -> None:
    cal = SIM.tables["dim_calendar"]
    holidays = set(cal.loc[cal["is_public_holiday_at"].astype(bool), "date_key"])
    products = SIM.tables["dim_product"].set_index("sku_id")
    assert not set(LINES["invoice_date"]) & holidays
    assert all(day.weekday() < 5 for day in LINES["invoice_date"])
    for row in LINES.itertuples(index=False):
        assert row.invoice_date >= products.loc[row.sku_id, "launch_date"]
        delist = products.loc[row.sku_id, "delist_date"]
        assert delist is None or row.invoice_date <= delist


def test_lines_only_for_listed_skus() -> None:
    pairs = SIM.sell_in.assortment[["customer_id", "sku_id"]]
    listed = set(pairs.itertuples(index=False, name=None))
    assert set(zip(LINES["customer_id"], LINES["sku_id"], strict=True)) <= listed


# ----------------------------------------------------------------------------- price rule


def expected_price(row: object, sim: Simulation, promos: pd.DataFrame | None) -> Decimal:
    """The documented price rule (commercial.py docstring), re-derived independently."""
    periods, fx, depth = _lookups(id(sim))
    terms = TERMS[row.customer_id]
    effective_from, list_price = None, None
    for pos, (valid_from, value) in enumerate(periods[row.sku_id]):
        start = valid_from
        if pos > 0:
            start += timedelta(weeks=terms.pass_through_delay_weeks)
        if start <= row.invoice_date:
            effective_from, list_price = start, value
    price = cents(list_price * (1 - Decimal(terms.price_discount_pct)))
    if CURRENCY[row.customer_id] != "EUR":
        price = cents(price / fx[max(effective_from, CONFIG.start_date).replace(day=1)])
    if promos is not None and row.promo_id is not None:
        price = cents(price * (1 - depth[row.promo_id]))
    return price


_SIMS = {id(SIM): (SIM, None), id(PROMO_SIM): (PROMO_SIM, PROMOS)}
_LOOKUPS: dict[int, tuple[dict, dict, dict]] = {}


def _lookups(key: int) -> tuple[dict, dict, dict]:
    """Price periods per SKU, CHF rate per month and promo depth, built once per run."""
    if key not in _LOOKUPS:
        sim, promos = _SIMS[key]
        periods: dict[str, list[tuple[date, Decimal]]] = {}
        prices = sim.tables["dim_price_list"].sort_values(["sku_id", "valid_from"])
        for p in prices.itertuples(index=False):
            periods.setdefault(p.sku_id, []).append((p.valid_from, p.list_price_eur))
        fx_table = sim.tables["dim_fx_rate"]
        chf = fx_table[fx_table["currency"] == "CHF"]
        fx = dict(zip(chf["month"], chf["eur_per_unit"], strict=True))
        depth = (
            {}
            if promos is None
            else dict(zip(promos["promo_id"], promos["depth_pct"], strict=True))
        )
        _LOOKUPS[key] = (periods, fx, depth)
    return _LOOKUPS[key]


@pytest.mark.parametrize("sim_name", ["no_promo", "with_promo"])
def test_invoice_price_follows_the_rule_on_every_line(sim_name: str) -> None:
    sim, promos = (SIM, None) if sim_name == "no_promo" else (PROMO_SIM, PROMOS)
    lines = sim.tables["fact_sell_in"]
    for row in lines[lines["document_type"] == "invoice"].itertuples(index=False):
        assert row.invoice_unit_price == expected_price(row, sim, promos), row


def test_late_pass_through_is_visible_only_for_delayed_customers() -> None:
    """Between the increase and the customer's delay, the old list price is invoiced."""
    increase = CONFIG.week_start(CONFIG.price_increase_week)
    for customer_id, terms in TERMS.items():
        window = DEMAND[
            (DEMAND["customer_id"] == customer_id)
            & (DEMAND["order_date"] >= increase)
            & (DEMAND["order_date"] < increase + timedelta(weeks=terms.pass_through_delay_weeks))
        ]
        if terms.pass_through_delay_weeks == 0:
            assert window.empty
            continue
        assert not window.empty
        prices = SIM.tables["dim_price_list"]
        new_price = prices[prices["valid_from"] == increase].set_index("sku_id")["list_price_eur"]
        assert (window["effective_list_price_eur"] < window["sku_id"].map(new_price)).all()


def test_promo_lines_reference_the_active_promotion() -> None:
    lines = PROMO_SIM.tables["fact_sell_in"]
    promos = PROMOS.set_index("promo_id")
    promoted = lines[lines["promo_id"].notna()]
    assert len(promoted) > 0.9 * len(PROMOS)  # nearly every promo week has an order
    for row in promoted.itertuples(index=False):
        promo = promos.loc[row.promo_id]
        assert (promo["customer_id"], promo["sku_id"]) == (row.customer_id, row.sku_id)
        assert promo["start_date"] <= row.invoice_date <= promo["end_date"]


# ----------------------------------------------------------------------------- demand model


def _season(category: str, day: date) -> float:
    spec = next(d for d in CATEGORY_DEMAND if d.category == category)
    week = day.isocalendar().week
    return 1 + spec.season_amplitude * math.cos(2 * math.pi * (week - spec.season_peak_week) / 52)


def test_expected_demand_is_base_times_season_times_price_effect() -> None:
    """Dividing out season and price effect must leave one constant per customer x SKU."""
    category = SIM.tables["dim_product"].set_index("sku_id")["category"]
    prices = SIM.tables["dim_price_list"].sort_values("valid_from")
    first_price = prices.groupby("sku_id")["list_price_eur"].first()
    base = [
        row.expected_units
        / _season(category[row.sku_id], row.order_date)
        / float(row.effective_list_price_eur / first_price[row.sku_id]) ** -CONFIG.price_elasticity
        for row in DEMAND.itertuples(index=False)
    ]
    spread = pd.Series(base).groupby([DEMAND["customer_id"], DEMAND["sku_id"]]).agg(["min", "max"])
    assert ((spread["max"] - spread["min"]) / spread["max"] < 1e-9).all()


def test_porridge_sells_more_in_winter() -> None:
    category = SIM.tables["dim_product"].set_index("sku_id")["category"]
    porridge = DEMAND[DEMAND["sku_id"].map(category) == "porridge"]
    week = porridge["order_date"].map(lambda d: d.isocalendar().week)
    assert (
        porridge.loc[week <= 6, "expected_units"].mean()
        > 1.5 * porridge.loc[week.between(27, 32), "expected_units"].mean()
    )


def test_ordered_units_match_expected_units_overall() -> None:
    """Units = case size x Poisson(expected / case size), so E[units] = expected and
    Var[units] = case size x expected. With ~22 000 independent rows the standardised
    difference of the totals is approximately normal; |z| < 4 fails by chance with a
    probability below 1 in 15 000, so a failure means the model is wrong."""
    case = {d.category: d.case_size for d in CATEGORY_DEMAND}
    category = SIM.tables["dim_product"].set_index("sku_id")["category"]
    size = DEMAND["sku_id"].map(category).map(case)
    z = (DEMAND["units"].sum() - DEMAND["expected_units"].sum()) / math.sqrt(
        (size * DEMAND["expected_units"]).sum()
    )
    assert abs(z) < 4


def test_promo_raises_expected_demand_by_the_configured_uplift() -> None:
    """Same seed with and without promotions: every draw before the Poisson step is
    identical, so in a promoted week the expected units must be exactly
    (1 + promo_uplift_per_depth x depth) times the unpromoted ones; elsewhere equal."""
    keys = ["customer_id", "sku_id", "week_start"]
    both = DEMAND.merge(PROMO_SIM.sell_in.demand, on=keys, suffixes=("_base", "_promo"))
    assert len(both) == len(DEMAND)
    promoted = both["promo_id_promo"].notna()
    uplift = 1 + CONFIG.promo_uplift_per_depth * float(PROMO_DEPTH)
    ratio = both["expected_units_promo"] / both["expected_units_base"]
    assert promoted.sum() == len(PROMOS)
    assert ((ratio[promoted] - uplift).abs() < 1e-9).all()
    assert ((ratio[~promoted] - 1).abs() < 1e-9).all()


def test_promo_weeks_sell_more_within_statistical_tolerance() -> None:
    """Observed uplift = promoted units / expected units without promotion, over all
    promoted weeks. Its standard error is sqrt(sum case x expected_promo) / sum
    expected_base (Poisson in cases, see above). A 4-sigma band around the configured
    uplift keeps the false-alarm rate below 1 in 15 000."""
    keys = ["customer_id", "sku_id", "week_start"]
    both = DEMAND.merge(PROMO_SIM.sell_in.demand, on=keys, suffixes=("_base", "_promo"))
    promoted = both[both["promo_id_promo"].notna()]
    case = {d.category: d.case_size for d in CATEGORY_DEMAND}
    category = SIM.tables["dim_product"].set_index("sku_id")["category"]
    size = promoted["sku_id"].map(category).map(case)
    observed = promoted["units_promo"].sum() / promoted["expected_units_base"].sum()
    sigma = (
        math.sqrt((size * promoted["expected_units_promo"]).sum())
        / promoted["expected_units_base"].sum()
    )
    uplift = 1 + CONFIG.promo_uplift_per_depth * float(PROMO_DEPTH)
    assert abs(observed - uplift) < 4 * sigma
    assert observed > 1.5  # and clearly above the unpromoted level


# ----------------------------------------------------------------------------- output


@pytest.fixture(scope="module")
def database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("sell_in") / "run"
    write_run(PROMO_SIM.tables, CONFIG, out)
    return out / DATABASE_NAME


def test_core_sell_in_is_enriched_with_list_price_and_eur_values(database: Path) -> None:
    con = db.connect(database, read_only=True)
    try:
        assert validate_database(con).findings == []
        counts = con.execute(
            "SELECT (SELECT count(*) FROM raw.fact_sell_in), "
            "(SELECT count(*) FROM core.fact_sell_in)"
        ).fetchone()
        assert counts == (len(PROMO_SIM.tables["fact_sell_in"]),) * 2
        wrong = con.execute(
            """
            SELECT count(*)
            FROM core.fact_sell_in AS s
            JOIN core.dim_price_list AS p
                ON p.sku_id = s.sku_id
                AND s.invoice_date BETWEEN p.valid_from AND COALESCE(p.valid_to, DATE '9999-12-31')
            JOIN core.dim_fx_rate AS fx
                ON fx.currency = s.currency AND fx.month = date_trunc('month', s.invoice_date)
            WHERE s.list_price_eur <> p.list_price_eur OR s.fx_rate_used <> fx.eur_per_unit
            """
        ).fetchone()[0]
        assert wrong == 0
        # Late pass-through shows up as positive list price variance at delayed customers.
        delayed = [cid for cid, t in TERMS.items() if t.pass_through_delay_weeks > 0]
        rows = con.execute(
            """
            SELECT customer_id, count(*) FILTER (WHERE list_price_variance_eur > 0)
            FROM core.fact_sell_in
            WHERE promo_id IS NULL AND currency = 'EUR' AND document_type = 'invoice'
            GROUP BY customer_id
            """
        ).fetchall()
        with_variance = {cid for cid, n in rows if n > 0}
        no_discount = {cid for cid, t in TERMS.items() if Decimal(t.price_discount_pct) == 0}
        assert (with_variance & no_discount) == (set(delayed) & no_discount) - {"C07"}
    finally:
        con.close()


def test_chf_price_is_fixed_while_its_eur_value_moves_with_the_rate(database: Path) -> None:
    con = db.connect(database, read_only=True)
    try:
        rows = con.execute(
            """
            SELECT count(DISTINCT invoice_unit_price), count(DISTINCT invoice_unit_price_eur)
            FROM core.fact_sell_in
            WHERE currency = 'CHF' AND promo_id IS NULL AND document_type = 'invoice'
                AND invoice_date < DATE '2026-01-19'
            GROUP BY sku_id
            HAVING count(DISTINCT date_trunc('month', invoice_date)) > 3
            """
        ).fetchall()
        assert rows
        assert all(chf == 1 and eur > 1 for chf, eur in rows)
    finally:
        con.close()


def test_same_seed_gives_identical_sell_in() -> None:
    pd.testing.assert_frame_equal(simulate(CONFIG, no_promos()).tables["fact_sell_in"], ALL_LINES)


def test_documented_customer_terms_match_the_configuration() -> None:
    """The terms table in docs/simulator.md must not drift from CUSTOMER_TERMS."""
    import re

    doc = (Path(__file__).resolve().parents[2] / "docs" / "simulator.md").read_text("utf-8")
    names = {c.customer_name: c.customer_id for c in CUSTOMERS}

    def pct(text: str) -> Decimal:
        return Decimal(0) if text == "–" else Decimal(text.rstrip("%").replace(",", ".")) / 100

    rows = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$", doc, re.MULTILINE)
    documented = {names[r[0]]: r[1:] for r in rows if r[0] in names}
    assert set(documented) == set(TERMS)
    for customer_id, (price, invoice, delay) in documented.items():
        terms = TERMS[customer_id]
        assert pct(price) == Decimal(terms.price_discount_pct), customer_id
        assert pct(invoice) == Decimal(terms.on_invoice_discount_pct), customer_id
        weeks = 0 if delay.startswith("azonnal") else int(delay.split()[0])
        assert weeks == terms.pass_through_delay_weeks, customer_id
