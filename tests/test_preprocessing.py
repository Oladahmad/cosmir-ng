import json
from pathlib import Path

import pytest

from preprocessing.process_transcript import process_manifest
from preprocessing.quality_validator import validate_cleaned_text
from preprocessing.text_cleaner import clean_text
from preprocessing.text_normalizer import normalise_text


def test_normalisation_preserves_yoruba_diacritics() -> None:
    text = "E\u0323 ka\u0301a\u0300ro\u0323\u0300\r\n"
    assert normalise_text(text) == "Ẹ káàrọ̀\n"


def test_cleaner_removes_technical_cues_but_keeps_repeated_lyrics() -> None:
    cleaned = clean_text("[Music]\n<i>Ẹ ṣé</i> ♪\nẸ ṣé\n")
    assert cleaned.cleaned_text == "Ẹ ṣé\nẸ ṣé"
    assert cleaned.removed_nonlexical_cues == 1


def test_quality_validator_flags_short_or_empty_text() -> None:
    assert validate_cleaned_text("").flags == ("empty_after_cleaning",)
    assert validate_cleaned_text("kedu").status == "needs_review"


def test_processing_writes_derived_record_without_overwriting(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "import_id": "transcript_example", "video_id": "video-1",
        "source_type": "human_provided_transcript", "rights_status": "permission_confirmed",
        "caption_language": "yo", "original_lyrics": "[Music]\nẸ ṣé pupọ\n",
    }, ensure_ascii=False), encoding="utf-8")

    output = process_manifest(manifest, tmp_path / "processed")
    processed = json.loads(output.read_text(encoding="utf-8"))
    assert processed["cleaned_lyrics"] == "Ẹ ṣé pupọ"
    assert processed["quality_report"]["status"] == "ready_for_annotation"
    with pytest.raises(FileExistsError):
        process_manifest(manifest, tmp_path / "processed")
