import pandas as pd

from preprocessing.orin_phase2_review import build_phase2_outputs, language_review_row


def test_multilingual_label_does_not_assign_a_final_code_switch_label() -> None:
    row = language_review_row(
        {"S/N": 1, "Artist": "Artist", "Title": "Song", "Language": "English/Yoruba", "Lyrics": "Thank you\nMo dúpẹ́"},
        {"English/Yoruba": {"languages_present": ["English", "Yoruba"]}},
    )

    assert row["label_review_status"] == "multilingual_label_requires_lyric_review"
    assert row["is_code_switched"] is None
    assert row["language_sequence"] is None


def test_phase2_keeps_features_outside_review_rows_and_flags_duplicates() -> None:
    frame = pd.DataFrame([
        {"S/N": 1, "Artist": "Artist", "Title": "Song", "Lyrics": "English lyric", "Language": "English", "Source": "source-a", "tokens": "['English']", "clean_text": "english lyric"},
        {"S/N": 2, "Artist": "artist", "Title": "Song", "Lyrics": "English lyric", "Language": "English", "Source": "source-a", "tokens": "['English']", "clean_text": "english lyric"},
    ])
    review, features, duplicates, summary = build_phase2_outputs(
        frame, {"English": {"languages_present": ["English"]}}
    )

    assert list(features.columns) == ["source_row_id", "tokens", "clean_text", "clean_text_sha256"]
    assert review["is_code_switched"].isna().all()
    assert set(duplicates["review_type"]) == {
        "artist_title_duplicate_candidate", "exact_clean_text_duplicate_candidate", "repeated_source_candidate",
    }
    assert summary["artist_title_duplicate_rows"] == 2
