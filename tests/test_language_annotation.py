import json
from pathlib import Path

from annotation.annotation_validator import apply_language_review
from annotation.language_annotation import annotate_processed_record
from preprocessing.code_switch_detector import analyse_code_switching
from preprocessing.language_detector import detect_lyrics


def test_baseline_detects_lyric_line_evidence_and_switches() -> None:
    detections = detect_lyrics("Mo dúpẹ́ lọwọ́ rẹ̀\nThank you for your love\nAbeg una dey")
    assert [detection.language for detection in detections] == ["yor", "eng", "pcm"]
    analysis = analyse_code_switching(detections)
    assert analysis.languages_present == ("yor", "eng", "pcm")
    assert analysis.is_code_switched is True
    assert analysis.switch_count == 2


def test_annotation_marks_machine_results_for_human_review(tmp_path: Path) -> None:
    processed = tmp_path / "processed.json"
    processed.write_text(json.dumps({"processed_id": "processed_1", "video_id": "video-1", "cleaned_lyrics": "Mo dúpẹ́"}, ensure_ascii=False), encoding="utf-8")
    output = annotate_processed_record(processed, tmp_path / "annotations")
    annotation = json.loads(output.read_text(encoding="utf-8"))
    assert annotation["review_status"] == "machine_generated_requires_human_review"
    assert annotation["dominant_language"] == "yor"


def test_human_review_recalculates_code_switch_summary(tmp_path: Path) -> None:
    annotation_path = tmp_path / "annotation.json"
    annotation_path.write_text(json.dumps({
        "annotation_id": "language_p1", "line_annotations": [
            {"line_number": 1, "text": "Mo dúpẹ́", "language": "yor", "confidence": 0.8},
            {"line_number": 2, "text": "A line", "language": "unknown", "confidence": 0.0},
        ],
    }), encoding="utf-8")
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({"reviewer_id": "annotator-a", "line_overrides": [{"line_number": 2, "language": "eng", "note": "Confirmed English"}]}), encoding="utf-8")
    output = apply_language_review(annotation_path, review_path, tmp_path / "annotations")
    reviewed = json.loads(output.read_text(encoding="utf-8"))
    assert reviewed["review_status"] == "human_reviewed"
    assert reviewed["switch_count"] == 1
    assert reviewed["line_annotations"][1]["human_override"]["reviewer_id"] == "annotator-a"
