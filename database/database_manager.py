"""SQLite storage with immutable source/processing records and audit logs."""

from __future__ import annotations

import csv
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from database.models import SCHEMA_VERSION


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _nullable_bool(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    return 1 if str(value).casefold() in {"true", "1", "yes"} else 0


class DatabaseManager:
    """Own a local CoSMIR-NG SQLite database and its transactional operations."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create schema idempotently; migration versions are recorded locally."""
        with self.connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS schema_metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS songs (
                    song_id TEXT PRIMARY KEY, video_id TEXT NOT NULL UNIQUE,
                    song_title TEXT, artist TEXT, album TEXT, release_year TEXT, genre TEXT, subgenre TEXT,
                    duration TEXT, duration_seconds INTEGER, video_url TEXT, channel_name TEXT,
                    thumbnail_url TEXT, published_at TEXT, description TEXT, view_count TEXT,
                    first_collected_at TEXT NOT NULL, last_collected_at TEXT NOT NULL,
                    search_query TEXT, discovery_language_group TEXT, caption_available INTEGER,
                    caption_source TEXT, caption_language TEXT, transcript_access_status TEXT,
                    source_url TEXT, rights_status TEXT, verification_status TEXT
                );
                CREATE TABLE IF NOT EXISTS raw_collection_records (
                    record_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, video_id TEXT,
                    captured_at TEXT NOT NULL, source_kind TEXT NOT NULL, payload_json TEXT NOT NULL,
                    FOREIGN KEY(video_id) REFERENCES songs(video_id)
                );
                CREATE TABLE IF NOT EXISTS transcripts (
                    transcript_id TEXT PRIMARY KEY, song_id TEXT NOT NULL, video_id TEXT NOT NULL,
                    source_type TEXT NOT NULL, rights_status TEXT NOT NULL, caption_language TEXT,
                    source_url TEXT, source_format TEXT NOT NULL, source_sha256 TEXT NOT NULL,
                    transcript_access_status TEXT NOT NULL, source_file TEXT, imported_at TEXT NOT NULL,
                    lyrics_length INTEGER, token_count INTEGER, line_count INTEGER, original_lyrics TEXT NOT NULL,
                    UNIQUE(video_id, source_sha256), FOREIGN KEY(song_id) REFERENCES songs(song_id)
                );
                CREATE TABLE IF NOT EXISTS processed_records (
                    processed_id TEXT PRIMARY KEY, transcript_id TEXT NOT NULL, song_id TEXT NOT NULL,
                    video_id TEXT NOT NULL, processing_version TEXT NOT NULL, processed_at TEXT NOT NULL,
                    original_text_sha256 TEXT NOT NULL, lyrics_length INTEGER, token_count INTEGER, line_count INTEGER,
                    removed_nonlexical_cues INTEGER NOT NULL, quality_status TEXT NOT NULL, quality_flags TEXT NOT NULL,
                    cleaned_lyrics TEXT NOT NULL, UNIQUE(transcript_id, processing_version),
                    FOREIGN KEY(transcript_id) REFERENCES transcripts(transcript_id),
                    FOREIGN KEY(song_id) REFERENCES songs(song_id)
                );
                CREATE TABLE IF NOT EXISTS language_annotations (
                    annotation_id TEXT PRIMARY KEY, processed_id TEXT NOT NULL, song_id TEXT NOT NULL,
                    video_id TEXT NOT NULL, created_at TEXT NOT NULL, method TEXT NOT NULL, review_status TEXT NOT NULL,
                    annotation_confidence REAL, dominant_language TEXT, languages_present TEXT NOT NULL,
                    language_count INTEGER NOT NULL, is_code_switched INTEGER NOT NULL, switch_count INTEGER NOT NULL,
                    language_sequence TEXT NOT NULL, line_annotations TEXT NOT NULL,
                    FOREIGN KEY(processed_id) REFERENCES processed_records(processed_id),
                    FOREIGN KEY(song_id) REFERENCES songs(song_id)
                );
                CREATE TABLE IF NOT EXISTS collection_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL, level TEXT NOT NULL,
                    event_type TEXT NOT NULL, run_id TEXT, video_id TEXT, message TEXT NOT NULL, details_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_transcripts_song ON transcripts(song_id);
                CREATE INDEX IF NOT EXISTS idx_processed_song ON processed_records(song_id);
                CREATE INDEX IF NOT EXISTS idx_annotations_song ON language_annotations(song_id);
            """)
            conn.execute("INSERT OR REPLACE INTO schema_metadata(key, value) VALUES('schema_version', ?)", (SCHEMA_VERSION,))

    def log_event(self, level: str, event_type: str, message: str, run_id: str | None = None, video_id: str | None = None, details: dict[str, Any] | None = None) -> None:
        self.initialize()
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO collection_logs(occurred_at, level, event_type, run_id, video_id, message, details_json) VALUES(?,?,?,?,?,?,?)",
                (utc_now(), level, event_type, run_id, video_id, message, json.dumps(details, ensure_ascii=False) if details else None),
            )

    def _ensure_song(self, conn: sqlite3.Connection, video_id: str, collected_at: str | None = None) -> str:
        existing = conn.execute("SELECT song_id FROM songs WHERE video_id = ?", (video_id,)).fetchone()
        if existing:
            return str(existing["song_id"])
        song_id = f"CSMIR-{uuid4().hex[:12].upper()}"
        now = collected_at or utc_now()
        conn.execute(
            "INSERT INTO songs(song_id, video_id, first_collected_at, last_collected_at, transcript_access_status, rights_status, verification_status) VALUES(?,?,?,?,?,?,?)",
            (song_id, video_id, now, now, "not_assessed", "not_assessed", "pending_manual_screening"),
        )
        return song_id

    def upsert_candidate(self, candidate: dict[str, Any], run_id: str | None = None) -> str:
        """Incrementally upsert public metadata by unique video ID and retain raw payload."""
        self.initialize()
        video_id = str(candidate.get("video_id") or "").strip()
        if not video_id:
            raise ValueError("Candidate has no video_id.")
        collected_at = str(candidate.get("collection_date") or utc_now())
        with self.connection() as conn:
            song_id = self._ensure_song(conn, video_id, collected_at)
            fields = (
                "song_title", "artist", "album", "release_year", "genre", "subgenre", "duration", "duration_seconds",
                "video_url", "channel_name", "thumbnail_url", "published_at", "description", "view_count", "search_query",
                "discovery_language_group", "caption_source", "caption_language", "transcript_access_status", "source_url",
                "rights_status", "verification_status",
            )
            assignments = ", ".join(f"{field} = COALESCE(?, {field})" for field in fields)
            values = [candidate.get(field) for field in fields]
            conn.execute(
                f"UPDATE songs SET {assignments}, caption_available = COALESCE(?, caption_available), last_collected_at = ? WHERE song_id = ?",
                (*values, _nullable_bool(candidate.get("caption_available")), collected_at, song_id),
            )
            conn.execute(
                "INSERT INTO raw_collection_records(run_id, video_id, captured_at, source_kind, payload_json) VALUES(?,?,?,?,?)",
                (run_id, video_id, collected_at, "youtube_candidate", json.dumps(candidate, ensure_ascii=False)),
            )
        self.log_event("INFO", "candidate_upserted", "Candidate metadata stored", run_id, video_id, {"song_id": song_id})
        return song_id

    def import_candidate_csv(self, csv_path: Path, run_id: str | None = None) -> int:
        """Import a discovery export incrementally; malformed rows are logged and skipped."""
        if not csv_path.is_file():
            raise FileNotFoundError(f"Candidate CSV does not exist: {csv_path}")
        count = 0
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row_number, row in enumerate(csv.DictReader(handle), start=2):
                try:
                    self.upsert_candidate(row, run_id)
                    count += 1
                except (ValueError, sqlite3.Error) as error:
                    self.log_event("ERROR", "candidate_import_failed", str(error), run_id, row.get("video_id"), {"row": row_number})
        return count

    def sync_transcript_manifest(self, manifest_path: Path) -> str:
        """Store an immutable authorised transcript manifest and its original text."""
        manifest = _read_json(manifest_path)
        transcript_id, video_id = manifest.get("import_id"), manifest.get("video_id")
        if not isinstance(transcript_id, str) or not isinstance(video_id, str):
            raise ValueError("Transcript manifest requires import_id and video_id.")
        if not isinstance(manifest.get("original_lyrics"), str):
            raise ValueError("Transcript manifest has no original_lyrics.")
        self.initialize()
        with self.connection() as conn:
            song_id = self._ensure_song(conn, video_id, manifest.get("imported_at"))
            existing = conn.execute("SELECT transcript_id, source_sha256 FROM transcripts WHERE transcript_id = ?", (transcript_id,)).fetchone()
            if existing:
                if existing["source_sha256"] != manifest.get("source_sha256"):
                    raise ValueError("Transcript ID already exists with a different source fingerprint.")
                return str(existing["transcript_id"])
            conn.execute("""INSERT INTO transcripts(transcript_id,song_id,video_id,source_type,rights_status,caption_language,source_url,source_format,source_sha256,transcript_access_status,source_file,imported_at,lyrics_length,token_count,line_count,original_lyrics)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                transcript_id, song_id, video_id, manifest.get("source_type"), manifest.get("rights_status"), manifest.get("caption_language"),
                manifest.get("source_url"), manifest.get("source_format"), manifest.get("source_sha256"), manifest.get("transcript_access_status"),
                manifest.get("source_file"), manifest.get("imported_at"), manifest.get("lyrics_length"), manifest.get("token_count"), manifest.get("line_count"), manifest["original_lyrics"],
            ))
        self.log_event("INFO", "transcript_synced", "Authorised transcript stored", video_id=video_id, details={"transcript_id": transcript_id})
        return transcript_id

    def sync_processed_record(self, processed_path: Path) -> str:
        """Store a derived processed record after its source transcript exists."""
        record = _read_json(processed_path)
        processed_id, source_import_id, video_id = record.get("processed_id"), record.get("source_import_id"), record.get("video_id")
        if not all(isinstance(value, str) and value for value in (processed_id, source_import_id, video_id)):
            raise ValueError("Processed record requires processed_id, source_import_id and video_id.")
        self.initialize()
        with self.connection() as conn:
            transcript = conn.execute("SELECT transcript_id, song_id FROM transcripts WHERE transcript_id = ?", (source_import_id,)).fetchone()
            if not transcript:
                raise ValueError("Source transcript must be synced before its processed record.")
            existing = conn.execute("SELECT processed_id FROM processed_records WHERE processed_id = ?", (processed_id,)).fetchone()
            if existing:
                return str(existing["processed_id"])
            quality = record.get("quality_report", {})
            conn.execute("""INSERT INTO processed_records(processed_id,transcript_id,song_id,video_id,processing_version,processed_at,original_text_sha256,lyrics_length,token_count,line_count,removed_nonlexical_cues,quality_status,quality_flags,cleaned_lyrics)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                processed_id, transcript["transcript_id"], transcript["song_id"], video_id, record.get("processing_version"), record.get("processed_at"),
                record.get("original_text_sha256"), record.get("lyrics_length"), record.get("token_count"), record.get("line_count"), record.get("removed_nonlexical_cues"),
                quality.get("status", "needs_review"), json.dumps(quality.get("flags", [])), record.get("cleaned_lyrics"),
            ))
        self.log_event("INFO", "processed_record_synced", "Processed transcript stored", video_id=video_id, details={"processed_id": processed_id})
        return processed_id

    def sync_language_annotation(self, annotation_path: Path) -> str:
        """Store a machine or human-reviewed language annotation without overwriting it."""
        annotation = _read_json(annotation_path)
        annotation_id, processed_id, video_id = annotation.get("annotation_id"), annotation.get("processed_id"), annotation.get("video_id")
        if not all(isinstance(value, str) and value for value in (annotation_id, processed_id, video_id)):
            raise ValueError("Language annotation requires annotation_id, processed_id and video_id.")
        self.initialize()
        with self.connection() as conn:
            processed = conn.execute("SELECT processed_id, song_id FROM processed_records WHERE processed_id = ?", (processed_id,)).fetchone()
            if not processed:
                raise ValueError("Processed record must be synced before its language annotation.")
            existing = conn.execute("SELECT annotation_id FROM language_annotations WHERE annotation_id = ?", (annotation_id,)).fetchone()
            if existing:
                return str(existing["annotation_id"])
            conn.execute("""INSERT INTO language_annotations(annotation_id,processed_id,song_id,video_id,created_at,method,review_status,annotation_confidence,dominant_language,languages_present,language_count,is_code_switched,switch_count,language_sequence,line_annotations)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                annotation_id, processed["processed_id"], processed["song_id"], video_id, annotation.get("created_at"),
                annotation.get("language_identification_method", "human_review"), annotation.get("review_status"), annotation.get("annotation_confidence"),
                annotation.get("dominant_language"), json.dumps(annotation.get("languages_present", [])), annotation.get("language_count", 0),
                int(bool(annotation.get("is_code_switched"))), annotation.get("switch_count", 0),
                json.dumps(annotation.get("language_sequence", []), ensure_ascii=False), json.dumps(annotation.get("line_annotations", []), ensure_ascii=False),
            ))
        self.log_event("INFO", "language_annotation_synced", "Language annotation stored", video_id=video_id, details={"annotation_id": annotation_id})
        return annotation_id

    def fetch_rows(self, table: str) -> list[dict[str, Any]]:
        allowed = {"songs", "transcripts", "processed_records", "language_annotations", "collection_logs"}
        if table not in allowed:
            raise ValueError(f"Unsupported table: {table}")
        self.initialize()
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]

    def quality_report(self) -> list[dict[str, object]]:
        """Return export-friendly metrics without inferring research findings."""
        self.initialize()
        with self.connection() as conn:
            queries = {
                "songs_total": "SELECT COUNT(*) FROM songs",
                "captions_available": "SELECT COUNT(*) FROM songs WHERE caption_available = 1",
                "captions_unavailable": "SELECT COUNT(*) FROM songs WHERE caption_available = 0",
                "captions_unknown": "SELECT COUNT(*) FROM songs WHERE caption_available IS NULL",
                "authorised_transcripts": "SELECT COUNT(*) FROM transcripts",
                "processed_records": "SELECT COUNT(*) FROM processed_records",
                "language_annotations": "SELECT COUNT(*) FROM language_annotations",
                "human_reviewed_annotations": "SELECT COUNT(*) FROM language_annotations WHERE review_status = 'human_reviewed'",
                "quality_needs_review": "SELECT COUNT(*) FROM processed_records WHERE quality_status = 'needs_review'",
            }
            return [{"metric": name, "value": conn.execute(query).fetchone()[0]} for name, query in queries.items()]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"JSON record does not exist: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON record: {path}") from error
    if not isinstance(value, dict):
        raise ValueError(f"JSON record must be an object: {path}")
    return value
