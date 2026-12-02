"""Net Revenue Check report (W15, ADR 0014): German and Hungarian PDF from the engine."""

from __future__ import annotations

import duckdb

from cri.report.model import ReportData, build_report
from cri.report.pdf import ReportMeta, render_pdf
from cri.report.texts import LANGUAGES, texts

__all__ = ["LANGUAGES", "ReportData", "ReportMeta", "build_report", "net_revenue_check"]


def net_revenue_check(con: duckdb.DuckDBPyConnection, meta: ReportMeta, lang: str) -> bytes:
    """The Net Revenue Check report of a database with a loaded core layer, as PDF bytes."""
    t = texts(lang)  # checks the language before any work
    return render_pdf(build_report(con), meta, t)
