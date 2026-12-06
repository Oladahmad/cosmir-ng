"""Discover Nigerian music-video candidates through the official YouTube API.

This command only collects public metadata and checks YouTube's caption flag.
It does not download caption tracks or lyrics.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collection.candidate_exporter import export_candidates
from collection.collection_manager import discover_candidates, save_raw_payload
from collection.youtube_api import make_youtube_client
from config.logging_config import configure_logging
from config.search_queries import SEARCH_QUERIES
from config.settings import ensure_project_directories, load_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Discover Nigerian music-video candidates for CoSMIR-NG.")
    parser.add_argument("--target", type=int, default=500, help="Maximum unique candidates to collect (default: 500).")
    parser.add_argument("--max-pages", type=int, default=2, help="Maximum search pages for each query (1-5; default: 2).")
    parser.add_argument("--page-size", type=int, default=50, help="Search results per page (1-50; default: 50).")
    parser.add_argument("--region", help="Two-letter YouTube region code (defaults to YOUTUBE_REGION_CODE or NG).")
    parser.add_argument("--group", action="append", choices=tuple(SEARCH_QUERIES), help="Restrict discovery to a language group; repeatable.")
    parser.add_argument("--captions-only", action="store_true", help="Ask YouTube Search to return only caption-marked videos.")
    parser.add_argument("--no-save-raw", action="store_true", help="Do not save raw public API responses to data/raw for this run.")
    parser.add_argument("--dry-run", action="store_true", help="Show planned groups without using the API or requiring a key.")
    return parser


def _selected_queries(groups: list[str] | None) -> dict[str, tuple[str, ...]]:
    return {group: SEARCH_QUERIES[group] for group in (groups or list(SEARCH_QUERIES))}


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.target < 1:
        parser.error("--target must be at least 1.")
    if not 1 <= args.max_pages <= 5:
        parser.error("--max-pages must be between 1 and 5.")
    if not 1 <= args.page_size <= 50:
        parser.error("--page-size must be between 1 and 50.")

    settings = load_settings()
    ensure_project_directories(settings)
    logger = configure_logging(settings.logs_dir, settings.log_level)
    queries = _selected_queries(args.group)
    if args.dry_run:
        for group, seeds in queries.items():
            print(f"{group}: {len(seeds)} configured discovery queries")
        print("Dry run complete. No API request or transcript acquisition was performed.")
        return 0

    try:
        api_key = settings.validate_youtube_api_key()
    except ValueError as error:
        parser.error(str(error))
    region = (args.region or settings.region_code).upper()
    if len(region) != 2 or not region.isalpha():
        parser.error("--region must be a two-letter ISO 3166-1 code.")

    run = discover_candidates(
        youtube=make_youtube_client(api_key), queries=queries, target=args.target,
        region_code=region, max_pages=args.max_pages, page_size=args.page_size,
        captions_only=args.captions_only, logger=logger,
    )
    if not run.records:
        logger.warning("No candidates returned. failed_queries=%s", len(run.failed_queries))
        return 0

    raw_file = None if args.no_save_raw else save_raw_payload(run, settings.raw_dir)
    for record in run.records:
        record["raw_response_file"] = str(raw_file.relative_to(settings.project_root)) if raw_file else None
    csv_path, excel_path = export_candidates(run.records, settings.exports_dir, run.run_id)
    captioned = sum(record["caption_available"] is True for record in run.records)
    unavailable = sum(record["caption_available"] is False for record in run.records)
    logger.info(
        "Discovery complete run_id=%s candidates=%s captions_true=%s captions_false=%s captions_unknown=%s",
        run.run_id, len(run.records), captioned, unavailable, len(run.records) - captioned - unavailable,
    )
    print(f"CSV saved to: {csv_path}")
    print(f"Excel saved to: {excel_path}")
    if raw_file:
        print(f"Raw API responses saved to: {raw_file}")
    print("Caption availability is not caption access permission. No caption text was downloaded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
