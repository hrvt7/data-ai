"""Lesson checker (T10): checks an SQL answer against the lesson's expected result.

Steps (CLAUDE.md 7):

1. **SQLGlot filter.** The answer must parse and be exactly one query (``SELECT``,
   ``WITH ... SELECT`` or a set operation such as ``UNION``). Anything that writes,
   changes settings or reads files is refused before it reaches the database.
2. **Read-only run** on the lesson's dataset (no writes, no file access).
3. **Comparison** with ``expected.csv``: column names (order free), row count, then
   every value; numbers within ``tolerance`` (default 0.005), everything else as text.
   Row order only counts if the exercise says so.
4. **Feedback** in Hungarian, one clear message per problem.
5. On success ``learning/progress.yaml`` is updated.

The verdict is always deterministic: an AI may explain it, never decide it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import sqlglot
import yaml
from sqlglot import exp

from cri.learning.datasets import connect_readonly, dataset_path, project_root

__all__ = ["CheckResult", "Lesson", "check", "check_file", "hint", "load_lesson"]

DEFAULT_TOLERANCE = 0.005
MAX_DIFFERENCES = 3
_FORBIDDEN = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
    exp.Command, exp.Copy, exp.Pragma, exp.Attach, exp.Detach, exp.Set, exp.Use,
)  # fmt: skip


@dataclass(frozen=True)
class Lesson:
    """A lesson's exercise, as defined by its folder (``learning/lessons/LNN_name/``)."""

    lesson_id: str
    title: str
    folder: Path
    dataset: str
    expected: pd.DataFrame  # all values as text, exactly as in expected.csv
    order_matters: bool = False
    tolerance: float = DEFAULT_TOLERANCE
    hints: tuple[str, ...] = ()


@dataclass
class CheckResult:
    """Outcome of a check. ``stage`` tells where it stopped:
    ``syntax``, ``safety``, ``runtime``, ``columns``, ``rows``, ``values`` or ``ok``."""

    lesson_id: str
    passed: bool
    stage: str
    messages: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        head = "✅ Helyes!" if self.passed else "❌ Még nem jó."
        return "\n".join([f"{head} ({self.lesson_id})", *self.messages])

    def __repr__(self) -> str:  # plain-text display in a notebook
        return str(self)

    def _repr_markdown_(self) -> str:  # nicer output in JupyterLab
        return str(self).replace("\n", "  \n")


# ----------------------------------------------------------------------------- lessons


def _lessons_dir(lessons_dir: Path | None) -> Path:
    return lessons_dir or project_root() / "learning" / "lessons"


def load_lesson(lesson_id: str, lessons_dir: Path | None = None) -> Lesson:
    """Load ``<lessons_dir>/<lesson_id>_*/exercise.yaml`` and ``expected.csv``."""
    folders = sorted(_lessons_dir(lessons_dir).glob(f"{lesson_id}_*"))
    if len(folders) != 1:
        raise FileNotFoundError(f"Nem találom a(z) {lesson_id} leckét ({len(folders)} találat).")
    folder = folders[0]
    spec = yaml.safe_load((folder / "exercise.yaml").read_text("utf-8")) or {}
    compare = spec.get("compare", {})
    expected = pd.read_csv(folder / "expected.csv", dtype=str, keep_default_na=False)
    return Lesson(
        lesson_id=lesson_id,
        title=str(spec.get("title", lesson_id)),
        folder=folder,
        dataset=str(spec.get("dataset", "golden")),
        expected=expected,
        order_matters=bool(compare.get("order_matters", False)),
        tolerance=float(compare.get("tolerance", DEFAULT_TOLERANCE)),
        hints=tuple(str(h).strip() for h in spec.get("hints", [])),
    )


def hint(lesson_id: str, level: int = 1, lessons_dir: Path | None = None) -> str:
    """Hint of the given level (1 = direction, 3 = solution detail)."""
    hints = load_lesson(lesson_id, lessons_dir).hints
    if not hints:
        return "Ehhez a leckéhez nincs tipp."
    level = min(max(level, 1), len(hints))
    return f"{level}. tipp ({len(hints)}-ból): {hints[level - 1]}"


# ----------------------------------------------------------------------------- step 1: filter


def _filter(sql: str) -> tuple[str, str] | None:
    """Return (stage, message) if the answer must be refused, else None."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except sqlglot.errors.ParseError as error:
        first = error.errors[0] if error.errors else {}
        where = (
            f" (a(z) {first.get('line')}. sor {first.get('col')}. karaktere körül)"
            if first.get("line")
            else ""
        )
        return (
            "syntax",
            f"Szintaktikai hiba{where}: a lekérdezést nem lehet értelmezni. Nézd meg a "
            "zárójeleket, a vesszőket és a kulcsszavak írását (SELECT, FROM, GROUP BY).",
        )
    if not statements:
        return "syntax", "Üres válasz: írj egy SELECT lekérdezést."
    if len(statements) > 1:
        return (
            "safety",
            f"{len(statements)} utasítást kaptam, de pontosan egy lekérdezést várok. "
            "Töröld a fölösleges részt (és a pontosvesszőt a lekérdezések között).",
        )
    statement = statements[0]
    if not isinstance(statement, exp.Query) or any(
        isinstance(node, _FORBIDDEN) for node in statement.walk()
    ):
        kind = statement.key.upper()
        return (
            "safety",
            f"Ez egy {kind} utasítás. A leckékben csak lekérdezés (SELECT) futhat, "
            "adatot módosítani vagy törölni nem lehet – ez a valódi adat védelme.",
        )
    return None


# ----------------------------------------------------------------------------- step 3: compare


def _as_text(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if value is pd.NaT:
        return ""
    if isinstance(value, datetime | pd.Timestamp):
        if value.hour == value.minute == value.second == 0 and not getattr(value, "microsecond", 0):
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def _sort_key(row: list[str]) -> tuple[tuple[int, float, str], ...]:
    key = []
    for cell in row:
        number = _number(cell)
        key.append((0, round(number, 2), "") if number is not None else (1, 0.0, cell))
    return tuple(key)


def _compare(lesson: Lesson, result: pd.DataFrame) -> tuple[str, list[str]] | None:
    expected_cols = list(lesson.expected.columns)
    actual_cols = [str(c) for c in result.columns]
    lower = {c.lower(): c for c in actual_cols}
    missing = [c for c in expected_cols if c.lower() not in lower]
    extra = [c for c in actual_cols if c.lower() not in {e.lower() for e in expected_cols}]
    if missing or extra:
        messages = ["Az oszlopok nem egyeznek a várt eredménnyel."]
        if missing:
            messages.append("Hiányzó oszlop: " + ", ".join(f"`{c}`" for c in missing) + ".")
        if extra:
            messages.append("Fölösleges oszlop: " + ", ".join(f"`{c}`" for c in extra) + ".")
        messages.append(
            "Tipp: az oszlopnak az `AS` kulcsszóval adhatsz nevet, pl. "
            "`SUM(net_invoice_amount) AS net_invoice_amount`. Várt oszlopok: "
            + ", ".join(f"`{c}`" for c in expected_cols)
            + "."
        )
        return "columns", messages

    actual = result[[lower[c.lower()] for c in expected_cols]]
    actual_rows = [[_as_text(v) for v in row] for row in actual.itertuples(index=False)]
    expected_rows = lesson.expected.to_numpy().tolist()
    if len(actual_rows) != len(expected_rows):
        return "rows", [
            f"A várt eredmény {len(expected_rows)} soros, a te lekérdezésed "
            f"{len(actual_rows)} sort adott.",
            "Tipp: ha több sor jött ki, hiányozhat egy szűrés (WHERE) vagy a csoportosítás "
            "(GROUP BY); ha kevesebb, lehet, hogy túl szigorú a szűrés.",
        ]
    if not lesson.order_matters:
        actual_rows = sorted(actual_rows, key=_sort_key)
        expected_rows = sorted(expected_rows, key=_sort_key)

    differences = []
    for number, (want, got) in enumerate(zip(expected_rows, actual_rows, strict=True), start=1):
        for column, w, g in zip(expected_cols, want, got, strict=True):
            w_num, g_num = _number(w), _number(g)
            if w_num is not None and g_num is not None:
                if abs(w_num - g_num) <= lesson.tolerance + 1e-9:
                    continue
                detail = f"{w} helyett {g} (eltérés: {g_num - w_num:+.4f})"
            elif w == g:
                continue
            else:
                detail = f"„{w}” helyett „{g}”"
            label = f"{expected_cols[0]} = {want[0]}"
            differences.append(f"{number}. sor ({label}), `{column}` oszlop: {detail}.")
    if differences:
        shown = differences[:MAX_DIFFERENCES]
        more = len(differences) - len(shown)
        messages = [f"A szerkezet jó, de {len(differences)} érték eltér a várttól:", *shown]
        if more:
            messages.append(f"… és még {more} eltérés.")
        messages.append(
            f"A számokat {lesson.tolerance} tűréssel hasonlítom össze. "
            "Ellenőrizd a szűrést, a képletet és azt, hogy a jóváírások is benne vannak-e."
        )
        return "values", messages
    return None


# ----------------------------------------------------------------------------- progress


def _record_success(progress_path: Path, lesson: Lesson, sql: str, today: date) -> None:
    data = {}
    if progress_path.is_file():
        data = yaml.safe_load(progress_path.read_text("utf-8")) or {}
    lessons = data.setdefault("lessons", {})
    entry = lessons.setdefault(lesson.lesson_id, {})
    entry["title"] = lesson.title
    entry["status"] = "passed"
    entry.setdefault("first_passed", today.isoformat())
    entry["last_passed"] = today.isoformat()
    entry["times_passed"] = int(entry.get("times_passed", 0)) + 1
    entry["last_answer"] = sql.strip()
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    progress_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=True), "utf-8")


# ----------------------------------------------------------------------------- public API


def check(
    lesson_id: str,
    answer: str,
    *,
    lessons_dir: Path | None = None,
    cache_dir: Path | None = None,
    progress_path: Path | None = None,
    record_progress: bool = True,
    today: date | None = None,
) -> CheckResult:
    """Check an SQL answer for a lesson, e.g. ``check("L01", "SELECT ...")``."""
    lesson = load_lesson(lesson_id, lessons_dir)
    refused = _filter(answer)
    if refused:
        return CheckResult(lesson_id, False, refused[0], [refused[1]])

    con = connect_readonly(dataset_path(lesson.dataset, cache_dir))
    try:
        result = con.execute(answer).df()
    except duckdb.Error as error:
        message = str(error).splitlines()[0]
        return CheckResult(
            lesson_id,
            False,
            "runtime",
            [
                "A lekérdezés futás közben hibát adott. Gyakori ok egy elírt tábla- vagy "
                "oszlopnév, vagy egy GROUP BY-ból kimaradt oszlop.",
                f"A DuckDB üzenete: {message}",
            ],
        )
    finally:
        con.close()

    problem = _compare(lesson, result)
    if problem:
        return CheckResult(lesson_id, False, problem[0], problem[1])

    if record_progress:
        path = progress_path or project_root() / "learning" / "progress.yaml"
        _record_success(path, lesson, answer, today or date.today())
    return CheckResult(
        lesson_id,
        True,
        "ok",
        [f"Minden oszlop, mind a(z) {len(result)} sor és minden érték egyezik a várttal."],
    )


def check_file(lesson_id: str, path: Path, **kwargs: object) -> CheckResult:
    """Check an answer saved in a file (``cri learn check L01 valasz.sql``)."""
    return check(lesson_id, Path(path).read_text("utf-8"), **kwargs)
