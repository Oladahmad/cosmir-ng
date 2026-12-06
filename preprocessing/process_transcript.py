"""Create a derived, auditable preprocessing record from an authorised import."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import ensure_project_directories, load_settings
from preprocessing.quality_validator import validate_cleaned_text
from preprocessing.text_cleaner import clean_text
from preprocessing.text_normalizer import NORMALIZATION_VERSION


def process_manifest(manifest_path: Path, processed_dir: Path) -> Path:
    """Write one immutable processed record from a raw import manifest."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Import manifest does not exist: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Import manifest is not valid JSON: {manifest_path}") from error
    import_id = manifest.get("import_id")
    original_text = manifest.get("original_lyrics")
    if not isinstance(import_id, str) or not import_id:
        raise ValueError("Import manifest has no import_id.")
    if not isinstance(original_text, str):
        raise ValueError("Import manifest has no original_lyrics text.")

    cleaned = clean_text(original_text)
    quality = validate_cleaned_text(cleaned.cleaned_text)
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_path = processed_dir / f"{import_id}_processed.json"
    if output_path.exists():
        raise FileExistsError(f"Processed record already exists and will not be overwritten: {output_path}")
    processed = {
        "processed_id": f"processed_{import_id}",
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "processing_version": NORMALIZATION_VERSION,
        "source_import_id": import_id,
        "video_id": manifest.get("video_id"),
        "source_type": manifest.get("source_type"),
        "rights_status": manifest.get("rights_status"),
        "caption_language": manifest.get("caption_language"),
        "original_text_sha256": hashlib.sha256(original_text.encode("utf-8")).hexdigest(),
        "cleaned_lyrics": cleaned.cleaned_text,
        "lyrics_length": len(cleaned.cleaned_text),
        "token_count": quality.token_count,
        "line_count": quality.line_count,
        "removed_nonlexical_cues": cleaned.removed_nonlexical_cues,
        "quality_report": quality.as_dict(),
    }
    output_path.write_text(json.dumps(processed, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a derived preprocessing record from an authorised transcript import.")
    parser.add_argument("--manifest", required=True, type=Path, help="Manifest JSON created by collection/transcript_importer.py.")
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    try:
        output = process_manifest(args.manifest, settings.processed_dir)
    except (FileNotFoundError, FileExistsError, ValueError) as error:
        parser.error(str(error))
    print(f"Processed record written to restricted storage: {output}")
    print("No lyric text was printed or exported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
