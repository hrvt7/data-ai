"""Display-ready views of engine results (JSON-friendly dictionaries).

Shared by the frontend demo export (``cri.frontend_demo``) and the HTTP API
(``cri.api``), so both serve exactly the same shapes. Nothing here defines a new
business figure: the measures come from ``cri.metrics.waterfall``; this module only
groups them, rounds them for display and converts types for JSON.
"""

from __future__ import annotations

import json
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import duckdb
import pandas as pd

from cri.load import raw_columns
from cri.metrics.leakage import late_pass_through, leakage_by_customer
from cri.metrics.opportunity import opportunity_sizing
from cri.metrics.promo import promo_evaluation, promo_summary
from cri.metrics.pvm import COMPONENTS, PvmResult, pvm
from cri.metrics.waterfall import MEASURES, customer_profitability, price_waterfall
from cri.quality.categories import CATEGORIES, SEVERITY
from cri.workspace.template import OPTIONAL_TABLES, REQUIRED_TABLES

__all__ = [
    "RATIOS",
    "activity_view",
    "dataset_view",
    "pass_through_view",
    "promotions_view",
    "pvm_presets",
    "pvm_view",
    "quality_view",
    "template_view",
    "upload_view",
]

RATIOS: tuple[str, ...] = ("discount_rate", "contribution_margin")

_UPLOAD_FIELDS = (
    "upload_id",
    "label",
    "status",
    "message",
    "created_at",
    "processed_at",
    "finding_count",
    "file_count",
    "size_bytes",
    "run_id",
)


def _num(value: object, places: int = 2) -> float | int | None:
    """Round a Decimal or float half-up for display; None and NaN become None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, int):
        return value
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, ROUND_HALF_UP))


def records(frame: pd.DataFrame, ratios: tuple[str, ...] = RATIOS) -> list[dict]:
    """Convert a measure frame to JSON records: units int, money 2 dp, ratios 4 dp."""
    out = []
    for row in frame.to_dict("records"):
        record = {}
        for key, value in row.items():
            if key == "units":
                record[key] = int(value)
            elif key in ratios or key == "net_price_per_unit_eur":
                record[key] = _num(value, 4)
            elif key.endswith("_eur"):
                record[key] = _num(value)
            else:
                record[key] = value
        out.append(record)
    return out


def _iso(value: object) -> str | None:
    return value.isoformat() if value is not None and hasattr(value, "isoformat") else value


def upload_view(upload: dict) -> dict:
    """The upload summary the frontend shows (UploadSummary)."""
    view = {key: upload.get(key) for key in _UPLOAD_FIELDS}
    view["created_at"] = _iso(view["created_at"])
    view["processed_at"] = _iso(view["processed_at"])
    return view


def activity_view(events: list[dict], upload: dict) -> list[dict]:
    """Processing-log events of one upload (ActivityEvent)."""
    return [
        {
            "upload_id": upload["upload_id"],
            "label": upload["label"],
            "at": _iso(event["logged_at"]),
            "level": event["level"],
            "step": event["step"],
            "message": event["message"],
        }
        for event in events
    ]


def quality_view(quality: dict, upload: dict) -> dict:
    """Quality summary of one processed upload from its ``quality.json`` (QualityReport)."""
    findings = quality["findings"]
    finding_rows = {(f["table"], f["source_row"]) for f in findings}
    total_rows = sum(quality["row_counts"].values())
    by_category = Counter(f["category"] for f in findings)
    return {
        "upload_id": upload["upload_id"],
        "status": upload["status"],
        "row_counts": quality["row_counts"],
        "total_rows": total_rows,
        "invalid_rows": len(finding_rows),
        "valid_rows": total_rows - len(finding_rows),
        "finding_count": len(findings),
        "categories": [
            {
                "id": cat,
                "label": label,
                "severity": SEVERITY[cat],
                "rules": list(rules),
                "count": by_category.get(cat, 0),
            }
            for cat, (label, rules) in CATEGORIES.items()
        ],
        "findings": [
            {"handling": None} | f | {"severity": SEVERITY[f["category"]]} for f in findings
        ],
        "coverage": quality.get("coverage"),  # ADR 0021; absent in older quality.json files
    }


def read_quality(folder: Path) -> dict:
    """Read ``quality.json`` written by the pipeline for one upload."""
    return json.loads((folder / "quality.json").read_text("utf-8"))


def template_view() -> dict:
    """The CRI upload template: required and optional tables with their columns."""
    return {
        "required": list(REQUIRED_TABLES),
        "optional": list(OPTIONAL_TABLES),
        "columns": raw_columns(),
    }


def _shift(month: str, months: int) -> str:
    year, mon = (int(x) for x in month.split("-"))
    index = year * 12 + mon - 1 + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def pvm_presets(months: list[str]) -> list[dict]:
    """Standard comparisons that the data supports (newest month = ``months[-1]``)."""
    if not months:
        return []
    first, last = min(months), max(months)
    candidates = [
        ("last12_vs_prev12", "Utolsó 12 hónap az előző 12 hónaphoz", 12, 12),
        ("last3_vs_ly", "Utolsó 3 hónap az egy évvel korábbihoz", 3, 12),
        ("last1_vs_ly", "Utolsó hónap az egy évvel korábbihoz", 1, 12),
        ("last1_vs_prev1", "Utolsó hónap az előzőhöz", 1, 1),
    ]
    presets = []
    for preset_id, label, length, back in candidates:
        current = (_shift(last, -(length - 1)), last)
        base = (_shift(current[0], -back), _shift(last, -back))
        if base[0] >= first:
            presets.append({"id": preset_id, "label": label, "base": base, "current": current})
    return presets


def pvm_view(result: PvmResult, preset: dict, top: int = 15) -> dict:
    """One PVM bridge for display: totals, components and the items that moved most."""
    items = result.items.assign(abs_change=result.items["change_eur"].map(abs))
    biggest = items.sort_values(
        ["abs_change", *result.by], ascending=[False, *[True] * len(result.by)]
    )
    money = ["base_revenue_eur", "current_revenue_eur", "change_eur"] + [
        f"{c}_eur" for c in COMPONENTS
    ]
    return {
        "id": preset["id"],
        "label": preset["label"],
        "base": {"first_month": result.base[0], "last_month": result.base[1]},
        "current": {"first_month": result.current[0], "last_month": result.current[1]},
        "by": list(result.by),
        "base_revenue_eur": _num(result.base_revenue_eur),
        "current_revenue_eur": _num(result.current_revenue_eur),
        "change_eur": _num(result.change_eur),
        "components": {k: _num(v) for k, v in result.components.items()},
        "item_count": len(items),
        "top_items": [
            {k: row[k] for k in result.by}
            | {"base_units": int(row["base_units"]), "current_units": int(row["current_units"])}
            | {k: _num(row[k]) for k in money}
            for row in biggest.head(top).to_dict("records")
        ],
    }


_PROMO_FIELDS = (
    "promo_id", "customer_id", "sku_id", "start_date", "end_date", "mechanic", "depth_pct",
    "evaluable", "promo_units", "baseline_units", "uplift", "investment_eur", "fee_eur",
    "incremental_contribution_eur", "roi", "paid_off",
)  # fmt: skip


def _plain(key: str, value: object) -> object:
    if value is None or isinstance(value, bool | str):
        return value
    if key in (
        "promo_units",
        "baseline_orders",
        "promo_count",
        "evaluable_count",
        "paid_off_count",
    ):
        return int(value)
    if key.endswith("_eur"):
        return _num(value)
    if hasattr(value, "is_integer") or isinstance(value, Decimal):
        return _num(value, 4)
    return value


def promotions_view(con: duckdb.DuckDBPyConnection) -> dict:
    """Promotion evaluation: every promotion plus summaries by mechanic × depth and customer."""
    evaluation = promo_evaluation(con)
    if evaluation.empty:
        return {"promotions": [], "by_mechanic": [], "by_customer": []}

    def rows(frame: pd.DataFrame, fields: tuple[str, ...] | None = None) -> list[dict]:
        cols = list(fields) if fields else list(frame.columns)
        return [{k: _plain(k, r[k]) for k in cols} for r in frame.to_dict("records")]

    return {
        "promotions": rows(evaluation, _PROMO_FIELDS),
        "by_mechanic": rows(promo_summary(evaluation)),
        "by_customer": rows(promo_summary(evaluation, ("customer_id",))),
    }


def _cell(key: str, value: object) -> object:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if key.endswith("_eur"):
        return _num(value)
    if key in ("old_price", "new_price"):
        return _num(value, 4)
    if isinstance(value, float | int) and not isinstance(value, bool):
        return int(value)
    return value


def pass_through_view(con: duckdb.DuckDBPyConnection) -> dict:
    """Late pass-through of list price increases: findings and per-customer summary."""
    findings = late_pass_through(con)
    if findings.empty:
        return {"findings": [], "by_customer": []}
    summary = leakage_by_customer(findings)
    return {
        "findings": [
            {k: _cell(k, v) for k, v in row.items()}
            for row in findings[findings["status"] != "on_time"].to_dict("records")
        ],
        "by_customer": [{k: _cell(k, v) for k, v in r.items()} for r in summary.to_dict("records")],
    }


def headlines_view(con: duckdb.DuckDBPyConnection) -> dict:
    """Headline totals for the web app's findings layer (UI audit, step 2).

    The UI shows one headline figure and one finding per screen; every total in them
    comes from here, so the frontend only selects and quotes, it never adds up.
    """
    evaluation = promo_evaluation(con)
    evaluable = evaluation[evaluation["evaluable"]] if not evaluation.empty else evaluation
    paid = evaluable[evaluable["paid_off"] == True] if not evaluable.empty else evaluable  # noqa: E712
    losing = evaluable[evaluable["paid_off"] == False] if not evaluable.empty else evaluable  # noqa: E712

    def total(frame: pd.DataFrame) -> float:
        if frame.empty:
            return 0.0
        return _num(sum(frame["incremental_contribution_eur"], Decimal(0)))

    findings = late_pass_through(con)
    summary = leakage_by_customer(findings) if not findings.empty else None
    try:
        opp = opportunity_sizing(con)
    except ValueError:
        opp = None
    return {
        "promo": {
            "promo_count": len(evaluation),
            "evaluable_count": len(evaluable),
            "paid_off_count": len(paid),
            "loss_count": len(losing),
            "incremental_contribution_eur": total(evaluable),
            "loss_eur": total(losing),
        },
        "pass_through": {
            "leakage_eur": _num(sum(summary["leakage_eur"], Decimal(0)))
            if summary is not None
            else 0.0,
            "customer_count": int((summary["leakage_eur"] > 0).sum()) if summary is not None else 0,
            "not_passed_through_count": (
                int(summary["not_passed_through_count"].sum()) if summary is not None else 0
            ),
        },
        "opportunity": (
            {
                "months": opp.months,
                "total_annual_eur": _num(opp.total_annual_eur),
                "low_annual_eur": _num(opp.low_annual_eur),
                "by_lever": {k: _num(v) for k, v in opp.by_lever.items()},
                "share_of_contribution": (
                    _num(opp.share_of_contribution, 4)
                    if opp.share_of_contribution is not None
                    else None
                ),
            }
            if opp is not None
            else None
        ),
    }


def dataset_view(con: duckdb.DuckDBPyConnection) -> dict:
    """Analysis views of a processed (``ready``) database.

    Returns customers, products, the month × customer × category cube of additive
    waterfall measures, customer / SKU totals with ratios and the overall total.
    """
    waterfall = price_waterfall(con)
    customers = con.execute(
        "SELECT customer_id, customer_name AS name, channel, country, invoice_currency "
        "FROM core.dim_customer ORDER BY customer_id"
    ).df()
    products = con.execute(
        "SELECT sku_id, sku_name, category, segment, pack_type, price_tier, pack_size_g "
        "FROM core.dim_product ORDER BY sku_id"
    ).df()
    category = dict(zip(products["sku_id"], products["category"], strict=True))
    waterfall["category"] = waterfall["sku_id"].map(category)
    cube = (
        waterfall.groupby(["month", "customer_id", "category"])[list(MEASURES)].sum().reset_index()
    )
    total = customer_profitability(waterfall.assign(scope="total"), ("scope",))
    bridges = [
        pvm_view(pvm(waterfall, tuple(p["base"]), tuple(p["current"])), p)
        for p in pvm_presets(sorted(set(waterfall["month"])))
    ]
    return {
        "period": (
            {"first_month": min(cube["month"]), "last_month": max(cube["month"])}
            if len(cube)
            else None
        ),
        "customers": customers.to_dict("records"),
        "products": [
            {k: row[k] for k in ("sku_id", "sku_name", "category", "segment", "pack_type")}
            | {"price_tier": row["price_tier"], "pack_size_g": int(row["pack_size_g"])}
            for row in products.to_dict("records")
        ],
        "cube": records(cube),
        "customer_totals": records(customer_profitability(waterfall, ("customer_id",))),
        "sku_totals": records(customer_profitability(waterfall, ("sku_id",))),
        "waterfall_total": records(total.drop(columns="scope"))[0] if len(cube) else None,
        "pvm": bridges,
        "promo": promotions_view(con),
        "pass_through": pass_through_view(con),
        "headlines": headlines_view(con),
    }
