# CoSMIR-NG data dictionary

The database and exports use `null`/blank values for unavailable information;
they do not invent artist, language, rights or lyric information.

## Song metadata

| Field | Meaning |
| --- | --- |
| `song_id` | Stable local identifier assigned by SQLite (`CSMIR-...`). |
| `video_id` | Unique YouTube video identifier; duplicate prevention key. |
| `song_title`, `artist`, `album`, `release_year`, `genre`, `subgenre` | Song-identification fields. `artist` is not inferred from a channel. |
| `channel_name`, `video_url`, `thumbnail_url`, `published_at`, `description`, `view_count`, `duration` | Public video metadata. |
| `search_query`, `discovery_language_group` | Discovery provenance only, never verified language labels. |
| `caption_available` | `true`, `false`, or unknown from video metadata. |
| `caption_source`, `caption_language`, `transcript_access_status` | Text acquisition provenance and status. |
| `source_url`, `rights_status`, `verification_status` | Source traceability and manual screening outcome. |

## Transcript records

| Field | Meaning |
| --- | --- |
| `transcript_id` | ID of the immutable authorised import manifest. |
| `source_type` | One of creator caption, automatic caption, human transcript, machine translation, OCR, or ASR. |
| `source_sha256` | Fingerprint of the imported original file. |
| `source_format` | `txt`, `srt`, `vtt`, or `csv`. |
| `original_lyrics` | Restricted original-language text; never public by default. |
| `lyrics_length`, `token_count`, `line_count` | Transparent text-volume statistics. |

## Processed and annotation records

| Field | Meaning |
| --- | --- |
| `processing_version`, `original_text_sha256` | Processing traceability. |
| `cleaned_lyrics` | Restricted derived text; raw text remains unchanged. |
| `quality_status`, `quality_flags` | Review aids, not research findings. |
| `dominant_language`, `languages_present`, `language_count` | Annotation outputs, pending or reflecting review. |
| `is_code_switched`, `language_sequence`, `switch_count` | Observed lyric-text transitions, not metadata labels. |
| `language_identification_method`, `annotation_confidence`, `review_status` | Method provenance, machine confidence, and review state. |

## Privacy rule

The default database export removes `original_lyrics`, `cleaned_lyrics`, and
detailed line annotations. Use `--include-text` only for an authorised local
research export; do not treat it as permission to redistribute copyrighted text.
