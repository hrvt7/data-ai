"""Notebook builder (T11): turns each lesson's ``lesson.md`` into a Jupyter notebook.

The Markdown is the source (ADR 0006); notebooks are generated into
``learning/notebooks/`` and are not in git. Rules:

- text becomes Markdown cells, a new cell at every ``## `` heading;
- an ``sql`` code block becomes a code cell ``sql(\"\"\"...\"\"\", dataset=...)``;
- a ``python`` code block becomes a code cell as it is;
- the first cell imports the helpers; after the exercise text two cells follow: one
  for the answer and one that checks it.

The output is deterministic: the same lesson gives a byte-identical notebook.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from cri.learning.datasets import project_root

__all__ = ["build_all", "build_notebook", "lesson_cells"]

_FENCE = re.compile(r"^```(\w*)\s*$")
EXERCISE_HEADING = "## 4. Gyakorlófeladat"


def _cell(kind: str, source: str, cell_id: str) -> dict[str, object]:
    lines = source.strip("\n").split("\n")
    cell: dict[str, object] = {
        "cell_type": kind,
        "id": cell_id,
        "metadata": {},
        "source": [line + "\n" for line in lines[:-1]] + [lines[-1]],
    }
    if kind == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    return cell


def lesson_cells(lesson_md: str, lesson_id: str, dataset: str) -> list[tuple[str, str]]:
    """(kind, source) pairs of a lesson, in order."""
    cells: list[tuple[str, str]] = [
        (
            "code",
            "# Előkészítés: a lecke segédfüggvényei. Futtasd le elsőként (Shift+Enter).\n"
            "from cri.learning.notebook import check, hint, sql",
        )
    ]
    text: list[str] = []
    code: list[str] | None = None
    language = ""

    def flush_text() -> None:
        if "".join(text).strip():
            cells.append(("markdown", "".join(text)))
        text.clear()

    for line in lesson_md.splitlines(keepends=True):
        fence = _FENCE.match(line.rstrip("\n"))
        if code is None and fence and fence.group(1) in ("sql", "python"):
            flush_text()
            code, language = [], fence.group(1)
            continue
        if code is not None:
            if line.rstrip("\n") == "```":
                body = "".join(code).strip("\n")
                if language == "sql":
                    body = f'sql(\n    """\n{body}\n""",\n    dataset="{dataset}",\n)'
                cells.append(("code", body))
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("## "):
            flush_text()
        text.append(line)
    if code is not None:
        raise ValueError(f"{lesson_id}: unclosed code block in lesson.md")
    flush_text()
    if not any(kind == "markdown" and src.startswith(EXERCISE_HEADING) for kind, src in cells):
        raise ValueError(f"{lesson_id}: lesson.md has no '{EXERCISE_HEADING}' section")
    cells.append(("code", 'valasz = """\n-- Írd ide a lekérdezésedet, például: SELECT ...\n"""'))
    cells.append(("code", f'check("{lesson_id}", valasz)'))
    return cells


def build_notebook(lesson_folder: Path, out_dir: Path) -> Path:
    """Build one lesson's notebook; returns its path."""
    lesson_id = lesson_folder.name.split("_", 1)[0]
    spec = yaml.safe_load((lesson_folder / "exercise.yaml").read_text("utf-8")) or {}
    dataset = str(spec.get("dataset", "golden"))
    pairs = lesson_cells((lesson_folder / "lesson.md").read_text("utf-8"), lesson_id, dataset)
    notebook = {
        "cells": [
            _cell(kind, source, f"{lesson_id.lower()}-{n:02d}")
            for n, (kind, source) in enumerate(pairs, start=1)
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{lesson_folder.name}.ipynb"
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", "utf-8")
    return path


def build_all(lessons_dir: Path | None = None, out_dir: Path | None = None) -> list[Path]:
    """Build every lesson in ``learning/lessons`` into ``learning/notebooks``."""
    root = project_root() if lessons_dir is None or out_dir is None else None
    lessons = lessons_dir or root / "learning" / "lessons"
    target = out_dir or root / "learning" / "notebooks"
    return [
        build_notebook(folder, target)
        for folder in sorted(lessons.iterdir())
        if folder.is_dir() and (folder / "lesson.md").is_file()
    ]
