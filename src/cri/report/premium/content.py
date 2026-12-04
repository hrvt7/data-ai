"""Figures of the premium Net Revenue Check (W17, ADR 0016).

Everything comes from the engine: the report content (``cri.report.model``), the
opportunity sizing (``cri.metrics.opportunity``) and two views defined here as ratios
of engine measures – the net-net price band of the top SKU and the focus customer.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import duckdb
import pandas as pd

from cri.metrics.opportunity import OpportunitySummary, opportunity_sizing
from cri.metrics.promo import promo_evaluation, promo_summary
from cri.metrics.waterfall import MEASURES, customer_profitability, price_waterfall
from cri.quality.quarantine import Coverage
from cri.report.coverage import report_coverage
from cri.report.model import ReportData, build_report, share

__all__ = ["BandRow", "FocusCustomer", "PremiumData", "build_premium", "price_band"]


@dataclass(frozen=True)
class BandRow:
    """Net-net and list price per unit of one customer for one SKU."""

    customer_id: str
    customer_name: str
    units: int
    net_net_per_unit: Decimal
    list_per_unit: Decimal


@dataclass(frozen=True)
class FocusCustomer:
    """The customer with the lowest contribution margin: the negotiation page."""

    customer_id: str
    name: str
    steps: dict[str, Decimal]
    margin: Decimal | None
    discount_rate: Decimal | None
    off_invoice_rate: Decimal | None
    benchmark_rate: Decimal | None
    promo: dict[str, object] | None
    pass_delay_days: int | None
    pass_leakage_eur: Decimal | None


@dataclass(frozen=True)
class PremiumData:
    """Everything the premium report shows."""

    report: ReportData
    opportunity: OpportunitySummary
    band_sku: str | None
    band: list[BandRow]
    focus: FocusCustomer | None
    customer_names: dict[str, str]
    #: What the figures rest on (ADR 0021); None for a database built before it.
    coverage: Coverage | None = None


def price_band(waterfall: pd.DataFrame, names: dict[str, str]) -> tuple[str | None, list[BandRow]]:
    """Top SKU by net-net revenue and its net-net / list price per unit by customer.

    Customers with no positive units are left out (no unit price). Sorted from the
    highest net-net price to the lowest. Fewer than two customers: no band.
    """
    if waterfall.empty:
        return None, []
    revenue = waterfall.groupby("sku_id")["net_net_eur"].sum()
    sku = max(revenue.index, key=lambda s: (revenue[s], s))
    rows = (
        waterfall[waterfall["sku_id"] == sku]
        .groupby("customer_id")[["units", "list_revenue_eur", "net_net_eur"]]
        .sum()
    )
    band = [
        BandRow(
            customer_id=c,
            customer_name=names[c],
            units=int(r["units"]),
            net_net_per_unit=r["net_net_eur"] / Decimal(int(r["units"])),
            list_per_unit=r["list_revenue_eur"] / Decimal(int(r["units"])),
        )
        for c, r in rows.iterrows()
        if int(r["units"]) > 0
    ]
    band.sort(key=lambda b: (-b.net_net_per_unit, b.customer_id))
    return (sku, band) if len(band) >= 2 else (None, [])


def _focus(
    con: duckdb.DuckDBPyConnection,
    waterfall: pd.DataFrame,
    report: ReportData,
    opportunity: OpportunitySummary,
) -> FocusCustomer | None:
    rows = [c for c in report.customers if c.contribution_margin is not None]
    if len(rows) < 2:
        return None
    worst = min(rows, key=lambda c: (c.contribution_margin, c.customer_id))
    totals = customer_profitability(waterfall, ("customer_id",)).set_index("customer_id")
    row = totals.loc[worst.customer_id]
    steps = {m: row[m] for m in MEASURES if m.endswith("_eur")}
    excess = next(
        (
            i
            for i in opportunity.items
            if i.lever == "off_invoice_excess" and i.scope == worst.customer_id
        ),
        None,
    )
    evaluation = promo_evaluation(con)
    promo = None
    if not evaluation.empty:
        summary = promo_summary(evaluation, ("customer_id",)).set_index("customer_id")
        if worst.customer_id in summary.index:
            r = summary.loc[worst.customer_id]
            promo = {
                "promo_count": int(r["promo_count"]),
                "evaluable_count": int(r["evaluable_count"]),
                "paid_off_count": int(r["paid_off_count"]),
                "incremental_contribution_eur": r["incremental_contribution_eur"],
            }
    passes = [p for p in report.pass_through if p.customer_name == worst.name]
    late = [p for p in passes if p.late_sku_count or p.not_passed_through_count]
    return FocusCustomer(
        customer_id=worst.customer_id,
        name=worst.name,
        steps=steps,
        margin=worst.contribution_margin,
        discount_rate=worst.discount_rate,
        off_invoice_rate=share(row["off_invoice_eur"], row["net_invoice_eur"]),
        benchmark_rate=excess.basis["benchmark_rate"] if excess else None,
        promo=promo,
        pass_delay_days=max((p.delay_days for p in late if p.delay_days is not None), default=None),
        pass_leakage_eur=sum((p.leakage_eur for p in late), Decimal(0)) if late else None,
    )


def build_premium(con: duckdb.DuckDBPyConnection) -> PremiumData:
    """Compute the premium report figures from a database with a loaded core layer."""
    report = build_report(con)
    opportunity = opportunity_sizing(con)
    waterfall = price_waterfall(con)
    names = dict(con.execute("SELECT customer_id, customer_name FROM core.dim_customer").fetchall())
    sku_names = dict(con.execute("SELECT sku_id, sku_name FROM core.dim_product").fetchall())
    sku, band = price_band(waterfall, names)
    return PremiumData(
        report=report,
        opportunity=opportunity,
        band_sku=sku_names[sku] if sku else None,
        band=band,
        focus=_focus(con, waterfall, report, opportunity),
        customer_names=names,
        coverage=report_coverage(con),
    )
