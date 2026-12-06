import json
from pathlib import Path

from openpyxl import load_workbook

from database.database_manager import DatabaseManager
from database.export_manager import export_database


def test_database_sync_is_incremental_and_exports_redacted_by_default(tmp_path: Path) -> None:
    manager = DatabaseManager(tmp_path / "cosmir.sqlite3")
    candidate = {
        "video_id": "video-1", "song_title": "Test song", "collection_date": "2026-12-06T00:00:00+00:00",
        "caption_available": True, "transcript_access_status": "not_assessed",
    }
    song_id = manager.upsert_candidate(candidate, run_id="run-1")
    assert manager.upsert_candidate(candidate, run_id="run-2") == song_id
    assert len(manager.fetch_rows("songs")) == 1

    transcript = tmp_path / "transcript.json"
    transcript.write_text(json.dumps({
        "import_id": "transcript-1", "video_id": "video-1", "source_type": "human_provided_transcript",
        "rights_status": "permission_confirmed", "source_format": "txt", "source_sha256": "a" * 64,
        "transcript_access_status": "authorised_imported", "imported_at": "2026-12-06T00:00:00+00:00",
        "lyrics_length": 10, "token_count": 2, "line_count": 1, "original_lyrics": "Ẹ ṣé pupọ",
    }, ensure_ascii=False), encoding="utf-8")
    manager.sync_transcript_manifest(transcript)

    processed = tmp_path / "processed.json"
    processed.write_text(json.dumps({
        "processed_id": "processed-1", "source_import_id": "transcript-1", "video_id": "video-1",
        "processing_version": "1.0", "processed_at": "2026-12-06T00:01:00+00:00", "original_text_sha256": "b" * 64,
        "lyrics_length": 10, "token_count": 2, "line_count": 1, "removed_nonlexical_cues": 0,
        "cleaned_lyrics": "Ẹ ṣé pupọ", "quality_report": {"status": "ready_for_annotation", "flags": []},
    }, ensure_ascii=False), encoding="utf-8")
    manager.sync_processed_record(processed)

    annotation = tmp_path / "annotation.json"
    annotation.write_text(json.dumps({
        "annotation_id": "language-1", "processed_id": "processed-1", "video_id": "video-1",
        "created_at": "2026-12-06T00:02:00+00:00", "language_identification_method": "test",
        "review_status": "human_reviewed", "annotation_confidence": 1.0, "dominant_language": "yor",
        "languages_present": ["yor"], "language_count": 1, "is_code_switched": False, "switch_count": 0,
        "language_sequence": [], "line_annotations": [],
    }), encoding="utf-8")
    manager.sync_language_annotation(annotation)

    outputs = export_database(manager, tmp_path / "exports")
    exported = json.loads(outputs["json"].read_text(encoding="utf-8"))
    assert exported["Lyrics Records"][0]["original_lyrics"] is None
    assert exported["Lyrics Records"][1]["cleaned_lyrics"] is None
    assert {sheet for sheet in load_workbook(outputs["excel"]).sheetnames} == {
        "Song Metadata", "Lyrics Records", "Language Annotations", "Collection Logs", "Data Quality Report",
    }
    metrics = {row["metric"]: row["value"] for row in manager.quality_report()}
    assert metrics["songs_total"] == 1
    assert metrics["human_reviewed_annotations"] == 1
