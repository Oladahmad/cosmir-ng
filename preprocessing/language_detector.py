"""A transparent baseline for Nigerian multilingual lyric language ID.

This is a review-assistance baseline, not a claim of production-quality
language identification. It favours ``unknown`` when evidence is weak and
records the method and confidence for every decision.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass


LANGUAGE_CODES = ("eng", "pcm", "yor", "ibo", "hau", "other", "unknown")
LANGUAGE_NAMES = {
    "eng": "English", "pcm": "Nigerian Pidgin", "yor": "Yoruba", "ibo": "Igbo",
    "hau": "Hausa", "other": "Other Nigerian language", "unknown": "Unknown",
}
METHOD_NAME = "heuristic_lexicon_v1"
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
_YORUBA_DIACRITIC = re.compile(r"[ẹ̀ẹ̀ọ́ọ́ṣṢẸẸ̀ỌỌ̀]", re.UNICODE)

# Small, auditable evidence sets. They deliberately do not attempt exhaustive
# vocabulary coverage, slang coverage, or automatic classification of names.
_LEXICONS: dict[str, frozenset[str]] = {
    "pcm": frozenset("abeg abi dey dem don e go how far na no o oga sha una wahala wetin".split()),
    "yor": frozenset("amọ́ bába dúpẹ́ ẹni ọwọ́ lọwọ́ lọwọ́ mi mo ọlọ́run ọmọ rẹ̀ ṣẹ́ ṣé iwọ́".split()),
    "ibo": frozenset("anyị azụ biko bụrụ ndụ ịhụnanya ezigbo enweghị okwu ọzọ nwanyị nwoke nsogbu".split()),
    "hau": frozenset("allah amma anfani baka da kai ke ku lafiya mai na ne yanzu sosai suna".split()),
    "eng": frozenset("a about and are be because but for from god heart i in is it love me my of on our song thank that the this to up we with you your".split()),
}


@dataclass(frozen=True, slots=True)
class WordAnnotation:
    text: str
    start_char: int
    end_char: int
    language: str
    confidence: float

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class LineDetection:
    line_number: int
    text: str
    language: str
    confidence: float
    evidence: dict[str, float]
    word_annotations: tuple[WordAnnotation, ...]

    def as_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["word_annotations"] = [annotation.as_dict() for annotation in self.word_annotations]
        return data


def _normalise_word(word: str) -> str:
    return word.casefold().replace("’", "'")


def _word_evidence(word: str) -> tuple[str, float]:
    normalised = _normalise_word(word)
    matches = [language for language, lexicon in _LEXICONS.items() if normalised in lexicon]
    if len(matches) == 1:
        language = matches[0]
        return language, 0.90 if language != "eng" else 0.70
    if _YORUBA_DIACRITIC.search(word):
        return "yor", 0.62
    return "unknown", 0.0


def detect_line(text: str, line_number: int) -> LineDetection:
    """Detect a single lyric line using only visible, inspectable evidence."""
    evidence: Counter[str] = Counter()
    annotations: list[WordAnnotation] = []
    for match in _WORD.finditer(text):
        language, confidence = _word_evidence(match.group())
        annotations.append(WordAnnotation(match.group(), match.start(), match.end(), language, confidence))
        if language != "unknown":
            # Pidgin gets a small weight to avoid English stop-words masking
            # characteristic Pidgin tokens in mixed lines.
            evidence[language] += 1.25 if language == "pcm" else 1.0
    if not evidence:
        return LineDetection(line_number, text, "unknown", 0.0, {}, tuple(annotations))
    ordered = evidence.most_common()
    language, score = ordered[0]
    total = sum(evidence.values())
    margin = score - (ordered[1][1] if len(ordered) > 1 else 0)
    confidence = min(0.95, round(0.35 + (score / total) * 0.35 + min(margin, 3) * 0.1, 3))
    if score < 1 or confidence < 0.5:
        language, confidence = "unknown", 0.0
    return LineDetection(line_number, text, language, confidence, dict(evidence), tuple(annotations))


def detect_lyrics(text: str) -> list[LineDetection]:
    """Return an inspection-ready detection for every non-empty lyric line."""
    return [
        detect_line(line, line_number)
        for line_number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]
