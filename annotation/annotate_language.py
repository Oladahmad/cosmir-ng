"""Command-line entry point for restricted machine-assisted language annotation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from annotation.language_annotation import annotate_processed_record
from config.settings import ensure_project_directories, load_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Create review-required language and code-switch annotations.")
    parser.add_argument("--processed", required=True, type=Path, help="Processed record created by preprocessing/process_transcript.py.")
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    try:
        output = annotate_processed_record(args.processed, settings.annotations_dir)
    except (FileNotFoundError, FileExistsError, ValueError) as error:
        parser.error(str(error))
    print(f"Review-required annotation written to restricted storage: {output}")
    print("No lyric text was printed or exported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
