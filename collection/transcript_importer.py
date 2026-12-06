"""Import authorised local transcript files while preserving their provenance.

No web scraping or platform-restriction bypass is performed here.  Input files
must be supplied by a rights holder or under the research team's documented
authorisation.  Imported files are copied only to git-ignored restricted raw
storage; this module never publishes their text.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from uuid import uuid4

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import ensure_project_directories, load_settings


SOURCE_TYPES = (
    "creator_provided_caption",
    "automatically_generated_caption",
    "human_provided_transcript",
    "machine_translated_caption",
    "ocr_extracted_text",
    "speech_recognition_transcript",
)
RIGHTS_STATUSES = ("permission_confirmed", "restricted_internal_research", "not_assessed")
_TIMESTAMP = re.compile(r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})$")


class TranscriptFormatError(ValueError):
    """Raised when a supplied transcript cannot be parsed reliably."""


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    """A text span with optional millisecond timestamps."""

    text: str
    start_ms: int | None = None
    end_ms: int | None = None


@dataclass(frozen=True, slots=True)
class ParsedTranscript:
    """Parsed, original-language text and its source format."""

    source_format: str
    original_text: str
    segments: tuple[TranscriptSegment, ...]

    @property
    def line_count(self) -> int:
        return len([line for line in self.original_text.splitlines() if line.strip()])

    @property
    def token_count(self) -> int:
        return len(re.findall(r"\S+", self.original_text, flags=re.UNICODE))


def _timestamp_to_ms(value: str) -> int:
    match = _TIMESTAMP.fullmatch(value.strip())
    if not match:
        raise TranscriptFormatError(f"Invalid timestamp: {value!r}")
    hours, minutes, seconds, milliseconds = match.groups()
    return ((int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)) * 1000) + int(milliseconds)


def _text_from_segments(segments: Iterable[TranscriptSegment]) -> str:
    return "\n".join(segment.text for segment in segments if segment.text.strip())


def parse_txt(text: str) -> ParsedTranscript:
    """Keep plain-text transcript content untouched except for a BOM marker."""
    original = text.removeprefix("\ufeff")
    segments = tuple(TranscriptSegment(line) for line in original.splitlines() if line.strip())
    if not segments:
        raise TranscriptFormatError("TXT transcript has no non-empty text lines.")
    return ParsedTranscript("txt", original, segments)


def _parse_timed_blocks(text: str, source_format: str) -> ParsedTranscript:
    normalised = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if source_format == "vtt":
        lines = normalised.split("\n")
        if not lines or not lines[0].strip().startswith("WEBVTT"):
            raise TranscriptFormatError("VTT transcript must begin with WEBVTT.")
        normalised = "\n".join(lines[1:])
    segments: list[TranscriptSegment] = []
    for block in re.split(r"\n{2,}", normalised.strip()):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines or lines[0].startswith("NOTE") or lines[0].startswith("STYLE") or lines[0].startswith("REGION"):
            continue
        timing_index = 1 if "-->" not in lines[0] and len(lines) > 1 else 0
        if timing_index >= len(lines) or "-->" not in lines[timing_index]:
            raise TranscriptFormatError(f"Missing timestamp range in {source_format.upper()} block: {block[:80]!r}")
        start, end = (part.strip().split()[0] for part in lines[timing_index].split("-->", maxsplit=1))
        caption_text = "\n".join(lines[timing_index + 1:]).strip()
        if not caption_text:
            raise TranscriptFormatError(f"Empty caption text in {source_format.upper()} block.")
        start_ms, end_ms = _timestamp_to_ms(start), _timestamp_to_ms(end)
        if end_ms < start_ms:
            raise TranscriptFormatError("Caption end timestamp precedes its start timestamp.")
        segments.append(TranscriptSegment(caption_text, start_ms, end_ms))
    if not segments:
        raise TranscriptFormatError(f"{source_format.upper()} transcript contains no caption blocks.")
    return ParsedTranscript(source_format, _text_from_segments(segments), tuple(segments))


def parse_srt(text: str) -> ParsedTranscript:
    """Parse standard SubRip blocks while retaining caption text and timestamps."""
    return _parse_timed_blocks(text, "srt")


def parse_vtt(text: str) -> ParsedTranscript:
    """Parse WebVTT blocks while retaining caption text and timestamps."""
    return _parse_timed_blocks(text, "vtt")


def _read_csv_time(row: dict[str, str], names: tuple[str, ...]) -> int | None:
    for name in names:
        value = (row.get(name) or "").strip()
        if value:
            if name.endswith("_ms"):
                try:
                    return int(value)
                except ValueError as error:
                    raise TranscriptFormatError(f"Invalid integer milliseconds in CSV column {name!r}.") from error
            if re.fullmatch(r"\d+(?:\.\d+)?", value):
                return round(float(value) * 1000)
            return _timestamp_to_ms(value)
    return None


def parse_csv(text: str) -> ParsedTranscript:
    """Parse CSV with a text/transcript/lyrics column and optional timestamp columns."""
    reader = csv.DictReader(text.removeprefix("\ufeff").splitlines())
    if not reader.fieldnames:
        raise TranscriptFormatError("CSV transcript must include a header row.")
    fields = {field.casefold().strip(): field for field in reader.fieldnames}
    text_key = next((fields[name] for name in ("text", "transcript", "caption_text", "lyrics") if name in fields), None)
    if not text_key:
        raise TranscriptFormatError("CSV transcript requires one of: text, transcript, caption_text, lyrics.")
    segments: list[TranscriptSegment] = []
    for number, raw_row in enumerate(reader, start=2):
        row = {key.casefold().strip(): (value or "") for key, value in raw_row.items() if key is not None}
        caption_text = row.get(text_key.casefold().strip(), "").strip()
        if not caption_text:
            raise TranscriptFormatError(f"CSV row {number} has no transcript text.")
        start_ms = _read_csv_time(row, ("start_ms", "start_time", "start"))
        end_ms = _read_csv_time(row, ("end_ms", "end_time", "end"))
        if start_ms is not None and end_ms is not None and end_ms < start_ms:
            raise TranscriptFormatError(f"CSV row {number} ends before it starts.")
        segments.append(TranscriptSegment(caption_text, start_ms, end_ms))
    if not segments:
        raise TranscriptFormatError("CSV transcript has no data rows.")
    return ParsedTranscript("csv", _text_from_segments(segments), tuple(segments))


def parse_transcript_text(text: str, source_format: str) -> ParsedTranscript:
    """Parse a supported local transcript format."""
    parsers = {"txt": parse_txt, "srt": parse_srt, "vtt": parse_vtt, "csv": parse_csv}
    try:
        return parsers[source_format.casefold()](text)
    except KeyError as error:
        raise TranscriptFormatError("Supported formats are TXT, SRT, VTT and CSV.") from error


def import_authorised_transcript(
    source_path: Path,
    raw_dir: Path,
    video_id: str,
    source_type: str,
    rights_status: str,
    caption_language: str | None = None,
    source_url: str | None = None,
) -> Path:
    """Copy an authorised source file and write a provenance manifest in restricted storage."""
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Unsupported source type: {source_type}")
    if rights_status not in RIGHTS_STATUSES:
        raise ValueError(f"Unsupported rights status: {rights_status}")
    if not source_path.is_file():
        raise FileNotFoundError(f"Transcript file does not exist: {source_path}")
    source_format = source_path.suffix.lower().lstrip(".")
    raw_bytes = source_path.read_bytes()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise TranscriptFormatError("Transcript must be UTF-8 encoded.") from error
    parsed = parse_transcript_text(raw_text, source_format)
    import_id = f"transcript_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}"
    destination = raw_dir / "transcript_imports" / import_id
    destination.mkdir(parents=True, exist_ok=False)
    copied_source = destination / f"source.{source_format}"
    shutil.copy2(source_path, copied_source)
    manifest = {
        "import_id": import_id,
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "video_id": video_id,
        "source_type": source_type,
        "rights_status": rights_status,
        "caption_language": caption_language,
        "source_url": source_url,
        "transcript_access_status": "authorised_imported",
        "source_file": copied_source.name,
        "source_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "source_format": parsed.source_format,
        "original_lyrics": parsed.original_text,
        "lyrics_length": len(parsed.original_text),
        "token_count": parsed.token_count,
        "line_count": parsed.line_count,
        "segments": [asdict(segment) for segment in parsed.segments],
    }
    manifest_path = destination / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Import an authorised local transcript into restricted CoSMIR-NG storage.")
    parser.add_argument("--file", type=Path, required=True, help="Authorised UTF-8 TXT, SRT, VTT or CSV file.")
    parser.add_argument("--video-id", required=True, help="YouTube video ID to which this transcript belongs.")
    parser.add_argument("--source-type", choices=SOURCE_TYPES, required=True)
    parser.add_argument("--rights-status", choices=RIGHTS_STATUSES, required=True)
    parser.add_argument("--caption-language", help="BCP-47 language tag when known; leave empty when unknown.")
    parser.add_argument("--source-url", help="Source URL or internal provenance reference when available.")
    args = parser.parse_args()
    settings = load_settings()
    ensure_project_directories(settings)
    try:
        manifest = import_authorised_transcript(
            args.file, settings.raw_dir, args.video_id, args.source_type, args.rights_status,
            args.caption_language, args.source_url,
        )
    except (FileNotFoundError, TranscriptFormatError, ValueError) as error:
        parser.error(str(error))
    print(f"Authorised transcript imported to restricted storage: {manifest}")
    print("The transcript text was not printed or exported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
