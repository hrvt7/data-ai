"""Promotion evaluation (Phase 1, W12): did each promotion pay off?

For every promotion in ``core.fact_promo`` with an invoiced promo line (invoices only;
credit notes are returns, not demand):

* **Promo week** – the invoice lines that reference the promotion: units, net invoice
  EUR, COGS EUR (units × COGS per unit valid on the invoice date).
* **Baseline** – the non-promoted invoice lines of the same customer × SKU within
  ±28 days of the promo line (``BASELINE_WINDOW_DAYS``). Baseline units per order =
  their average quantity; baseline net price = their net EUR / their units. This is
  the same definition as the simulator truth ``promo_uplift_20pct_median``. A week
  without an order has no line and is therefore not in the average (the ordering
  rhythm is weekly). Without baseline lines the promotion is reported as
  *not evaluable*, never guessed.
* **Fee** – off-invoice terms tied to the promotion: SKU-specific marketing support of
  the same customer and SKU whose period lies inside the promotion (the display fee).

Measures (EUR):

    uplift                    = promo units / baseline units
    incremental_units         = promo units − baseline units
    investment_eur            = promo units × (baseline net price − promo net price)
                                (what the price cut cost on the promoted volume)
    baseline_contribution_eur = baseline units × (baseline net price − promo COGS/unit)
    promo_contribution_eur    = promo net − promo COGS − fee
    incremental_contribution_eur = promo_contribution − baseline_contribution
    roi                       = incremental_contribution / (investment + fee), if > 0

A promotion *paid off* when its incremental contribution is positive. Known limits
(``docs/metrics.md``): no post-promotion dip (forward buying) and no cannibalisation
of other SKUs; the baseline uses COGS of the promo date so that cost changes do not
move the result.

Money is ``Decimal`` (DuckDB DECIMAL values arrive in pandas as float64 and are
converted through their shortest text form, as in ``cri.metrics.waterfall``); rounding
once, at the end (cents; ratios to 4 places).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

__all__ = ["BASELINE_WINDOW_DAYS", "promo_evaluation", "promo_summary"]

BASELINE_WINDOW_DAYS = 28
CENT = Decimal("0.01")
RATIO = Decimal("0.0001")

_SQL = f"""
WITH inv AS (
    SELECT s.invoice_line_id, s.customer_id, s.sku_id, s.invoice_date, s.promo_id,
           s.quantity_units, s.net_invoice_amount_eur,
           s.quantity_units * c.cogs_per_unit_eur AS cogs_eur,
           c.cogs_per_unit_eur
    FROM core.fact_sell_in AS s
    LEFT JOIN core.fact_cogs AS c
        ON c.sku_id = s.sku_id
        AND s.invoice_date BETWEEN c.valid_from AND coalesce(c.valid_to, DATE '9999-12-31')
    WHERE s.document_type = 'invoice'
),
promo_lines AS (
    SELECT promo_id,
           min(invoice_date) AS invoice_date,
           sum(quantity_units) AS promo_units,
           sum(net_invoice_amount_eur) AS promo_net_eur,
           sum(cogs_eur) AS promo_cogs_eur,
           max(cogs_per_unit_eur) AS cogs_per_unit_eur,
           count(*) FILTER (WHERE cogs_eur IS NULL) AS missing_cogs
    FROM inv WHERE promo_id IS NOT NULL
    GROUP BY promo_id
),
baseline AS (
    SELECT p.promo_id,
           count(b.invoice_line_id) AS baseline_orders,
           sum(b.quantity_units) AS baseline_units_sum,
           sum(b.net_invoice_amount_eur) AS baseline_net_sum
    FROM core.fact_promo AS p
    JOIN promo_lines AS l USING (promo_id)
    LEFT JOIN inv AS b
        ON b.customer_id = p.customer_id AND b.sku_id = p.sku_id
        AND b.promo_id IS NULL
        AND abs(date_diff('day', l.invoice_date, b.invoice_date)) <= {BASELINE_WINDOW_DAYS}
    GROUP BY p.promo_id
),
fees AS (
    SELECT p.promo_id, sum(o.amount_eur) AS fee_eur
    FROM core.fact_promo AS p
    JOIN core.fact_off_invoice AS o
        ON o.customer_id = p.customer_id AND o.sku_id = p.sku_id
        AND o.allocation_basis = 'sku_specific' AND o.term_type = 'marketing_support'
        AND o.period_start >= p.start_date AND o.period_end <= p.end_date
    GROUP BY p.promo_id
)
SELECT p.promo_id, p.customer_id, p.sku_id, p.start_date, p.end_date, p.mechanic,
       p.depth_pct, l.invoice_date, l.promo_units, l.promo_net_eur, l.promo_cogs_eur,
       l.cogs_per_unit_eur, l.missing_cogs, coalesce(b.baseline_orders, 0) AS baseline_orders,
       b.baseline_units_sum, b.baseline_net_sum, coalesce(f.fee_eur, 0) AS fee_eur
FROM core.fact_promo AS p
JOIN promo_lines AS l USING (promo_id)
LEFT JOIN baseline AS b USING (promo_id)
LEFT JOIN fees AS f USING (promo_id)
ORDER BY p.start_date, p.promo_id
"""


def _d(value: object) -> Decimal:
    """DuckDB hands DECIMAL to pandas as float64; go through its shortest text form."""
    return Decimal(str(value))


def _q(value: Decimal | None, step: Decimal = CENT) -> Decimal | None:
    return None if value is None else value.quantize(step, ROUND_HALF_UP)


def promo_evaluation(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """One row per invoiced promotion with uplift, investment and incremental contribution.

    Raises ``ValueError`` when a promo line has no COGS (the result would be wrong).
    """
    rows = con.execute(_SQL).df()
    if (rows["missing_cogs"] > 0).any():
        missing = ", ".join(rows.loc[rows["missing_cogs"] > 0, "promo_id"].head(5))
        raise ValueError(f"Akciós számlasor önköltség nélkül ({missing}); az értékelés megáll.")
    out = []
    for r in rows.to_dict("records"):
        promo_units = Decimal(int(r["promo_units"]))
        promo_net = _d(r["promo_net_eur"])
        promo_cogs = _d(r["promo_cogs_eur"])
        fee = _d(r["fee_eur"])
        record = {
            k: r[k] for k in ("promo_id", "customer_id", "sku_id", "mechanic", "baseline_orders")
        } | {
            "start_date": r["start_date"].date().isoformat(),
            "end_date": r["end_date"].date().isoformat(),
            "depth_pct": Decimal(str(r["depth_pct"])).quantize(RATIO, ROUND_HALF_UP),
            "promo_units": int(promo_units),
            "promo_net_eur": _q(promo_net),
            "fee_eur": _q(fee),
            "promo_contribution_eur": _q(promo_net - promo_cogs - fee),
            "evaluable": bool(r["baseline_orders"]),
        }
        if r["baseline_orders"]:
            base_units_sum = Decimal(int(r["baseline_units_sum"]))
            base_units = base_units_sum / Decimal(int(r["baseline_orders"]))
            base_price = _d(r["baseline_net_sum"]) / base_units_sum
            promo_price = promo_net / promo_units
            cogs_unit = _d(r["cogs_per_unit_eur"])
            investment = promo_units * (base_price - promo_price)
            base_contrib = base_units * (base_price - cogs_unit)
            incremental = promo_net - promo_cogs - fee - base_contrib
            cost = investment + fee
            record |= {
                "baseline_units": _q(base_units, Decimal("0.01")),
                "uplift": _q(promo_units / base_units, RATIO),
                "incremental_units": _q(promo_units - base_units, Decimal("0.01")),
                "baseline_net_price_eur": _q(base_price, RATIO),
                "promo_net_price_eur": _q(promo_price, RATIO),
                "investment_eur": _q(investment),
                "baseline_contribution_eur": _q(base_contrib),
                "incremental_contribution_eur": _q(incremental),
                "roi": _q(incremental / cost, RATIO) if cost > 0 else None,
                "paid_off": incremental > 0,
            }
        else:
            record |= dict.fromkeys(
                (
                    "baseline_units", "uplift", "incremental_units", "baseline_net_price_eur",
                    "promo_net_price_eur", "investment_eur", "baseline_contribution_eur",
                    "incremental_contribution_eur", "roi", "paid_off",
                )
            )  # fmt: skip
        out.append(record)
    return pd.DataFrame(out)


def promo_summary(
    evaluation: pd.DataFrame, by: tuple[str, ...] = ("mechanic", "depth_pct")
) -> pd.DataFrame:
    """Promotions grouped by mechanic and depth: counts, median uplift, totals."""
    rows = []
    for key, group in evaluation.groupby(list(by), sort=True):
        key = key if isinstance(key, tuple) else (key,)
        ok = group[group["evaluable"]]
        uplifts = sorted(ok["uplift"])
        n = len(uplifts)
        median = (
            None
            if not n
            else uplifts[n // 2]
            if n % 2
            else ((uplifts[n // 2 - 1] + uplifts[n // 2]) / 2).quantize(RATIO, ROUND_HALF_UP)
        )
        rows.append(
            dict(zip(by, key, strict=True))
            | {
                "promo_count": len(group),
                "evaluable_count": n,
                "paid_off_count": int(ok["paid_off"].sum()),
                "median_uplift": median,
                "investment_eur": sum(ok["investment_eur"], Decimal(0)),
                "fee_eur": sum(group["fee_eur"], Decimal(0)),
                "incremental_contribution_eur": sum(ok["incremental_contribution_eur"], Decimal(0)),
            }
        )
    return pd.DataFrame(rows)
