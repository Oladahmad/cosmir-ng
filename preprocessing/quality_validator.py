"""Transparent quality checks for authorised transcript records."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class QualityReport:
    """Machine-readable review flags; no record is deleted by this validator."""

    status: str
    flags: tuple[str, ...]
    character_count: int
    token_count: int
    line_count: int

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def validate_cleaned_text(text: str, minimum_tokens: int = 3) -> QualityReport:
    """Flag empty or unusually short text for manual review."""
    nonempty_lines = [line for line in text.splitlines() if line.strip()]
    tokens = re.findall(r"\S+", text, flags=re.UNICODE)
    flags: list[str] = []
    if not text.strip():
        flags.append("empty_after_cleaning")
    elif len(tokens) < minimum_tokens:
        flags.append("very_short_transcript")
    if "\ufffd" in text:
        flags.append("replacement_character_present")
    return QualityReport(
        status="needs_review" if flags else "ready_for_annotation",
        flags=tuple(flags),
        character_count=len(text),
        token_count=len(tokens),
        line_count=len(nonempty_lines),
    )
