"""Content of the Net Revenue Check report (W15), computed from the core layer.

Nothing here is a new business definition: every figure comes from
``cri.metrics`` (waterfall, profitability, PVM, promotions, late pass-through) or is a
share of two of those figures. Money stays ``Decimal`` and unrounded; rounding for
display happens once, in ``cri.report.texts`` (ADR 0014).

The *key findings* are rules, not prose: each one is a key plus the computed values
it rests on; ``cri.report.texts`` turns it into a German or Hungarian sentence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

from cri.metrics.leakage import late_pass_through, leakage_by_customer
from cri.metrics.promo import promo_evaluation, promo_summary
from cri.metrics.pvm import COMPONENTS, pvm
from cri.metrics.waterfall import (
    MEASURES,
    customer_profitability,
    price_waterfall,
    unallocated_off_invoice,
)
from cri.views import pvm_presets

__all__ = [
    "WATERFALL_STEPS",
    "CustomerRow",
    "DataInfo",
    "Finding",
    "PassThroughRow",
    "PromoRow",
    "PvmItem",
    "PvmSection",
    "ReportData",
    "WaterfallStep",
    "build_report",
    "share",
]

RATIO = Decimal("0.0001")

#: The waterfall as printed: (measure, kind). Totals are levels, deductions are steps.
WATERFALL_STEPS: tuple[tuple[str, str], ...] = (
    ("list_revenue_eur", "total"),
    ("price_deviation_eur", "deduction"),
    ("gross_amount_eur", "total"),
    ("on_invoice_discount_eur", "deduction"),
    ("net_invoice_eur", "total"),
    ("off_invoice_eur", "deduction"),
    ("net_net_eur", "total"),
    ("cogs_eur", "deduction"),
    ("contribution_eur", "total"),
)

#: How many PVM items the report lists.
PVM_TOP = 10


def share(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    """``numerator / denominator`` to 4 places (half up); None when the base is zero."""
    if not denominator:
        return None
    return (Decimal(numerator) / Decimal(denominator)).quantize(RATIO, ROUND_HALF_UP)


@dataclass(frozen=True)
class WaterfallStep:
    """One printed step of the total price waterfall."""

    measure: str
    kind: str
    amount_eur: Decimal
    share_of_list: Decimal | None


@dataclass(frozen=True)
class CustomerRow:
    """Profitability of one customer over the whole period."""

    customer_id: str
    name: str
    channel: str
    currency: str
    list_revenue_eur: Decimal
    net_invoice_eur: Decimal
    net_net_eur: Decimal
    contribution_eur: Decimal
    discount_rate: Decimal | None
    off_invoice_rate: Decimal | None
    contribution_margin: Decimal | None


@dataclass(frozen=True)
class PvmItem:
    """A customer × SKU that moved revenue most between the two periods."""

    customer_name: str
    sku_name: str
    change_eur: Decimal
    components: dict[str, Decimal]


@dataclass(frozen=True)
class PvmSection:
    """The price–volume–mix bridge of the main comparison."""

    preset: str
    base: tuple[str, str]
    current: tuple[str, str]
    base_revenue_eur: Decimal
    current_revenue_eur: Decimal
    change_eur: Decimal
    components: dict[str, Decimal]
    top_items: list[PvmItem]


@dataclass(frozen=True)
class PromoRow:
    """Promotions of one mechanic and depth."""

    mechanic: str
    depth_pct: Decimal
    promo_count: int
    evaluable_count: int
    paid_off_count: int
    median_uplift: Decimal | None
    investment_eur: Decimal
    fee_eur: Decimal
    incremental_contribution_eur: Decimal


@dataclass(frozen=True)
class PassThroughRow:
    """Late pass-through of one list price increase at one customer."""

    customer_name: str
    increase_date: str
    sku_count: int
    late_sku_count: int
    not_passed_through_count: int
    delay_days: int | None
    leakage_eur: Decimal


@dataclass(frozen=True)
class DataInfo:
    """What the analysis rests on (method page)."""

    first_month: str
    last_month: str
    invoice_lines: int
    credit_note_lines: int
    customer_count: int
    sku_count: int
    currencies: list[tuple[str, str, int]]
    unallocated_off_invoice_count: int
    unallocated_off_invoice_eur: Decimal


@dataclass(frozen=True)
class Finding:
    """A key finding: a text key and the computed values it states."""

    key: str
    values: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ReportData:
    """Everything the Net Revenue Check report prints, in EUR, unrounded."""

    data: DataInfo
    totals: dict[str, Decimal]
    waterfall: list[WaterfallStep]
    customers: list[CustomerRow]
    pvm: PvmSection | None
    promotions: list[PromoRow]
    promo_totals: dict[str, object] | None
    pass_through: list[PassThroughRow]
    pass_through_totals: dict[str, object] | None
    findings: list[Finding]


def _dec(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _data_info(con: duckdb.DuckDBPyConnection, months: list[str]) -> DataInfo:
    lines = dict(
        con.execute("SELECT document_type, count(*) FROM core.fact_sell_in GROUP BY ALL").fetchall()
    )
    currencies = con.execute(
        """
        SELECT currency, fx_rate_source, count(*) AS line_count
        FROM core.fact_sell_in GROUP BY currency, fx_rate_source
        ORDER BY currency <> 'EUR', currency, fx_rate_source
        """
    ).fetchall()
    customers, skus = con.execute(
        "SELECT count(DISTINCT customer_id), count(DISTINCT sku_id) FROM core.fact_sell_in"
    ).fetchone()
    unallocated = unallocated_off_invoice(con)
    return DataInfo(
        first_month=min(months),
        last_month=max(months),
        invoice_lines=int(lines.get("invoice", 0)),
        credit_note_lines=int(lines.get("credit_note", 0)),
        customer_count=int(customers),
        sku_count=int(skus),
        currencies=[(c, s, int(n)) for c, s, n in currencies],
        unallocated_off_invoice_count=len(unallocated),
        unallocated_off_invoice_eur=sum((_dec(v) for v in unallocated["amount_eur"]), Decimal(0)),
    )


def _customers(
    waterfall: pd.DataFrame, names: dict[str, tuple[str, str, str]]
) -> list[CustomerRow]:
    rows = []
    for r in customer_profitability(waterfall, ("customer_id",)).to_dict("records"):
        name, channel, currency = names[r["customer_id"]]
        rows.append(
            CustomerRow(
                customer_id=r["customer_id"],
                name=name,
                channel=channel,
                currency=currency,
                list_revenue_eur=r["list_revenue_eur"],
                net_invoice_eur=r["net_invoice_eur"],
                net_net_eur=r["net_net_eur"],
                contribution_eur=r["contribution_eur"],
                discount_rate=r["discount_rate"],
                off_invoice_rate=share(r["off_invoice_eur"], r["net_invoice_eur"]),
                contribution_margin=r["contribution_margin"],
            )
        )
    return sorted(rows, key=lambda c: (-c.net_invoice_eur, c.customer_id))


def _pvm(
    waterfall: pd.DataFrame, customer_names: dict[str, str], sku_names: dict[str, str]
) -> PvmSection | None:
    presets = pvm_presets(sorted(set(waterfall["month"])))
    if not presets:
        return None
    preset = presets[0]
    result = pvm(waterfall, tuple(preset["base"]), tuple(preset["current"]))
    items = result.items.assign(abs_change=result.items["change_eur"].map(abs))
    biggest = items.sort_values(
        ["abs_change", "customer_id", "sku_id"], ascending=[False, True, True]
    ).head(PVM_TOP)
    return PvmSection(
        preset=preset["id"],
        base=tuple(result.base),
        current=tuple(result.current),
        base_revenue_eur=result.base_revenue_eur,
        current_revenue_eur=result.current_revenue_eur,
        change_eur=result.change_eur,
        components=dict(result.components),
        top_items=[
            PvmItem(
                customer_name=customer_names[row["customer_id"]],
                sku_name=sku_names[row["sku_id"]],
                change_eur=row["change_eur"],
                components={c: row[f"{c}_eur"] for c in COMPONENTS},
            )
            for row in biggest.to_dict("records")
        ],
    )


def _promotions(con: duckdb.DuckDBPyConnection) -> tuple[list[PromoRow], dict | None]:
    evaluation = promo_evaluation(con)
    if evaluation.empty:
        return [], None
    rows = [
        PromoRow(
            mechanic=r["mechanic"],
            depth_pct=_dec(r["depth_pct"]),
            promo_count=int(r["promo_count"]),
            evaluable_count=int(r["evaluable_count"]),
            paid_off_count=int(r["paid_off_count"]),
            median_uplift=None if r["median_uplift"] is None else _dec(r["median_uplift"]),
            investment_eur=r["investment_eur"],
            fee_eur=r["fee_eur"],
            incremental_contribution_eur=r["incremental_contribution_eur"],
        )
        for r in promo_summary(evaluation).to_dict("records")
    ]
    totals = {
        "promo_count": sum(r.promo_count for r in rows),
        "evaluable_count": sum(r.evaluable_count for r in rows),
        "paid_off_count": sum(r.paid_off_count for r in rows),
        "investment_eur": sum((r.investment_eur for r in rows), Decimal(0)),
        "fee_eur": sum((r.fee_eur for r in rows), Decimal(0)),
        "incremental_contribution_eur": sum(
            (r.incremental_contribution_eur for r in rows), Decimal(0)
        ),
    }
    return rows, totals


def _pass_through(
    con: duckdb.DuckDBPyConnection, customer_names: dict[str, str]
) -> tuple[list[PassThroughRow], dict | None]:
    findings = late_pass_through(con)
    if findings.empty:
        return [], None
    summary = leakage_by_customer(findings)
    rows = [
        PassThroughRow(
            customer_name=customer_names[r["customer_id"]],
            increase_date=r["increase_date"].isoformat(),
            sku_count=int(r["sku_count"]),
            late_sku_count=int(r["late_sku_count"]),
            not_passed_through_count=int(r["not_passed_through_count"]),
            delay_days=None
            if r["delay_days"] is None or pd.isna(r["delay_days"])
            else int(r["delay_days"]),
            leakage_eur=r["leakage_eur"],
        )
        for r in summary.to_dict("records")
    ]
    affected = [r for r in rows if r.late_sku_count or r.not_passed_through_count]
    delays = [r.delay_days for r in affected if r.delay_days is not None]
    totals = {
        "leakage_eur": sum((r.leakage_eur for r in rows), Decimal(0)),
        "increase_count": len({r.increase_date for r in rows}),
        "affected_count": len(affected),
        "customer_count": len({r.customer_name for r in affected}),
        "pair_count": len(rows),
        "max_delay_days": max(delays) if delays else None,
        "open_count": sum(r.not_passed_through_count for r in rows),
    }
    return rows, totals


def _findings(report: ReportData) -> list[Finding]:
    t = report.totals
    out = [
        Finding(
            "gap",
            {
                "amount": t["list_revenue_eur"] - t["net_net_eur"],
                "share": share(t["list_revenue_eur"] - t["net_net_eur"], t["list_revenue_eur"]),
                "off_invoice": t["off_invoice_eur"],
                "off_invoice_share": share(t["off_invoice_eur"], t["net_invoice_eur"]),
            },
        )
    ]
    with_margin = [c for c in report.customers if c.contribution_margin is not None]
    if len(with_margin) > 1:
        low = min(with_margin, key=lambda c: (c.contribution_margin, c.customer_id))
        out.append(
            Finding(
                "margin_negative" if low.contribution_margin < 0 else "margin_low",
                {
                    "customer": low.name,
                    "margin": low.contribution_margin,
                    "total_margin": share(t["contribution_eur"], t["net_invoice_eur"]),
                    "discount_rate": low.discount_rate,
                    "contribution": low.contribution_eur,
                },
            )
        )
    pt = report.pass_through_totals
    if pt is not None:
        if pt["affected_count"]:
            out.append(Finding("pass_through", dict(pt)))
        else:
            out.append(Finding("pass_through_none", {"increase_count": pt["increase_count"]}))
    promo = report.promo_totals
    if promo is not None and promo["evaluable_count"]:
        out.append(Finding("promotions", dict(promo)))
    if report.pvm is not None:
        driver = max(report.pvm.components.items(), key=lambda kv: (abs(kv[1]), kv[0]))
        out.append(
            Finding(
                "pvm",
                {
                    "preset": report.pvm.preset,
                    "change": report.pvm.change_eur,
                    "change_share": share(report.pvm.change_eur, report.pvm.base_revenue_eur),
                    "driver": driver[0],
                    "driver_amount": driver[1],
                },
            )
        )
    return out


def build_report(con: duckdb.DuckDBPyConnection) -> ReportData:
    """Compute the report content from a database with a loaded core layer.

    Raises ``ValueError`` when there are no invoice lines: an empty report would look
    like a result (CLAUDE.md 4.6).
    """
    waterfall = price_waterfall(con)
    if waterfall.empty:
        raise ValueError("No invoice lines in the core layer: there is nothing to report.")
    customers = con.execute(
        "SELECT customer_id, customer_name, channel, invoice_currency FROM core.dim_customer"
    ).fetchall()
    names = {c: (n, ch, cur) for c, n, ch, cur in customers}
    customer_names = {c: n for c, (n, _, _) in names.items()}
    sku_names = dict(con.execute("SELECT sku_id, sku_name FROM core.dim_product").fetchall())

    totals = {m: sum(waterfall[m], Decimal(0)) for m in MEASURES if m.endswith("_eur")}
    totals["units"] = int(waterfall["units"].sum())
    steps = [
        WaterfallStep(m, kind, totals[m], share(totals[m], totals["list_revenue_eur"]))
        for m, kind in WATERFALL_STEPS
    ]
    promotions, promo_totals = _promotions(con)
    pass_through, pass_through_totals = _pass_through(con, customer_names)
    report = ReportData(
        data=_data_info(con, sorted(set(waterfall["month"]))),
        totals=totals,
        waterfall=steps,
        customers=_customers(waterfall, names),
        pvm=_pvm(waterfall, customer_names, sku_names),
        promotions=promotions,
        promo_totals=promo_totals,
        pass_through=pass_through,
        pass_through_totals=pass_through_totals,
        findings=[],
    )
    report.findings.extend(_findings(report))
    return report
