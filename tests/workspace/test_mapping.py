"""Client format → template mapping (W14, ADR 0013).

The golden data is rewritten the way a German/Hungarian ERP might export it: own
column names, ``dd.mm.yyyy`` dates, decimal commas, ``RE``/``GS`` document codes,
semicolon CSV in Windows-1252 and an Excel workbook with own sheet names. With the
confirmed mapping the engine must produce exactly the same analysis as from the
template files, and every raw row must point at its original file and row.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from cri import db
from cri.views import dataset_view
from cri.workspace.catalog import Workspace
from cri.workspace.mapping import (
    apply_mapping,
    inspect_files,
    suggest_mapping,
    validate_mapping,
)
from cri.workspace.pipeline import DATABASE_NAME, process_upload

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"

# How the "client" names our columns, per table (what a person confirms in the UI).
CLIENT = {
    "dim_product": ("Artikel.xlsx#Artikelstamm", {
        "sku_id": "Artikelnummer", "ean": "EAN", "sku_name": "Bezeichnung", "brand": "Marke",
        "category": "Kategorie", "segment": "Segment", "pack_size_g": "Gewicht",
        "pack_type": "Verpackung", "price_tier": "Preisklasse", "launch_date": "Einführung",
        "delist_date": "Auslistung"}),
    "dim_customer": ("Artikel.xlsx#Kunden", {
        "customer_id": "Kundennummer", "customer_name": "Kundenname", "retailer_group": "Kette",
        "channel": "Vertriebskanal", "country": "Land", "invoice_currency": "Rechnungswährung"}),
    "dim_price_list": ("Preise.csv", {
        "sku_id": "Artikelnummer", "valid_from": "Gültig ab", "valid_to": "Gültig bis",
        "list_price_eur": "Listenpreis"}),
    "dim_fx_rate": ("Kurse.csv", {
        "currency": "Währung", "month": "Monat", "eur_per_unit": "Kurs",
        "fx_rate_source": "Kursquelle"}),
    "fact_cogs": ("Kosten.csv", {
        "sku_id": "Artikelnummer", "valid_from": "Gültig ab", "valid_to": "Gültig bis",
        "cogs_per_unit_eur": "Herstellkosten"}),
    "fact_sell_in": ("Umsatz.csv", {
        "invoice_line_id": "Positions-ID", "invoice_id": "Belegnummer", "document_type": "Belegart",
        "reference_invoice_line_id": "Bezug", "invoice_date": "Belegdatum",
        "customer_id": "Kundennummer", "sku_id": "Artikelnummer", "quantity_units": "Menge",
        "invoice_unit_price": "Einzelpreis", "gross_amount": "Bruttobetrag",
        "on_invoice_discount": "Rabatt", "net_invoice_amount": "Nettobetrag",
        "currency": "Währung", "promo_id": "Aktion"}),
    "fact_promo": ("Aktionen.csv", {
        "promo_id": "Aktion", "customer_id": "Kundennummer", "sku_id": "Artikelnummer",
        "start_date": "Beginn", "end_date": "Ende", "mechanic": "Aktionsart",
        "depth_pct": "Rabattsatz", "funding_per_unit_eur": "WKZ"}),
    "fact_off_invoice": ("Konditionen.csv", {
        "off_invoice_id": "Konditionsnummer", "customer_id": "Kundennummer",
        "term_type": "Konditionsart", "period_start": "Zeitraum von", "period_end": "Zeitraum bis",
        "amount": "Betrag", "currency": "Währung", "allocation_basis": "Verteilung",
        "sku_id": "Artikelnummer"}),
}  # fmt: skip
DATES = {"launch_date", "delist_date", "valid_from", "valid_to", "month", "invoice_date",
         "start_date", "end_date", "period_start", "period_end"}  # fmt: skip
NUMBERS = {"list_price_eur", "eur_per_unit", "cogs_per_unit_eur", "invoice_unit_price",
           "gross_amount", "on_invoice_discount", "net_invoice_amount", "depth_pct",
           "funding_per_unit_eur", "amount"}  # fmt: skip
CODES = {"invoice": "RE", "credit_note": "GS"}


def to_client(table: str, value: str, column: str) -> str:
    if not value:
        return value
    if column in DATES:
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    if column in NUMBERS:
        return value.replace(".", ",")
    if column == "document_type":
        return CODES[value]
    return value


def golden_rows(table: str) -> list[dict]:
    with (GOLDEN / f"{table}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_client_files(tmp_path: Path) -> Path:
    """Write the golden data in the client's format into ``tmp_path/client``."""
    out = tmp_path / "client"
    out.mkdir()
    workbook = Workbook()
    workbook.remove(workbook.active)
    for table, (source, names) in CLIENT.items():
        rows = golden_rows(table)
        header = list(names.values())
        body = [[to_client(table, r[c], c) for c in names] for r in rows]
        if "#" in source:
            sheet = workbook.create_sheet(source.split("#")[1])
            sheet.append(header)
            sheet.append([None] * len(header))  # a blank row: row numbers must survive
            for row in body:
                sheet.append(row)
        else:
            text = io.StringIO()
            writer = csv.writer(text, delimiter=";")
            writer.writerow(header)
            writer.writerows(body)
            (out / source).write_bytes(text.getvalue().encode("cp1252"))
    workbook.save(out / "Artikel.xlsx")
    return out


@pytest.fixture
def client_files(tmp_path: Path) -> Path:
    return write_client_files(tmp_path)


def confirmed_mapping(files: list[Path]) -> tuple[dict, dict]:
    """The suggestion, completed the way a person would in the UI."""
    sources = inspect_files(files)
    suggestion = suggest_mapping(sources)
    spec = json.loads(json.dumps(suggestion))
    for table, (source, names) in CLIENT.items():
        entry = spec["tables"].setdefault(table, {"source": source, "columns": {}})
        entry["source"] = source
        entry["columns"] = {t: {"from": c} for t, c in names.items()}
        entry["date_format"] = "dmy_dot"
        entry["decimal"] = ","
    spec["tables"]["fact_sell_in"]["columns"]["document_type"]["map"] = {
        v: k for k, v in CODES.items()
    }
    return suggestion, spec


def test_suggestion_finds_most_columns(client_files: Path) -> None:
    """Synonyms recognise the German export: sources, most columns, formats."""
    files = sorted(client_files.iterdir())
    suggestion = suggest_mapping(inspect_files(files))["tables"]
    for table, (source, names) in CLIENT.items():
        assert suggestion[table]["source"] == source, table
        found = suggestion[table]["columns"]
        hits = sum(1 for t, c in names.items() if found.get(t, {}).get("from") == c)
        assert hits >= len(names) * 0.7, (table, hits, len(names))
    assert suggestion["fact_sell_in"]["date_format"] == "dmy_dot"
    assert suggestion["fact_sell_in"]["decimal"] == ","


def test_mapped_upload_equals_template_upload(client_files: Path, tmp_path: Path) -> None:
    """Same analysis from the client format as from the template; lineage to the original."""
    ws = Workspace(tmp_path / "ws")
    client = ws.create_client("Arany GmbH", "AT")
    files = sorted(client_files.iterdir())
    _, spec = confirmed_mapping(files)
    assert validate_mapping(spec, inspect_files(files)) == []
    mapped = ws.create_upload(
        client["client_id"], [(p.name, p.read_bytes()) for p in files], mapping=spec
    )
    template = ws.create_upload(
        client["client_id"], [(p.name, p.read_bytes()) for p in sorted(GOLDEN.glob("*.csv"))]
    )
    results = {}
    for upload in (mapped, template):
        done = process_upload(ws, upload["upload_id"])
        assert done["status"] == "ready", done["message"]
        con = db.connect(ws.upload_dir(client["client_id"], upload["upload_id"]) / DATABASE_NAME,
                         read_only=True)  # fmt: skip
        try:
            results[upload["upload_id"]] = dataset_view(con)
            if upload is mapped:
                lineage = con.execute(
                    "SELECT DISTINCT source_file FROM raw.dim_product UNION ALL "
                    "SELECT min(source_row)::VARCHAR FROM raw.dim_product"
                ).fetchall()
        finally:
            con.close()
    a, b = results[mapped["upload_id"]], results[template["upload_id"]]
    for key in ("cube", "customer_totals", "sku_totals", "waterfall_total", "pvm", "promo"):
        assert a[key] == b[key], key
    # Excel sheet name kept as lineage; the blank row after the header is skipped, so the
    # first product is data row 2 of the sheet, as in the original file.
    assert lineage == [("Artikel.xlsx#Artikelstamm",), ("2",)]
    assert ws.client_mapping(client["client_id"]) == spec


def test_unparsable_values_are_passed_on_not_fixed(client_files: Path) -> None:
    """A date in the wrong format stays as written, so the quality check reports it."""
    files = sorted(client_files.iterdir())
    _, spec = confirmed_mapping(files)
    spec["tables"]["fact_sell_in"]["date_format"] = "iso"  # wrong on purpose
    data = apply_mapping(files, spec)
    assert data.frames["fact_sell_in"]["invoice_date"].iloc[0].count(".") == 2


def test_invalid_mapping_is_refused(client_files: Path) -> None:
    files = sorted(client_files.iterdir())
    _, spec = confirmed_mapping(files)
    del spec["tables"]["fact_cogs"]
    spec["tables"]["dim_product"]["columns"]["sku_id"] = {"from": "Nincs ilyen"}
    problems = validate_mapping(spec, inspect_files(files))
    assert any("fact_cogs" in p for p in problems)
    assert any("Nincs ilyen" in p for p in problems)


def test_saved_mapping_is_reused(client_files: Path, tmp_path: Path) -> None:
    """Next month: the saved mapping comes back as the suggestion."""
    files = sorted(client_files.iterdir())
    _, spec = confirmed_mapping(files)
    again = suggest_mapping(inspect_files(files), previous=spec)
    assert again["tables"]["fact_sell_in"] == spec["tables"]["fact_sell_in"]
