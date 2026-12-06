"""
CoSMIR-NG Stage 1: YouTube song discovery and metadata collection.

This script:
1. Searches YouTube for Nigerian songs using language-oriented search queries.
2. Collects public video metadata.
3. Checks YouTube's caption-availability flag.
4. Saves candidate records to CSV and Excel for manual screening.

Important:
- This script does NOT download caption text.
- The YouTube Data API's captions download endpoint is restricted and requires
  suitable authorisation for the video. A public video URL or API key alone
  does not grant permission to download its captions.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "exports"

# Search queries are discovery seeds, not confirmed language labels.
SEARCH_QUERIES = {
    "Yoruba": [
        "Nigerian Yoruba song official video lyrics",
        "Yoruba music Nigeria official song",
    ],
    "English": [
        "Nigerian music English lyrics official video",
        "Nigerian English song official music video",
    ],
    "Nigerian Pidgin": [
        "Nigerian pidgin song official lyrics",
        "Naija pidgin music official video",
    ],
    "Igbo": [
        "Igbo Nigerian song official lyrics",
        "Igbo music official video Nigeria",
    ],
    "Hausa": [
        "Hausa Nigerian song official lyrics",
        "Hausa music official video Nigeria",
    ],
    "Other Nigerian languages": [
        "Nigerian indigenous language song official video",
        "Edo Tiv Efik Urhobo Nupe Nigerian music",
    ],
}

COLUMNS = [
    "song_id",
    "video_id",
    "video_title",
    "artist_or_channel",
    "published_at",
    "description",
    "duration",
    "video_url",
    "thumbnail_url",
    "view_count",
    "caption_available",
    "discovery_language_group",
    "search_query",
    "collection_timestamp_utc",
    "lyrics_text",
    "caption_language",
    "caption_source",
    "dominant_language",
    "languages_present",
    "is_code_switched",
    "language_sequence",
    "switch_count",
    "verification_status",
    "rights_status",
]


def safe_text(value: Any) -> str:
    """Convert optional API fields to clean strings."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def make_youtube_client(api_key: str):
    return build("youtube", "v3", developerKey=api_key)


def search_videos(
    youtube,
    query: str,
    max_pages: int,
    region_code: str = "NG",
) -> list[dict[str, Any]]:
    """Search up to max_pages * 50 video results for one query."""
    results: list[dict[str, Any]] = []
    page_token = None

    for _ in range(max_pages):
        request = youtube.search().list(
            part="snippet",
            q=query,
            type="video",
            maxResults=50,
            regionCode=region_code,
            videoCaption="closedCaption",
            safeSearch="moderate",
            pageToken=page_token,
        )
        response = request.execute()
        results.extend(response.get("items", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break
        time.sleep(0.15)

    return results


def get_video_details(youtube, video_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Fetch video details in batches of up to 50 IDs."""
    details: dict[str, dict[str, Any]] = {}

    for start in range(0, len(video_ids), 50):
        batch = video_ids[start : start + 50]
        response = youtube.videos().list(
            part="snippet,contentDetails,statistics",
            id=",".join(batch),
        ).execute()

        for item in response.get("items", []):
            details[item["id"]] = item

    return details


def collect_candidates(
    youtube,
    target: int,
    max_pages: int,
) -> pd.DataFrame:
    discovered: dict[str, dict[str, Any]] = {}
    collection_time = datetime.now(timezone.utc).isoformat()

    for language_group, queries in SEARCH_QUERIES.items():
        for query in queries:
            if len(discovered) >= target:
                break

            print(f"[SEARCH] {language_group}: {query}")
            try:
                items = search_videos(youtube, query, max_pages=max_pages)
            except HttpError as exc:
                print(f"[WARNING] YouTube API error for query {query!r}: {exc}")
                continue

            for item in items:
                video_id = item.get("id", {}).get("videoId")
                if not video_id or video_id in discovered:
                    continue

                snippet = item.get("snippet", {})
                discovered[video_id] = {
                    "video_id": video_id,
                    "video_title": safe_text(snippet.get("title")),
                    "artist_or_channel": safe_text(snippet.get("channelTitle")),
                    "published_at": safe_text(snippet.get("publishedAt")),
                    "description": safe_text(snippet.get("description")),
                    "thumbnail_url": (
                        snippet.get("thumbnails", {})
                        .get("high", {})
                        .get("url", "")
                    ),
                    "video_url": f"https://www.youtube.com/watch?v={video_id}",
                    "discovery_language_group": language_group,
                    "search_query": query,
                    "collection_timestamp_utc": collection_time,
                }

            print(f"       Unique candidates collected: {len(discovered)}")
            if len(discovered) >= target:
                break

    if not discovered:
        return pd.DataFrame(columns=COLUMNS)

    video_ids = list(discovered.keys())[:target]
    details = get_video_details(youtube, video_ids)

    rows = []
    for index, video_id in enumerate(video_ids, start=1):
        record = discovered[video_id]
        detail = details.get(video_id, {})
        snippet = detail.get("snippet", {})
        content = detail.get("contentDetails", {})
        stats = detail.get("statistics", {})

        # The search filter returns captioned candidates. The videos.list
        # contentDetails.caption value is retained as a second availability check.
        caption_flag = content.get("caption", "")
        record.update(
            {
                "song_id": f"CSMIR-{index:04d}",
                "duration": content.get("duration", ""),
                "view_count": stats.get("viewCount", ""),
                "caption_available": (
                    str(caption_flag).lower() == "true"
                    if caption_flag != ""
                    else True
                ),
                "lyrics_text": "",
                "caption_language": "",
                "caption_source": "",
                "dominant_language": "",
                "languages_present": "",
                "is_code_switched": "",
                "language_sequence": "",
                "switch_count": "",
                "verification_status": "pending_manual_screening",
                "rights_status": "not_assessed",
            }
        )
        rows.append(record)

    frame = pd.DataFrame(rows)
    for column in COLUMNS:
        if column not in frame.columns:
            frame[column] = ""
    return frame[COLUMNS]


def main():
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(
        description="Discover Nigerian music videos with captions for CoSMIR-NG."
    )
    parser.add_argument("--target", type=int, default=500,
                        help="Maximum unique video candidates to collect (default: 500).")
    parser.add_argument("--max-pages", type=int, default=2,
                        help="Maximum search pages per query, 1-2 recommended.")
    parser.add_argument("--region", default="NG",
                        help="YouTube region code (default: NG).")
    args = parser.parse_args()

    if args.target < 1:
        parser.error("--target must be at least 1.")
    if not 1 <= args.max_pages <= 5:
        parser.error("--max-pages must be between 1 and 5.")

    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key or api_key == "PASTE_YOUR_API_KEY_HERE":
        print(
            "ERROR: Set YOUTUBE_API_KEY in the project .env file. "
            "See README.md for setup instructions.",
            file=sys.stderr,
        )
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        youtube = make_youtube_client(api_key)
        df = collect_candidates(
            youtube,
            target=args.target,
            max_pages=args.max_pages,
        )
    except HttpError as exc:
        print(f"YouTube API request failed: {exc}", file=sys.stderr)
        sys.exit(1)

    if df.empty:
        print("No candidates were returned. Check the API key, quota and queries.")
        sys.exit(0)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = OUTPUT_DIR / f"youtube_candidates_{timestamp}.csv"
    xlsx_path = OUTPUT_DIR / f"youtube_candidates_{timestamp}.xlsx"

    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Song_Candidates", index=False)
        worksheet = writer.sheets["Song_Candidates"]
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for column_cells in worksheet.columns:
            max_length = max(
                (len(str(cell.value or "")) for cell in column_cells[:100]),
                default=12,
            )
            worksheet.column_dimensions[column_cells[0].column_letter].width = min(
                max(max_length + 2, 12), 45
            )

    print("\nCOLLECTION COMPLETE")
    print(f"Unique candidate videos: {len(df)}")
    print(f"Caption-available candidates: {int(df['caption_available'].sum())}")
    print(f"CSV saved to: {csv_path}")
    print(f"Excel saved to: {xlsx_path}")
    print("\nNext step: manually screen candidates and confirm that each is a Nigerian song")
    print("and that its caption track is suitable and authorised for research use.")


if __name__ == "__main__":
    main()
