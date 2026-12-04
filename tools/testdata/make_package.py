"""Synthetic CRI test package in a German ERP format (customer format), any length.

usage: make_package.py <out_dir> <years>
"""

import csv
import io
import sys
import time
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

from cri.simulator.config import SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import simulate

SHEETS = {
    "dim_product": "Artikel",
    "dim_customer": "Kunden",
    "dim_price_list": "Preise",
    "fact_cogs": "Kosten",
    "dim_fx_rate": "Kurse",
}
CLIENT = {
    "dim_product": {
        "sku_id": "Artikelnummer",
        "ean": "EAN",
        "sku_name": "Bezeichnung",
        "brand": "Marke",
        "category": "Kategorie",
        "segment": "Segment",
        "pack_size_g": "Gewicht",
        "pack_type": "Verpackung",
        "price_tier": "Preisklasse",
        "launch_date": "Einführung",
        "delist_date": "Auslistung",
    },
    "dim_customer": {
        "customer_id": "Kundennummer",
        "customer_name": "Kundenname",
        "retailer_group": "Kette",
        "channel": "Vertriebskanal",
        "country": "Land",
        "invoice_currency": "Rechnungswährung",
    },
    "dim_price_list": {
        "sku_id": "Artikelnummer",
        "valid_from": "Gültig ab",
        "valid_to": "Gültig bis",
        "list_price_eur": "Listenpreis",
    },
    "dim_fx_rate": {
        "currency": "Währung",
        "month": "Monat",
        "eur_per_unit": "Kurs",
        "fx_rate_source": "Kursquelle",
    },
    "fact_cogs": {
        "sku_id": "Artikelnummer",
        "valid_from": "Gültig ab",
        "valid_to": "Gültig bis",
        "cogs_per_unit_eur": "Herstellkosten",
    },
    "fact_sell_in": {
        "invoice_line_id": "Positions-ID",
        "invoice_id": "Belegnummer",
        "document_type": "Belegart",
        "reference_invoice_line_id": "Bezug",
        "invoice_date": "Belegdatum",
        "customer_id": "Kundennummer",
        "sku_id": "Artikelnummer",
        "quantity_units": "Menge",
        "invoice_unit_price": "Einzelpreis",
        "gross_amount": "Bruttobetrag",
        "on_invoice_discount": "Rabatt",
        "net_invoice_amount": "Nettobetrag",
        "currency": "Währung",
        "promo_id": "Aktion",
    },
    "fact_promo": {
        "promo_id": "Aktion",
        "customer_id": "Kundennummer",
        "sku_id": "Artikelnummer",
        "start_date": "Beginn",
        "end_date": "Ende",
        "mechanic": "Aktionsart",
        "depth_pct": "Rabattsatz",
        "funding_per_unit_eur": "WKZ",
    },
    "fact_off_invoice": {
        "off_invoice_id": "Konditionsnummer",
        "customer_id": "Kundennummer",
        "term_type": "Konditionsart",
        "period_start": "Zeitraum von",
        "period_end": "Zeitraum bis",
        "amount": "Betrag",
        "currency": "Währung",
        "allocation_basis": "Verteilung",
        "sku_id": "Artikelnummer",
    },
}
DATES = {
    "launch_date",
    "delist_date",
    "valid_from",
    "valid_to",
    "month",
    "invoice_date",
    "start_date",
    "end_date",
    "period_start",
    "period_end",
}
NUMBERS = {
    "list_price_eur",
    "eur_per_unit",
    "cogs_per_unit_eur",
    "invoice_unit_price",
    "gross_amount",
    "on_invoice_discount",
    "net_invoice_amount",
    "depth_pct",
    "funding_per_unit_eur",
    "amount",
}
CODES = {"invoice": "RE", "credit_note": "GS"}


def cell(column: str, value: str) -> str:
    if not value:
        return value
    if column in DATES:
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    if column in NUMBERS:
        return value.replace(".", ",")
    if column == "document_type":
        return CODES[value]
    return value


def main() -> None:
    out, years = Path(sys.argv[1]), int(sys.argv[2])
    weeks = 52 * years
    end = date(2026, 11, 30)  # Monday; period ends Sunday 2026-11-29 -> start = end - weeks
    start = end - timedelta(weeks=weeks)
    config = replace(
        SimulatorConfig(),
        start_date=start,
        weeks=weeks,
        first_launch=min(date(2019, 1, 7), start - timedelta(days=700)),
        late_launch_week=min(30 * years, weeks - 10),
        delist_week=weeks - 24,
        price_increase_week=weeks - 44,
    )
    t0 = time.time()
    run = simulate(config)
    tmp = out.parent / f".{out.name}_sim"
    write_run(run.tables, config, tmp, run.truths, load_core=False)
    out.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    book.remove(book.active)
    first, last = start.strftime("%Y-%m"), (end - timedelta(days=1)).strftime("%Y-%m")
    names = {
        "fact_sell_in": f"Umsatz_{first}_bis_{last}.csv",
        "fact_promo": "Aktionen.csv",
        "fact_off_invoice": "Konditionen.csv",
    }
    counts = {}
    for table, columns in CLIENT.items():
        with (tmp / "delivery" / f"{table}.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        counts[table] = len(rows)
        body = [[cell(c, r[c]) for c in columns] for r in rows]
        if table in SHEETS:
            sheet = book.create_sheet(SHEETS[table])
            sheet.append(list(columns.values()))
            for row in body:
                sheet.append(row)
        else:
            text = io.StringIO()
            w = csv.writer(text, delimiter=";", lineterminator="\r\n")
            w.writerow(list(columns.values()))
            w.writerows(body)
            (out / names[table]).write_bytes(text.getvalue().encode("cp1252"))
    book.save(out / "Stammdaten_Alpenkorn.xlsx")
    print(
        f"{out.name}: {years} év ({first} – {last}), számlasor {counts['fact_sell_in']:,}, "
        f"akció {counts['fact_promo']:,}, kondíció {counts['fact_off_invoice']:,}, "
        f"{time.time() - t0:.0f} mp"
    )


if __name__ == "__main__":
    main()
