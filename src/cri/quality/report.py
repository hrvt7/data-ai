"""Quality findings and the Markdown report read by the analyst (T04)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from cri.quality.rules import RULES


@dataclass(frozen=True, order=True)
class Finding:
    """One rule violation on one source row."""

    table: str
    source_row: int
    rule_id: str
    source_file: str = ""
    column: str | None = None
    value: str | None = None


@dataclass
class QualityReport:
    """All findings of one validation run, with row counts per table."""

    findings: list[Finding] = field(default_factory=list)
    row_counts: dict[str, int] = field(default_factory=dict)

    @property
    def has_findings(self) -> bool:
        return bool(self.findings)

    def counts(self) -> Counter[tuple[str, str]]:
        """Number of findings per (rule_id, table)."""
        return Counter((f.rule_id, f.table) for f in self.findings)

    def to_markdown(self, max_rows_per_rule: int = 50) -> str:
        """Render the report in Hungarian Markdown: summary table, then details per rule."""
        total_rows = sum(self.row_counts.values())
        lines = [
            "# Adatminőségi jelentés",
            "",
            f"Ellenőrzött táblák: {len(self.row_counts)}, sorok: {total_rows}. "
            f"Talált hibák: {len(self.findings)}.",
            "",
        ]
        if not self.findings:
            lines.append("Nem találtunk hibát.")
            return "\n".join(lines) + "\n"

        lines += [
            "## Összesítés",
            "",
            "| Szabály | Tábla | Darab | Leírás |",
            "| --- | --- | --- | --- |",
        ]
        counts = self.counts()
        for (rule_id, table), count in sorted(counts.items()):
            lines.append(f"| {rule_id} | {table} | {count} | {RULES[rule_id].message_hu} |")

        lines += ["", "## Részletek", ""]
        for rule_id, table in sorted(counts):
            rows = sorted(f for f in self.findings if f.rule_id == rule_id and f.table == table)
            lines += [
                f"### {rule_id} – {table}",
                "",
                RULES[rule_id].message_hu,
                "",
                "| Forrás | Mező | Érték |",
                "| --- | --- | --- |",
            ]
            for f in rows[:max_rows_per_rule]:
                source = f"{f.source_file}:{f.source_row}" if f.source_file else str(f.source_row)
                value = "" if f.value is None else f"`{_escape(f.value)}`"
                lines.append(f"| {source} | {f.column or ''} | {value} |")
            if len(rows) > max_rows_per_rule:
                lines.append(f"| … további {len(rows) - max_rows_per_rule} sor | | |")
            lines.append("")
        return "\n".join(lines)


def _escape(text: str) -> str:
    return text.replace("|", "\\|").replace("`", "'")
