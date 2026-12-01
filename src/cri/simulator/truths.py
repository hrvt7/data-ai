"""Built-in truths of a simulator run (T08): ``truths.json``.

Each truth is a statement about the generated data that an analysis should find. It
has a value computed here in Python from the simulator's own tables, and a DuckDB
query on the core schema that must return the same value (within ``tolerance``).
The two computations are independent, so ``tests/simulator/test_truths.py`` checks
both the data and the statement. Claims are in Hungarian, for Fruzsina; every number
in them comes from this code.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import TYPE_CHECKING

import pandas as pd

from cri.simulator.config import CUSTOMER_TERMS, CUSTOMERS, RETAIL_MARKUP, SimulatorConfig

if TYPE_CHECKING:
    from cri.simulator.run import Simulation

__all__ = ["compute_truths"]

CENT = Decimal("0.01")
UPLIFT_WINDOW_DAYS = 28


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def _truth(
    truth_id: str, claim: str, value: object, query: str, tolerance: float = 0.0
) -> dict[str, object]:
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, date):
        value = value.isoformat()
    return {
        "id": truth_id,
        "claim": claim,
        "value": value,
        "tolerance": tolerance,
        "query": " ".join(query.split()),
    }


def _hu(value: float, places: int = 1) -> str:
    """Hungarian number format: decimal comma."""
    return f"{value:,.{places}f}".replace(",", " ").replace(".", ",")


def compute_truths(config: SimulatorConfig, simulation: Simulation) -> list[dict[str, object]]:
    """All truths of a run, in a fixed order."""
    t = simulation.tables
    lines = t["fact_sell_in"]
    invoices = lines[lines["document_type"] == "invoice"]
    credits = lines[lines["document_type"] == "credit_note"]
    names = {c.customer_id: c.customer_name for c in CUSTOMERS}
    currency = {c.customer_id: c.invoice_currency for c in CUSTOMERS}
    truths: list[dict[str, object]] = []

    # ------------------------------------------------------------------ volumes, credit notes
    truths.append(
        _truth(
            "invoice_lines",
            f"{len(invoices)} számlasor van.",
            len(invoices),
            "SELECT count(*) FROM core.fact_sell_in WHERE document_type = 'invoice'",
        )
    )
    originals = invoices.set_index("invoice_line_id")
    credited = credits.groupby("reference_invoice_line_id")["quantity_units"].sum()
    invalid = sum(
        1
        for ref, qty in credited.items()
        if ref not in originals.index or -qty > originals.loc[ref, "quantity_units"]
    )
    truths.append(
        _truth(
            "credit_note_lines",
            f"{len(credits)} szabályos jóváírási sor van; mindegyik egy létező számlasorra "
            "hivatkozik, és nem haladja meg annak mennyiségét.",
            len(credits),
            "SELECT count(*) FROM core.fact_sell_in WHERE document_type = 'credit_note'",
        )
    )
    truths.append(
        _truth(
            "credit_notes_invalid",
            "Nincs hibás jóváírás (hivatkozás nélküli vagy az eredetinél nagyobb).",
            invalid,
            """
            WITH c AS (
                SELECT reference_invoice_line_id AS ref, -sum(quantity_units) AS qty,
                       any_value(customer_id) AS customer_id, any_value(sku_id) AS sku_id
                FROM core.fact_sell_in WHERE document_type = 'credit_note' GROUP BY 1
            )
            SELECT count(*) FROM c
            LEFT JOIN core.fact_sell_in AS i
                ON i.invoice_line_id = c.ref AND i.document_type = 'invoice'
                AND i.customer_id = c.customer_id AND i.sku_id = c.sku_id
            WHERE i.invoice_line_id IS NULL OR c.qty > i.quantity_units
            """,
        )
    )

    # ------------------------------------------------------------------ price increase
    increase = config.week_start(config.price_increase_week)
    prices = t["dim_price_list"]
    old = prices[prices["valid_to"] == increase - timedelta(days=1)].set_index("sku_id")
    new = prices[prices["valid_from"] == increase].set_index("sku_id")
    pct = (new["list_price_eur"] / old.loc[new.index, "list_price_eur"] - 1).astype(float)
    truths.append(
        _truth(
            "price_increase_date",
            f"Általános listaár-emelés {increase.isoformat()}-tól (a {config.price_increase_week}."
            " héten).",
            increase,
            f"""
            SELECT CAST(min(valid_from) AS VARCHAR) FROM core.dim_price_list
            WHERE valid_from > DATE '{config.start_date.isoformat()}'
                AND sku_id IN (SELECT sku_id FROM core.dim_product
                               WHERE launch_date < DATE '{config.start_date.isoformat()}')
            """,
        )
    )
    truths.append(
        _truth(
            "price_increase_avg_pct",
            f"Az áremelés termékenként átlagosan {_hu(pct.mean() * 100)}%.",
            round(pct.mean(), 6),
            f"""
            WITH o AS (SELECT sku_id, list_price_eur AS p FROM core.dim_price_list
                       WHERE valid_to = DATE '{(increase - timedelta(days=1)).isoformat()}'),
                 n AS (SELECT sku_id, list_price_eur AS p FROM core.dim_price_list
                       WHERE valid_from = DATE '{increase.isoformat()}')
            SELECT round(avg(n.p / o.p - 1), 6) FROM n JOIN o USING (sku_id)
            """,
            tolerance=1e-6,
        )
    )

    # ------------------------------------------------------------------ late pass-through
    demand = simulation.sell_in.demand
    regular = invoices[invoices["promo_id"].isna()]
    for terms in CUSTOMER_TERMS:
        cid = terms.customer_id
        if currency[cid] != "EUR":
            continue
        effective = increase + timedelta(weeks=terms.pass_through_delay_weeks)
        own = regular[regular["customer_id"] == cid]
        first_new = min(d for d in own["invoice_date"] if d >= effective)
        series = f"""
            WITH t AS (
                SELECT sku_id, invoice_date, invoice_unit_price, quantity_units
                FROM core.fact_sell_in
                WHERE customer_id = '{cid}' AND document_type = 'invoice' AND promo_id IS NULL
            ),
            pre AS (
                SELECT sku_id, arg_max(invoice_unit_price, invoice_date) AS price FROM t
                WHERE invoice_date < DATE '{increase.isoformat()}' GROUP BY sku_id
            ),
            first_new AS (
                SELECT min(t.invoice_date) AS d FROM t JOIN pre USING (sku_id)
                WHERE t.invoice_unit_price > pre.price
                    AND t.invoice_date >= DATE '{increase.isoformat()}'
            )"""
        delay_text = (
            "azonnal"
            if terms.pass_through_delay_weeks == 0
            else f"{terms.pass_through_delay_weeks} hét késéssel"
        )
        truths.append(
            _truth(
                f"pass_through_first_new_price_{cid}",
                f"{names[cid]} az áremelést {delay_text} kapta meg: az első új árú számla "
                f"{first_new.isoformat()}.",
                first_new,
                series + " SELECT CAST(d AS VARCHAR) FROM first_new",
            )
        )
        if terms.pass_through_delay_weeks == 0:
            continue
        window = demand[
            (demand["customer_id"] == cid)
            & demand["promo_id"].isna()
            & (demand["units"] > 0)
            & (demand["order_date"] >= increase)
            & (demand["order_date"] < effective)
        ]
        discount = Decimal(terms.price_discount_pct)
        leakage = sum(
            (
                (
                    _cents(new.loc[r.sku_id, "list_price_eur"] * (1 - discount))
                    - r.invoice_unit_price
                )
                * int(r.units)
                for r in window.itertuples(index=False)
            ),
            Decimal(0),
        )
        truths.append(
            _truth(
                f"late_pass_through_leakage_eur_{cid}",
                f"A késve átvezetett áremelés {names[cid]} esetén {_hu(float(leakage), 2)} EUR "
                "bevételkiesést okozott.",
                leakage,
                series
                + """,
            newp AS (
                SELECT sku_id, arg_min(invoice_unit_price, invoice_date) AS price FROM t
                WHERE invoice_date >= (SELECT d FROM first_new) GROUP BY sku_id
            )
            SELECT sum((newp.price - t.invoice_unit_price) * t.quantity_units)
            FROM t JOIN newp USING (sku_id)
            WHERE t.invoice_date >= DATE '"""
                + increase.isoformat()
                + "' AND t.invoice_date < (SELECT d FROM first_new)",
                tolerance=0.005,
            )
        )

    # ------------------------------------------------------------------ promotions
    promos = t["fact_promo"]
    truths.append(
        _truth(
            "promo_count",
            f"{len(promos)} egyhetes akció volt a kiskereskedelmi láncoknál.",
            len(promos),
            "SELECT count(*) FROM core.fact_promo",
        )
    )
    promo_lines = invoices[invoices["promo_id"].notna()]
    truths.append(
        _truth(
            "promoted_invoice_lines",
            f"{len(promo_lines)} számlasor akciós.",
            len(promo_lines),
            "SELECT count(*) FROM core.fact_sell_in "
            "WHERE document_type = 'invoice' AND promo_id IS NOT NULL",
        )
    )
    p20 = promos[(promos["mechanic"] == "pct_off") & (promos["depth_pct"] == Decimal("0.2"))]
    ratios = []
    by_pair = {k: g for k, g in invoices.groupby(["customer_id", "sku_id"])}
    for row in promo_lines[promo_lines["promo_id"].isin(set(p20["promo_id"]))].itertuples():
        pair = by_pair[(row.customer_id, row.sku_id)]
        near = pair[
            pair["promo_id"].isna()
            & pair["invoice_date"].map(
                lambda d, day=row.invoice_date: abs((d - day).days) <= UPLIFT_WINDOW_DAYS
            )
        ]
        if len(near):
            ratios.append(row.quantity_units / near["quantity_units"].astype(float).mean())
    if ratios:  # a run without 20 % promotions has no such statement
        uplift = round(median(ratios), 6)
        truths.append(
            _truth(
                "promo_uplift_20pct_median",
                f"Egy 20%-os árakció héten a rendelt mennyiség a környező (±4 hét) nem akciós "
                f"hetek átlagának mediánban {_hu(uplift, 2)}-szerese (a modell paramétere: "
                f"{_hu(1 + config.promo_uplift_per_depth * 0.2, 2)}).",
                uplift,
                f"""
                WITH inv AS (
                    SELECT s.*, p.mechanic, p.depth_pct FROM core.fact_sell_in AS s
                    LEFT JOIN core.fact_promo AS p USING (promo_id)
                    WHERE s.document_type = 'invoice'
                ),
                promo AS (SELECT * FROM inv WHERE mechanic = 'pct_off' AND depth_pct = 0.2),
                base AS (
                    SELECT pr.invoice_line_id, avg(b.quantity_units) AS q
                    FROM promo AS pr JOIN inv AS b
                        ON b.customer_id = pr.customer_id AND b.sku_id = pr.sku_id
                        AND b.promo_id IS NULL
                        AND abs(date_diff('day', b.invoice_date, pr.invoice_date))
                            <= {UPLIFT_WINDOW_DAYS}
                    GROUP BY 1
                )
                SELECT round(median(pr.quantity_units / base.q), 6)
                FROM promo AS pr JOIN base USING (invoice_line_id)
                """,
                tolerance=1e-6,
            )
        )

    # ------------------------------------------------------------------ contribution
    fx = {(r.currency, r.month): r.eur_per_unit for r in t["dim_fx_rate"].itertuples()}
    cogs_steps: dict[str, list[tuple[date, date | None, Decimal]]] = {}
    for r in t["fact_cogs"].itertuples():
        cogs_steps.setdefault(r.sku_id, []).append((r.valid_from, r.valid_to, r.cogs_per_unit_eur))

    def cogs_at(sku_id: str, day: date) -> Decimal:
        return next(v for s, e, v in cogs_steps[sku_id] if s <= day and (e is None or day <= e))

    net_eur: dict[str, Decimal] = {}
    cogs_eur: dict[str, Decimal] = {}
    for r in lines.itertuples(index=False):
        rate = fx[(r.currency, r.invoice_date.replace(day=1))]
        net_eur[r.customer_id] = net_eur.get(r.customer_id, Decimal(0)) + _cents(
            r.net_invoice_amount * rate
        )
        cogs_eur[r.customer_id] = (
            cogs_eur.get(r.customer_id, Decimal(0))
            + cogs_at(r.sku_id, r.invoice_date) * r.quantity_units
        )
    oi_eur: dict[str, Decimal] = {}
    for r in t["fact_off_invoice"].itertuples(index=False):
        rate = fx[(r.currency, r.period_end.replace(day=1))]
        oi_eur[r.customer_id] = oi_eur.get(r.customer_id, Decimal(0)) + _cents(r.amount * rate)

    contribution_sql = """
        WITH si AS (
            SELECT s.customer_id, sum(s.net_invoice_amount_eur) AS net,
                   sum(s.quantity_units * c.cogs_per_unit_eur) AS cogs
            FROM core.fact_sell_in AS s
            JOIN core.fact_cogs AS c
                ON c.sku_id = s.sku_id
                AND s.invoice_date BETWEEN c.valid_from AND COALESCE(c.valid_to, DATE '9999-12-31')
            GROUP BY 1
        ),
        oi AS (SELECT customer_id, sum(amount_eur) AS oi FROM core.fact_off_invoice GROUP BY 1),
        m AS (
            SELECT si.customer_id, round((net - cogs - COALESCE(oi, 0)) / net, 4) AS margin
            FROM si LEFT JOIN oi USING (customer_id)
        )"""
    negative = []
    for cid in sorted(net_eur):
        margin = (net_eur[cid] - cogs_eur[cid] - oi_eur.get(cid, Decimal(0))) / net_eur[cid]
        margin = margin.quantize(Decimal("0.0001"), ROUND_HALF_UP)
        if margin < 0:
            negative.append(cid)
        truths.append(
            _truth(
                f"contribution_margin_{cid}",
                f"{names[cid]} fedezete az önköltség és a számlán kívüli feltételek után a "
                f"nettó számlázott érték {_hu(float(margin) * 100)}%-a.",
                margin,
                contribution_sql + f" SELECT margin FROM m WHERE customer_id = '{cid}'",
                tolerance=0.0001,
            )
        )
    truths.append(
        _truth(
            "negative_contribution_customers",
            "Negatív fedezetű vevő: "
            + ", ".join(names[c] for c in negative)
            + " (gazdag éves feltételcsomag és a legmélyebb akciók miatt).",
            ",".join(negative),
            contribution_sql
            + " SELECT COALESCE(string_agg(customer_id, ',' ORDER BY customer_id), '') "
            "FROM m WHERE margin < 0",
        )
    )

    # ------------------------------------------------------------------ sell-out
    sell_out = t["fact_sell_out"]
    mapping = t["map_retailer_sku"]
    code_to_sku = {(r.customer_id, r.retailer_sku_code): r.sku_id for r in mapping.itertuples()}
    unmapped = sum(
        (r.customer_id, r.retailer_sku_code) not in code_to_sku for r in sell_out.itertuples()
    )
    truths.append(
        _truth(
            "sell_out_unmapped_rows",
            f"A {len(mapping)} láncos cikkszám mindegyike megfeleltethető; nincs "
            "megfeleltethetetlen sell-out sor.",
            unmapped,
            """
            SELECT count(*) FROM core.fact_sell_out AS o
            LEFT JOIN core.map_retailer_sku AS m USING (customer_id, retailer_sku_code)
            WHERE m.sku_id IS NULL
            """,
        )
    )
    channel = {c.customer_id: c.channel for c in CUSTOMERS}
    for cid in sorted(set(sell_out["customer_id"])):
        if channel[cid] not in RETAIL_MARKUP:  # pragma: no cover - only retailers report
            continue
        sold = sum(sell_out.loc[sell_out["customer_id"] == cid, "units_sold"])
        bought = sum(invoices.loc[invoices["customer_id"] == cid, "quantity_units"])
        ratio = round(sold / bought, 4)
        truths.append(
            _truth(
                f"sell_out_to_sell_in_units_{cid}",
                f"{names[cid]}: a két év alatt eladott darabszám a rendelt darabszám "
                f"{_hu(ratio * 100)}%-a (sell-out ≈ sell-in).",
                ratio,
                f"""
                SELECT round(
                    (SELECT sum(units_sold) FROM core.fact_sell_out WHERE customer_id = '{cid}')
                    / (SELECT sum(quantity_units) FROM core.fact_sell_in
                       WHERE customer_id = '{cid}' AND document_type = 'invoice'), 4)
                """,
                tolerance=0.0001,
            )
        )
    return truths


def truths_frame(truths: list[dict[str, object]]) -> pd.DataFrame:
    """Truths as a table (id, claim, value), e.g. for a lesson or a report."""
    return pd.DataFrame(truths)[["id", "claim", "value"]]
