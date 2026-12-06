"""Validate and apply human corrections to machine language annotations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from preprocessing.code_switch_detector import analyse_code_switching
from preprocessing.language_detector import LANGUAGE_CODES, LineDetection


def apply_language_review(annotation_path: Path, review_path: Path, annotations_dir: Path) -> Path:
    """Create an immutable human-reviewed annotation from a correction JSON file.

    Review JSON requires ``reviewer_id`` and may include ``line_overrides`` such
    as ``[{"line_number": 2, "language": "yor", "note": "..."}]``.
    """
    try:
        annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
        review = json.loads(review_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise FileNotFoundError(f"Annotation or review file does not exist: {error.filename}") from error
    except json.JSONDecodeError as error:
        raise ValueError("Annotation and review files must be valid JSON.") from error
    reviewer_id = review.get("reviewer_id")
    if not isinstance(reviewer_id, str) or not reviewer_id.strip():
        raise ValueError("Review JSON requires a non-empty reviewer_id.")
    lines = annotation.get("line_annotations")
    if not isinstance(lines, list):
        raise ValueError("Annotation has no line_annotations list.")
    overrides = review.get("line_overrides", [])
    if not isinstance(overrides, list):
        raise ValueError("line_overrides must be a list.")
    by_line: dict[int, dict[str, object]] = {}
    for override in overrides:
        if not isinstance(override, dict):
            raise ValueError("Each line override must be an object.")
        line_number, language = override.get("line_number"), override.get("language")
        if not isinstance(line_number, int) or not isinstance(language, str) or language not in LANGUAGE_CODES:
            raise ValueError("Each override needs a valid line_number and language code.")
        by_line[line_number] = override

    detections: list[LineDetection] = []
    updated_lines: list[dict[str, object]] = []
    for line in lines:
        if not isinstance(line, dict):
            raise ValueError("Annotation line entries must be objects.")
        line_number = line.get("line_number")
        if not isinstance(line_number, int):
            raise ValueError("Annotation line entry has no valid line_number.")
        updated = dict(line)
        if line_number in by_line:
            override = by_line[line_number]
            updated["language"] = override["language"]
            updated["confidence"] = 1.0
            updated["human_override"] = {"note": override.get("note"), "reviewer_id": reviewer_id}
        updated_lines.append(updated)
        detections.append(LineDetection(
            line_number=line_number, text=str(updated.get("text") or ""),
            language=str(updated.get("language") or "unknown"), confidence=float(updated.get("confidence") or 0.0),
            evidence={}, word_annotations=(),
        ))
    analysis = analyse_code_switching(detections)
    updated_annotation = dict(annotation)
    updated_annotation.update({
        "annotation_id": f"{annotation.get('annotation_id', 'language_annotation')}_reviewed",
        "review_status": "human_reviewed",
        "human_review": {
            "reviewer_id": reviewer_id,
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
            "override_count": len(by_line),
        },
        **analysis.as_dict(),
        "line_annotations": updated_lines,
    })
    annotations_dir.mkdir(parents=True, exist_ok=True)
    stem = annotation_path.stem
    output_path = annotations_dir / f"{stem}_reviewed.json"
    if output_path.exists():
        raise FileExistsError(f"Reviewed annotation already exists and will not be overwritten: {output_path}")
    output_path.write_text(json.dumps(updated_annotation, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path
