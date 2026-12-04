"""Draft the AI interpretation with Claude (ADR 0017).

The model receives only the report facts (:mod:`cri.ai.facts`) and must answer through
one tool whose input is the interpretation. The draft is number-checked; a draft with
an unknown number is sent back once with the problems listed, and anything still
failing is dropped rather than shown. The result is a *draft*: approval is a separate,
human step (:mod:`cri.ai.store`).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from cri.ai.check import FINDING_PARTS, CheckResult, check_content

__all__ = [
    "DEFAULT_MODEL",
    "AIUnavailableError",
    "Interpretation",
    "draft_interpretation",
    "mask_names",
    "unmask",
]

#: Model used unless ``CRI_AI_MODEL`` says otherwise.
DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 12000

_LANG = {"de": "German (for an Austrian client)", "hu": "Hungarian"}

SYSTEM = """You are a senior revenue growth management (RGM) consultant writing a paid \
diagnostic report for an FMCG manufacturer. You interpret figures that a deterministic \
engine has already calculated. You never calculate.

Rules for numbers:
- Use only numbers that appear in the facts, copied exactly as written there. Never \
add, subtract, round, convert or estimate a number. If a point needs a number that \
is not in the facts, make it without a number.
- Name customers and products exactly as in the facts.

What to write:
- Titles are action titles: one sentence stating the conclusion, not the topic, at \
most 110 characters.
- Notes: two or three sentences that tell the reader what to notice and why it matters. \
They are printed in the report, so they must stay this short.
- Explanations: one per page, four to six sentences, for the analyst and the client's \
commercial team. Explain in this order: what the figure on the page measures and how \
to read it; the commercial mechanism that typically produces the pattern seen here \
(for example price realisation against list price, on-invoice versus off-invoice \
conditions, delayed pass-through of a price increase, promotional depth against \
incremental volume, customer or product mix); what it means for margin; and what \
should be verified in the client's own records before acting. Say clearly which part \
is observed in the data and which part is your interpretation.
- Findings: three to five, most money first. Each has a short title; the finding (what \
the data shows); why (the likely commercial mechanism behind it, two or three \
sentences, worded as an interpretation, with the alternative explanation worth \
ruling out); and a concrete action for the next negotiation or decision, naming who \
on the client side would own it (for example key account management, pricing, trade \
marketing, finance).

Style:
- Professional RGM vocabulary, used precisely: list price, invoice price, net invoice \
value, net-net revenue, trade terms, pass-through, contribution margin, price-volume-mix. \
The first time a technical term appears in a text, add a short plain explanation in \
the same sentence.
- Plain, confident business language. No hedging filler, no marketing words, no emojis.
- Plain text only: no Markdown, no HTML, no bullet characters.
- Write in {language}."""

TOOL = {
    "name": "write_interpretation",
    "description": "Return the interpretation of the Net Revenue Check report.",
    "input_schema": {
        "type": "object",
        "properties": {
            "titles": {
                "type": "object",
                "description": "Action title per page key.",
                "additionalProperties": {"type": "string"},
            },
            "notes": {
                "type": "object",
                "description": "Two or three sentences per page key.",
                "additionalProperties": {"type": "string"},
            },
            "explanations": {
                "type": "object",
                "description": "Four to six sentences per page key: how to read the "
                "figure, the mechanism behind it, what it means, what to verify.",
                "additionalProperties": {"type": "string"},
            },
            "findings": {
                "type": "array",
                "minItems": 3,
                "maxItems": 5,
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "finding": {"type": "string"},
                        "why": {"type": "string"},
                        "action": {"type": "string"},
                    },
                    "required": ["title", "finding", "why", "action"],
                },
            },
        },
        "required": ["titles", "notes", "explanations", "findings"],
    },
}


MASK_NOTE = (
    "\n\nCustomer and product names are replaced by codes such as N001. Use the codes "
    "exactly as written wherever you would write the name; they are restored afterwards."
)


def mask_names(facts: dict) -> tuple[dict, dict[str, str]]:
    """Replace every customer and product name in ``facts`` by a code (``N001`` …).

    Returns the masked facts and the code → name map. Names leave the machine only as
    codes (ADR 0017, amendment of 2026-12-04); figures are unchanged.
    """
    names = sorted(facts.get("names", []), key=len, reverse=True)
    codes = {name: f"N{n:03d}" for n, name in enumerate(sorted(names), start=1)}
    text = json.dumps(facts, ensure_ascii=False)
    for name in names:
        text = text.replace(json.dumps(name, ensure_ascii=False)[1:-1], codes[name])
    masked = json.loads(text)
    masked["names"] = sorted(codes.values())
    return masked, {code: name for name, code in codes.items()}


def unmask(content: dict, codes: dict[str, str]) -> dict:
    """Put the real names back into every text of an answer."""
    text = json.dumps(content, ensure_ascii=False)
    for code, name in codes.items():
        text = text.replace(code, json.dumps(name, ensure_ascii=False)[1:-1])
    return json.loads(text)


def _mask_default() -> bool:
    return os.environ.get("CRI_AI_MASK_NAMES", "1").strip().lower() not in ("0", "false", "no")


class AIUnavailableError(RuntimeError):
    """No API key, or the API could not be reached."""


class _Client(Protocol):
    messages: Any


@dataclass(frozen=True)
class Interpretation:
    """A checked draft: content, the model that wrote it and the number check."""

    lang: str
    model: str
    content: dict
    check: CheckResult
    dropped: list[str] = field(default_factory=list)


def _api_key() -> str | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        return key
    env = Path(".env")
    if env.is_file():
        for line in env.read_text("utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "ANTHROPIC_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    return None


def _default_client() -> _Client:
    key = _api_key()
    if not key:
        raise AIUnavailableError(
            "Nincs Anthropic API-kulcs: tedd az ANTHROPIC_API_KEY=… sort a .env fájlba."
        )
    import anthropic

    return anthropic.Anthropic(api_key=key)


def _ask(client: _Client, model: str, facts: dict, extra: str = "") -> dict:
    prompt = (
        "Report facts (JSON). Write a title, a note and an explanation for each of these "
        "page keys: "
        f"{', '.join(facts['pages'])}.\n\n{json.dumps(facts, ensure_ascii=False, indent=1)}"
    )
    messages = [{"role": "user", "content": prompt + extra}]
    try:
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=SYSTEM.format(language=_LANG[facts["lang"]]),
            messages=messages,
            tools=[TOOL],
            tool_choice={"type": "tool", "name": TOOL["name"]},
        )
    except Exception as error:  # network, auth, rate limit: one message for the user
        if type(error).__module__.startswith("anthropic"):
            raise AIUnavailableError(f"Az AI-hívás nem sikerült: {error}") from error
        raise
    for block in response.content:
        if getattr(block, "type", None) == "tool_use":
            return dict(block.input)
    raise AIUnavailableError("Az AI nem adott értelmezést.")


def _clean(content: dict, pages: list[str]) -> dict:
    return {
        "titles": {
            k: str(v).strip() for k, v in (content.get("titles") or {}).items() if k in pages
        },
        "notes": {k: str(v).strip() for k, v in (content.get("notes") or {}).items() if k in pages},
        "explanations": {
            k: str(v).strip() for k, v in (content.get("explanations") or {}).items() if k in pages
        },
        "findings": [
            {k: str(item.get(k, "")).strip() for k in FINDING_PARTS}
            for item in (content.get("findings") or [])[:5]
        ],
    }


def _drop_failing(content: dict, check: CheckResult) -> tuple[dict, list[str]]:
    bad = {p["where"] for p in check.problems}
    dropped = sorted(bad)
    out = {
        "titles": {k: v for k, v in content["titles"].items() if f"titles.{k}" not in bad},
        "notes": {k: v for k, v in content["notes"].items() if f"notes.{k}" not in bad},
        "explanations": {
            k: v for k, v in content["explanations"].items() if f"explanations.{k}" not in bad
        },
        "findings": [
            item
            for n, item in enumerate(content["findings"], start=1)
            if not any(w.startswith(f"findings.{n}.") for w in bad)
        ],
    }
    return out, dropped


def draft_interpretation(
    facts: dict,
    client: _Client | None = None,
    model: str | None = None,
    mask: bool | None = None,
) -> Interpretation:
    """Ask Claude for a draft, number-check it, retry once, drop what still fails.

    With ``mask`` (default: on, ``CRI_AI_MASK_NAMES=0`` turns it off) customer and
    product names are sent as codes and restored in the answer.
    """
    client = client or _default_client()
    model = model or os.environ.get("CRI_AI_MODEL", DEFAULT_MODEL)
    codes: dict[str, str] = {}
    sent, note = facts, ""
    if _mask_default() if mask is None else mask:
        sent, codes = mask_names(facts)
        note = MASK_NOTE

    def ask(extra: str = "") -> dict:
        return _clean(unmask(_ask(client, model, sent, note + extra), codes), facts["pages"])

    content = ask()
    check = check_content(content, facts)
    if not check.ok:
        listed = "\n".join(f"- {p['where']}: {p['number']}" for p in check.problems)
        extra = (
            "\n\nYour previous answer used numbers that are not in the facts:\n"
            f"{listed}\nAnswer again; use only numbers copied from the facts."
        )
        content = ask(extra)
        check = check_content(content, facts)
    dropped: list[str] = []
    if not check.ok:
        content, dropped = _drop_failing(content, check)
        check = check_content(content, facts)
    return Interpretation(facts["lang"], model, content, check, dropped)
