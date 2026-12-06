"""Careful cleaning of caption formatting, not semantic lyric rewriting."""

from __future__ import annotations

import re
from dataclasses import dataclass

from preprocessing.text_normalizer import normalise_text


_HTML_TAG = re.compile(r"</?[^>]+>")
_MUSIC_SYMBOLS = re.compile(r"[♪♫]+")
_WHITESPACE = re.compile(r"[ \t]+")
_NON_LEXICAL_CUE = re.compile(
    r"^\s*[\[\(](?:music|instrumental|applause|laughter|cheering|inaudible)[\]\)]\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class CleaningResult:
    """Cleaned text plus a transparent count of removed technical annotations."""

    cleaned_text: str
    removed_nonlexical_cues: int


def clean_text(text: str) -> CleaningResult:
    """Remove only technical caption markup and standalone non-lexical cues.

    Repeated lyric lines, stanza breaks, casing, punctuation and words remain
    intact. This intentionally avoids heuristic deduplication of a chorus.
    """
    lines: list[str] = []
    removed_cues = 0
    for raw_line in normalise_text(text).split("\n"):
        line = _HTML_TAG.sub("", raw_line)
        line = _MUSIC_SYMBOLS.sub("", line)
        line = _WHITESPACE.sub(" ", line).strip()
        if _NON_LEXICAL_CUE.fullmatch(line):
            removed_cues += 1
            continue
        lines.append(line)
    # Preserve stanza boundaries, but avoid arbitrary trailing blank lines.
    while lines and not lines[-1]:
        lines.pop()
    return CleaningResult("\n".join(lines), removed_cues)
