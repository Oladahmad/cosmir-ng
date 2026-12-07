# CoSMIR-NG

**Code-Switching-Aware Music Information Retrieval for Nigerian Multilingual Lyrics**

## Documentation

- [Architecture](docs/architecture.md)
- [Data dictionary](docs/data_dictionary.md)
- [Collection runbook: start to finish](docs/collection_runbook.md)
- [Reproducibility and research limits](docs/reproducibility.md)

## Current phase: SQLite dataset management and export

Phase 1 established environment-backed configuration, project-owned data
directories, operational logging and a test foundation. Phase 2 provides a
modular metadata-only discovery workflow. Phase 3 adds captions-first,
authorised local transcript imports and an OAuth-only official caption access
interface. Phase 4 produces auditable, derived cleaned text records without
modifying raw imports. Phase 5 adds review-required language and code-switch
annotations from processed text. Phase 6 adds incremental SQLite storage and
privacy-aware dataset exports.

This is the starter project for building a Nigerian multilingual song discovery and lyrics research dataset. The initial collection target is 500 songs across Yoruba, English, Nigerian Pidgin, Igbo, Hausa and other Nigerian languages.

## Stage 1: YouTube discovery

The discovery command searches YouTube for Nigerian music videos and collects
public metadata. By default it keeps candidates regardless of the caption flag,
then records `true`, `false`, or unknown caption availability after the video
details check. Use `--captions-only` only when you deliberately want YouTube's
caption-marked search filter.

**Important limitation:** this script does not download caption text. YouTube's official captions download endpoint is not a general public transcript service. It requires suitable authorisation for the video. A public video URL or API key alone does not grant permission to download its captions. Use caption text only where you have the required access and rights.

## Project structure

```text
CoSMIR-NG/
├── collection/
│   └── youtube_discovery.py
├── data/
│   ├── raw/
│   └── exports/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## 1. Requirements

- Python 3.10 or newer
- A Google account
- A Google Cloud project with YouTube Data API v3 enabled
- A YouTube Data API key

## 2. Create an API key

1. Open https://console.cloud.google.com/
2. Create or select a Google Cloud project.
3. Enable **YouTube Data API v3**.
4. Create an API key under **APIs & Services > Credentials**.
5. Restrict the key to YouTube Data API v3 where possible.
6. Keep the key private. Do not upload `.env` or share the key publicly.

## 3. Install the project

Open a terminal in the `CoSMIR-NG` folder.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace the placeholder with your API key:

```text
YOUTUBE_API_KEY=your_actual_api_key
```

## 4. Run the first collection script

Before collection, initialise the local data directories and validate local
configuration without calling YouTube:

```powershell
python main.py --check-config
```

The command exits with code 2 until a non-placeholder `YOUTUBE_API_KEY` is set
in a local `.env`; it never prints the key.

```powershell
python collection/youtube_discovery.py --target 500 --max-pages 2
```

For a small test first:

```powershell
python collection/youtube_discovery.py --target 30 --max-pages 1
```

Preview the configured discovery groups without using the API or requiring a
key:

```powershell
python collection/youtube_discovery.py --dry-run
```

The script saves timestamped CSV and Excel files inside `data/exports/`.

Run the test suite:

```powershell
pytest
```

The regression suite covers missing-caption handling, malformed timed
transcripts, duplicate flags, interrupted/resumed candidate imports,
mixed-language code-switch annotations, immutable human corrections, and
privacy-safe exports. It uses temporary fixtures only and never contacts
YouTube or prints stored lyrics.

## Phase 1 and 2 layout

- `config/settings.py` loads local configuration and creates only project-owned data directories.
- `config/logging_config.py` configures an operational log at `data/logs/cosmir_ng.log`.
- `config/search_queries.py` centralises discovery seeds. These labels are discovery aids, never verified language labels.
- `collection/youtube_api.py` is a bounded-retry wrapper for the official public metadata API only.
- `collection/metadata_extractor.py` builds schema-complete records without inventing unavailable fields.
- `collection/collection_manager.py` rotates discovery across language groups and preserves raw API provenance locally.
- `collection/candidate_exporter.py` produces timestamped CSV/XLSX candidate exports without overwriting prior runs.
- `preprocessing/duplicate_checker.py` flags possible title/channel duplicates for review; it never silently removes them.
- `tests/` covers settings, query seeds, metadata extraction, duplicate flagging and discovery ordering.

## 5. Import an authorised transcript

The project does not download public captions using an API key or scrape
transcripts. For creator-supplied, licensed, or otherwise authorised text,
import a UTF-8 TXT, SRT, VTT, or CSV file:

```powershell
python collection/transcript_importer.py --file C:\authorised\song.vtt --video-id VIDEO_ID --source-type human_provided_transcript --rights-status permission_confirmed --caption-language yo
```

The importer preserves the original file, timestamps where provided, SHA-256
fingerprint, source type, rights status and import time in git-ignored
`data/raw/transcript_imports/`. It does not print lyric text or publish it.

For creator-owned videos, `collection/caption_collector.py` provides official
caption-list and download helpers for an already-authorised OAuth client. A
YouTube API key alone cannot authorise these calls. HTTP 401/403 is recorded as
`access_restricted`; no fallback extraction is attempted.

## 6. Process an authorised import

Raw transcript imports remain unchanged in `data/raw/`. Create a separate,
git-ignored processed record only after import:

```powershell
python preprocessing/process_transcript.py --manifest data\raw\transcript_imports\IMPORT_ID\manifest.json
```

Processing uses Unicode NFC, retains Yoruba diacritics and local spellings,
removes only HTML-like caption markup, music symbols and standalone technical
cues such as `[Music]`. It preserves repeated lyric lines, stanza order,
punctuation and casing. The quality report flags empty or unusually short text
for review; it never deletes source records or silently merges duplicates.

## 7. Annotate language and code switching

Create a restricted, machine-assisted annotation from a processed record:

```powershell
python annotation/annotate_language.py --processed data\processed\IMPORT_ID_processed.json
```

The included `heuristic_lexicon_v1` baseline uses small, inspectable lexical
and Yoruba-diacritic evidence sets. It produces line-level and word-span
evidence for English (`eng`), Nigerian Pidgin (`pcm`), Yoruba (`yor`), Igbo
(`ibo`) and Hausa (`hau`), but defaults to `unknown` when evidence is weak. It
is not a substitute for validated FastText or transformer models, and every
output is marked `machine_generated_requires_human_review`.

A code switch is counted only when high-enough-confidence lyric-line labels
change; discovery metadata never contributes to this decision. Human review can
create an immutable corrected result with a JSON review file:

```powershell
python annotation/apply_language_review.py --annotation data\annotations\PROCESSED_ID_language.json --review review.json
```

## 8. Synchronise the local database

SQLite is local-only at `data/cosmir_ng.sqlite3` and is excluded from Git. Sync
records in dependency order: discovery candidates, authorised transcript
manifest, processed record, then language annotation. The operation is
incremental and preserves prior raw collection payloads and audit logs.

```powershell
python database/sync_database.py --candidate-csv data\exports\RUN_candidates.csv
python database/sync_database.py --transcript-manifest data\raw\transcript_imports\IMPORT_ID\manifest.json
python database/sync_database.py --processed-record data\processed\IMPORT_ID_processed.json
python database/sync_database.py --language-annotation data\annotations\PROCESSED_ID_language.json
```

Export the structured dataset:

```powershell
python database/export_manager.py
```

This produces CSV files, JSON, and an Excel workbook with **Song Metadata**,
**Lyrics Records**, **Language Annotations**, **Collection Logs**, and **Data
Quality Report** sheets. By default, lyric text is excluded. Use
`--include-text` only for an authorised restricted local export.

## 9. What the discovery script collects

- YouTube video ID (a database-backed internal `song_id` is added in the database phase)
- YouTube video ID and URL
- Video title and channel name
- Publication date and description
- Duration and view count, where returned
- Thumbnail URL
- Search query and discovery language group
- Caption availability as verified by `videos.list`; absent API values remain unknown rather than being treated as available
- Empty fields reserved for lyrics, caption language, language labels, code-switching annotations, verification and rights status
- JSON discovery provenance identifying every matched search route
- Conservative possible-duplicate flags for manual review

The discovery language group is only the search category used to find the video. It is **not** a verified language label for the song. Each candidate must be screened.

## 10. Suggested collection practice

- Run a 30-video pilot before attempting the full 500.
- Review the returned candidates and remove non-Nigerian or irrelevant videos.
- Check that captions are in the original language or clearly record when they are translations.
- Keep original caption text separate from translated captions.
- Record caption source, language, permission/rights status and verification status.
- Do not publish or redistribute full copyrighted lyrics unless you have permission or another valid legal basis.
- Keep a copy of the raw API output and a log of collection dates for reproducibility.

## 11. Next development stages

1. Candidate screening and duplicate resolution.
2. An authorised caption import workflow.
3. Lyrics normalisation that preserves Yoruba diacritics and local spellings.
4. Language identification and human-verified code-switch annotation.
5. Query and relevance benchmark creation.
6. Semantic retrieval models and evaluation.

## Official YouTube API references

- YouTube Data API overview: https://developers.google.com/youtube/data/getting-started
- Search list endpoint: https://developers.google.com/youtube/v3/docs/search/list
- Quota calculator: https://developers.google.com/youtube/data/determine_quota_cost
