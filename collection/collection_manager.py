"""Orchestrate a reproducible public-metadata discovery run."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from googleapiclient.errors import HttpError

from collection.metadata_extractor import build_candidate_record
from collection.youtube_api import get_video_details, search_videos
from preprocessing.duplicate_checker import flag_potential_duplicates


@dataclass(frozen=True, slots=True)
class DiscoveryRun:
    """Result of one public metadata discovery attempt."""

    run_id: str
    collected_at: str
    records: list[dict[str, Any]]
    raw_payload: dict[str, Any]
    failed_queries: tuple[str, ...]


def new_run_id() -> str:
    return f"discovery_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}"


def discover_candidates(
    youtube: Any,
    queries: dict[str, tuple[str, ...]],
    target: int,
    region_code: str,
    max_pages: int,
    page_size: int,
    captions_only: bool,
    logger: logging.Logger,
) -> DiscoveryRun:
    """Discover candidates round-robin across groups and preserve every search path."""
    run_id = new_run_id()
    collected_at = datetime.now(timezone.utc).isoformat()
    discovered: dict[str, dict[str, Any]] = {}
    raw_searches: list[dict[str, Any]] = []
    failed_queries: list[str] = []
    query_rounds = max((len(group_queries) for group_queries in queries.values()), default=0)
    group_names = tuple(queries)
    base_limit, remainder = divmod(target, len(group_names)) if group_names else (0, 0)
    # Reserve an initial share for every discovery group. This reduces discovery
    # bias while retaining search labels as provenance rather than language truth.
    group_limits = {
        group: base_limit + (1 if index < remainder else 0)
        for index, group in enumerate(group_names)
    }
    group_counts = {group: 0 for group in group_names}

    for round_index in range(query_rounds):
        for language_group, group_queries in queries.items():
            if (
                len(discovered) >= target
                or group_counts[language_group] >= group_limits[language_group]
                or round_index >= len(group_queries)
            ):
                continue
            query = group_queries[round_index]
            logger.info("Searching group=%s query=%s", language_group, query)
            try:
                items, pages = search_videos(
                    youtube, query, region_code, max_pages, page_size, captions_only, logger
                )
            except HttpError as error:
                logger.error("Discovery query failed for %r: %s", query, error)
                failed_queries.append(query)
                continue
            raw_searches.append({"language_group": language_group, "query": query, "pages": pages})
            for item in items:
                video_id = item.get("id", {}).get("videoId")
                if not video_id:
                    continue
                path = {"language_group": language_group, "query": query}
                if video_id not in discovered:
                    if len(discovered) >= target or group_counts[language_group] >= group_limits[language_group]:
                        break
                    discovered[video_id] = {"search_item": item, "paths": [path]}
                    group_counts[language_group] += 1
                elif path not in discovered[video_id]["paths"]:
                    discovered[video_id]["paths"].append(path)

    details, raw_details = get_video_details(youtube, list(discovered), logger) if discovered else ({}, [])
    raw_payload = {"run_id": run_id, "collected_at": collected_at, "search": raw_searches, "video_details": raw_details}
    records = [
        build_candidate_record(
            video_id=video_id,
            search_item=payload["search_item"],
            video_detail=details.get(video_id),
            collection_date=collected_at,
            discovery_paths=payload["paths"],
        )
        for video_id, payload in discovered.items()
    ]
    return DiscoveryRun(run_id, collected_at, flag_potential_duplicates(records), raw_payload, tuple(failed_queries))


def save_raw_payload(run: DiscoveryRun, raw_dir: Path) -> Path:
    """Save raw public API responses for reproducibility; this file is git-ignored."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{run.run_id}.json"
    path.write_text(json.dumps(run.raw_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
