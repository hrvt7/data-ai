"""Processing an upload (ADR 0011): template → raw → quality check → core.

Steps, each written to the processing log:

1. **Read** the uploaded files as the CRI template (:mod:`cri.workspace.template`).
2. **Raw layer:** a new ``cri.duckdb`` for this upload; every value as text with its
   source file, row and file hash.
3. **Quality check:** all data contracts (T04); findings are saved with their reason
   and handling (``quality.json``, ``quality.md``). Nothing is deleted.
4. **Handling (ADR 0021):** a finding in a master or reference table blocks the upload
   (``quality_failed``). Findings on transaction rows put those rows in quarantine:
   they are logged in ``core.load_log`` with their reason, rows referring to them
   follow (cascade), and the coverage is measured. If more than 5% of the net invoice
   value (EUR) would be excluded, the upload is blocked as well.
5. **Core layer:** typed tables without the quarantined rows, list price and EUR
   values, a calendar covering the invoice and sell-out dates.

Statuses: ``processing`` → ``ready`` | ``quality_failed`` | ``failed`` (with a message).
A ``ready`` upload with quarantined rows says so in its message and in ``quality.json``.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import cri
from cri import db
from cri.bi import CURRENT_DIR, export_bi, publish
from cri.load import insert_raw, kept_rows, load_core
from cri.quality.categories import CATEGORIES, category_of
from cri.quality.quarantine import (
    CUSTOMER_WARNING_SHARE,
    MAX_QUARANTINE_SHARE,
    Coverage,
    coverage,
    handling_of,
    plan_quarantine,
    write_load_log,
)
from cri.quality.rules import RULES
from cri.schema.contracts import RAW_TABLES, validate_database
from cri.simulator.dims import build_calendar
from cri.workspace.catalog import MAPPING_FILE, Workspace, WorkspaceError
from cri.workspace.mapping import apply_mapping
from cri.workspace.template import TemplateError, read_template

__all__ = [
    "DATABASE_NAME",
    "ProcessingError",
    "coverage_view",
    "percent_hu",
    "process_upload",
    "quality_findings",
]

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
        f"""
        SELECT min(d), max(d) FROM (
            SELECT TRY_CAST(invoice_date AS DATE) AS d FROM {kept_rows("fact_sell_in")}
            UNION ALL SELECT TRY_CAST(week_start AS DATE) FROM {kept_rows("fact_sell_out")}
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
            "handling": handling_of(f.table, f.rule_id),
        }
        for f in report.findings
    ]


def percent_hu(share: object) -> str:
    """A share as a Hungarian percentage with one decimal: 0.9741 -> ``97,4%``."""
    return f"{Decimal(str(share)) * 100:.1f}%".replace(".", ",")


def coverage_view(cov: Coverage) -> dict:
    """Coverage as JSON-ready values (shares as decimal strings, 4 places)."""
    return {
        "invoice_lines": cov.invoice_lines,
        "excluded_lines": cov.excluded_lines,
        "excluded_rows": cov.excluded_rows,
        "net_eur_abs": str(cov.net_eur_abs),
        "excluded_net_eur_abs": str(cov.excluded_net_eur_abs),
        "value_readable": cov.value_readable,
        "excluded_share": str(cov.excluded_share),
        "covered_share": str(cov.covered_share),
        "max_excluded_share": str(MAX_QUARANTINE_SHARE),
        "customers_over_warning": {c: str(s) for c, s in cov.customers_over_warning.items()},
        "tables": {t.table: {"rows": t.rows, "excluded": t.excluded} for t in cov.tables},
    }


def _write_quality(folder: Path, report: object, findings: list[dict], cov: dict | None) -> None:
    (folder / "quality.json").write_text(
        json.dumps(
            {"row_counts": report.row_counts, "findings": findings, "coverage": cov},
            ensure_ascii=False,
            indent=1,
            default=str,
        ),
        "utf-8",
    )
    markdown = report.to_markdown()
    if cov is not None and cov["excluded_rows"]:
        markdown += (
            "\n## Karantén (ADR 0021)\n\n"
            f"A validált rétegből kimaradt {cov['excluded_rows']} sor, köztük "
            f"{cov['excluded_lines']} számlasor. Az elemzés a nettó számlázott árbevétel "
            f"(EUR, abszolút érték) {percent_hu(cov['covered_share'])}-án alapul. "
            "A kimaradt sorok és okuk: `core.load_log`.\n"
        )
    (folder / "quality.md").write_text(markdown, "utf-8")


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
        run_id = _run_id(upload)
        plan = plan_quarantine(con, report.findings)
        cov: dict | None = None
        status = ""

        if plan.is_blocked:
            tables = sorted({f.table for f in plan.blocking})
            ws.log(
                upload_id,
                "warning",
                "quality",
                f"{len(findings)} adatminőségi hiba, ebből {len(plan.blocking)} törzs- vagy "
                f"referenciaadatban ({', '.join(tables)}). Ez sok számlasort érint, ezért az "
                "adat nem kerül a validált rétegbe, elemzés nem fut rajta (ADR 0021). "
                "A hibák soronként megtekinthetők.",
            )
            status = "quality_failed"
            message = f"{len(plan.blocking)} blokkoló adatminőségi hiba ({', '.join(tables)})"
        else:
            if findings:
                ws.log(
                    upload_id,
                    "warning",
                    "quality",
                    f"{len(findings)} adatminőségi hiba számlasorokon vagy más tételsorokon; "
                    "az érintett sorok karanténba kerülnek (ADR 0021).",
                )
            else:
                ws.log(upload_id, "info", "quality", "Adatminőség: nincs hiba.")
            con.execute("BEGIN TRANSACTION")
            try:
                write_load_log(con, plan)
                measured = coverage(con)
                cov = coverage_view(measured)
                if measured.over_threshold:
                    con.execute("ROLLBACK")
                    share = percent_hu(measured.excluded_share)
                    limit = percent_hu(MAX_QUARANTINE_SHARE)
                    ws.log(
                        upload_id,
                        "warning",
                        "quarantine",
                        f"A hibás sorok a nettó számlázott árbevétel {share}-át adják, ez több a "
                        f"megengedett {limit}-nál. Az adat nem kerül a validált rétegbe "
                        "(ADR 0021); a hibák javítása után töltsd fel újra.",
                    )
                    status = "quality_failed"
                    message = f"túl sok hibás sor: a nettó árbevétel {share}-a ({limit} felett)"
                else:
                    first, last = _calendar_range(con)
                    load_core(con, build_calendar(first, last))
                    con.execute("COMMIT")
            except Exception as error:
                if not status:
                    con.execute("ROLLBACK")
                raise ProcessingError(
                    "A validált rétegbe töltés megállt (az adatbázis-szabály nem teljesült): "
                    f"{str(error).splitlines()[0]}"
                ) from error

        if status != "quality_failed":
            ws.log(
                upload_id, "info", "core", f"Validált réteg betöltve ({first}–{last} naptárral)."
            )
            status, message = "ready", "Feldolgozva, elemezhető"
            if measured.excluded_rows:
                covered = percent_hu(measured.covered_share)
                ws.log(
                    upload_id,
                    "warning",
                    "quarantine",
                    f"Karanténba került {measured.excluded_rows} sor (köztük "
                    f"{measured.excluded_lines} számlasor); az elemzés a nettó számlázott "
                    f"árbevétel {covered}-án alapul. A sorok és okuk: core.load_log.",
                )
                message = (
                    f"Feldolgozva, elemezhető; {measured.excluded_rows} sor karanténban "
                    f"(lefedettség {covered})"
                )
            for customer, share in measured.customers_over_warning.items():
                ws.log(
                    upload_id,
                    "warning",
                    "quarantine",
                    f"A(z) {customer} vevő nettó árbevételének {percent_hu(share)}-a "
                    f"karanténban van ({percent_hu(CUSTOMER_WARNING_SHARE)} felett): az ő "
                    "számai torzulhatnak.",
                )
            try:  # BI tables for Metabase (ADR 0019); never blocks the upload itself
                export_bi(con, folder / "bi")
                publish(folder / "bi", ws.root / CURRENT_DIR)
            except Exception as error:  # reported, not fatal
                ws.log(upload_id, "warning", "bi", f"A BI-táblák írása nem sikerült: {error}")

        _write_quality(folder, report, findings, cov)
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
                    "coverage": cov,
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
