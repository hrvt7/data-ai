"""Coverage statement shared by the client reports (ADR 0021).

Every report says what its figures rest on: the share of net invoice value (EUR,
absolute values) that is in the analysis, and how many rows were kept out because of
data errors. All numbers come from :func:`cri.quality.quarantine.coverage`.
"""

from __future__ import annotations

import duckdb

from cri.quality.quarantine import CUSTOMER_WARNING_SHARE, Coverage, coverage
from cri.report.texts import texts

__all__ = ["COVERAGE_TEXTS", "cover_note", "coverage_paragraphs", "report_coverage"]

COVERAGE_TEXTS: dict[str, dict[str, str]] = {
    "de": {
        "title": "Datenabdeckung",
        "full": "Vollständig: keine Zeile wegen Datenfehlern ausgeschlossen.",
        "partial": (
            "Die Auswertung umfasst {share} des Netto-Rechnungsumsatzes (Absolutbeträge). "
            "{rows} Zeilen wurden wegen Datenfehlern ausgeschlossen, davon {lines} "
            "Rechnungszeilen; die Liste steht im Datenqualitätsbericht."
        ),
        "unreadable": (
            "Bei einzelnen ausgeschlossenen Zeilen ist der Betrag nicht lesbar; maßgeblich "
            "ist daher der höhere Anteil aus Wert und Zeilenzahl."
        ),
        "warn": (
            "Bei {names} fehlt mehr als {limit} des Umsatzes; diese Zahlen können verzerrt sein."
        ),
        "cover": "Abdeckung {share}",
    },
    "hu": {
        "title": "Adatlefedettség",
        "full": "Teljes: adathiba miatt egyetlen sor sem maradt ki.",
        "partial": (
            "Az elemzés a nettó számlázott árbevétel {share}-át fedi le (abszolút értékben). "
            "Adathiba miatt {rows} sor kimaradt, köztük {lines} számlasor; a lista az "
            "adatminőségi jelentésben szerepel."
        ),
        "unreadable": (
            "Néhány kimaradt sor összege nem olvasható, ezért az érték és a sorszám szerinti "
            "arány közül a nagyobbik számít."
        ),
        "warn": "{names}: az árbevétel több mint {limit}-a kimaradt, ezek a számok torzulhatnak.",
        "cover": "lefedettség {share}",
    },
}


def report_coverage(con: duckdb.DuckDBPyConnection) -> Coverage | None:
    """Coverage of a report database; ``None`` for a database built before ADR 0021."""
    has_log = con.execute(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema = 'core' AND table_name = 'load_log'"
    ).fetchone()[0]
    return coverage(con) if has_log else None


def coverage_paragraphs(cov: Coverage | None, lang: str, names: dict[str, str]) -> list[str]:
    """The methodology text on coverage (plain text, not escaped)."""
    if cov is None:
        return []
    s, t = COVERAGE_TEXTS[lang], texts(lang)
    if not cov.excluded_rows:
        return [s["full"]]
    out = [
        s["partial"].format(
            share=t.pct(cov.covered_share),
            rows=t.integer(cov.excluded_rows),
            lines=t.integer(cov.excluded_lines),
        )
    ]
    if not cov.value_readable:
        out.append(s["unreadable"])
    if cov.customers_over_warning:
        listed = ", ".join(names.get(c, c) for c in cov.customers_over_warning)
        out.append(s["warn"].format(names=listed, limit=t.pct(CUSTOMER_WARNING_SHARE)))
    return out


def cover_note(cov: Coverage | None, lang: str) -> str:
    """A short note for the cover, only when rows were excluded (else empty)."""
    if cov is None or not cov.excluded_rows:
        return ""
    return COVERAGE_TEXTS[lang]["cover"].format(share=texts(lang).pct(cov.covered_share))
