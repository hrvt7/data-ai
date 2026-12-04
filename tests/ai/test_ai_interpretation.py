"""AI interpretation (W18, ADR 0017), without calling the real API.

1. The number check reads German and Hungarian formats, masks names, rejects any
   number that is not one of the report's figures.
2. Drafting: the model must answer through the tool; a draft with an unknown number is
   sent back once; what still fails is dropped. No API key: a clear error.
3. Storage: drafts, edits and approval are re-checked; text for other data is ignored.
4. Report: approved or draft AI text is marked as such; a text that no longer matches
   the figures is refused at print time.
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from cri import db
from cri.ai import (
    AIUnavailableError,
    check_content,
    draft_interpretation,
    numbers_in,
    report_facts,
    store,
)
from cri.learning.datasets import dataset_path
from cri.report import ReportMeta
from cri.report.premium import build_premium, premium_html
from cri.report.texts import texts

NOW = datetime(2026, 12, 2, 10, 0)
META = ReportMeta("Arany Kft.", "2026-12-02", "golden", run_id="r", code_version="0.1.0")


class FakeClient:
    """Returns the given tool inputs one after the other and records the requests."""

    def __init__(self, *answers: dict) -> None:
        self.answers = list(answers)
        self.calls: list[dict] = []
        self.messages = self

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="tool_use", input=self.answers.pop(0))]
        )


@pytest.fixture(scope="module")
def golden(tmp_path_factory: pytest.TempPathFactory):
    con = db.connect(dataset_path("golden", tmp_path_factory.mktemp("g")), read_only=True)
    try:
        data = build_premium(con)
    finally:
        con.close()
    return data, report_facts(data, "hu")


def good_content(data) -> dict:
    t = texts("hu")
    contribution = t.money(data.report.totals["contribution_eur"])
    margin = t.pct(data.report.customers[0].contribution_margin)
    return {
        "titles": {"waterfall": f"A fedezet {contribution}, ez a lényeg"},
        "notes": {"customers": f"{data.report.customers[0].name} fedezeti hányada {margin}."},
        "findings": [
            {"title": "Első", "finding": f"Fedezet: {contribution}.", "action": "Tárgyalni."},
            {"title": "Második", "finding": "Számok nélkül.", "action": "Ellenőrizni."},
            {"title": "Harmadik", "finding": "Szintén.", "action": "Mérni."},
        ],
    }


def test_numbers_in_both_formats_and_names_masked() -> None:
    text = "Granola Nut 750g: 1.234.567 € und 35,3 %; 1 234 567 € és −4,8%; 2026. 01. 19."
    assert numbers_in(text, ["Granola Nut 750g"]) == [
        Decimal("1234567"), Decimal("35.3"), Decimal("1234567"), Decimal("4.8"),
        Decimal("2026"), Decimal("1"), Decimal("19"),
    ]  # fmt: skip


def test_check_accepts_report_figures_and_rejects_others(golden) -> None:
    data, facts = golden
    assert check_content(good_content(data), facts).ok
    bad = good_content(data)
    bad["findings"][1]["finding"] = "Évente 987 654 € nyerhető vissza."
    result = check_content(bad, facts)
    assert [(p["where"], p["number"]) for p in result.problems] == [
        ("findings.2.finding", "987654")
    ]


def test_draft_retries_once_then_drops(golden) -> None:
    data, facts = golden
    bad = good_content(data)
    bad["titles"]["exec"] = "Évente 4 444 444 € nyerhető vissza"
    client = FakeClient(bad, bad)
    draft = draft_interpretation(facts, client=client, model="test-model")
    assert len(client.calls) == 2
    assert "not in the facts" in client.calls[1]["messages"][0]["content"]
    assert client.calls[0]["tool_choice"] == {"type": "tool", "name": "write_interpretation"}
    assert draft.check.ok
    assert draft.dropped == ["titles.exec"]
    assert "exec" not in draft.content["titles"]


def test_draft_accepts_a_clean_answer_first_time(golden) -> None:
    data, facts = golden
    client = FakeClient(good_content(data))
    # mask=False: this test is about "nothing but the facts"; masking has its own test
    draft = draft_interpretation(facts, client=client, model="test-model", mask=False)
    assert len(client.calls) == 1 and draft.check.ok and not draft.dropped
    sent = json.loads(client.calls[0]["messages"][0]["content"].split("\n\n", 1)[1])
    assert sent == facts  # only the computed facts go to the model


def test_no_api_key_is_a_clear_error(golden, monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(AIUnavailableError, match="API-kulcs"):
        draft_interpretation(golden[1])


def test_store_edit_and_approve(golden, tmp_path: Path) -> None:
    data, facts = golden
    draft = draft_interpretation(facts, client=FakeClient(good_content(data)), model="m")
    record = store.save_draft(tmp_path, draft, facts, NOW)
    assert record["status"] == "draft"
    assert store.load(tmp_path, "hu", facts)["content"] == draft.content
    edited = json.loads(json.dumps(draft.content))
    edited["findings"][0]["action"] = "Tárgyalni 123 456 € célértékkel."
    with pytest.raises(store.InterpretationRejected) as error:
        store.approve(tmp_path, "hu", edited, facts, NOW, "Fruzsina")
    assert error.value.problems[0]["number"] == "123456"
    approved = store.approve(tmp_path, "hu", draft.content, facts, NOW, "Fruzsina")
    assert (approved["status"], approved["approved_by"]) == ("approved", "Fruzsina")
    other = dict(facts, lang="hu", names=[*facts["names"], "Új vevő"])
    assert store.load(tmp_path, "hu", other) is None  # written for other data


def test_report_marks_ai_text(golden) -> None:
    data, _ = golden
    content = good_content(data)
    draft_html = premium_html(data, META, "hu", {"status": "draft", "content": content})
    assert "AI-TERVEZET · FRUZSINA JÓVÁHAGYÁSÁRA VÁR" in draft_html
    assert "Elemzői értékelés és javaslatok" in draft_html
    assert content["titles"]["waterfall"] in draft_html
    approved = {"status": "approved", "approved_by": "Fruzsina", "content": content}
    approved_html = premium_html(data, META, "hu", approved)
    assert "AI-ÉRTELMEZÉS · JÓVÁHAGYTA: Fruzsina" in approved_html
    assert "AI-TERVEZET" not in approved_html
    plain = premium_html(data, META, "hu")
    assert "AI-" not in plain and "Elemzői értékelés" not in plain


def test_print_refuses_text_with_unknown_numbers(golden, tmp_path: Path) -> None:
    from cri.report.premium import premium_report

    data, _ = golden
    bad = good_content(data)
    bad["notes"]["customers"] = "Egy kitalált szám: 31 337 €."
    con = db.connect(dataset_path("golden", tmp_path), read_only=True)
    try:
        with pytest.raises(ValueError, match="numbers not in the report"):
            premium_report(con, META, "hu", {"status": "draft", "content": bad})
    finally:
        con.close()


def explained_content(data) -> dict:
    """A draft with the longer professional parts: page explanations and reasons."""
    content = good_content(data)
    contribution = texts("hu").money(data.report.totals["contribution_eur"])
    content["explanations"] = {
        "waterfall": f"Az árlépcső a listaártól a fedezetig vezet; a fedezet {contribution}.",
        "unknown_page": "Ilyen oldal nincs.",
    }
    content["findings"][0]["why"] = "A feltételek évek alatt rakódtak egymásra."
    return content


def test_explanations_and_reasons_are_kept_and_number_checked(golden) -> None:
    """The longer texts follow the same rule: only computed figures, checked per part."""
    data, facts = golden
    draft = draft_interpretation(facts, client=FakeClient(explained_content(data)), model="m")
    assert draft.check.ok and not draft.dropped
    assert set(draft.content["explanations"]) == {"waterfall"}  # unknown page keys go
    assert draft.content["findings"][0]["why"].startswith("A feltételek")
    assert draft.content["findings"][1]["why"] == ""  # optional part

    bad = explained_content(data)
    bad["explanations"]["waterfall"] = "A fedezet 7 654 321 € lenne."
    bad["findings"][0]["why"] = "Ez 31 415 € hatás."
    problems = check_content(bad, facts).problems
    assert {(p["where"], p["number"]) for p in problems} == {
        ("explanations.waterfall", "7654321"),
        ("findings.1.why", "31415"),
    }
    dropped = draft_interpretation(facts, client=FakeClient(bad, bad), model="m")
    assert dropped.check.ok
    assert "explanations.waterfall" in dropped.dropped
    assert "waterfall" not in dropped.content["explanations"]


def test_approve_keeps_explanations_and_rejects_unknown_numbers(golden, tmp_path: Path) -> None:
    data, facts = golden
    draft = draft_interpretation(facts, client=FakeClient(explained_content(data)), model="m")
    store.save_draft(tmp_path, draft, facts, NOW)
    approved = store.approve(tmp_path, "hu", draft.content, facts, NOW, "Fruzsina")
    assert approved["content"]["explanations"] == draft.content["explanations"]
    assert approved["content"]["findings"][0]["why"]
    edited = json.loads(json.dumps(draft.content))
    edited["explanations"]["waterfall"] = "Kézzel beírt 424 242 €."
    with pytest.raises(store.InterpretationRejected):
        store.approve(tmp_path, "hu", edited, facts, NOW, "Fruzsina")


def test_prompt_asks_for_professional_explanations() -> None:
    from cri.ai.interpret import SYSTEM, TOOL

    assert "Explanations" in SYSTEM and "mechanism" in SYSTEM and "never calculate" in SYSTEM
    assert "explanations" in TOOL["input_schema"]["required"]


def test_names_leave_only_as_codes_and_come_back(golden) -> None:
    """Customer and product names are not sent to the API; the answer gets them back."""
    from cri.ai.interpret import mask_names

    data, facts = golden
    assert facts["names"], "the golden report names customers"
    masked, codes = mask_names(facts)
    name = data.report.customers[0].name
    code = next(c for c, n in codes.items() if n == name)
    answer = good_content(data)
    answer["notes"]["customers"] = answer["notes"]["customers"].replace(name, code)
    client = FakeClient(answer)
    draft = draft_interpretation(facts, client=client, model="m")  # masking is the default
    prompt = client.calls[0]["messages"][0]["content"]
    for real in facts["names"]:
        assert real not in prompt
    assert code in prompt and "replaced by codes" in prompt
    assert name in draft.content["notes"]["customers"] and code not in json.dumps(draft.content)
    assert draft.check.ok
    # figures are untouched by masking
    assert json.dumps(masked["facts"]).count("€") == json.dumps(facts["facts"]).count("€")
