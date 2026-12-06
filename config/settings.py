"""Environment-backed settings and project-path helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_REGION_CODE = "NG"
DEFAULT_LOG_LEVEL = "INFO"
PLACEHOLDER_API_KEY = "PASTE_YOUR_API_KEY_HERE"


@dataclass(frozen=True, slots=True)
class Settings:
    """Resolved local paths and non-secret collection defaults."""

    project_root: Path
    youtube_api_key: str | None = field(repr=False)
    region_code: str = DEFAULT_REGION_CODE
    log_level: str = DEFAULT_LOG_LEVEL

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def annotations_dir(self) -> Path:
        return self.data_dir / "annotations"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "cosmir_ng.sqlite3"

    def required_directories(self) -> tuple[Path, ...]:
        """Return directories safe to create during local initialization."""
        return (self.raw_dir, self.processed_dir, self.annotations_dir, self.exports_dir, self.logs_dir)

    def validate_youtube_api_key(self) -> str:
        """Return a configured key or explain how to configure one locally."""
        if not self.youtube_api_key or self.youtube_api_key == PLACEHOLDER_API_KEY:
            raise ValueError(
                "YOUTUBE_API_KEY is not configured. Copy .env.example to .env and "
                "set a restricted YouTube Data API v3 key locally."
            )
        return self.youtube_api_key


def project_root_from(module_path: Path) -> Path:
    """Resolve the project root from a file inside the config package."""
    return module_path.resolve().parents[1]


def load_settings(project_root: Path | None = None) -> Settings:
    """Load `.env` without overriding explicitly supplied environment values."""
    root = (project_root or project_root_from(Path(__file__))).resolve()
    load_dotenv(root / ".env", override=False)
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip() or None
    region_code = os.getenv("YOUTUBE_REGION_CODE", DEFAULT_REGION_CODE).strip().upper()
    log_level = os.getenv("COSMIR_LOG_LEVEL", DEFAULT_LOG_LEVEL).strip().upper()
    if len(region_code) != 2 or not region_code.isalpha():
        raise ValueError("YOUTUBE_REGION_CODE must be a two-letter ISO 3166-1 code.")
    if log_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
        raise ValueError("COSMIR_LOG_LEVEL must be a standard Python logging level.")
    return Settings(root, api_key, region_code, log_level)


def ensure_project_directories(settings: Settings) -> None:
    """Create the project-owned data directories, preserving existing contents."""
    for directory in settings.required_directories():
        directory.mkdir(parents=True, exist_ok=True)
