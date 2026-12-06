"""Derive within-song language transitions from lyric-line detections."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from preprocessing.language_detector import LineDetection


@dataclass(frozen=True, slots=True)
class CodeSwitchAnalysis:
    dominant_language: str | None
    languages_present: tuple[str, ...]
    language_count: int
    is_code_switched: bool
    language_sequence: tuple[dict[str, object], ...]
    switch_count: int

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def analyse_code_switching(detections: list[LineDetection], minimum_confidence: float = 0.5) -> CodeSwitchAnalysis:
    """Count observed lyric transitions, never metadata labels, as switches."""
    sequence: list[dict[str, object]] = []
    language_counts: dict[str, int] = {}
    previous_language: str | None = None
    switches = 0
    for detection in detections:
        if detection.language == "unknown" or detection.confidence < minimum_confidence:
            continue
        language_counts[detection.language] = language_counts.get(detection.language, 0) + 1
        item = {"line_number": detection.line_number, "language": detection.language, "confidence": detection.confidence}
        sequence.append(item)
        if previous_language is not None and detection.language != previous_language:
            switches += 1
        previous_language = detection.language
    languages = tuple(language_counts)
    dominant = max(language_counts, key=language_counts.get) if language_counts else None
    return CodeSwitchAnalysis(
        dominant_language=dominant, languages_present=languages, language_count=len(languages),
        is_code_switched=switches > 0, language_sequence=tuple(sequence), switch_count=switches,
    )
