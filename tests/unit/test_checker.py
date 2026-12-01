"""Lesson checker and CLI (T10): every branch gives the expected verdict and message.

The test lesson ``L00`` asks for the net invoice amount per original currency on the
golden dataset; its expected result is the hand-checked golden file
``data/golden/expected/net_by_original_currency.csv`` (T05), copied at test time.
"""

import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml

from cri.cli import main
from cri.learning.checker import check, hint, load_lesson
from cri.learning.datasets import connect_readonly, dataset_path

ROOT = Path(__file__).resolve().parents[2]
SOLUTION = """
SELECT currency, SUM(net_invoice_amount) AS net_invoice_amount
FROM fact_sell_in
GROUP BY currency
ORDER BY currency
"""
EXERCISE = {
    "title": "Teszt: nettó árbevétel eredeti pénznemben",
    "dataset": "golden",
    "compare": {"order_matters": False, "tolerance": 0.005},
    "hints": ["Irány: csoportosíts pénznemenként.", "Használd a SUM-ot.", "GROUP BY currency"],
}


def make_lessons(folder: Path, **changes: object) -> Path:
    lesson = folder / "L00_teszt"
    lesson.mkdir(parents=True)
    (lesson / "exercise.yaml").write_text(
        yaml.safe_dump({**EXERCISE, **changes}, allow_unicode=True), "utf-8"
    )
    shutil.copy(ROOT / "data/golden/expected/net_by_original_currency.csv", lesson / "expected.csv")
    (lesson / "solution.sql").write_text(SOLUTION, "utf-8")
    return folder


@pytest.fixture(scope="module")
def cache(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("cache")


@pytest.fixture
def lessons(tmp_path: Path) -> Path:
    return make_lessons(tmp_path / "lessons")


def run(answer: str, lessons: Path, cache: Path, tmp_path: Path, **kwargs: object):
    return check(
        "L00",
        answer,
        lessons_dir=lessons,
        cache_dir=cache,
        progress_path=tmp_path / "progress.yaml",
        today=date(2026, 12, 1),
        **kwargs,
    )


# ----------------------------------------------------------------------------- correct


def test_reference_solution_passes_and_records_progress(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    result = run(SOLUTION, lessons, cache, tmp_path)
    assert result.passed and result.stage == "ok"
    assert "Helyes" in str(result)
    progress = yaml.safe_load((tmp_path / "progress.yaml").read_text("utf-8"))
    entry = progress["lessons"]["L00"]
    assert entry["status"] == "passed"
    assert entry["first_passed"] == entry["last_passed"] == "2026-12-01"
    assert entry["times_passed"] == 1
    assert "SUM(net_invoice_amount)" in entry["last_answer"]

    later = check(
        "L00", SOLUTION, lessons_dir=lessons, cache_dir=cache,
        progress_path=tmp_path / "progress.yaml", today=date(2026, 12, 5),
    )  # fmt: skip
    assert later.passed
    entry = yaml.safe_load((tmp_path / "progress.yaml").read_text("utf-8"))["lessons"]["L00"]
    assert (entry["first_passed"], entry["last_passed"], entry["times_passed"]) == (
        "2026-12-01",
        "2026-12-05",
        2,
    )


def test_column_and_row_order_and_case_do_not_matter(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    answer = """
    with t as (select currency, net_invoice_amount from fact_sell_in)
    SELECT SUM(net_invoice_amount) AS NET_INVOICE_AMOUNT, currency AS Currency
    FROM t GROUP BY currency ORDER BY currency DESC
    """
    assert run(answer, lessons, cache, tmp_path).passed


def test_values_within_tolerance_pass(lessons: Path, cache: Path, tmp_path: Path) -> None:
    near = SOLUTION.replace("SUM(net_invoice_amount)", "SUM(net_invoice_amount) + 0.004")
    assert run(near, lessons, cache, tmp_path).passed


# ----------------------------------------------------------------------------- wrong answers


def test_wrong_values_name_the_row_column_and_difference(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    """Typical mistake: credit notes left out."""
    answer = SOLUTION.replace(
        "FROM fact_sell_in", "FROM fact_sell_in WHERE document_type = 'invoice'"
    )
    result = run(answer, lessons, cache, tmp_path)
    assert not result.passed and result.stage == "values"
    text = str(result)
    assert "`net_invoice_amount`" in text and "currency = EUR" in text
    assert "jóváírások" in text
    assert not (tmp_path / "progress.yaml").exists()  # only success is recorded


def test_values_just_outside_tolerance_fail(lessons: Path, cache: Path, tmp_path: Path) -> None:
    far = SOLUTION.replace("SUM(net_invoice_amount)", "SUM(net_invoice_amount) + 0.006")
    result = run(far, lessons, cache, tmp_path)
    assert result.stage == "values"
    assert "2 érték eltér" in str(result)


def test_missing_alias_is_reported_as_column_problem(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    answer = "SELECT currency, SUM(net_invoice_amount) FROM fact_sell_in GROUP BY currency"
    result = run(answer, lessons, cache, tmp_path)
    assert result.stage == "columns"
    text = str(result)
    assert "Hiányzó oszlop: `net_invoice_amount`" in text
    assert "Fölösleges oszlop" in text and "AS" in text


def test_wrong_grouping_is_reported_as_row_count(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    answer = """
    SELECT currency, SUM(net_invoice_amount) AS net_invoice_amount
    FROM fact_sell_in GROUP BY currency, customer_id
    """
    result = run(answer, lessons, cache, tmp_path)
    assert result.stage == "rows"
    assert "2 soros" in str(result) and "GROUP BY" in str(result)


def test_order_counts_when_the_exercise_says_so(cache: Path, tmp_path: Path) -> None:
    lessons = make_lessons(tmp_path / "ordered", compare={"order_matters": True})
    reversed_order = SOLUTION.replace("ORDER BY currency", "ORDER BY currency DESC")
    result = run(reversed_order, lessons, cache, tmp_path)
    assert result.stage == "values"
    assert run(SOLUTION, lessons, cache, tmp_path).passed


# ----------------------------------------------------------------------------- refused answers


@pytest.mark.parametrize(
    ("answer", "word"),
    [
        ("DROP TABLE fact_sell_in", "DROP"),
        ("DELETE FROM fact_sell_in", "DELETE"),
        ("INSERT INTO fact_sell_in SELECT * FROM fact_sell_in", "INSERT"),
        ("UPDATE fact_sell_in SET quantity_units = 0", "UPDATE"),
        ("CREATE TABLE x AS SELECT 1", "CREATE"),
        ("COPY (SELECT 1) TO 'x.csv'", "COPY"),
        ("ATTACH 'x.duckdb'", "ATTACH"),
        ("PRAGMA database_list", "PRAGMA"),
        ("SET threads = 1", "SET"),
    ],
)
def test_dangerous_statements_are_refused_before_running(
    answer: str, word: str, lessons: Path, cache: Path, tmp_path: Path
) -> None:
    result = run(answer, lessons, cache, tmp_path)
    assert not result.passed and result.stage == "safety"
    assert word in str(result) and "csak lekérdezés" in str(result)
    # The data is untouched: the reference solution still passes.
    assert run(SOLUTION, lessons, cache, tmp_path, record_progress=False).passed


def test_more_than_one_statement_is_refused(lessons: Path, cache: Path, tmp_path: Path) -> None:
    result = run(SOLUTION + "; DROP TABLE fact_sell_in", lessons, cache, tmp_path)
    assert result.stage == "safety"
    assert "pontosan egy lekérdezést" in str(result)


@pytest.mark.parametrize(
    "answer",
    [
        "SELECT currency, SUM(net_invoice_amount AS x FROM fact_sell_in",
        "SELEC * FROM fact_sell_in",
    ],
)
def test_syntax_errors_give_a_syntax_message(
    answer: str, lessons: Path, cache: Path, tmp_path: Path
) -> None:
    result = run(answer, lessons, cache, tmp_path)
    assert result.stage == "syntax"
    assert "Szintaktikai hiba" in str(result)


@pytest.mark.parametrize("answer", ["", "   ", "-- csak egy megjegyzés"])
def test_empty_answer(answer: str, lessons: Path, cache: Path, tmp_path: Path) -> None:
    result = run(answer, lessons, cache, tmp_path)
    assert result.stage == "syntax" and "Üres válasz" in str(result)


def test_unknown_column_is_a_runtime_error_with_duckdb_message(
    lessons: Path, cache: Path, tmp_path: Path
) -> None:
    result = run("SELECT curency FROM fact_sell_in", lessons, cache, tmp_path)
    assert result.stage == "runtime"
    assert "elírt" in str(result) and "curency" in str(result)


def test_reading_files_is_blocked(lessons: Path, cache: Path, tmp_path: Path) -> None:
    result = run("SELECT * FROM read_csv('/etc/passwd')", lessons, cache, tmp_path)
    assert not result.passed and result.stage == "runtime"


# ----------------------------------------------------------------------------- lessons, hints


def test_hints_go_from_direction_to_detail(lessons: Path) -> None:
    assert hint("L00", 1, lessons) == "1. tipp (3-ból): Irány: csoportosíts pénznemenként."
    assert hint("L00", 3, lessons).endswith("GROUP BY currency")
    assert hint("L00", 9, lessons).startswith("3. tipp")
    assert hint("L00", 0, lessons).startswith("1. tipp")


def test_lesson_is_loaded_with_defaults(tmp_path: Path) -> None:
    folder = tmp_path / "lessons" / "L00_teszt"
    folder.mkdir(parents=True)
    (folder / "exercise.yaml").write_text("title: Minimál\n", "utf-8")
    (folder / "expected.csv").write_text("a\n1\n", "utf-8")
    lesson = load_lesson("L00", tmp_path / "lessons")
    assert (lesson.dataset, lesson.order_matters, lesson.tolerance) == ("golden", False, 0.005)
    with pytest.raises(FileNotFoundError):
        load_lesson("L99", tmp_path / "lessons")


def test_dataset_connection_is_read_only(cache: Path) -> None:
    con = connect_readonly(dataset_path("golden", cache))
    try:
        with pytest.raises(Exception, match=r"read-only|Cannot execute"):
            con.execute("CREATE TABLE x (a INTEGER)")
        with pytest.raises(Exception, match="configuration"):
            con.execute("SET enable_external_access = true")
    finally:
        con.close()
    with pytest.raises(ValueError, match="Ismeretlen"):
        dataset_path("nincs", cache)


# ----------------------------------------------------------------------------- CLI


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A minimal project folder: golden data and the test lesson."""
    root = tmp_path / "project"
    shutil.copytree(ROOT / "data" / "golden", root / "data" / "golden")
    make_lessons(root / "learning" / "lessons")
    monkeypatch.setenv("CRI_PROJECT_ROOT", str(root))
    return root


def test_cli_learn_check_and_hint(
    project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = tmp_path / "jo.sql"
    good.write_text(SOLUTION, "utf-8")
    bad = tmp_path / "rossz.sql"
    bad.write_text("DROP TABLE fact_sell_in", "utf-8")
    assert main(["learn", "check", "L00", str(good)]) == 0
    assert "Helyes" in capsys.readouterr().out
    assert (project / "learning" / "progress.yaml").is_file()
    assert main(["learn", "check", "L00", str(bad), "--no-progress"]) == 1
    assert "DROP" in capsys.readouterr().out
    assert main(["learn", "hint", "L00", "--level", "2"]) == 0
    assert "Használd a SUM-ot" in capsys.readouterr().out
    assert main(["learn", "check", "L42", str(good)]) == 2


def test_cli_learn_build(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lesson = project / "learning" / "lessons" / "L00_teszt"
    (lesson / "lesson.md").write_text(
        "# L00\n\n## 3. Kód\n\n```sql\nSELECT 1\n```\n\n## 4. Gyakorlófeladat\n\nFeladat.\n",
        "utf-8",
    )
    assert main(["learn", "build"]) == 0
    assert (project / "learning" / "notebooks" / "L00_teszt.ipynb").is_file()
    assert "jupyter lab" in capsys.readouterr().out


def test_cli_generate_and_validate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "generated"
    assert main(["generate", "--seed", "42", "--out", str(out), "--with-defects"]) == 0
    assert (out / "seed-42" / "clean" / "truths.json").is_file()
    assert (out / "seed-42" / "dirty" / "defects.json").is_file()
    capsys.readouterr()
    assert main(["validate", str(out / "seed-42" / "clean")]) == 0
    assert "Nem találtunk hibát" in capsys.readouterr().out
    report = tmp_path / "hibalista.md"
    assert main(["validate", str(out / "seed-42" / "dirty"), "--report", str(report)]) == 1
    assert "# Adatminőségi jelentés" in report.read_text("utf-8")
    assert main(["validate", str(tmp_path / "nincs")]) == 2
