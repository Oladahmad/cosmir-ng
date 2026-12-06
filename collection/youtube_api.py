"""Thin, retry-aware wrapper around the authorised YouTube Data API v3."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def make_youtube_client(api_key: str) -> Any:
    """Create the official API client. Caption download is deliberately absent."""
    return build("youtube", "v3", developerKey=api_key, cache_discovery=False)


def _is_retryable(error: HttpError) -> bool:
    response = getattr(error, "resp", None)
    return getattr(response, "status", None) in RETRYABLE_STATUS_CODES


def execute_with_retry(
    request: Any,
    logger: logging.Logger,
    max_attempts: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Execute an API request with bounded exponential retry for transient failures."""
    for attempt in range(1, max_attempts + 1):
        try:
            return request.execute()
        except HttpError as error:
            if attempt == max_attempts or not _is_retryable(error):
                raise
            delay = float(2 ** (attempt - 1))
            logger.warning("Transient YouTube API error; retrying attempt %s/%s in %.0fs", attempt, max_attempts, delay)
            sleep(delay)
    raise RuntimeError("Unreachable retry state")


def search_videos(
    youtube: Any,
    query: str,
    region_code: str,
    max_pages: int,
    page_size: int,
    captions_only: bool,
    logger: logging.Logger,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return public search items and raw page responses for one discovery query."""
    items: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    page_token: str | None = None
    for _ in range(max_pages):
        parameters: dict[str, Any] = {
            "part": "snippet", "q": query, "type": "video", "maxResults": page_size,
            "regionCode": region_code, "safeSearch": "moderate", "pageToken": page_token,
        }
        if captions_only:
            parameters["videoCaption"] = "closedCaption"
        response = execute_with_retry(youtube.search().list(**parameters), logger)
        pages.append(response)
        items.extend(response.get("items", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return items, pages


def get_video_details(youtube: Any, video_ids: list[str], logger: logging.Logger) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Retrieve public details in API-supported batches of at most 50 IDs."""
    details: dict[str, dict[str, Any]] = {}
    responses: list[dict[str, Any]] = []
    for start in range(0, len(video_ids), 50):
        response = execute_with_retry(
            youtube.videos().list(part="snippet,contentDetails,statistics", id=",".join(video_ids[start:start + 50])),
            logger,
        )
        responses.append(response)
        for item in response.get("items", []):
            if item.get("id"):
                details[item["id"]] = item
    return details, responses
