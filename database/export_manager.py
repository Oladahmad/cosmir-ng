"""Privacy-aware CSV, Excel and JSON exports from the local SQLite database."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import ensure_project_directories, load_settings
from database.database_manager import DatabaseManager


TEXT_FIELDS = {"original_lyrics", "cleaned_lyrics", "line_annotations"}


def _redact_text(rows: list[dict[str, Any]], include_text: bool) -> list[dict[str, Any]]:
    """Return export copies, excluding restricted lyric text unless requested."""
    exported: list[dict[str, Any]] = []
    for row in rows:
        copy = dict(row)
        if not include_text:
            for field in TEXT_FIELDS:
                if field in copy:
                    copy[field] = None
        exported.append(copy)
    return exported


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    headers = _headers(rows)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _write_sheet(workbook: Workbook, title: str, rows: list[dict[str, Any]]) -> None:
    sheet = workbook.create_sheet(title)
    headers = _headers(rows)
    if not headers:
        sheet.append(["No records"])
        return
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header) for header in headers])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column_cells in sheet.columns:
        width = max((len(str(cell.value or "")) for cell in column_cells[:100]), default=10)
        sheet.column_dimensions[column_cells[0].column_letter].width = min(max(width + 2, 12), 45)


def _headers(rows: list[dict[str, Any]]) -> list[str]:
    """Keep every field when related record types share an export sheet."""
    return list(dict.fromkeys(field for row in rows for field in row))


def export_database(manager: DatabaseManager, output_dir: Path, include_text: bool = False) -> dict[str, Path]:
    """Export all required datasets; full lyric text is opt-in and stays local."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tables = {
        "Song Metadata": manager.fetch_rows("songs"),
        "Lyrics Records": _redact_text(manager.fetch_rows("transcripts") + manager.fetch_rows("processed_records"), include_text),
        "Language Annotations": _redact_text(manager.fetch_rows("language_annotations"), include_text),
        "Collection Logs": manager.fetch_rows("collection_logs"),
        "Data Quality Report": manager.quality_report(),
    }
    outputs: dict[str, Path] = {}
    for sheet_name, rows in tables.items():
        csv_path = output_dir / f"{stamp}_{sheet_name.lower().replace(' ', '_')}.csv"
        _write_csv(csv_path, rows)
        outputs[f"csv_{sheet_name}"] = csv_path
    json_path = output_dir / f"{stamp}_dataset.json"
    json_path.write_text(json.dumps(tables, ensure_ascii=False, indent=2), encoding="utf-8")
    outputs["json"] = json_path
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_name, rows in tables.items():
        _write_sheet(workbook, sheet_name, rows)
    excel_path = output_dir / f"{stamp}_dataset.xlsx"
    workbook.save(excel_path)
    outputs["excel"] = excel_path
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Export CoSMIR-NG SQLite records to CSV, Excel and JSON.")
    parser.add_argument("--include-text", action="store_true", help="Include restricted original/cleaned lyric text in local exports.")
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    manager = DatabaseManager(settings.database_path)
    manager.initialize()
    paths = export_database(manager, settings.exports_dir, args.include_text)
    print(f"Excel export: {paths['excel']}")
    print(f"JSON export: {paths['json']}")
    print("Lyric text included." if args.include_text else "Lyric text excluded (default privacy mode).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
