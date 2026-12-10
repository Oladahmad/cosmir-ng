from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from database.orin_final_dataset import create_songs_frame, write_two_sheet_workbook


def test_simplified_songs_mapping_preserves_lyrics_and_blanks_unverified_fields() -> None:
    source = pd.DataFrame([
        {"S/N": 1, "Artist": "Artist", "Lyrics": "Ẹ ṣé pupọ", "Title": "Song", "Language": "Yoruba", "Source": "https://example.test/song"},
    ])
    songs = create_songs_frame(source, {"Yoruba": {"languages_present": ["Yoruba"]}})

    assert list(songs.columns) == [
        "song_id", "song_title", "artist", "lyrics", "languages_present",
        "dominant_language", "is_code_switched", "language_sequence", "source_url",
    ]
    assert songs.loc[0, "lyrics"] == "Ẹ ṣé pupọ"
    assert songs.loc[0, "languages_present"] == "Yoruba"
    assert songs.loc[0, "dominant_language"] is None
    assert songs.loc[0, "is_code_switched"] is None
    assert songs.loc[0, "language_sequence"] is None


def test_two_sheet_workbook_has_no_fabricated_query_rows(tmp_path: Path) -> None:
    songs = pd.DataFrame([{
        "song_id": "CSMIR-NG-ORIN-0001", "song_title": "Song", "artist": "Artist", "lyrics": "Text",
        "languages_present": "English", "dominant_language": None, "is_code_switched": None,
        "language_sequence": None, "source_url": "https://example.test/song",
    }])
    output = tmp_path / "CoSMIR-NG Data.xlsx"
    write_two_sheet_workbook(songs, output)

    workbook = load_workbook(output, data_only=False)
    assert workbook.sheetnames == ["Songs", "Search_Queries"]
    assert workbook["Songs"].max_row == 2
    assert workbook["Search_Queries"].max_row == 1
    assert workbook["Songs"]["D2"].value == "Text"
