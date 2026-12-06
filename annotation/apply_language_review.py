"""CLI for applying a human language-review JSON to an annotation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from annotation.annotation_validator import apply_language_review
from config.settings import ensure_project_directories, load_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an immutable human-reviewed language annotation.")
    parser.add_argument("--annotation", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    try:
        output = apply_language_review(args.annotation, args.review, settings.annotations_dir)
    except (FileNotFoundError, FileExistsError, ValueError) as error:
        parser.error(str(error))
    print(f"Human-reviewed annotation written to restricted storage: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
