"""Create restricted, machine-assisted language annotations from processed text."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from preprocessing.code_switch_detector import analyse_code_switching
from preprocessing.language_detector import METHOD_NAME, detect_lyrics


def annotate_processed_record(processed_path: Path, annotations_dir: Path) -> Path:
    """Write a non-overwriting annotation record which explicitly requires review."""
    if not processed_path.is_file():
        raise FileNotFoundError(f"Processed record does not exist: {processed_path}")
    try:
        processed = json.loads(processed_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Processed record is not valid JSON: {processed_path}") from error
    processed_id = processed.get("processed_id")
    text = processed.get("cleaned_lyrics")
    if not isinstance(processed_id, str) or not processed_id:
        raise ValueError("Processed record has no processed_id.")
    if not isinstance(text, str):
        raise ValueError("Processed record has no cleaned_lyrics text.")
    detections = detect_lyrics(text)
    analysis = analyse_code_switching(detections)
    annotations_dir.mkdir(parents=True, exist_ok=True)
    output_path = annotations_dir / f"{processed_id}_language.json"
    if output_path.exists():
        raise FileExistsError(f"Annotation already exists and will not be overwritten: {output_path}")
    annotation = {
        "annotation_id": f"language_{processed_id}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "processed_id": processed_id,
        "video_id": processed.get("video_id"),
        "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "language_identification_method": METHOD_NAME,
        "review_status": "machine_generated_requires_human_review",
        "annotation_confidence": (
            round(sum(detection.confidence for detection in detections) / len(detections), 3)
            if detections else 0.0
        ),
        **analysis.as_dict(),
        "line_annotations": [detection.as_dict() for detection in detections],
    }
    output_path.write_text(json.dumps(annotation, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path
