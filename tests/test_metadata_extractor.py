from collection.metadata_extractor import build_candidate_record, duration_to_seconds


def test_duration_parser_handles_youtube_duration() -> None:
    assert duration_to_seconds("PT1H2M3S") == 3723
    assert duration_to_seconds("not-a-duration") is None


def test_missing_caption_flag_remains_unknown_not_true() -> None:
    record = build_candidate_record(
        video_id="video-1",
        search_item={"snippet": {"title": "Ìfẹ́", "channelTitle": "Artist"}},
        video_detail={"id": "video-1", "snippet": {"title": "Ìfẹ́"}, "contentDetails": {}},
        collection_date="2026-12-06T00:00:00+00:00",
        discovery_paths=[{"language_group": "Yoruba", "query": "Yoruba song"}],
    )

    assert record["caption_available"] is None
    assert record["transcript_access_status"] == "not_assessed"
    assert record["song_id"] is None
    assert record["original_lyrics"] is None


def test_explicit_unavailable_caption_is_recorded() -> None:
    record = build_candidate_record(
        video_id="video-2",
        search_item={"snippet": {}},
        video_detail={"contentDetails": {"caption": "false", "duration": "PT3M"}},
        collection_date="2026-12-06T00:00:00+00:00",
        discovery_paths=[],
    )

    assert record["caption_available"] is False
    assert record["transcript_access_status"] == "caption_unavailable"
    assert record["duration_seconds"] == 180
