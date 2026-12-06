"""Conservative candidate-level duplicate flagging.

This module never deletes or merges records. A matching video ID is an exact
duplicate; title/channel similarity only produces a review flag.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any


_BOILERPLATE = re.compile(
    r"\b(official|music|video|lyrics?|audio|visuali[sz]er|hd|4k)\b", re.IGNORECASE
)


def normalise_for_match(value: object) -> str:
    """Normalise labels only for matching; never use this as stored lyric text."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = _BOILERPLATE.sub(" ", text.casefold())
    return re.sub(r"[^\w]+", " ", text).strip()


def _similarity(left: str, right: str) -> float:
    return SequenceMatcher(a=left, b=right).ratio() if left and right else 0.0


def flag_potential_duplicates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return copies of records annotated with cautious duplicate-review fields."""
    reviewed: list[dict[str, Any]] = []
    seen_video_ids: dict[str, str] = {}

    for source in records:
        record = dict(source)
        record["possible_duplicate_of"] = None
        record["duplicate_match_basis"] = None
        record["duplicate_similarity"] = None
        video_id = str(record.get("video_id") or "")

        if video_id and video_id in seen_video_ids:
            record["possible_duplicate_of"] = seen_video_ids[video_id]
            record["duplicate_match_basis"] = "exact_video_id"
            record["duplicate_similarity"] = 1.0
            reviewed.append(record)
            continue

        title = normalise_for_match(record.get("song_title"))
        channel = normalise_for_match(record.get("channel_name"))
        for earlier in reviewed:
            earlier_title = normalise_for_match(earlier.get("song_title"))
            earlier_channel = normalise_for_match(earlier.get("channel_name"))
            title_score = _similarity(title, earlier_title)
            channel_score = _similarity(channel, earlier_channel)
            if title_score >= 0.94 and (channel == earlier_channel or channel_score >= 0.88):
                record["possible_duplicate_of"] = earlier.get("video_id")
                record["duplicate_match_basis"] = "title_and_channel_similarity"
                record["duplicate_similarity"] = round((title_score + channel_score) / 2, 3)
                break

        if video_id:
            seen_video_ids[video_id] = video_id
        reviewed.append(record)
    return reviewed


def text_similarity(left: str, right: str) -> float:
    """Return a review aid for cleaned text; callers must not auto-merge records."""
    return SequenceMatcher(a=normalise_for_match(left), b=normalise_for_match(right)).ratio()
