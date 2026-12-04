"""HTTP API (ADR 0010/0012): a thin layer over the workspace pipeline and the metrics."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from cri import db
from cri.api import create_app
from cri.workspace.catalog import Workspace

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"


def golden_files() -> list[tuple[str, tuple[str, bytes, str]]]:
    return [("files", (p.name, p.read_bytes(), "text/csv")) for p in sorted(GOLDEN.glob("*.csv"))]


@pytest.fixture
def api(tmp_path: Path) -> TestClient:
    ticks = iter(range(10_000))
    ws = Workspace(tmp_path / "ws", clock=lambda: datetime(2026, 12, 1, 9, 0, next(ticks) % 60))
    return TestClient(create_app(ws, origins=("http://localhost:3000",)))


@pytest.fixture
def ready(api: TestClient) -> dict:
    """A client with the golden dataset uploaded and processed."""
    client = api.post("/api/clients", json={"name": "Arany Kft.", "country": "AT"}).json()
    upload = api.post(
        f"/api/clients/{client['client_id']}/uploads", files=golden_files(), data={"label": "arany"}
    ).json()
    assert upload["status"] == "uploaded"
    processed = api.post(f"/api/uploads/{upload['upload_id']}/process").json()
    assert processed["status"] == "ready", processed["message"]
    return processed


def test_health_and_template(api: TestClient) -> None:
    """The API answers and serves the template definition."""
    assert api.get("/api/health").json()["status"] == "ok"
    template = api.get("/api/template").json()
    assert "fact_sell_in" in template["required"]
    assert "invoice_unit_price" in template["columns"]["fact_sell_in"]


def test_dataset_matches_golden_expected(api: TestClient, ready: dict) -> None:
    """Customer × month figures of the API equal the hand-checked golden results."""
    data = api.get(f"/api/uploads/{ready['upload_id']}/dataset").json()
    got: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in data["cube"]:
        cell = got[(row["customer_id"], row["month"])]
        for key in ("net_invoice_eur", "cogs_eur", "off_invoice_eur", "contribution_eur"):
            cell[key] += row[key]
    with (GOLDEN / "expected" / "customer_month_summary.csv").open(encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    assert len(expected) == len(got)
    pairs = {
        "net_invoice_amount_eur": "net_invoice_eur",
        "cogs_eur": "cogs_eur",
        "off_invoice_eur": "off_invoice_eur",
        "margin_after_off_invoice_eur": "contribution_eur",
    }
    for row in expected:
        cell = got[(row["customer_id"], row["month"])]
        for golden_key, api_key in pairs.items():
            assert abs(cell[api_key] - float(row[golden_key])) <= 0.005, (row, api_key)


def test_dataset_is_cached_and_consistent(api: TestClient, ready: dict) -> None:
    """A second call returns the same payload; totals agree with customer totals."""
    url = f"/api/uploads/{ready['upload_id']}/dataset"
    first, second = api.get(url).json(), api.get(url).json()
    assert first == second
    total = first["waterfall_total"]["contribution_eur"]
    assert abs(sum(c["contribution_eur"] for c in first["customer_totals"]) - total) <= 0.05
    assert {c["customer_id"] for c in first["customers"]} >= {
        c["customer_id"] for c in first["customer_totals"]
    }


def test_dataset_has_pvm_bridge(api: TestClient, ready: dict) -> None:
    """The golden data (March and April) supports the month-on-month bridge."""
    data = api.get(f"/api/uploads/{ready['upload_id']}/dataset").json()
    assert [b["id"] for b in data["pvm"]] == ["last1_vs_prev1"]
    bridge = data["pvm"][0]
    assert abs(sum(bridge["components"].values()) - bridge["change_eur"]) <= 0.001


def test_current_and_lists(api: TestClient, ready: dict) -> None:
    """The newest ready upload is the current one; lists include it."""
    assert api.get("/api/current").json()["upload"]["upload_id"] == ready["upload_id"]
    uploads = api.get("/api/uploads", params={"client_id": ready["client_id"]}).json()
    assert [u["upload_id"] for u in uploads] == [ready["upload_id"]]
    assert api.get("/api/clients").json()[0]["ready_count"] == 1
    events = api.get(f"/api/uploads/{ready['upload_id']}/events").json()
    assert events[-1]["step"] == "done"


def test_quality_endpoint(api: TestClient, ready: dict) -> None:
    """A clean upload has a quality report with no findings."""
    quality = api.get(f"/api/uploads/{ready['upload_id']}/quality").json()
    assert quality["finding_count"] == 0
    assert quality["total_rows"] == quality["valid_rows"] > 0
    assert quality["coverage"]["excluded_rows"] == 0  # ADR 0021: full coverage


def test_quality_failed_upload_has_no_dataset(api: TestClient) -> None:
    """Golden data is small: one duplicated line exceeds the 5% coverage threshold
    (ADR 0021), so the upload is not analysed and the dataset answers 409."""
    client = api.post("/api/clients", json={"name": "Hibás Kft."}).json()
    files = golden_files()
    broken = []
    for field, (name, content, kind) in files:
        if name == "fact_sell_in.csv":
            lines = content.decode("utf-8").splitlines(keepends=True)
            content = "".join([*lines, lines[1]]).encode("utf-8")  # full duplicate row
        broken.append((field, (name, content, kind)))
    upload = api.post(f"/api/clients/{client['client_id']}/uploads", files=broken).json()
    processed = api.post(f"/api/uploads/{upload['upload_id']}/process").json()
    assert processed["status"] == "quality_failed"
    assert api.get(f"/api/uploads/{upload['upload_id']}/dataset").status_code == 409
    assert api.get(f"/api/uploads/{upload['upload_id']}/report").status_code == 409
    markdown = api.get(f"/api/uploads/{upload['upload_id']}/quality.md")
    assert markdown.status_code == 200
    assert markdown.headers["content-type"].startswith("text/markdown")
    assert markdown.headers["content-disposition"].endswith(f'hibalista_{upload["upload_id"]}.md"')
    assert "fact_sell_in" in markdown.text
    quality = api.get(f"/api/uploads/{upload['upload_id']}/quality").json()
    assert {f["handling"] for f in quality["findings"]} == {"quarantine"}
    # both copies of golden line 1, plus credit note line 6 that references it (ADR 0021)
    assert quality["coverage"]["excluded_rows"] == 3
    quality = api.get(f"/api/uploads/{upload['upload_id']}/quality").json()
    assert quality["finding_count"] >= 1
    assert api.get("/api/current").json()["upload"] is None


def test_errors_are_hungarian_and_typed(api: TestClient) -> None:
    """Unknown ids give 404, invalid requests 400, both with a Hungarian message."""
    response = api.get("/api/uploads/up-99999")
    assert response.status_code == 404
    assert "Nincs ilyen" in response.json()["detail"]
    assert api.post("/api/clients", json={"name": " "}).status_code == 400
    client = api.post("/api/clients", json={"name": "X"}).json()
    bad = api.post(
        f"/api/clients/{client['client_id']}/uploads",
        files=[("files", ("notes.txt", b"x", "text/plain"))],
    )
    assert bad.status_code == 400


def test_cors_allows_the_frontend(api: TestClient) -> None:
    """The local Next.js origin may call the API from the browser."""
    response = api.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_inspect_and_mapped_upload(api: TestClient, tmp_path: Path) -> None:
    """Client-format files: inspect suggests a mapping; the confirmed mapping processes."""
    import json

    from workspace.test_mapping import CLIENT, confirmed_mapping, write_client_files

    folder = write_client_files(tmp_path)
    files = sorted(folder.iterdir())
    payload = [("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in files]
    client = api.post("/api/clients", json={"name": "Arany GmbH"}).json()
    seen = api.post("/api/inspect", params={"client_id": client["client_id"]}, files=payload).json()
    assert seen["template"] is False
    assert seen["suggestion"]["tables"]["fact_sell_in"]["source"] == CLIENT["fact_sell_in"][0]
    assert any(c["name"] == "document_type" and c["codes"] for c in
               seen["targets"]["fact_sell_in"]["columns"])  # fmt: skip
    _, spec = confirmed_mapping(files)
    bad = api.post(f"/api/clients/{client['client_id']}/uploads", files=payload,
                   data={"mapping": json.dumps({"tables": {}})})  # fmt: skip
    assert bad.status_code == 400
    upload = api.post(f"/api/clients/{client['client_id']}/uploads", files=payload,
                      data={"mapping": json.dumps(spec)}).json()  # fmt: skip
    done = api.post(f"/api/uploads/{upload['upload_id']}/process").json()
    assert done["status"] == "ready", done["message"]
    assert api.get(f"/api/clients/{client['client_id']}/mapping").json()["mapping"] == spec
    again = api.post(
        "/api/inspect", params={"client_id": client["client_id"]}, files=payload
    ).json()
    assert again["from_saved"] is True
    assert again["problems"] == []


def test_report_pdf_draft_and_approved(api: TestClient, ready: dict) -> None:
    """The Net Revenue Check PDF (ADR 0014): draft by default, logged, both languages."""
    uid = ready["upload_id"]
    draft = api.get(f"/api/uploads/{uid}/report?lang=de")
    assert draft.status_code == 200
    assert draft.headers["content-type"] == "application/pdf"
    assert draft.content.startswith(b"%PDF-")
    assert draft.headers["content-disposition"] == (
        f'attachment; filename="net-revenue-check_arany-kft_{uid}_de_draft.pdf"'
    )
    approved = api.get(
        f"/api/uploads/{uid}/report", params={"lang": "hu", "approved_by": "Fruzsina"}
    )
    assert approved.status_code == 200
    assert approved.headers["content-disposition"].endswith(f'_{uid}_hu.pdf"')
    messages = [e["message"] for e in api.get(f"/api/uploads/{uid}/events").json()]
    assert "Net Revenue Check PDF (de, tervezet)." in messages
    assert "Net Revenue Check PDF (hu, jóváhagyta: Fruzsina)." in messages
    assert api.get(f"/api/uploads/{uid}/report?lang=en").status_code == 422
    assert api.get(f"/api/uploads/{uid}/report?kind=slides").status_code == 422
    detail = api.get(f"/api/uploads/{uid}/report", params={"lang": "de", "kind": "detail"})
    assert detail.headers["content-disposition"] == (
        f'attachment; filename="net-revenue-check-detail_arany-kft_{uid}_de_draft.pdf"'
    )
    messages = [e["message"] for e in api.get(f"/api/uploads/{uid}/events").json()]
    assert "Net Revenue Check részletes melléklet (de, tervezet)." in messages


def test_ai_interpretation_flow(tmp_path: Path) -> None:
    """Draft (fake model), refused edit, approval, and the report includes it (ADR 0017)."""
    from ai.test_ai_interpretation import FakeClient, good_content
    from cri.learning.datasets import dataset_path
    from cri.report.premium import build_premium

    con = db.connect(dataset_path("golden", tmp_path / "g"), read_only=True)
    try:
        content = good_content(build_premium(con))
    finally:
        con.close()
    ticks = iter(range(10_000))
    ws = Workspace(tmp_path / "ws", clock=lambda: datetime(2026, 12, 1, 9, 0, next(ticks) % 60))
    api = TestClient(create_app(ws, origins=(), ai_client=FakeClient(content)))
    client = api.post("/api/clients", json={"name": "Arany Kft."}).json()
    upload = api.post(f"/api/clients/{client['client_id']}/uploads", files=golden_files()).json()
    uid = api.post(f"/api/uploads/{upload['upload_id']}/process").json()["upload_id"]

    assert api.get(f"/api/uploads/{uid}/interpretation?lang=hu").status_code == 404
    draft = api.post(f"/api/uploads/{uid}/interpretation?lang=hu")
    assert draft.status_code == 201
    assert draft.json()["status"] == "draft"
    assert "waterfall" in draft.json()["pages"]

    bad = json.loads(json.dumps(content))
    bad["notes"]["customers"] = "Kitalált szám: 31 337 €."
    refused = api.put(f"/api/uploads/{uid}/interpretation?lang=hu", json={"content": bad})
    assert refused.status_code == 422
    assert refused.json()["problems"][0]["number"] == "31337"

    ok = api.put(
        f"/api/uploads/{uid}/interpretation?lang=hu",
        json={"content": content, "approved_by": "Fruzsina"},
    )
    assert (ok.json()["status"], ok.json()["approved_by"]) == ("approved", "Fruzsina")
    assert api.get(f"/api/uploads/{uid}/interpretation?lang=hu").json()["status"] == "approved"
    messages = [e["message"] for e in api.get(f"/api/uploads/{uid}/events").json()]
    assert "AI-értelmezés jóváhagyva (hu): Fruzsina." in messages
    report = api.get(f"/api/uploads/{uid}/report?lang=hu")
    assert report.status_code == 200 and report.content.startswith(b"%PDF-")


def test_ai_without_key_is_503(api: TestClient, ready: dict, monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    response = api.post(f"/api/uploads/{ready['upload_id']}/interpretation?lang=de")
    assert response.status_code == 503
    assert "API-kulcs" in response.json()["detail"]


def test_pulse_pdf(api: TestClient, ready: dict) -> None:
    """Commercial Pulse of the newest month (golden: April 2026, compared with March)."""
    uid = ready["upload_id"]
    response = api.get(f"/api/uploads/{uid}/pulse?lang=hu")
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-")
    assert response.headers["content-disposition"] == (
        f'attachment; filename="commercial-pulse_arany-kft_{uid}_hu_draft.pdf"'
    )
    assert api.get(f"/api/uploads/{uid}/pulse?month=2030-01").status_code == 404
    assert api.get(f"/api/uploads/{uid}/pulse?month=jan").status_code == 422
    messages = [e["message"] for e in api.get(f"/api/uploads/{uid}/events").json()]
    assert "Commercial Pulse (utolsó hónap, hu, tervezet)." in messages
