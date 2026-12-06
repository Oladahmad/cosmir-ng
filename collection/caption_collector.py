"""Official, authenticated caption-track access helpers.

The YouTube Data API allows caption listing and download only with suitable
OAuth authorisation. An API key and public video URL are not sufficient. These
helpers deliberately classify access failures instead of bypassing them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from googleapiclient.errors import HttpError


@dataclass(frozen=True, slots=True)
class CaptionTrack:
    caption_id: str
    video_id: str
    language: str | None
    name: str | None
    source_type: str
    is_draft: bool | None


@dataclass(frozen=True, slots=True)
class CaptionDownloadResult:
    transcript_access_status: str
    content: bytes | None = None
    error_message: str | None = None


def caption_source_type(track_kind: str | None) -> str:
    """Map the documented API track kind without assuming language or rights."""
    return "automatically_generated_caption" if str(track_kind).upper() == "ASR" else "creator_provided_caption"


def access_status_for_http_status(status_code: int | None) -> str:
    """Translate official endpoint failures into auditable access statuses."""
    if status_code in {401, 403}:
        return "access_restricted"
    if status_code == 404:
        return "caption_unavailable"
    return "collection_error"


def list_authorised_caption_tracks(youtube: Any, video_id: str) -> list[CaptionTrack]:
    """List tracks visible to an already-authorised OAuth client."""
    response = youtube.captions().list(part="snippet", videoId=video_id).execute()
    tracks: list[CaptionTrack] = []
    for item in response.get("items", []):
        snippet = item.get("snippet", {})
        if not item.get("id"):
            continue
        tracks.append(CaptionTrack(
            caption_id=item["id"], video_id=str(snippet.get("videoId") or video_id),
            language=snippet.get("language"), name=snippet.get("name"),
            source_type=caption_source_type(snippet.get("trackKind")), is_draft=snippet.get("isDraft"),
        ))
    return tracks


def download_authorised_caption(youtube: Any, caption_id: str, format: str = "srt") -> CaptionDownloadResult:
    """Download a track only through an already-authorised official API client."""
    if format not in {"srt", "vtt", "sbv", "ttml"}:
        raise ValueError("Supported official caption download formats: srt, vtt, sbv, ttml.")
    try:
        content = youtube.captions().download(id=caption_id, tfmt=format).execute()
    except HttpError as error:
        status_code = getattr(getattr(error, "resp", None), "status", None)
        return CaptionDownloadResult(access_status_for_http_status(status_code), error_message=str(error))
    if isinstance(content, str):
        content = content.encode("utf-8")
    if not isinstance(content, bytes):
        return CaptionDownloadResult("collection_error", error_message="Official API returned an unexpected caption payload type.")
    return CaptionDownloadResult("authorised_downloaded", content=content)
