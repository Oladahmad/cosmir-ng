"""Small operational entry point for project setup checks."""

from __future__ import annotations

import argparse

from config.logging_config import configure_logging
from config.settings import ensure_project_directories, load_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="CoSMIR-NG project utilities.")
    parser.add_argument("--check-config", action="store_true", help="Validate configuration without calling external services.")
    args = parser.parse_args()
    try:
        settings = load_settings()
        ensure_project_directories(settings)
    except ValueError as exc:
        parser.error(str(exc))
    logger = configure_logging(settings.logs_dir, settings.log_level)
    logger.info("Project directories are ready at %s", settings.project_root)
    if args.check_config:
        try:
            settings.validate_youtube_api_key()
        except ValueError as exc:
            logger.warning("Configuration check incomplete: %s", exc)
            return 2
        logger.info("Configuration check passed; YouTube API key is configured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
