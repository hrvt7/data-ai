"""Figures of the monthly Commercial Pulse (W19, ADR 0018).

One month (default: the newest in the data) against the previous month and the same
month a year earlier. Everything is a sum or ratio of engine measures
(``cri.metrics.waterfall``) or an existing metric filtered to the month (PVM, promotion
evaluation, late pass-through). No new business definition.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

from cri.metrics.leakage import late_pass_through
from cri.metrics.promo import promo_evaluation
from cri.metrics.pvm import PvmResult, pvm
from cri.metrics.waterfall import MEASURES, customer_profitability, price_waterfall
from cri.quality.quarantine import Coverage
from cri.report.coverage import report_coverage
from cri.report.model import share

__all__ = [
    "WATCH_MARGIN_DROP",
    "CustomerMonth",
    "PeriodTotals",
    "PromoMonth",
    "PulseData",
    "build_pulse",
    "change",
    "shift_month",
]

#: A customer is on the watch list when its margin fell by at least this much (share).
WATCH_MARGIN_DROP = Decimal("0.02")
RATIO = Decimal("0.0001")


def shift_month(month: str, months: int) -> str:
    """``2026-11`` shifted by ``months`` (may be negative)."""
    year, mon = (int(x) for x in month.split("-"))
    index = year * 12 + mon - 1 + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


@dataclass(frozen=True)
class PeriodTotals:
    """Waterfall totals of one month (None when the month has no data)."""

    month: str
    measures: dict[str, Decimal]
    units: int
    margin: Decimal | None
    discount_rate: Decimal | None


@dataclass(frozen=True)
class CustomerMonth:
    """One customer in the month, with the comparison month."""

    customer_id: str
    name: str
    net_invoice_eur: Decimal
    contribution_eur: Decimal
    margin: Decimal | None
    compare_net_invoice_eur: Decimal | None
    compare_margin: Decimal | None

    @property
    def margin_change(self) -> Decimal | None:
        if self.margin is None or self.compare_margin is None:
            return None
        return self.margin - self.compare_margin


@dataclass(frozen=True)
class PromoMonth:
    """Promotions that started in the month."""

    count: int
    evaluable: int
    paid_off: int
    incremental_contribution_eur: Decimal
    investment_eur: Decimal
    fee_eur: Decimal
    worst: list[dict[str, object]]


@dataclass(frozen=True)
class PulseData:
    """Everything the Commercial Pulse shows."""

    month: str
    first_month: str
    current: PeriodTotals
    previous: PeriodTotals | None
    last_year: PeriodTotals | None
    compare: str  # "last_year" or "previous"
    bridge: PvmResult | None
    customers: list[CustomerMonth]
    watch: list[CustomerMonth]
    promo: PromoMonth | None
    pass_through_open: list[dict[str, object]]
    pass_through_month_eur: Decimal
    trend: list[PeriodTotals]
    customer_names: dict[str, str]
    sku_names: dict[str, str]
    #: What the figures rest on (ADR 0021); None for a database built before it.
    coverage: Coverage | None = None


def _totals(waterfall: pd.DataFrame, month: str) -> PeriodTotals | None:
    rows = waterfall[waterfall["month"] == month]
    if rows.empty:
        return None
    measures = {m: sum(rows[m], Decimal(0)) for m in MEASURES if m.endswith("_eur")}
    return PeriodTotals(
        month=month,
        measures=measures,
        units=int(rows["units"].sum()),
        margin=share(measures["contribution_eur"], measures["net_invoice_eur"]),
        discount_rate=share(
            measures["price_deviation_eur"] + measures["on_invoice_discount_eur"],
            measures["list_revenue_eur"],
        ),
    )


def _customers(
    waterfall: pd.DataFrame, month: str, compare: str, names: dict[str, str]
) -> list[CustomerMonth]:
    def by_customer(m: str) -> pd.DataFrame:
        rows = waterfall[waterfall["month"] == m]
        if rows.empty:
            return pd.DataFrame()
        return customer_profitability(rows, ("customer_id",)).set_index("customer_id")

    now, before = by_customer(month), by_customer(compare)
    out = []
    for customer, row in now.iterrows():
        old = before.loc[customer] if customer in before.index else None
        out.append(
            CustomerMonth(
                customer_id=customer,
                name=names[customer],
                net_invoice_eur=row["net_invoice_eur"],
                contribution_eur=row["contribution_eur"],
                margin=row["contribution_margin"],
                compare_net_invoice_eur=None if old is None else old["net_invoice_eur"],
                compare_margin=None if old is None else old["contribution_margin"],
            )
        )
    return sorted(out, key=lambda c: (-c.net_invoice_eur, c.customer_id))


def _promo(con: duckdb.DuckDBPyConnection, month: str, names: dict[str, str]) -> PromoMonth | None:
    ev = promo_evaluation(con)
    if ev.empty:
        return None
    rows = ev[ev["start_date"].str[:7] == month]
    if rows.empty:
        return None
    ok = rows[rows["evaluable"]]
    worst = ok.sort_values(["incremental_contribution_eur", "promo_id"]).head(5)
    return PromoMonth(
        count=len(rows),
        evaluable=len(ok),
        paid_off=int(ok["paid_off"].sum()),
        incremental_contribution_eur=sum(ok["incremental_contribution_eur"], Decimal(0)),
        investment_eur=sum(ok["investment_eur"], Decimal(0)),
        fee_eur=sum(rows["fee_eur"], Decimal(0)),
        worst=[
            {
                "promo_id": r["promo_id"],
                "customer": names[r["customer_id"]],
                "sku_id": r["sku_id"],
                "mechanic": r["mechanic"],
                "depth_pct": r["depth_pct"],
                "incremental_contribution_eur": r["incremental_contribution_eur"],
            }
            for r in worst.to_dict("records")
            if r["incremental_contribution_eur"] < 0
        ],
    )


def _pass_through(
    con: duckdb.DuckDBPyConnection, month: str, names: dict[str, str]
) -> tuple[list[dict[str, object]], Decimal]:
    """Customers with increases still not passed through at the end of the month (SKU
    count, longest days open), and the leakage of the increases that started in the month."""
    findings = late_pass_through(con)
    if findings.empty:
        return [], Decimal(0)
    end = pd.Timestamp(f"{month}-01") + pd.offsets.MonthEnd(0)
    by_customer: dict[str, dict[str, object]] = {}
    for r in findings.to_dict("records"):
        start = pd.Timestamp(r["increase_date"])
        if start > end:
            continue
        first = r["first_new_price_date"]
        if first is None or pd.isna(first) or pd.Timestamp(first) > end:
            case = by_customer.setdefault(
                r["customer_id"],
                {"customer": names[r["customer_id"]], "sku_count": 0, "days_open": 0,
                 "increase_date": start.date().isoformat()},
            )  # fmt: skip
            case["sku_count"] += 1
            case["days_open"] = max(case["days_open"], (end - start).days)
    open_cases = sorted(by_customer.values(), key=lambda c: (-c["days_open"], c["customer"]))
    in_month = findings[findings["increase_date"].map(lambda d: d.isoformat()[:7] == month)]
    leakage = sum(
        (v for v in in_month["leakage_eur"] if v is not None and not pd.isna(v)), Decimal(0)
    )
    return open_cases, leakage


def build_pulse(con: duckdb.DuckDBPyConnection, month: str | None = None) -> PulseData:
    """The Commercial Pulse of ``month`` (``YYYY-MM``; default: the newest month).

    Raises ``ValueError`` when the month has no invoice lines.
    """
    waterfall = price_waterfall(con)
    if waterfall.empty:
        raise ValueError("No invoice lines in the core layer: there is nothing to report.")
    months = sorted(set(waterfall["month"]))
    month = month or months[-1]
    current = _totals(waterfall, month)
    if current is None:
        raise ValueError(f"No invoice lines in {month}.")
    previous = _totals(waterfall, shift_month(month, -1))
    last_year = _totals(waterfall, shift_month(month, -12))
    compare = "last_year" if last_year is not None else "previous"
    compare_month = shift_month(month, -12 if compare == "last_year" else -1)
    names = dict(con.execute("SELECT customer_id, customer_name FROM core.dim_customer").fetchall())
    bridge = None
    if (last_year or previous) is not None:
        bridge = pvm(waterfall, (compare_month, compare_month), (month, month))
    customers = _customers(waterfall, month, compare_month, names)
    watch = [
        c
        for c in customers
        if (c.margin is not None and c.margin < 0)
        or (c.margin_change is not None and c.margin_change <= -WATCH_MARGIN_DROP)
    ]
    open_cases, leakage = _pass_through(con, month, names)
    return PulseData(
        month=month,
        first_month=months[0],
        current=current,
        previous=previous,
        last_year=last_year,
        compare=compare,
        bridge=bridge,
        customers=customers,
        watch=sorted(watch, key=lambda c: (c.margin_change or Decimal(0), c.customer_id)),
        promo=_promo(con, month, names),
        pass_through_open=open_cases,
        pass_through_month_eur=leakage,
        customer_names=names,
        sku_names=dict(con.execute("SELECT sku_id, sku_name FROM core.dim_product").fetchall()),
        trend=[
            t
            for m in months
            if shift_month(month, -12) <= m <= month and (t := _totals(waterfall, m)) is not None
        ],
        coverage=report_coverage(con),
    )


def change(new: Decimal, old: Decimal | None) -> Decimal | None:
    """Relative change ``new / old − 1`` to 4 places; None without a base."""
    if old is None or not old:
        return None
    return (new / old - 1).quantize(RATIO, ROUND_HALF_UP)
