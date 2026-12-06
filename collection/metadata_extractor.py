"""Transform public YouTube API responses into traceable candidate records."""

from __future__ import annotations

import re
from typing import Any


CANDIDATE_COLUMNS = (
    "song_id", "video_id", "song_title", "artist", "album", "release_year", "genre",
    "subgenre", "duration", "duration_seconds", "video_url", "channel_name", "thumbnail_url",
    "published_at", "description", "view_count", "collection_date", "search_query",
    "discovery_language_group", "discovery_provenance", "caption_available", "caption_source",
    "caption_language", "transcript_access_status", "source_url", "rights_status",
    "verification_status", "original_lyrics", "translated_lyrics", "cleaned_lyrics",
    "lyrics_length", "token_count", "line_count", "dominant_language", "languages_present",
    "language_count", "is_code_switched", "language_sequence", "switch_count",
    "language_identification_method", "annotation_confidence", "lyrical_theme", "sentiment",
    "emotion", "semantic_summary", "keywords", "metadata_status", "raw_response_file",
    "possible_duplicate_of", "duplicate_match_basis", "duplicate_similarity",
)

_DURATION_PATTERN = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def safe_text(value: Any) -> str | None:
    """Return compact metadata text, retaining missing values as ``None``."""
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def duration_to_seconds(iso_duration: str | None) -> int | None:
    """Convert a YouTube ISO-8601 duration to seconds without approximating months."""
    if not iso_duration:
        return None
    match = _DURATION_PATTERN.fullmatch(iso_duration)
    if not match:
        return None
    values = {name: int(value or 0) for name, value in match.groupdict().items()}
    return values["days"] * 86400 + values["hours"] * 3600 + values["minutes"] * 60 + values["seconds"]


def _thumbnail_url(snippet: dict[str, Any]) -> str | None:
    thumbnails = snippet.get("thumbnails", {})
    for size in ("maxres", "standard", "high", "medium", "default"):
        url = thumbnails.get(size, {}).get("url")
        if url:
            return str(url)
    return None


def build_candidate_record(
    video_id: str,
    search_item: dict[str, Any],
    video_detail: dict[str, Any] | None,
    collection_date: str,
    discovery_paths: list[dict[str, str]],
    raw_response_file: str | None = None,
) -> dict[str, Any]:
    """Build a schema-complete candidate without inventing absent song values."""
    detail = video_detail or {}
    snippet = detail.get("snippet") or search_item.get("snippet") or {}
    content = detail.get("contentDetails") or {}
    statistics = detail.get("statistics") or {}
    duration = safe_text(content.get("duration"))
    caption_raw = content.get("caption")
    caption_available = str(caption_raw).casefold() == "true" if caption_raw is not None else None
    first_path = discovery_paths[0] if discovery_paths else {}

    record = {column: None for column in CANDIDATE_COLUMNS}
    record.update(
        {
            "song_id": None,
            "video_id": video_id,
            "song_title": safe_text(snippet.get("title")),
            "duration": duration,
            "duration_seconds": duration_to_seconds(duration),
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "channel_name": safe_text(snippet.get("channelTitle")),
            "thumbnail_url": _thumbnail_url(snippet),
            "published_at": safe_text(snippet.get("publishedAt")),
            "description": safe_text(snippet.get("description")),
            "view_count": safe_text(statistics.get("viewCount")),
            "collection_date": collection_date,
            "search_query": first_path.get("query"),
            "discovery_language_group": first_path.get("language_group"),
            "discovery_provenance": discovery_paths,
            "caption_available": caption_available,
            "transcript_access_status": (
                "caption_unavailable" if caption_available is False else "not_assessed"
            ),
            "source_url": f"https://www.youtube.com/watch?v={video_id}",
            "rights_status": "not_assessed",
            "verification_status": "pending_manual_screening",
            "metadata_status": "retrieved" if video_detail else "not_returned",
            "raw_response_file": raw_response_file,
        }
    )
    return record
