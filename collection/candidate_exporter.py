"""Export discovery candidates without overwriting earlier collection runs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from collection.metadata_extractor import CANDIDATE_COLUMNS


def export_candidates(records: list[dict[str, Any]], output_dir: Path, run_id: str) -> tuple[Path, Path]:
    """Write CSV and Excel candidate exports for one immutable discovery run."""
    output_dir.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(records, columns=CANDIDATE_COLUMNS)
    if "discovery_provenance" in frame:
        frame["discovery_provenance"] = frame["discovery_provenance"].map(
            lambda value: json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
        )
    csv_path = output_dir / f"{run_id}_candidates.csv"
    excel_path = output_dir / f"{run_id}_candidates.xlsx"
    frame.to_csv(csv_path, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Song_Candidates", index=False)
        worksheet = writer.sheets["Song_Candidates"]
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for cells in worksheet.columns:
            sample_width = max((len(str(cell.value or "")) for cell in cells[:100]), default=10)
            worksheet.column_dimensions[cells[0].column_letter].width = min(max(sample_width + 2, 12), 45)
    return csv_path, excel_path
