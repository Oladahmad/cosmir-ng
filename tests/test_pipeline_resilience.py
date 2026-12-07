import csv
import json
from pathlib import Path

import pytest

from annotation.language_annotation import annotate_processed_record
from collection.transcript_importer import TranscriptFormatError, parse_srt
from database.database_manager import DatabaseManager
from database.export_manager import export_database
from preprocessing.process_transcript import process_manifest


def test_malformed_caption_timestamps_are_rejected() -> None:
    with pytest.raises(TranscriptFormatError, match="precedes"):
        parse_srt("1\n00:00:04,000 --> 00:00:01,000\nInvalid timing\n")


def test_database_resumes_after_a_partial_candidate_import(tmp_path: Path) -> None:
    database_path = tmp_path / "cosmir.sqlite3"
    candidate_csv = tmp_path / "candidates.csv"
    with candidate_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["video_id", "song_title", "collection_date", "caption_available"])
        writer.writeheader()
        writer.writerow({"video_id": "valid-video", "song_title": "Valid", "collection_date": "2026-12-07T00:00:00+00:00", "caption_available": "true"})
        writer.writerow({"video_id": "", "song_title": "Interrupted row", "collection_date": "2026-12-07T00:00:00+00:00", "caption_available": ""})

    first_run = DatabaseManager(database_path)
    assert first_run.import_candidate_csv(candidate_csv, run_id="run-1") == 1
    assert len(first_run.fetch_rows("songs")) == 1
    assert any(log["event_type"] == "candidate_import_failed" for log in first_run.fetch_rows("collection_logs"))

    resumed_run = DatabaseManager(database_path)
    assert resumed_run.import_candidate_csv(candidate_csv, run_id="run-2") == 1
    assert len(resumed_run.fetch_rows("songs")) == 1
    assert resumed_run.fetch_rows("songs")[0]["video_id"] == "valid-video"


def test_authorised_text_pipeline_reaches_redacted_export(tmp_path: Path) -> None:
    raw_manifest = tmp_path / "manifest.json"
    raw_manifest.write_text(json.dumps({
        "import_id": "transcript-e2e", "video_id": "video-e2e", "source_type": "human_provided_transcript",
        "rights_status": "permission_confirmed", "source_format": "txt", "source_sha256": "c" * 64,
        "transcript_access_status": "authorised_imported", "imported_at": "2026-12-07T00:00:00+00:00",
        "lyrics_length": 38, "token_count": 7, "line_count": 3,
        "original_lyrics": "[Music]\nMo dúpẹ́ lọwọ́ rẹ̀\nThank you for your love\n",
    }, ensure_ascii=False), encoding="utf-8")
    processed_path = process_manifest(raw_manifest, tmp_path / "processed")
    annotation_path = annotate_processed_record(processed_path, tmp_path / "annotations")

    manager = DatabaseManager(tmp_path / "cosmir.sqlite3")
    manager.sync_transcript_manifest(raw_manifest)
    manager.sync_processed_record(processed_path)
    manager.sync_language_annotation(annotation_path)
    exported = export_database(manager, tmp_path / "exports", include_text=False)
    dataset = json.loads(exported["json"].read_text(encoding="utf-8"))

    assert dataset["Lyrics Records"][0]["original_lyrics"] is None
    assert dataset["Lyrics Records"][1]["cleaned_lyrics"] is None
    assert dataset["Language Annotations"][0]["review_status"] == "machine_generated_requires_human_review"
    metrics = {row["metric"]: row["value"] for row in manager.quality_report()}
    assert metrics["authorised_transcripts"] == metrics["processed_records"] == metrics["language_annotations"] == 1
