"""Lessons (T11-T12): every lesson is complete, its reference solution passes the
checker, its typical mistakes fail at the right stage, and its notebook runs."""

import ast
import json
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
import yaml

from cri.learning.build_notebooks import build_notebook
from cri.learning.checker import _filter, check, load_lesson
from cri.learning.datasets import DATASETS, connect_readonly, dataset_path
from cri.schema.contracts import RAW_TABLES, validate_frames

ROOT = Path(__file__).resolve().parents[2]
LESSONS = ROOT / "learning" / "lessons"
FOLDERS = sorted(p for p in LESSONS.iterdir() if p.is_dir())
IDS = [p.name.split("_", 1)[0] for p in FOLDERS]
SECTIONS = [
    "## 1. Üzleti probléma",
    "## 2. Technikai magyarázat",
    "## 3. Kód",
    "## 4. Gyakorlófeladat",
]


def spec(folder: Path) -> dict:
    return yaml.safe_load((folder / "exercise.yaml").read_text("utf-8"))


@pytest.fixture(scope="module")
def cache(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("lesson-cache")


def test_there_is_at_least_one_lesson() -> None:
    assert "L01" in IDS


@pytest.mark.parametrize("folder", FOLDERS, ids=IDS)
def test_lesson_folder_is_complete(folder: Path) -> None:
    for name in ("lesson.md", "example.sql", "exercise.yaml", "expected.csv", "solution.sql"):
        assert (folder / name).is_file(), name
    text = (folder / "lesson.md").read_text("utf-8")
    positions = [text.find(heading) for heading in SECTIONS]
    assert all(p >= 0 for p in positions) and positions == sorted(positions)
    exercise = spec(folder)
    assert exercise["dataset"] in DATASETS
    assert exercise["title"] and exercise["concept"]
    assert len(exercise["hints"]) == 3  # direction, method, detail
    assert len(exercise["typical_mistakes"]) >= 3


@pytest.mark.parametrize("folder", FOLDERS, ids=IDS)
def test_reference_solution_passes(folder: Path, cache: Path) -> None:
    lesson_id = folder.name.split("_", 1)[0]
    result = check(
        lesson_id, (folder / "solution.sql").read_text("utf-8"), cache_dir=cache,
        record_progress=False,
    )  # fmt: skip
    assert result.passed, str(result)


@pytest.mark.parametrize(
    ("lesson_id", "mistake"),
    [
        (folder.name.split("_", 1)[0], mistake)
        for folder in FOLDERS
        for mistake in spec(folder)["typical_mistakes"]
    ],
    ids=lambda v: v["description"] if isinstance(v, dict) else v,
)
def test_typical_mistakes_fail_at_the_right_stage(
    lesson_id: str, mistake: dict, cache: Path
) -> None:
    result = check(lesson_id, mistake["sql"], cache_dir=cache, record_progress=False)
    assert not result.passed
    assert result.stage == mistake["stage"], str(result)


@pytest.mark.parametrize("folder", FOLDERS, ids=IDS)
def test_example_is_one_query_that_runs(folder: Path, cache: Path) -> None:
    example = (folder / "example.sql").read_text("utf-8")
    assert _filter(example) is None
    con = connect_readonly(dataset_path(spec(folder)["dataset"], cache))
    try:
        assert len(con.execute(example).df()) > 0
    finally:
        con.close()

    # The example in lesson.md is the same query as example.sql.
    def norm(sql: str) -> str:
        return " ".join(line.split("--")[0] for line in sql.split("\n")).split()

    lesson = (folder / "lesson.md").read_text("utf-8")
    blocks = re.findall(r"```sql\n(.*?)```", lesson, flags=re.S)
    assert any(norm(block) == norm(example) for block in blocks)


def test_l01_expected_is_the_hand_checked_golden_result() -> None:
    """L01 has no numbers of its own: its expected result is the golden file (T05)."""
    lesson = load_lesson("L01")
    golden = pd.read_csv(
        ROOT / "data" / "golden" / "expected" / "net_by_original_currency.csv",
        dtype=str,
        keep_default_na=False,
    )
    pd.testing.assert_frame_equal(lesson.expected, golden)
    lines = len(pd.read_csv(ROOT / "data" / "golden" / "fact_sell_in.csv"))
    assert f"{lines} számlasor" in (LESSONS / "L01_netto_arbevetel" / "lesson.md").read_text(
        "utf-8"
    )


def test_l02_expected_follows_from_the_golden_enrichment() -> None:
    """L02 = invoice lines with positive list price variance in the hand-checked golden
    enrichment, times the line quantity."""
    golden = ROOT / "data" / "golden"
    enrichment = pd.read_csv(golden / "expected" / "sell_in_enrichment.csv", dtype=str)
    lines = pd.read_csv(golden / "fact_sell_in.csv", dtype=str, keep_default_na=False)
    merged = enrichment.merge(lines, on="invoice_line_id")
    merged = merged[
        (merged["document_type"] == "invoice")
        & (merged["list_price_variance_eur"].astype(float) > 0)
    ]
    derived = pd.DataFrame(
        {
            "invoice_line_id": merged["invoice_line_id"],
            "customer_id": merged["customer_id"],
            "price_gap_eur": merged["list_price_variance_eur"],
            "price_gap_total_eur": [
                f"{Decimal(v) * int(q):.2f}"
                for v, q in zip(
                    merged["list_price_variance_eur"], merged["quantity_units"], strict=True
                )
            ],
        }
    ).reset_index(drop=True)
    pd.testing.assert_frame_equal(load_lesson("L02").expected, derived)


def test_l03_expected_matches_the_quality_check_on_the_dirty_export() -> None:
    """The duplicated line ids are exactly the rows the T04 quality check reports as
    DUP_FULL or DUP_KEY in the dirty ERP export."""
    golden = ROOT / "data" / "golden"
    frames = {
        table: pd.read_csv(golden / f"{table}.csv", dtype=str, keep_default_na=False)
        for table in RAW_TABLES
    }
    export = pd.read_excel(
        golden / "erp_export_dirty.xlsx", sheet_name="fact_sell_in", dtype=str,
        keep_default_na=False,
    )  # fmt: skip
    export["source_row"] = range(1, len(export) + 1)
    frames["fact_sell_in"] = export
    findings = validate_frames(frames).findings
    rows = {f.source_row for f in findings if f.rule_id in ("DUP_FULL", "DUP_KEY")}
    assert {f.rule_id for f in findings} == {"DUP_FULL", "DUP_KEY"}
    ids = export.loc[export["source_row"].isin(rows), "invoice_line_id"].value_counts()
    derived = (
        pd.DataFrame(
            {"invoice_line_id": ids.index.astype(str), "row_count": ids.to_numpy().astype(str)}
        )
        .sort_values("invoice_line_id", key=lambda s: s.astype(int))
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(load_lesson("L03").expected, derived, check_names=False)


def test_curriculum_lists_the_ready_lessons() -> None:
    curriculum = yaml.safe_load((ROOT / "learning" / "curriculum.yaml").read_text("utf-8"))
    ready = {item["folder"] for item in curriculum["lessons"] if item["status"] == "ready"}
    assert ready == {folder.name for folder in FOLDERS}
    ids = [item["id"] for item in curriculum["lessons"]]
    assert ids == sorted(ids) and len(ids) == len(set(ids))


@pytest.mark.parametrize("folder", FOLDERS, ids=IDS)
def test_notebook_is_valid_deterministic_and_runs(
    folder: Path, tmp_path: Path, cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = build_notebook(folder, tmp_path / "a")
    second = build_notebook(folder, tmp_path / "b")
    assert first.read_bytes() == second.read_bytes()
    notebook = json.loads(first.read_text("utf-8"))
    assert notebook["nbformat"] == 4
    cells = notebook["cells"]
    assert len({c["id"] for c in cells}) == len(cells)
    code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    assert code[0].endswith("from cri.learning.notebook import check, hint, sql")
    assert code[-1] == f'check("{folder.name.split("_", 1)[0]}", valasz)'

    # Run every code cell in order, as the kernel would, on the test cache.
    import cri.learning.notebook as nb

    monkeypatch.setattr(nb, "dataset_path", lambda name: dataset_path(name, cache))
    namespace: dict[str, object] = {}
    results = []
    for source in code:
        tree = ast.parse(source)
        last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
        exec(compile(tree, "<cell>", "exec"), namespace)
        value = None
        if last is not None:
            value = eval(compile(ast.Expression(last.value), "<cell>", "eval"), namespace)
        results.append(value)
    tables = [r for r in results if isinstance(r, pd.DataFrame)]
    assert tables and all(len(t) > 0 for t in tables)
    assert results[-1].stage == "syntax"  # the empty answer cell asks for a query
