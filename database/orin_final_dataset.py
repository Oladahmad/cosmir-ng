"""Build the simplified two-sheet CoSMIR-NG workbook from an ORIN source file.

The original source workbook is copied byte-for-byte to restricted raw storage.
The main workbook contains only fields approved for the research dataset.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import ensure_project_directories, load_settings
from preprocessing.orin_phase2_review import clean_text_fingerprint, normalise_for_match


SONGS_COLUMNS = (
    "song_id", "song_title", "artist", "lyrics", "languages_present",
    "dominant_language", "is_code_switched", "language_sequence", "source_url",
)
QUERY_COLUMNS = (
    "query_id", "search_query", "query_language", "relevant_song_id", "relevance_score",
)
HEADER_FILL = PatternFill("solid", fgColor="233B50")


def sha256_file(path: Path) -> str:
    """Return a SHA-256 checksum without changing the source file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_source(source_path: Path, backup_dir: Path) -> tuple[Path, str]:
    """Create or verify a byte-identical source backup in restricted storage."""
    if not source_path.is_file():
        raise FileNotFoundError(f"ORIN source workbook does not exist: {source_path}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    checksum = sha256_file(source_path)
    backup_path = backup_dir / "orin_cleaned_lyrics_dataset_source.xlsx"
    if backup_path.exists() and sha256_file(backup_path) != checksum:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = backup_dir / f"orin_cleaned_lyrics_dataset_source_{stamp}.xlsx"
    if not backup_path.exists():
        shutil.copy2(source_path, backup_path)
    if sha256_file(backup_path) != checksum:
        raise ValueError("Source backup checksum does not match the uploaded workbook.")
    return backup_path, checksum


def load_mapping(mapping_path: Path) -> dict[str, dict[str, Any]]:
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(mapping, dict):
        raise ValueError("Language mapping must be a JSON object.")
    return mapping


def create_songs_frame(frame: pd.DataFrame, mapping: dict[str, dict[str, Any]]) -> pd.DataFrame:
    """Map ORIN source rows into the exact simplified CoSMIR-NG schema."""
    required = {"S/N", "Artist", "Lyrics", "Title", "Language", "Source"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"ORIN source is missing required columns: {sorted(missing)}")

    songs: list[dict[str, Any]] = []
    for position, (_, record) in enumerate(frame.iterrows(), start=1):
        original_label = str(record["Language"] or "").strip()
        mapped = mapping.get(original_label)
        if not mapped:
            raise ValueError(f"Unmapped source language label: {original_label!r}")
        languages = mapped.get("languages_present")
        if not isinstance(languages, list) or not languages:
            raise ValueError(f"Invalid language mapping for {original_label!r}")
        source = record["Source"]
        songs.append({
            "song_id": f"CSMIR-NG-ORIN-{position:04d}",
            "song_title": record["Title"],
            "artist": record["Artist"],
            "lyrics": record["Lyrics"],
            "languages_present": "; ".join(str(language) for language in languages),
            "dominant_language": None,
            "is_code_switched": None,
            "language_sequence": None,
            "source_url": None if pd.isna(source) or not str(source).strip() else str(source).strip(),
        })
    return pd.DataFrame(songs, columns=SONGS_COLUMNS)


def _write_sheet_headers(sheet: Any, headers: tuple[str, ...]) -> None:
    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(1, column, header)
        cell.fill = HEADER_FILL
        cell.font = Font(name="Helvetica Neue", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 28


def write_two_sheet_workbook(songs: pd.DataFrame, output_path: Path) -> None:
    """Write exactly Songs and Search_Queries, preserving original lyric strings."""
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite an existing workbook: {output_path}")
    workbook = Workbook()
    songs_sheet = workbook.active
    songs_sheet.title = "Songs"
    queries_sheet = workbook.create_sheet("Search_Queries")
    for sheet in (songs_sheet, queries_sheet):
        sheet.sheet_view.showGridLines = False
        sheet.freeze_panes = "A2"
    _write_sheet_headers(songs_sheet, SONGS_COLUMNS)
    _write_sheet_headers(queries_sheet, QUERY_COLUMNS)

    for row in songs.itertuples(index=False, name=None):
        songs_sheet.append(list(row))
    for row_number in range(2, len(songs) + 2):
        for column in range(1, len(SONGS_COLUMNS) + 1):
            cell = songs_sheet.cell(row_number, column)
            cell.font = Font(name="Helvetica Neue", size=10)
            cell.alignment = Alignment(vertical="top", wrap_text=column in {4, 5, 8, 9})
        url_cell = songs_sheet.cell(row_number, 9)
        if url_cell.value:
            url_cell.hyperlink = str(url_cell.value)
            url_cell.font = Font(name="Helvetica Neue", size=10, color="0563C1", underline="single")
        songs_sheet.row_dimensions[row_number].height = 30

    widths = {"A": 22, "B": 42, "C": 30, "D": 60, "E": 38, "F": 22, "G": 22, "H": 34, "I": 50}
    for column, width in widths.items():
        songs_sheet.column_dimensions[column].width = width
    for column, width in {"A": 20, "B": 50, "C": 22, "D": 24, "E": 18}.items():
        queries_sheet.column_dimensions[column].width = width

    songs_table = Table(displayName="SongsTable", ref=f"A1:I{len(songs) + 1}")
    songs_table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False)
    songs_sheet.add_table(songs_table)
    query_table = Table(displayName="SearchQueriesTable", ref="A1:E1")
    query_table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False)
    queries_sheet.add_table(query_table)
    workbook.properties.title = "CoSMIR-NG Data"
    workbook.properties.subject = "Simplified Nigerian multilingual lyrics research dataset"
    workbook.properties.creator = "CoSMIR-NG"
    workbook.save(output_path)


def build_quality_metrics(source: pd.DataFrame, songs: pd.DataFrame) -> dict[str, Any]:
    """Calculate transparent Phase 3 quality metrics without deleting records."""
    source_key = source["Source"].fillna("").astype(str).str.strip()
    artist_title_key = source["Artist"].map(normalise_for_match) + "||" + source["Title"].map(normalise_for_match)
    clean_fingerprints = source["clean_text"].map(clean_text_fingerprint)
    return {
        "source_records": len(source),
        "songs_records": len(songs),
        "source_url_missing": int(source_key.eq("").sum()),
        "languages_present_populated": int(songs["languages_present"].notna().sum()),
        "dominant_language_blank": int(songs["dominant_language"].isna().sum()),
        "is_code_switched_blank": int(songs["is_code_switched"].isna().sum()),
        "language_sequence_blank": int(songs["language_sequence"].isna().sum()),
        "artist_title_duplicate_candidate_rows": int((artist_title_key.duplicated(False) & artist_title_key.ne("||")).sum()),
        "exact_clean_text_duplicate_candidate_rows": int(clean_fingerprints.duplicated(False).sum()),
        "repeated_source_candidate_rows": int(source_key[source_key.ne("")].duplicated(False).sum()),
        "original_language_labels": {str(key): int(value) for key, value in Counter(source["Language"]).items()},
    }


def write_quality_report(report_path: Path, metrics: dict[str, Any], backup_path: Path, source_checksum: str) -> None:
    """Write a standalone report so the final workbook retains only two sheets."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        "# ORIN to CoSMIR-NG Phase 3 data quality report\n\n"
        "## Source preservation\n\n"
        f"- Source backup: `{backup_path.name}`\n"
        f"- SHA-256: `{source_checksum}`\n"
        "- The backup was checksum-verified against the uploaded source workbook.\n\n"
        "## Main workbook\n\n"
        "The final workbook has exactly two sheets: `Songs` and `Search_Queries`.\n\n"
        f"- Source records: {metrics['source_records']}\n"
        f"- Songs rows created: {metrics['songs_records']}\n"
        "- Search_Queries rows created: 0; no queries or relevance labels were fabricated.\n"
        f"- Missing source URLs: {metrics['source_url_missing']}\n"
        f"- Standardised languages_present values: {metrics['languages_present_populated']}\n"
        f"- Blank dominant_language values pending verification: {metrics['dominant_language_blank']}\n"
        f"- Blank is_code_switched values pending lyric review: {metrics['is_code_switched_blank']}\n"
        f"- Blank language_sequence values pending lyric review: {metrics['language_sequence_blank']}\n\n"
        "## Mapping and retained data\n\n"
        "- `song_title` came from ORIN `Title`.\n"
        "- `artist` came from ORIN `Artist`.\n"
        "- `lyrics` preserves the exact ORIN `Lyrics` value; no translation replaced it.\n"
        "- `languages_present` was standardised from the original ORIN `Language` label using the committed mapping.\n"
        "- `tokens` and `clean_text` are retained outside the workbook in restricted experiment sidecars.\n\n"
        "## Review flags retained outside the main workbook\n\n"
        f"- Artist-title duplicate-candidate rows: {metrics['artist_title_duplicate_candidate_rows']}\n"
        f"- Exact cleaned-text duplicate-candidate rows: {metrics['exact_clean_text_duplicate_candidate_rows']}\n"
        f"- Repeated-source candidate rows: {metrics['repeated_source_candidate_rows']}\n"
        "\nNo record was deleted or merged because these are review flags, not final duplicate decisions.\n",
        encoding="utf-8",
    )


def build_orin_final_dataset(source_path: Path, mapping_path: Path, output_path: Path, backup_dir: Path, report_path: Path) -> dict[str, Any]:
    """Back up source, generate the workbook, and write its quality report."""
    source = pd.read_excel(source_path)
    if len(source) != 853:
        raise ValueError(f"Expected 853 ORIN records, found {len(source)}")
    backup_path, checksum = backup_source(source_path, backup_dir)
    songs = create_songs_frame(source, load_mapping(mapping_path))
    write_two_sheet_workbook(songs, output_path)
    metrics = build_quality_metrics(source, songs)
    write_quality_report(report_path, metrics, backup_path, checksum)
    return {"output_path": output_path, "backup_path": backup_path, "report_path": report_path, "metrics": metrics}


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the simplified two-sheet CoSMIR-NG dataset from the ORIN workbook.")
    parser.add_argument("--source", type=Path, required=True, help="Untouched ORIN source workbook.")
    parser.add_argument("--output", type=Path, required=True, help="New CoSMIR-NG workbook path; it must not already exist.")
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    result = build_orin_final_dataset(
        args.source, settings.project_root / "config" / "orin_language_mapping.json", args.output,
        settings.raw_dir / "backups", settings.project_root / "docs" / "orin_phase3_data_quality_report.md",
    )
    print(f"Workbook: {result['output_path']}")
    print(f"Source backup: {result['backup_path']}")
    print(f"Quality report: {result['report_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
