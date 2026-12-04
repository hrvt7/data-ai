"""Number check: every number in an AI text must be one of the report's figures.

Numbers are read the same way from the facts and from the text (German and Hungarian
formats: ``1.234.567`` / ``1 234 567``, decimal comma, signs ignored), so a figure the
report prints can be quoted in any of its forms, but a number that is not in the facts
– a sum, a difference, a guess – is rejected. Customer and product names are masked
first, because they may contain digits.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

__all__ = ["FINDING_PARTS", "CheckResult", "check_content", "numbers_in"]

#: Text parts of one finding; ``why`` (the commercial mechanism) is optional.
FINDING_PARTS = ("title", "finding", "why", "action")

_NUMBER = re.compile(
    r"\d{1,3}(?:\.\d{3})+(?:,\d+)?"  # 1.234.567(,89)   German grouping
    r"|\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?"  # 1 234 567(,89)   Hungarian grouping
    r"|\d+(?:,\d+)?"  # 1234, 35,3
)
_TAGS = re.compile(r"<[^>]+>")


def numbers_in(text: str, names: list[str] | tuple[str, ...] = ()) -> list[Decimal]:
    """The numbers of ``text`` as absolute values, names masked."""
    clean = _TAGS.sub(" ", text)
    for name in sorted(names, key=len, reverse=True):
        clean = clean.replace(name, " ")
    out = []
    for match in _NUMBER.finditer(clean):
        raw = match.group(0)
        digits = re.sub(r"[ \u00a0\u202f]", "", raw)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", digits):
            digits = digits.replace(".", "")
        out.append(abs(Decimal(digits.replace(",", "."))))
    return out


def _texts(obj: object) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _texts(v)]
    if isinstance(obj, (list, tuple)):
        return [s for v in obj for s in _texts(v)]
    return []


@dataclass(frozen=True)
class CheckResult:
    """Result of a number check: how many numbers, and which were not in the facts."""

    numbers: int
    problems: list[dict[str, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def check_content(content: dict, facts: dict) -> CheckResult:
    """Check every text of ``content`` (titles, notes, explanations, findings) against
    ``facts``."""
    names = facts.get("names", [])
    allowed = {n for value in _texts(facts["facts"]) for n in numbers_in(value, names)}
    count, problems = 0, []
    for where, text in _flatten(content):
        for number in numbers_in(text, names):
            count += 1
            if number not in allowed:
                problems.append({"where": where, "number": f"{number}", "text": text})
    return CheckResult(count, problems)


def _flatten(content: dict) -> list[tuple[str, str]]:
    out = []
    for group in ("titles", "notes", "explanations"):
        for key, text in (content.get(group) or {}).items():
            out.append((f"{group}.{key}", text))
    for n, item in enumerate(content.get("findings") or [], start=1):
        for part in FINDING_PARTS:
            out.append((f"findings.{n}.{part}", item.get(part, "")))
    return out
