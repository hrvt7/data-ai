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
from cri.metrics.waterfall import MEASURES, customer_profitability, price_waterfall
from cri.quality.categories import CATEGORIES, SEVERITY
from cri.workspace.template import OPTIONAL_TABLES, REQUIRED_TABLES

__all__ = [
    "RATIOS",
    "activity_view",
    "dataset_view",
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
        "findings": [f | {"severity": SEVERITY[f["category"]]} for f in findings],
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
    }
