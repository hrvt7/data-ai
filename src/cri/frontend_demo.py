"""Synthetic demo data for the web frontend (Phase 1).

The frontend never calculates business figures (ADR 0004, ADR 0012). Until it talks
to the engine through an API, it shows this export: the Alpenkorn Foods simulator
(seed 42) run through the real engine — workspace pipeline, quality checks and the
price waterfall — written as JSON into ``frontend/src/data/demo/``. Every file says
it is synthetic. ``tests/frontend/test_demo_export.py`` checks that the committed
files are exactly what this code produces, so the demo can never drift from Python.
"""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

import cri
from cri import db
from cri.load import raw_columns
from cri.metrics.waterfall import MEASURES, customer_profitability, price_waterfall
from cri.quality.categories import CATEGORIES, SEVERITY
from cri.simulator.config import CUSTOMERS, SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import simulate
from cri.workspace.catalog import Workspace
from cri.workspace.pipeline import DATABASE_NAME, process_upload
from cri.workspace.template import OPTIONAL_TABLES, REQUIRED_TABLES

__all__ = ["DEMO_FILES", "export_demo"]

DEMO_FILES: tuple[str, ...] = (
    "meta.json",
    "customers.json",
    "products.json",
    "cube.json",
    "customer_totals.json",
    "sku_totals.json",
    "waterfall_total.json",
    "leakage.json",
    "quality.json",
    "activity.json",
    "template.json",
)


def _num(value: object, places: int = 2) -> float | int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, int):
        return value
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, ROUND_HALF_UP))


def _records(frame: pd.DataFrame, ratios: tuple[str, ...] = ()) -> list[dict]:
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


def _write(out: Path, name: str, payload: object) -> None:
    (out / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8"
    )


def export_demo(out_dir: str | Path, config: SimulatorConfig | None = None) -> list[Path]:
    """Run the simulator through the engine and write the demo JSON files."""
    config = config or SimulatorConfig()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    sim = simulate(config, defects=True)
    disclaimer = (
        "Szintetikus demóadat: az Alpenkorn Foods szimulátor kitalált adatai, "
        "nem valódi ügyféleredmény."
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_run(sim.tables, config, tmp_path / "clean", sim.truths)
        write_run(
            sim.dirty.frames, config, tmp_path / "dirty", load_core=False, defects=sim.dirty.defects
        )
        # The real pipeline, with a fixed clock so the log is reproducible.
        ticks = iter(range(100_000))
        start = config.generated_at

        def clock() -> datetime:
            return start + timedelta(seconds=next(ticks))

        ws = Workspace(tmp_path / "ws", clock=clock)
        client = ws.create_client(config.company, "AT", disclaimer)
        uploads = []
        for kind, label in (("clean", "Teljes adatállomány"), ("dirty", "ERP-export hibákkal")):
            files = [
                (p.name, p.read_bytes())
                for p in sorted((tmp_path / kind / "delivery").glob("*.csv"))
            ]
            upload = ws.create_upload(client["client_id"], files, label=f"{label} (demó)")
            uploads.append(process_upload(ws, upload["upload_id"]))
        clean, dirty = uploads

        con = db.connect(
            ws.upload_dir(client["client_id"], clean["upload_id"]) / DATABASE_NAME, read_only=True
        )
        try:
            waterfall = price_waterfall(con)
        finally:
            con.close()
        quality = json.loads(
            (ws.upload_dir(client["client_id"], dirty["upload_id"]) / "quality.json").read_text(
                "utf-8"
            )
        )
        activity = []
        for upload in uploads:
            for event in ws.events(upload["upload_id"]):
                activity.append(
                    {
                        "upload_id": upload["upload_id"],
                        "label": upload["label"],
                        "at": event["logged_at"].isoformat(),
                        "level": event["level"],
                        "step": event["step"],
                        "message": event["message"],
                    }
                )
        upload_summaries = [
            {
                k: u[k]
                for k in (
                    "upload_id", "label", "status", "message", "created_at", "processed_at",
                    "finding_count", "file_count", "size_bytes", "run_id",
                )
            }
            | {
                "created_at": u["created_at"].isoformat(),
                "processed_at": u["processed_at"].isoformat(),
            }
            for u in uploads
        ]  # fmt: skip

    products = sim.tables["dim_product"]
    category = dict(zip(products["sku_id"], products["category"], strict=True))
    waterfall["category"] = waterfall["sku_id"].map(category)
    cube = (
        waterfall.groupby(["month", "customer_id", "category"])[list(MEASURES)].sum().reset_index()
    )
    customers = customer_profitability(waterfall, ("customer_id",))
    skus = customer_profitability(waterfall, ("sku_id",))
    total = customer_profitability(waterfall.assign(scope="total"), ("scope",))
    ratios = ("discount_rate", "contribution_margin")

    leakage = [
        {
            "id": t["id"],
            "customer_id": t["id"].rsplit("_", 1)[1],
            "claim": t["claim"],
            "value_eur": t["value"],
        }
        for t in sim.truths
        if t["id"].startswith("late_pass_through_leakage_eur_")
    ]  # fmt: skip

    finding_rows = {(f["table"], f["source_row"]) for f in quality["findings"]}
    total_rows = sum(quality["row_counts"].values())
    by_category = Counter(f["category"] for f in quality["findings"])
    quality_payload = {
        "upload_id": dirty["upload_id"],
        "status": dirty["status"],
        "row_counts": quality["row_counts"],
        "total_rows": total_rows,
        "invalid_rows": len(finding_rows),
        "valid_rows": total_rows - len(finding_rows),
        "finding_count": len(quality["findings"]),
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
        "findings": [f | {"severity": SEVERITY[f["category"]]} for f in quality["findings"]],
    }

    payloads = {
        "meta.json": {
            "synthetic": True,
            "disclaimer": disclaimer,
            "source": "cri.simulator (Alpenkorn Foods)",
            "seed": config.seed,
            "generated_at": config.generated_at.isoformat(),
            "code_version": cri.__version__,
            "currency": "EUR",
            "period": {"first_month": min(cube["month"]), "last_month": max(cube["month"])},
            "company": config.company,
            "uploads": upload_summaries,
        },
        "customers.json": [
            {
                "customer_id": c.customer_id,
                "name": c.customer_name,
                "channel": c.channel,
                "country": c.country,
                "invoice_currency": c.invoice_currency,
            }
            for c in CUSTOMERS
        ],
        "products.json": [
            {
                k: row[k]
                for k in ("sku_id", "sku_name", "category", "segment", "pack_type", "price_tier")
            }
            | {"pack_size_g": int(row["pack_size_g"])}
            for row in products.to_dict("records")
        ],
        "cube.json": _records(cube),
        "customer_totals.json": _records(customers, ratios),
        "sku_totals.json": _records(skus, ratios),
        "waterfall_total.json": _records(total.drop(columns="scope"), ratios)[0],
        "leakage.json": leakage,
        "quality.json": quality_payload,
        "activity.json": activity,
        "template.json": {
            "required": list(REQUIRED_TABLES),
            "optional": list(OPTIONAL_TABLES),
            "columns": raw_columns(),
        },
    }
    for name in DEMO_FILES:
        _write(out, name, payloads[name])
    return [out / name for name in DEMO_FILES]
