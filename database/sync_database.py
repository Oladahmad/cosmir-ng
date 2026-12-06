"""Synchronise discovery, transcript, processed and annotation records into SQLite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import ensure_project_directories, load_settings
from database.database_manager import DatabaseManager


def main() -> int:
    parser = argparse.ArgumentParser(description="Incrementally sync CoSMIR-NG local records into SQLite.")
    parser.add_argument("--candidate-csv", action="append", type=Path, default=[], help="Discovery CSV export; repeatable.")
    parser.add_argument("--transcript-manifest", action="append", type=Path, default=[], help="Authorised transcript manifest; repeatable.")
    parser.add_argument("--processed-record", action="append", type=Path, default=[], help="Processed record JSON; repeatable.")
    parser.add_argument("--language-annotation", action="append", type=Path, default=[], help="Language annotation JSON; repeatable.")
    args = parser.parse_args()
    if not any((args.candidate_csv, args.transcript_manifest, args.processed_record, args.language_annotation)):
        parser.error("Supply at least one record path.")
    settings = load_settings()
    ensure_project_directories(settings)
    manager = DatabaseManager(settings.database_path)
    manager.initialize()
    try:
        candidate_count = sum(manager.import_candidate_csv(path) for path in args.candidate_csv)
        for path in args.transcript_manifest:
            manager.sync_transcript_manifest(path)
        for path in args.processed_record:
            manager.sync_processed_record(path)
        for path in args.language_annotation:
            manager.sync_language_annotation(path)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))
    print(f"SQLite database synchronised: {settings.database_path}")
    print(f"Candidate rows imported: {candidate_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
