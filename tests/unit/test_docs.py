"""Documentation consistency checks (T02).

These tests do not judge the content of the documents; that is a manual review.
They guard against drift: missing files, ADRs not listed in the index, broken
relative links and an incomplete task list.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
ADR_FILE_PATTERN = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def adr_files() -> list[Path]:
    """Return all numbered ADR files except the template, sorted by number."""
    return sorted(
        p for p in ADR_DIR.iterdir() if ADR_FILE_PATTERN.match(p.name) and p.name[:4] != "0000"
    )


@pytest.mark.parametrize(
    "relative_path",
    [
        "CLAUDE.md",
        "README.md",
        "docs/architecture.md",
        "docs/phase-0-plan.md",
        "docs/phase-0-review.md",
        "docs/phase-1-plan.md",
        "docs/adr/README.md",
        "docs/adr/0000-template.md",
    ],
)
def test_required_document_exists(relative_path: str) -> None:
    path = ROOT / relative_path
    assert path.is_file(), f"Hiányzó dokumentum: {relative_path}"
    assert path.read_text(encoding="utf-8").strip(), f"Üres dokumentum: {relative_path}"


def test_adr_numbers_are_contiguous() -> None:
    numbers = [int(p.name[:4]) for p in adr_files()]
    assert numbers, "Nincs egyetlen ADR sem."
    assert numbers == list(range(1, len(numbers) + 1)), f"Hiányzó ADR-sorszám: {numbers}"


def test_every_adr_is_listed_in_index_and_vice_versa() -> None:
    index_text = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    linked = {link for link in MARKDOWN_LINK.findall(index_text) if ADR_FILE_PATTERN.match(link)}
    on_disk = {p.name for p in adr_files()}
    assert on_disk - linked == set(), f"Az indexből hiányzik: {sorted(on_disk - linked)}"
    assert linked - on_disk == set(), (
        f"Az index nem létező ADR-re mutat: {sorted(linked - on_disk)}"
    )


@pytest.mark.parametrize("adr_path", adr_files(), ids=lambda p: p.name)
def test_adr_has_required_sections(adr_path: Path) -> None:
    text = adr_path.read_text(encoding="utf-8")
    assert text.startswith(f"# ADR {adr_path.name[:4]} "), "A cím nem egyezik a sorszámmal."
    for marker in ("**Állapot:**", "**Dátum:**", "## Kontextus", "## Döntés", "## Következmények"):
        assert marker in text, f"{adr_path.name}: hiányzik a(z) {marker!r} rész."


@pytest.mark.parametrize(
    "doc_path",
    [
        ROOT / "README.md",
        ROOT / "docs" / "architecture.md",
        ROOT / "docs" / "data-model.md",
        *sorted(ADR_DIR.glob("*.md")),
    ],
    ids=lambda p: p.relative_to(ROOT).as_posix(),
)
def test_relative_links_resolve(doc_path: Path) -> None:
    for target in MARKDOWN_LINK.findall(doc_path.read_text(encoding="utf-8")):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        assert (doc_path.parent / target).exists(), f"{doc_path.name}: törött link → {target}"


def test_phase_0_plan_lists_all_tasks() -> None:
    text = (ROOT / "docs" / "phase-0-plan.md").read_text(encoding="utf-8")
    for number in range(1, 15):
        # Headings use an EN DASH ("## T01 \u2013 ..."), as in the Hungarian docs.
        assert f"## T{number:02d} \u2013 " in text, f"Hiányzik a T{number:02d} feladat."


def test_claude_md_references_existing_documents() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    for referenced in ("docs/phase-0-plan.md", "docs/architecture.md", "docs/adr/"):
        assert referenced in text, f"A CLAUDE.md nem hivatkozik erre: {referenced}"
        assert (ROOT / referenced).exists(), f"A CLAUDE.md nem létező fájlra mutat: {referenced}"
