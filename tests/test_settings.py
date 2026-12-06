from pathlib import Path

import pytest

from config.settings import Settings, ensure_project_directories, load_settings


def test_settings_creates_project_owned_data_directories(tmp_path: Path) -> None:
    settings = Settings(project_root=tmp_path, youtube_api_key=None)
    ensure_project_directories(settings)
    assert all(directory.is_dir() for directory in settings.required_directories())


def test_api_key_validation_rejects_missing_key(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="YOUTUBE_API_KEY"):
        Settings(project_root=tmp_path, youtube_api_key=None).validate_youtube_api_key()


def test_load_settings_prefers_environment_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YOUTUBE_API_KEY", "local-test-key")
    monkeypatch.setenv("YOUTUBE_REGION_CODE", "ng")
    monkeypatch.setenv("COSMIR_LOG_LEVEL", "debug")
    settings = load_settings(tmp_path)
    assert settings.youtube_api_key == "local-test-key"
    assert settings.region_code == "NG"
    assert settings.log_level == "DEBUG"
