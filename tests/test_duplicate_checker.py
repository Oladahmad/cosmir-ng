from preprocessing.duplicate_checker import flag_potential_duplicates, normalise_for_match


def test_match_normalisation_keeps_stored_records_untouched() -> None:
    assert normalise_for_match("Ìfẹ́ (Official Music Video)") == "ife"


def test_similar_title_and_channel_is_flagged_for_review_not_removed() -> None:
    records = [
        {"video_id": "one", "song_title": "Ìfẹ́ (Official Music Video)", "channel_name": "Artist NG"},
        {"video_id": "two", "song_title": "Ife", "channel_name": "Artist NG"},
    ]

    reviewed = flag_potential_duplicates(records)

    assert len(reviewed) == 2
    assert reviewed[1]["possible_duplicate_of"] == "one"
    assert reviewed[1]["duplicate_match_basis"] == "title_and_channel_similarity"
    assert records[1].get("possible_duplicate_of") is None
