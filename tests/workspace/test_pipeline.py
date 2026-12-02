"""Workspace and processing pipeline (ADR 0011): real files, real DuckDB, real checks."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from cri import db
from cri.quality.categories import CATEGORIES, category_of
from cri.quality.rules import RULES
from cri.simulator.run import Simulation
from cri.workspace.catalog import Workspace, WorkspaceError
from cri.workspace.pipeline import DATABASE_NAME, process_upload

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"


def files_in(folder: Path, pattern: str = "*.csv") -> list[tuple[str, bytes]]:
    return [(p.name, p.read_bytes()) for p in sorted(folder.glob(pattern))]


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    ticks = iter(range(10_000))
    return Workspace(tmp_path / "ws", clock=lambda: datetime(2026, 12, 1, 9, 0, next(ticks) % 60))


def db_count(ws: Workspace, upload: dict, sql: str) -> int:
    path = ws.upload_dir(upload["client_id"], upload["upload_id"]) / DATABASE_NAME
    con = db.connect(path, read_only=True)
    try:
        return con.execute(sql).fetchone()[0]
    finally:
        con.close()


# ----------------------------------------------------------------------------- clients, uploads


def test_clients_are_created_listed_and_kept_apart(ws: Workspace, golden_files) -> None:
    a = ws.create_client("Alpenkorn Foods", "AT", "teszt")
    b = ws.create_client("Golden Test")
    assert (a["client_id"], b["client_id"]) == ("cl-00001", "cl-00002")
    with pytest.raises(WorkspaceError, match="Már van ilyen nevű"):
        ws.create_client("alpenkorn foods")
    with pytest.raises(WorkspaceError, match="nem lehet üres"):
        ws.create_client("  ")
    with pytest.raises(WorkspaceError, match="két nagybetű"):
        ws.create_client("X", "aut")
    upload = ws.create_upload(a["client_id"], golden_files)
    assert ws.upload_dir(a["client_id"], upload["upload_id"]).parent.parent.name == a["client_id"]
    assert [c["upload_count"] for c in ws.list_clients()] == [1, 0]
    assert ws.list_uploads(b["client_id"]) == []


def test_uploaded_files_are_stored_unchanged(ws: Workspace, golden_files) -> None:
    client = ws.create_client("Golden Test")
    upload = ws.create_upload(client["client_id"], golden_files, label="2026 Q1")
    assert upload["status"] == "uploaded" and upload["label"] == "2026 Q1"
    assert upload["file_count"] == len(golden_files)
    assert upload["size_bytes"] == sum(len(c) for _, c in golden_files)
    stored = {p.name: p.read_bytes() for p in ws.upload_files(upload["upload_id"])}
    assert stored == dict(golden_files)
    assert [e["step"] for e in ws.events(upload["upload_id"])] == ["upload"]


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ([], "Nincs feltöltött fájl"),
        ([("../x.csv", b"a")], "Nem engedélyezett fájlnév"),
        ([("adat.pdf", b"a")], "nem támogatott fájltípus"),
        ([("dim_product.csv", b"")], "üres fájl"),
        ([("a.csv", b"1"), ("A.csv", b"2")], "ugyanaz a neve"),
    ],
)
def test_bad_uploads_are_refused(ws: Workspace, files, message: str) -> None:
    client = ws.create_client("Golden Test")
    with pytest.raises(WorkspaceError, match=message):
        ws.create_upload(client["client_id"], files)
    with pytest.raises(WorkspaceError, match="Nincs ilyen ügyfél"):
        ws.create_upload("cl-99999", [("a.csv", b"1")])


# ----------------------------------------------------------------------------- processing


def test_golden_data_is_processed_into_core(ws: Workspace, golden_files) -> None:
    client = ws.create_client("Golden Test")
    upload = process_upload(ws, ws.create_upload(client["client_id"], golden_files)["upload_id"])
    assert upload["status"] == "ready", upload["message"]
    assert upload["finding_count"] == 0 and upload["run_id"].startswith("run-up-00001-")
    assert db_count(ws, upload, "SELECT count(*) FROM core.fact_sell_in") == 12
    assert db_count(ws, upload, "SELECT count(*) FROM raw.fact_sell_in") == 12
    # Calendar covers whole years around the invoice dates.
    assert db_count(ws, upload, "SELECT count(*) FROM core.dim_calendar") == 365
    steps = [e["step"] for e in ws.events(upload["upload_id"])]
    assert steps == ["upload", "start", "read", "raw", "quality", "core", "done"]
    folder = ws.upload_dir(client["client_id"], upload["upload_id"])
    manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
    assert manifest["status"] == "ready" and manifest["row_counts"]["fact_sell_in"] == 12
    assert "Nem találtunk hibát" in (folder / "quality.md").read_text("utf-8")


def test_dirty_erp_export_stops_before_core_and_explains_why(ws: Workspace) -> None:
    files = [f for f in files_in(GOLDEN) if f[0] != "fact_sell_in.csv"]
    files += files_in(GOLDEN, "erp_export_dirty.xlsx")
    client = ws.create_client("Golden Test")
    upload = process_upload(ws, ws.create_upload(client["client_id"], files)["upload_id"])
    assert upload["status"] == "quality_failed"
    assert upload["finding_count"] == 4  # 2 x DUP_FULL + 2 x DUP_KEY
    assert db_count(ws, upload, "SELECT count(*) FROM raw.fact_sell_in") == 14  # nothing deleted
    assert db_count(ws, upload, "SELECT count(*) FROM core.fact_sell_in") == 0
    quality = json.loads(
        (ws.upload_dir(client["client_id"], upload["upload_id"]) / "quality.json").read_text(
            "utf-8"
        )
    )
    rules = sorted(f["rule_id"] for f in quality["findings"])
    assert rules == ["DUP_FULL", "DUP_FULL", "DUP_KEY", "DUP_KEY"]
    first = quality["findings"][0]
    assert first["source_file"] == "erp_export_dirty.xlsx#fact_sell_in"
    assert first["reason"] == RULES[first["rule_id"]].message_hu
    assert first["category"] == "duplicate"


def test_alpenkorn_clean_and_dirty(ws: Workspace, alpenkorn: tuple[Simulation, Path]) -> None:
    sim, out = alpenkorn
    client = ws.create_client("Alpenkorn Foods", "AT")
    clean = process_upload(
        ws, ws.create_upload(client["client_id"], files_in(out / "clean" / "delivery"))["upload_id"]
    )
    assert clean["status"] == "ready"
    lines = len(sim.tables["fact_sell_in"])
    assert db_count(ws, clean, "SELECT count(*) FROM core.fact_sell_in") == lines
    dirty = process_upload(
        ws, ws.create_upload(client["client_id"], files_in(out / "dirty" / "delivery"))["upload_id"]
    )
    assert dirty["status"] == "quality_failed"
    quality = json.loads(
        (ws.upload_dir(client["client_id"], dirty["upload_id"]) / "quality.json").read_text("utf-8")
    )
    found = {(f["table"], f["source_row"], f["rule_id"]) for f in quality["findings"]}
    assert found == sim.dirty.expected_findings()  # exactly the injected defects
    assert ws.summary()["findings"] == len(found)


def test_broken_upload_fails_with_message_and_can_be_retried(ws: Workspace) -> None:
    client = ws.create_client("Golden Test")
    upload = ws.create_upload(client["client_id"], [("invoices.csv", b"a,b\n1,2\n")])
    result = process_upload(ws, upload["upload_id"])
    assert result["status"] == "failed"
    assert "ismeretlen tábla" in result["message"]
    assert ws.events(upload["upload_id"])[-1]["level"] == "error"
    again = process_upload(ws, upload["upload_id"])  # failed uploads may be retried
    assert again["status"] == "failed"


def test_processed_upload_is_not_processed_twice(ws: Workspace, golden_files) -> None:
    client = ws.create_client("Golden Test")
    upload = process_upload(ws, ws.create_upload(client["client_id"], golden_files)["upload_id"])
    with pytest.raises(WorkspaceError, match="csak új vagy hibával"):
        process_upload(ws, upload["upload_id"])


def test_invalid_value_is_caught_before_core(ws: Workspace, golden_files) -> None:
    """A zero list price would violate a core CHECK; the contracts report it first, so
    the upload stops at quality_failed with a reason instead of a database error."""
    files = dict(golden_files)
    files["dim_price_list.csv"] = files["dim_price_list.csv"].replace(b"4.2000", b"0.0000", 1)
    client = ws.create_client("Golden Test")
    upload = process_upload(
        ws, ws.create_upload(client["client_id"], list(files.items()))["upload_id"]
    )
    assert upload["status"] == "quality_failed"  # POSITIVE: caught by the contracts first
    assert any(
        f["rule_id"] == "POSITIVE"
        for f in json.loads(
            (ws.upload_dir(client["client_id"], upload["upload_id"]) / "quality.json").read_text()
        )["findings"]
    )


def test_every_rule_has_a_category() -> None:
    assert {category_of(rule) for rule in RULES} <= set(CATEGORIES)
    with pytest.raises(KeyError):
        category_of("NO_SUCH_RULE")


def test_a_ready_upload_refreshes_the_bi_tables(ws: Workspace, golden_files) -> None:
    """After a clean upload the stable BI folder (Metabase, ADR 0019) is up to date."""
    client = ws.create_client("Golden Test")
    upload = process_upload(ws, ws.create_upload(client["client_id"], golden_files)["upload_id"])
    assert upload["status"] == "ready", upload["message"]
    assert not [e for e in ws.events(upload["upload_id"]) if e["step"] == "bi"]
    current = ws.root / "bi" / "current"
    assert (current / "catalog.sql").is_file()
    assert (current / "gold_price_waterfall.parquet").stat().st_size > 0
