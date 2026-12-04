"""Keep the AI interpretation next to an upload: draft, edits and approval (ADR 0017).

One file per language (``interpretation_<lang>.json``). An edited or approved text is
number-checked again: a human edit may not bring in a figure the engine did not
compute either.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

from cri.ai.check import FINDING_PARTS, check_content
from cri.ai.interpret import Interpretation

__all__ = ["InterpretationRejected", "approve", "facts_digest", "load", "save_draft"]


class InterpretationRejected(ValueError):
    """An edit contains numbers that are not in the facts."""

    def __init__(self, problems: list[dict[str, str]]) -> None:
        super().__init__(f"{len(problems)} szám nem szerepel a kiszámolt eredmények között.")
        self.problems = problems


def facts_digest(facts: dict) -> str:
    """SHA-256 of the facts, to tell whether a stored text still fits the data."""
    return hashlib.sha256(
        json.dumps(facts, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _path(folder: Path, lang: str) -> Path:
    return folder / f"interpretation_{lang}.json"


def load(folder: Path, lang: str, facts: dict | None = None) -> dict | None:
    """The stored record, or None. With ``facts``: None if it was written for other data."""
    path = _path(folder, lang)
    if not path.exists():
        return None
    record = json.loads(path.read_text("utf-8"))
    if facts is not None and record.get("facts_sha256") != facts_digest(facts):
        return None
    return record


def save_draft(folder: Path, draft: Interpretation, facts: dict, now: datetime) -> dict:
    """Store a fresh draft (replaces any earlier text of this language)."""
    record = {
        "lang": draft.lang,
        "model": draft.model,
        "status": "draft",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "approved_by": None,
        "content": draft.content,
        "check": {"numbers": draft.check.numbers, "problems": draft.check.problems},
        "dropped": draft.dropped,
        "facts_sha256": facts_digest(facts),
    }
    _path(folder, draft.lang).write_text(json.dumps(record, ensure_ascii=False, indent=1), "utf-8")
    return record


def approve(
    folder: Path,
    lang: str,
    content: dict,
    facts: dict,
    now: datetime,
    approved_by: str | None,
) -> dict:
    """Save edited content; with ``approved_by`` it becomes the approved version.

    Raises :class:`InterpretationRejected` when the text has numbers not in the facts,
    and ``FileNotFoundError`` when there is no draft to edit.
    """
    record = load(folder, lang)
    if record is None:
        raise FileNotFoundError("Nincs AI-tervezet ehhez a feltöltéshez és nyelvhez.")
    content = {
        "titles": {
            k: str(v).strip() for k, v in (content.get("titles") or {}).items() if str(v).strip()
        },
        "notes": {
            k: str(v).strip() for k, v in (content.get("notes") or {}).items() if str(v).strip()
        },
        "explanations": {
            k: str(v).strip()
            for k, v in (content.get("explanations") or {}).items()
            if str(v).strip()
        },
        "findings": [
            {k: str(f.get(k, "")).strip() for k in FINDING_PARTS}
            for f in (content.get("findings") or [])
            if str(f.get("title", "")).strip()
        ],
    }
    check = check_content(content, facts)
    if not check.ok:
        raise InterpretationRejected(check.problems)
    approver = (approved_by or "").strip() or None
    record |= {
        "content": content,
        "status": "approved" if approver else "draft",
        "approved_by": approver,
        "updated_at": now.isoformat(),
        "check": {"numbers": check.numbers, "problems": []},
        "facts_sha256": facts_digest(facts),
    }
    _path(folder, lang).write_text(json.dumps(record, ensure_ascii=False, indent=1), "utf-8")
    return record
