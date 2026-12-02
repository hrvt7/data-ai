"""Processing an upload (ADR 0011): template → raw → quality check → core.

Steps, each written to the processing log:

1. **Read** the uploaded files as the CRI template (:mod:`cri.workspace.template`).
2. **Raw layer:** a new ``cri.duckdb`` for this upload; every value as text with its
   source file, row and file hash.
3. **Quality check:** all data contracts (T04); findings are saved with their reason
   (``quality.json``, ``quality.md``). Nothing is deleted.
4. **Core layer, only without findings:** typed tables, list price and EUR values,
   a calendar covering the invoice and sell-out dates. With findings the upload stops
   at ``quality_failed``: defective data never reaches an analysis.

Statuses: ``processing`` → ``ready`` | ``quality_failed`` | ``failed`` (with a message).
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import cri
from cri import db
from cri.bi import CURRENT_DIR, export_bi, publish
from cri.load import insert_raw, load_core
from cri.quality.categories import CATEGORIES, category_of
from cri.quality.rules import RULES
from cri.schema.contracts import RAW_TABLES, validate_database
from cri.simulator.dims import build_calendar
from cri.workspace.catalog import MAPPING_FILE, Workspace, WorkspaceError
from cri.workspace.mapping import apply_mapping
from cri.workspace.template import TemplateError, read_template

__all__ = ["DATABASE_NAME", "ProcessingError", "process_upload", "quality_findings"]

DATABASE_NAME = "cri.duckdb"


class ProcessingError(RuntimeError):
    """Processing cannot continue; the message is Hungarian, for the user."""


def _run_id(upload: dict) -> str:
    digest = hashlib.sha256()
    for file in upload["files"]:
        digest.update(f"{file['file_name']}:{file['sha256']}\n".encode())
    digest.update(f"cri {cri.__version__}".encode())
    return f"run-{upload['upload_id']}-{digest.hexdigest()[:12]}"


def _calendar_range(con: object) -> tuple[date, date]:
    first, last = con.execute(
        """
        SELECT min(d), max(d) FROM (
            SELECT CAST(invoice_date AS DATE) AS d FROM raw.fact_sell_in
            UNION ALL SELECT CAST(week_start AS DATE) FROM raw.fact_sell_out
        )
        """
    ).fetchone()
    if first is None:
        raise ProcessingError("Nincs egyetlen számlasor sem: üres a fact_sell_in tábla.")
    return date(first.year, 1, 1), date(last.year, 12, 31)


def quality_findings(report: object) -> list[dict]:
    """Findings as plain dicts with Hungarian reason and category."""
    return [
        {
            "table": f.table,
            "source_file": f.source_file,
            "source_row": f.source_row,
            "rule_id": f.rule_id,
            "category": category_of(f.rule_id),
            "category_label": CATEGORIES[category_of(f.rule_id)][0],
            "column": f.column,
            "value": f.value,
            "reason": RULES[f.rule_id].message_hu,
        }
        for f in report.findings
    ]


def process_upload(ws: Workspace, upload_id: str) -> dict:
    """Process one upload; returns the updated upload record. Never raises for bad data:
    problems end in status ``quality_failed`` or ``failed`` with a clear message."""
    upload = ws.get_upload(upload_id)
    if upload["status"] not in ("uploaded", "failed"):
        raise WorkspaceError(
            f"A(z) {upload_id} feltöltés állapota „{upload['status']}”; csak új vagy hibával "
            "leállt feltöltés dolgozható fel."
        )
    folder = ws.upload_dir(upload["client_id"], upload_id)
    database = folder / DATABASE_NAME
    lock = ws.client_lock(upload["client_id"])
    if not lock.acquire(blocking=False):
        raise WorkspaceError("Ennél az ügyfélnél már fut egy feldolgozás; várd meg a végét.")
    con = None
    try:
        ws.set_status(upload_id, "processing")
        ws.log(upload_id, "info", "start", "Feldolgozás indul.")
        if database.exists():  # an earlier attempt stopped half-way: start clean
            database.unlink()
            Path(f"{database}.wal").unlink(missing_ok=True)
            ws.log(
                upload_id,
                "warning",
                "start",
                "Az előző, félbemaradt próbálkozás adatbázisát újraépítem.",
            )

        mapping_file = folder / MAPPING_FILE
        if mapping_file.exists():
            spec = json.loads(mapping_file.read_text("utf-8"))
            data = apply_mapping(ws.upload_files(upload_id), spec)
            ws.log(
                upload_id,
                "info",
                "map",
                "Ügyfélformátum átalakítva a mentett hozzárendeléssel: "
                + ", ".join(f"{t} ← {e['source']}" for t, e in sorted(spec["tables"].items()))
                + ".",
            )
        else:
            data = read_template(ws.upload_files(upload_id))
        counts = data.row_counts()
        ws.log(
            upload_id,
            "info",
            "read",
            "Beolvasva: "
            + ", ".join(f"{t} {counts[t]} sor" for t in RAW_TABLES if counts[t])
            + ".",
        )

        con = db.create_database(database)
        now = ws.clock()
        con.execute("BEGIN TRANSACTION")
        for table in RAW_TABLES:
            source_file, sha = data.sources.get(table, ("", ""))
            if table in data.sources:
                insert_raw(
                    con,
                    table,
                    data.frames[table],
                    source_file=source_file,
                    file_sha256=sha,
                    ingested_at=now,
                    source_rows=data.rows.get(table),
                )
        con.execute("COMMIT")
        ws.log(upload_id, "info", "raw", "Nyers réteg betöltve, forrásmezőkkel.")

        report = validate_database(con)
        findings = quality_findings(report)
        (folder / "quality.json").write_text(
            json.dumps(
                {"row_counts": report.row_counts, "findings": findings},
                ensure_ascii=False,
                indent=1,
                default=str,
            ),
            "utf-8",
        )
        (folder / "quality.md").write_text(report.to_markdown(), "utf-8")
        run_id = _run_id(upload)

        if findings:
            ws.log(
                upload_id,
                "warning",
                "quality",
                f"{len(findings)} adatminőségi hiba. Az adat nem kerül a validált rétegbe, "
                "elemzés nem fut rajta (ADR 0011). A hibák soronként megtekinthetők.",
            )
            status, message = "quality_failed", f"{len(findings)} adatminőségi hiba"
        else:
            ws.log(upload_id, "info", "quality", "Adatminőség: nincs hiba.")
            first, last = _calendar_range(con)
            con.execute("BEGIN TRANSACTION")
            try:
                load_core(con, build_calendar(first, last))
                con.execute("COMMIT")
            except Exception as error:
                con.execute("ROLLBACK")
                raise ProcessingError(
                    "A validált rétegbe töltés megállt (az adatbázis-szabály nem teljesült): "
                    f"{str(error).splitlines()[0]}"
                ) from error
            ws.log(
                upload_id, "info", "core", f"Validált réteg betöltve ({first}–{last} naptárral)."
            )
            status, message = "ready", "Feldolgozva, elemezhető"
            try:  # BI tables for Metabase (ADR 0019); never blocks the upload itself
                export_bi(con, folder / "bi")
                publish(folder / "bi", ws.root / CURRENT_DIR)
            except Exception as error:  # reported, not fatal
                ws.log(upload_id, "warning", "bi", f"A BI-táblák írása nem sikerült: {error}")

        (folder / "manifest.json").write_text(
            json.dumps(
                {
                    "upload_id": upload_id,
                    "client_id": upload["client_id"],
                    "run_id": run_id,
                    "code_version": cri.__version__,
                    "files": upload["files"],
                    "sources": {t: list(s) for t, s in sorted(data.sources.items())},
                    "row_counts": counts,
                    "finding_count": len(findings),
                    "status": status,
                },
                ensure_ascii=False,
                indent=1,
                sort_keys=True,
            ),
            "utf-8",
        )
        ws.set_status(
            upload_id,
            status,
            message,
            row_counts=counts,
            finding_count=len(findings),
            run_id=run_id,
        )
        ws.log(upload_id, "info", "done", f"Kész: {message}.")
    except (TemplateError, ProcessingError) as error:
        ws.log(upload_id, "error", "failed", str(error))
        ws.set_status(upload_id, "failed", str(error))
    except Exception as error:  # unexpected: keep the message, never a silent failure
        text = f"Váratlan hiba a feldolgozás közben ({type(error).__name__}): {error}"
        ws.log(upload_id, "error", "failed", text)
        ws.set_status(upload_id, "failed", text)
    finally:
        if con is not None:
            con.close()
        lock.release()
    return ws.get_upload(upload_id)
