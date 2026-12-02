"""Synthetic demo data for the web frontend (Phase 1).

The frontend never calculates business figures (ADR 0004, ADR 0012). Until it talks
to the engine through an API, it shows this export: the Alpenkorn Foods simulator
(seed 42) run through the real engine — workspace pipeline, quality checks and the
price waterfall — written as JSON into ``frontend/src/data/demo/``. Every file says
it is synthetic. ``tests/frontend/test_demo_export.py`` checks that the committed
files are exactly what this code produces, so the demo can never drift from Python.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

import cri
from cri import db
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import simulate
from cri.views import (
    activity_view,
    dataset_view,
    quality_view,
    read_quality,
    template_view,
    upload_view,
)
from cri.workspace.catalog import Workspace
from cri.workspace.pipeline import DATABASE_NAME, process_upload

__all__ = ["DEMO_FILES", "DEMO_PDFS", "DEMO_PREMIUM", "export_demo"]

DEMO_FILES: tuple[str, ...] = (
    "meta.json",
    "customers.json",
    "products.json",
    "cube.json",
    "customer_totals.json",
    "sku_totals.json",
    "waterfall_total.json",
    "pvm.json",
    "promo.json",
    "pass_through.json",
    "headlines.json",
    "leakage.json",
    "quality.json",
    "activity.json",
    "template.json",
)


#: Demo Net Revenue Check reports (ADR 0014), served as static files by the frontend.
DEMO_PDFS: dict[str, str] = {
    "net-revenue-check-demo-detail_de.pdf": "de",
    "net-revenue-check-demo-detail_hu.pdf": "hu",
}
#: Premium demo reports (ADR 0016) and Commercial Pulse (ADR 0018), newest month; each
#: with the SHA-256 of the HTML it was printed from.
DEMO_PREMIUM: dict[str, str] = {
    "net-revenue-check-demo_de.pdf": "de",
    "net-revenue-check-demo_hu.pdf": "hu",
    "commercial-pulse-demo_de.pdf": "de",
    "commercial-pulse-demo_hu.pdf": "hu",
}
_DEMO_CLIENT = {
    "de": "{company} (synthetische Demodaten)",
    "hu": "{company} (szintetikus demóadat)",
}


def _write(out: Path, name: str, payload: object) -> None:
    (out / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8"
    )


def export_demo(
    out_dir: str | Path, config: SimulatorConfig | None = None, pdf_dir: str | Path | None = None
) -> list[Path]:
    """Run the simulator through the engine and write the demo JSON files.

    With ``pdf_dir``, the Net Revenue Check report of the clean upload is also written
    there in German and Hungarian (draft, labelled synthetic).
    """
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
        pdfs: list[Path] = []
        try:
            dataset = dataset_view(con)
            if pdf_dir is not None:
                pdfs = _write_pdfs(Path(pdf_dir), con, config, clean)
        finally:
            con.close()
        quality = quality_view(
            read_quality(ws.upload_dir(client["client_id"], dirty["upload_id"])), dirty
        )
        activity = [e for u in uploads for e in activity_view(ws.events(u["upload_id"]), u)]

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

    payloads = {
        "meta.json": {
            "synthetic": True,
            "disclaimer": disclaimer,
            "source": "cri.simulator (Alpenkorn Foods)",
            "seed": config.seed,
            "generated_at": config.generated_at.isoformat(),
            "code_version": cri.__version__,
            "currency": "EUR",
            "period": dataset["period"],
            "company": config.company,
            "uploads": [upload_view(u) for u in uploads],
        },
        "customers.json": dataset["customers"],
        "products.json": dataset["products"],
        "cube.json": dataset["cube"],
        "customer_totals.json": dataset["customer_totals"],
        "sku_totals.json": dataset["sku_totals"],
        "waterfall_total.json": dataset["waterfall_total"],
        "pvm.json": dataset["pvm"],
        "promo.json": dataset["promo"],
        "pass_through.json": dataset["pass_through"],
        "headlines.json": dataset["headlines"],
        "leakage.json": leakage,
        "quality.json": quality,
        "activity.json": activity,
        "template.json": template_view(),
    }
    for name in DEMO_FILES:
        _write(out, name, payloads[name])
    return [out / name for name in DEMO_FILES] + pdfs


def _write_pdfs(
    pdf_dir: Path, con: duckdb.DuckDBPyConnection, config: SimulatorConfig, upload: dict
) -> list[Path]:
    from cri.report import ReportMeta, net_revenue_check
    from cri.report.premium import build_premium, premium_html
    from cri.report.premium.render import html_to_pdf
    from cri.report.pulse import build_pulse, pulse_html

    pdf_dir.mkdir(parents=True, exist_ok=True)

    def meta(lang: str) -> ReportMeta:
        return ReportMeta(
            client_name=_DEMO_CLIENT[lang].format(company=config.company),
            report_date=config.generated_at.date().isoformat(),
            dataset_label=upload["label"],
            run_id=upload["run_id"],
            code_version=cri.__version__,
            synthetic=True,
        )

    paths = []
    for name, lang in DEMO_PDFS.items():
        (pdf_dir / name).write_bytes(net_revenue_check(con, meta(lang), lang))
        paths.append(pdf_dir / name)
    data = build_premium(con)
    pulse = build_pulse(con)
    for name, lang in DEMO_PREMIUM.items():
        if name.startswith("commercial-pulse"):
            html = pulse_html(pulse, meta(lang), lang)
        else:
            html = premium_html(data, meta(lang), lang)
        (pdf_dir / name).write_bytes(html_to_pdf(html))
        digest = pdf_dir / f"{name}.html.sha256"
        digest.write_text(hashlib.sha256(html.encode("utf-8")).hexdigest() + "\n", "utf-8")
        paths += [pdf_dir / name, digest]
    return paths
