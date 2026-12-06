import json
from pathlib import Path

import pytest

from collection.transcript_importer import TranscriptFormatError, import_authorised_transcript, parse_csv, parse_srt, parse_vtt


def test_srt_preserves_yoruba_text_and_timestamps() -> None:
    parsed = parse_srt("1\n00:00:01,200 --> 00:00:03,500\nẸ ṣé pupọ\n")
    assert parsed.original_text == "Ẹ ṣé pupọ"
    assert parsed.segments[0].start_ms == 1200
    assert parsed.segments[0].end_ms == 3500


def test_vtt_rejects_a_missing_header() -> None:
    with pytest.raises(TranscriptFormatError, match="WEBVTT"):
        parse_vtt("00:00:00.000 --> 00:00:01.000\nhello")


def test_csv_accepts_seconds_and_transcript_column() -> None:
    parsed = parse_csv("start,end,transcript\n1.25,2.5,How far\n")
    assert parsed.segments[0].start_ms == 1250
    assert parsed.segments[0].end_ms == 2500
    assert parsed.original_text == "How far"


def test_authorised_import_copies_source_and_writes_restricted_manifest(tmp_path: Path) -> None:
    source = tmp_path / "authorised.txt"
    source.write_text("anyị nọ ebe a\n", encoding="utf-8")
    manifest_path = import_authorised_transcript(
        source_path=source, raw_dir=tmp_path / "raw", video_id="example-video",
        source_type="human_provided_transcript", rights_status="permission_confirmed", caption_language="ig",
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert (manifest_path.parent / "source.txt").read_text(encoding="utf-8") == "anyị nọ ebe a\n"
    assert manifest["video_id"] == "example-video"
    assert manifest["transcript_access_status"] == "authorised_imported"
    assert manifest["original_lyrics"] == source.read_bytes().decode("utf-8")
