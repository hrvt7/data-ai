"""Commercial Pulse (W19, ADR 0018): the monthly follow-up report, DE and HU."""

from __future__ import annotations

import duckdb

from cri.report.pdf import ReportMeta
from cri.report.premium.render import html_to_pdf
from cri.report.pulse.content import PulseData, build_pulse
from cri.report.pulse.html import pulse_html
from cri.report.texts import texts

__all__ = ["PulseData", "build_pulse", "pulse_html", "pulse_report"]


def pulse_report(
    con: duckdb.DuckDBPyConnection, meta: ReportMeta, lang: str, month: str | None = None
) -> bytes:
    """The Commercial Pulse of ``month`` (default: the newest) as PDF bytes."""
    texts(lang)  # checks the language before any work
    return html_to_pdf(pulse_html(build_pulse(con, month), meta, lang))
