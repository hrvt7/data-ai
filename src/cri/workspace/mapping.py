"""Client format → CRI template (Phase 1, W14; ADR 0013).

A client's export rarely has our column names, date format or codes. A **mapping**
says, per template table, which uploaded file (or Excel sheet) holds it and, per
template column, which source column feeds it (or a fixed value), how dates and
decimals are written, and how codes translate (``"RE" → "invoice"``). The mapping is
saved per client and reused for the next delivery.

What the mapping may and may not do (ADR 0013):

* it **renames** columns, **reformats** dates and decimal numbers to the template's
  notation and **translates** codes listed in the mapping – nothing else;
* it never computes, fills in or drops values: an unmapped column stays empty and the
  quality check reports it; a value that does not parse is passed on unchanged, so the
  quality check reports it with its original text;
* the original files are stored unchanged; every raw row keeps the original file name
  (``file`` or ``file#sheet``) and its row number in that file.

Suggestions (:func:`suggest_mapping`) are deterministic: normalised header names and a
fixed synonym list (Hungarian, German, English). A person confirms them in the UI.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from cri import db
from cri.load import raw_columns
from cri.schema.contracts import RAW_TABLES
from cri.workspace.template import (
    OPTIONAL_TABLES,
    REQUIRED_TABLES,
    TemplateData,
    TemplateError,
    _cell_text,
)

__all__ = [
    "DATE_FORMATS",
    "ENUMS",
    "Source",
    "apply_mapping",
    "column_types",
    "inspect_files",
    "suggest_mapping",
    "target_schema",
    "validate_mapping",
]

#: Allowed codes of the coded columns (from the core CHECK constraints).
ENUMS: dict[str, tuple[str, ...]] = {
    "document_type": ("invoice", "credit_note"),
    "channel": ("grocery", "discount", "drugstore", "wholesale", "export"),
    "price_tier": ("value", "core", "premium"),
    "mechanic": ("pct_off", "multibuy", "display"),
    "term_type": ("annual_bonus", "listing_fee", "marketing_support", "payment_discount"),
    "allocation_basis": ("net_invoice", "units", "sku_specific"),
    "promo_flag": ("true", "false"),
}

#: Date notations offered in the UI (``iso`` = already ``YYYY-MM-DD``).
DATE_FORMATS: dict[str, str] = {
    "iso": "%Y-%m-%d",
    "dmy_dot": "%d.%m.%Y",
    "ymd_dot": "%Y.%m.%d",
    "dmy_slash": "%d/%m/%Y",
    "mdy_slash": "%m/%d/%Y",
    "ymd_compact": "%Y%m%d",
}

SAMPLE_ROWS = 5
DISTINCT_LIMIT = 20

# Synonyms per template column (normalised: lower case, no accents, letters/digits).
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "sku_id": ("sku", "cikkszam", "termekkod", "artikelnummer", "artnr", "material",
               "materialnummer", "itemno", "productid", "productcode", "articleno"),
    "ean": ("ean", "gtin", "vonalkod", "barcode", "eancode"),
    "sku_name": ("termeknev", "megnevezes", "bezeichnung", "artikelbezeichnung",
                 "productname", "itemname", "description"),
    "brand": ("marka", "marke", "brand"),
    "category": ("kategoria", "kategorie", "category", "warengruppe", "termekcsoport"),
    "segment": ("szegmens", "segment", "subkategorie", "alkategoria"),
    "pack_size_g": ("kiszereles", "grammage", "gewicht", "weight", "packsize", "netweight",
                    "inhalt"),
    "pack_type": ("csomagolas", "verpackung", "packtype", "packaging"),
    "price_tier": ("arsav", "preisklasse", "pricetier", "tier"),
    "launch_date": ("bevezetes", "launch", "launchdate", "einfuhrung", "listingdate"),
    "delist_date": ("kivezetes", "delist", "delistdate", "auslistung"),
    "customer_id": ("vevokod", "vevoazonosito", "kundennummer", "kundennr", "kunde",
                    "customer", "customerid", "customerno", "partner", "debitor"),
    "customer_name": ("vevonev", "vevo", "kundenname", "customername", "name1"),
    "retailer_group": ("lanc", "kette", "retailergroup", "einkaufsverband", "group"),
    "channel": ("csatorna", "kanal", "vertriebskanal", "channel"),
    "country": ("orszag", "land", "country", "countrycode"),
    "invoice_currency": ("szamlazasipenznem", "rechnungswahrung", "invoicecurrency"),
    "valid_from": ("ervenyesseg", "ervenyestol", "gultigab", "gueltigab", "validfrom", "von",
                   "from", "startdate"),
    "valid_to": ("ervenyesig", "gultigbis", "gueltigbis", "validto", "bis", "to", "enddate"),
    "list_price_eur": ("listaar", "listenpreis", "listprice", "bruttolistenpreis"),
    "currency": ("penznem", "deviza", "wahrung", "waehrung", "currency", "curr", "cur"),
    "month": ("honap", "monat", "month", "period", "periode"),
    "eur_per_unit": ("arfolyam", "kurs", "wechselkurs", "rate", "fxrate", "eurperunit"),
    "fx_rate_source": ("arfolyamforras", "kursquelle", "ratesource", "source"),
    "cogs_per_unit_eur": ("onkoltseg", "herstellkosten", "cogs", "unitcost", "standardcost",
                          "costperunit", "stuckkosten"),
    "invoice_line_id": ("szamlasor", "sorazonosito", "positionsid", "lineid", "invoicelineid",
                        "belegposition", "rechnungsposition"),
    "invoice_id": ("szamlaszam", "rechnungsnummer", "invoiceid", "invoiceno", "belegnummer",
                   "beleg", "invoicenumber"),
    "document_type": ("bizonylattipus", "belegart", "documenttype", "doctype", "typ", "type"),
    "reference_invoice_line_id": ("hivatkozas", "referenz", "bezug", "reference",
                                  "originalline", "refline"),
    "invoice_date": ("szamladatum", "datum", "rechnungsdatum", "invoicedate", "belegdatum",
                     "date"),
    "quantity_units": ("mennyiseg", "menge", "quantity", "qty", "units", "stuck", "db",
                       "darab"),
    "invoice_unit_price": ("egysegar", "einzelpreis", "stuckpreis", "unitprice", "price",
                           "preis", "nettopreis"),
    "gross_amount": ("brutto", "bruttoertek", "bruttobetrag", "grossamount", "umsatzbrutto",
                     "warenwert"),
    "on_invoice_discount": ("kedvezmeny", "engedmeny", "rabatt", "discount", "skonto"),
    "net_invoice_amount": ("netto", "nettoertek", "nettobetrag", "netamount", "netsales",
                           "nettoumsatz", "umsatz"),
    "promo_id": ("akcio", "akcioazonosito", "aktion", "aktionsnummer", "promo", "promoid",
                 "promotion"),
    "retailer_sku_code": ("lancoscikkszam", "kundenartikelnummer", "retailersku",
                          "retailercode"),
    "start_date": ("kezdet", "kezdete", "beginn", "startdate", "start", "von"),
    "end_date": ("vege", "ende", "enddate", "end", "bis"),
    "mechanic": ("mechanika", "mechanik", "mechanic", "aktionsart", "promotype"),
    "depth_pct": ("melyseg", "kedvezmenymertek", "rabattsatz", "depth", "discountpct"),
    "funding_per_unit_eur": ("tamogatas", "wkz", "funding", "fundingperunit"),
    "off_invoice_id": ("feltetelazonosito", "konditionsnummer", "termid", "conditionid"),
    "term_type": ("feltetel", "feltetelfajta", "konditionsart", "termtype", "conditiontype"),
    "period_start": ("idoszakkezdet", "zeitraumvon", "periodstart"),
    "period_end": ("idoszakvege", "zeitraumbis", "periodend"),
    "amount": ("osszeg", "betrag", "amount", "wert", "value"),
    "allocation_basis": ("felosztas", "verteilung", "allocation", "allocationbasis"),
    "week_start": ("het", "hetkezdet", "woche", "kalenderwoche", "weekstart", "week"),
    "units_sold": ("eladottdb", "abverkaufmenge", "abverkauf", "unitssold", "salesunits"),
    "sales_value_eur": ("eladasiertek", "abverkaufwert", "salesvalue", "umsatzvk"),
    "avg_shelf_price_eur": ("polcar", "regalpreis", "shelfprice", "avgprice", "vkpreis"),
    "promo_flag": ("akcioshet", "aktionskennzeichen", "promoflag", "onpromo"),
}  # fmt: skip


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text.lower())


def column_types() -> dict[str, dict[str, str]]:
    """Core column type per template table and column (DATE, DECIMAL(..), INTEGER, ...)."""
    con = db.create_database(None)
    try:
        columns = raw_columns()
        out = {}
        for table in RAW_TABLES:
            types = {r[0]: r[1] for r in con.execute(f"DESCRIBE core.{table}").fetchall()}
            out[table] = {c: types.get(c, "VARCHAR") for c in columns[table]}
        return out
    finally:
        con.close()


def target_schema() -> dict[str, dict]:
    """What a mapping fills: per template table its columns with type, NOT NULL flag
    (``required``) and allowed codes, and whether the table itself is required."""
    con = db.create_database(None)
    try:
        columns = raw_columns()
        out = {}
        for table in RAW_TABLES:
            described = {r[0]: r for r in con.execute(f"DESCRIBE core.{table}").fetchall()}
            out[table] = {
                "required": table in REQUIRED_TABLES,
                "columns": [
                    {
                        "name": c,
                        "type": described[c][1] if c in described else "VARCHAR",
                        "required": c in described and described[c][2] == "NO",
                        "codes": list(ENUMS.get(c, ())),
                    }
                    for c in columns[table]
                ],
            }
        return out
    finally:
        con.close()


@dataclass
class Source:
    """One table-like source: a CSV file or an Excel sheet, with text cells."""

    source_id: str  # "file.csv" or "file.xlsx#Sheet1"
    file_name: str
    sha256: str
    headers: list[str]
    rows: list[list[str]]
    row_numbers: list[int]  # 1 = first data row after the header, in the original file

    def summary(self) -> dict:
        """Headers, a few sample rows and distinct values per column (for the UI)."""
        distinct = {}
        for i, header in enumerate(self.headers):
            values = []
            for row in self.rows:
                value = row[i] if i < len(row) else ""
                if value not in values:
                    values.append(value)
                if len(values) > DISTINCT_LIMIT:
                    break
            distinct[header] = values[:DISTINCT_LIMIT]
        return {
            "source_id": self.source_id,
            "file_name": self.file_name,
            "headers": self.headers,
            "row_count": len(self.rows),
            "sample": self.rows[:SAMPLE_ROWS],
            "distinct": distinct,
        }


def _decode(raw: bytes, name: str) -> str:
    for encoding in ("utf-8-sig", "cp1250", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise TemplateError(f"{name}: a szövegkódolás nem ismerhető fel (UTF-8, Windows-1250/1252).")


def _read_csv_source(path: Path, sha: str) -> Source:
    text = _decode(path.read_bytes(), path.name)
    try:
        dialect = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    lines = list(reader)
    if not lines:
        raise TemplateError(f"{path.name}: üres fájl.")
    header = [h.strip() for h in lines[0]]
    rows, numbers = [], []
    for n, line in enumerate(lines[1:], start=1):
        if any(cell.strip() for cell in line):
            rows.append(
                [cell.strip() for cell in line[: len(header)]] + [""] * (len(header) - len(line))
            )
            numbers.append(n)
    return Source(path.name, path.name, sha, header, rows, numbers)


def _read_xlsx_sources(path: Path, sha: str) -> list[Source]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as error:
        raise TemplateError(f"{path.name}: az Excel-fájl nem nyitható meg.") from error
    sources = []
    try:
        for name in workbook.sheetnames:
            rows = list(workbook[name].iter_rows(values_only=True))
            if not rows:
                continue
            header = [_cell_text(v).strip() for v in rows[0]]
            while header and header[-1] == "":
                header.pop()
            if not header:
                continue
            body, numbers = [], []
            for n, row in enumerate(rows[1:], start=1):
                cells = [_cell_text(v).strip() for v in row[: len(header)]]
                cells += [""] * (len(header) - len(cells))
                if any(cells):
                    body.append(cells)
                    numbers.append(n)
            sources.append(Source(f"{path.name}#{name}", path.name, sha, header, body, numbers))
    finally:
        workbook.close()
    return sources


def inspect_files(paths: list[Path]) -> list[Source]:
    """Read every CSV file and Excel sheet as text, keeping original row numbers."""
    sources: list[Source] = []
    for path in sorted(paths):
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        suffix = path.suffix.lower()
        if suffix == ".csv":
            sources.append(_read_csv_source(path, sha))
        elif suffix == ".xlsx":
            sources.extend(_read_xlsx_sources(path, sha))
        else:
            raise TemplateError(f"{path.name}: csak .csv és .xlsx fájl tölthető fel.")
    return sources


def _match(target: str, headers: list[str]) -> str | None:
    wanted = {_norm(target), *_SYNONYMS.get(target, ())}
    normalised = {_norm(h): h for h in headers}
    for key in (_norm(target), *_SYNONYMS.get(target, ())):
        if key in normalised:
            return normalised[key]
    return next((h for h in headers if _norm(h) in wanted), None)


def _guess_date_format(values: list[str]) -> str:
    values = [v for v in values if v][:50]
    for key, fmt in DATE_FORMATS.items():
        try:
            for v in values:
                datetime.strptime(v[:10] if key == "iso" else v, fmt)
        except ValueError:
            continue
        if values:
            return key
    return "iso"


def _guess_decimal(values: list[str]) -> str:
    comma = sum(1 for v in values if re.fullmatch(r"-?[\d. ]*,\d+", v))
    dot = sum(1 for v in values if re.fullmatch(r"-?[\d, ]*\.\d+", v))
    return "," if comma > dot else "."


def suggest_mapping(sources: list[Source], previous: dict | None = None) -> dict:
    """A mapping proposal: for each table the best-matching source and columns.

    A saved mapping (``previous``) wins wherever its source and columns still exist.
    """
    columns = raw_columns()
    types = column_types()
    by_id = {s.source_id: s for s in sources}
    tables: dict[str, dict] = {}
    used: set[str] = set()
    for table in RAW_TABLES:
        old = (previous or {}).get("tables", {}).get(table)
        if old and old.get("source") in by_id:
            source = by_id[old["source"]]
            kept = {
                k: v for k, v in old.get("columns", {}).items()
                if "value" in v or v.get("from") in source.headers
            }  # fmt: skip
            tables[table] = old | {"columns": kept}
            used.add(source.source_id)

    # Every (table, source) pair is scored by the share of the table's columns found;
    # the best pairs are taken first, each table and source once.
    pairs = []
    for table in RAW_TABLES:
        if table in tables:
            continue
        for source in sources:
            if source.source_id in used:
                continue
            hits = sum(1 for c in columns[table] if _match(c, source.headers))
            if hits >= max(2, len(columns[table]) // 3):
                pairs.append((hits / len(columns[table]), hits, table, source.source_id))
    for _, _, table, source_id in sorted(pairs, key=lambda p: (-p[0], -p[1], p[2], p[3])):
        if table in tables or source_id in used:
            continue
        best = by_id[source_id]
        used.add(source_id)
        mapped = {}
        dates, decimals = [], []
        for col in columns[table]:
            header = _match(col, best.headers)
            if header is None:
                continue
            mapped[col] = {"from": header}
            i = best.headers.index(header)
            values = [r[i] for r in best.rows[:200]]
            if types[table][col] == "DATE":
                dates.extend(values)
            elif types[table][col].startswith("DECIMAL"):
                decimals.extend(values)
        tables[table] = {
            "source": source_id,
            "columns": mapped,
            "date_format": _guess_date_format(dates),
            "decimal": _guess_decimal(decimals),
        }
    return {"version": 1, "tables": tables}


def validate_mapping(spec: dict, sources: list[Source]) -> list[str]:
    """Problems that block processing (Hungarian); empty list = usable."""
    problems = []
    by_id = {s.source_id: s for s in sources}
    columns = raw_columns()
    tables = spec.get("tables", {})
    for table in REQUIRED_TABLES:
        if table not in tables:
            problems.append(f"{table}: nincs hozzárendelt forrás (kötelező tábla).")
    for table, entry in tables.items():
        if table not in RAW_TABLES:
            problems.append(f"{table}: ismeretlen tábla.")
            continue
        source = by_id.get(entry.get("source"))
        if source is None:
            problems.append(f"{table}: a forrás ({entry.get('source')}) nincs a feltöltésben.")
            continue
        for col, rule in entry.get("columns", {}).items():
            if col not in columns[table]:
                problems.append(f"{table}.{col}: ismeretlen oszlop.")
            elif "from" in rule and rule["from"] not in source.headers:
                problems.append(f"{table}.{col}: a(z) „{rule['from']}” oszlop nincs a forrásban.")
        if entry.get("date_format", "iso") not in DATE_FORMATS:
            problems.append(f"{table}: ismeretlen dátumformátum.")
        if entry.get("decimal", ".") not in (".", ","):
            problems.append(f"{table}: a tizedesjel pont vagy vessző lehet.")
    return problems


def _date(value: str, fmt: str) -> str:
    if not value:
        return value
    try:
        candidate = value[:10] if fmt == "iso" else value.split(" ")[0]
        return datetime.strptime(candidate, DATE_FORMATS[fmt]).date().isoformat()
    except ValueError:
        return value  # left as is: the quality check reports it with the original text


def _number(value: str, decimal: str) -> str:
    if not value:
        return value
    text = value.replace("\u00a0", "").replace(" ", "")
    # Decimal comma: dots are thousands separators; decimal point: commas are.
    text = text.replace(".", "").replace(",", ".") if decimal == "," else text.replace(",", "")
    return text if re.fullmatch(r"-?\d+(\.\d+)?", text) else value


def apply_mapping(paths: list[Path], spec: dict) -> TemplateData:
    """Build template tables from client files with a confirmed mapping (no guessing)."""
    sources = inspect_files(paths)
    problems = validate_mapping(spec, sources)
    if problems:
        raise TemplateError("A hozzárendelés nem használható: " + " ".join(problems))
    by_id = {s.source_id: s for s in sources}
    columns = raw_columns()
    types = column_types()
    data = TemplateData()
    for table in RAW_TABLES:
        entry = spec["tables"].get(table)
        if entry is None:
            data.frames[table] = pd.DataFrame(columns=columns[table], dtype=object)
            continue
        source = by_id[entry["source"]]
        frame = {}
        for col in columns[table]:
            rule = entry.get("columns", {}).get(col)
            if rule is None:
                values = [""] * len(source.rows)
            elif "value" in rule:
                values = [str(rule["value"])] * len(source.rows)
            else:
                i = source.headers.index(rule["from"])
                values = [row[i] for row in source.rows]
            kind = types[table][col]
            if kind == "DATE":
                values = [_date(v, entry.get("date_format", "iso")) for v in values]
            elif kind.startswith("DECIMAL") or kind in ("INTEGER", "BIGINT"):
                values = [_number(v, entry.get("decimal", ".")) for v in values]
            codes = (rule or {}).get("map")
            if codes:
                values = [codes.get(v, v) for v in values]
            frame[col] = values
        data.frames[table] = pd.DataFrame(frame, columns=columns[table], dtype=object)
        data.sources[table] = (source.source_id, source.sha256)
        data.rows[table] = list(source.row_numbers)
    for table in (*REQUIRED_TABLES, *OPTIONAL_TABLES):
        data.frames.setdefault(table, pd.DataFrame(columns=columns[table], dtype=object))
    return data
