"""Shared database schema metadata."""

from __future__ import annotations


SCHEMA_VERSION = "1"

SONG_COLUMNS = (
    "song_id", "video_id", "song_title", "artist", "album", "release_year", "genre", "subgenre",
    "duration", "duration_seconds", "video_url", "channel_name", "thumbnail_url", "published_at",
    "description", "view_count", "first_collected_at", "last_collected_at", "search_query",
    "discovery_language_group", "caption_available", "caption_source", "caption_language",
    "transcript_access_status", "source_url", "rights_status", "verification_status",
)

TRANSCRIPT_COLUMNS = (
    "transcript_id", "song_id", "video_id", "source_type", "rights_status", "caption_language",
    "source_url", "source_format", "source_sha256", "transcript_access_status", "source_file",
    "imported_at", "lyrics_length", "token_count", "line_count", "original_lyrics",
)

PROCESSED_COLUMNS = (
    "processed_id", "transcript_id", "song_id", "video_id", "processing_version", "processed_at",
    "original_text_sha256", "lyrics_length", "token_count", "line_count", "removed_nonlexical_cues",
    "quality_status", "quality_flags", "cleaned_lyrics",
)

ANNOTATION_COLUMNS = (
    "annotation_id", "processed_id", "song_id", "video_id", "created_at", "method", "review_status",
    "annotation_confidence", "dominant_language", "languages_present", "language_count", "is_code_switched",
    "switch_count", "language_sequence", "line_annotations",
)
