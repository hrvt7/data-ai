"""AI interpretation of the Net Revenue Check (W18, ADR 0017).

Claude writes page titles, short page notes and recommendations from the engine's
computed figures. It never calculates (ADR 0004): every number in its text must be one
of the figures it was given (:mod:`cri.ai.check`), and nothing reaches a client report
without Fruzsina's approval.
"""

from __future__ import annotations

from cri.ai.check import CheckResult, check_content, numbers_in
from cri.ai.facts import PAGE_KEYS, report_facts
from cri.ai.interpret import AIUnavailableError, Interpretation, draft_interpretation

__all__ = [
    "PAGE_KEYS",
    "AIUnavailableError",
    "CheckResult",
    "Interpretation",
    "check_content",
    "draft_interpretation",
    "numbers_in",
    "report_facts",
]
