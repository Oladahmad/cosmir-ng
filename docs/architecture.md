# CoSMIR-NG architecture

CoSMIR-NG is a local, traceable research-data pipeline for Nigerian music
metadata and authorised lyric/transcript text. It does not scrape public
captions or download media.

```text
Official YouTube Data API
        |
        v
Discovery candidates + raw public API responses
        |
        v
Human relevance / rights screening
        |
        +--> caption unavailable or access restricted: retain status only
        |
        v
Authorised TXT/SRT/VTT/CSV transcript import
        |
        v
Raw import manifest (restricted local storage)
        |
        v
Conservative processing -> language/code-switch annotation -> human review
        |
        v
SQLite dataset -> privacy-aware CSV / Excel / JSON exports
```

## Components

| Area | Responsibility | Key constraint |
| --- | --- | --- |
| `config/` | Local paths, environment validation, search seeds and logging. | Never commits `.env` secrets. |
| `collection/` | Official metadata discovery, authorised caption helpers and local transcript import. | API keys cannot download captions. |
| `preprocessing/` | Unicode-preserving cleanup, quality checks and duplicate-review aids. | Raw imports are never overwritten. |
| `annotation/` | Machine-assisted line/word evidence and immutable human corrections. | Baseline labels require review. |
| `database/` | Incremental SQLite storage, audit logs and exports. | Lyrics are redacted from exports by default. |
| `tests/` | Unit, integration and resilience tests. | Uses temporary fixtures only. |

## Data boundaries

- Git-tracked code and documentation contain no collected lyrics or credentials.
- `data/raw/`, `data/processed/`, `data/annotations/`, `data/exports/`, and
  `data/cosmir_ng.sqlite3` are local and ignored by Git.
- `data/raw/` holds authorised source copies and raw public API responses.
- `data/processed/` holds derived cleaned text. It references the raw import
  with an ID and SHA-256 fingerprint.
- `data/annotations/` holds restricted machine and human-review annotations.
- The SQLite database links each layer using stable IDs and retains audit logs.

## Status meanings

`caption_available` describes YouTube's metadata flag only. It does not mean
the research team can download or use the caption text.

`transcript_access_status` records the actual collection outcome:

- `not_assessed`: no acquisition decision yet.
- `caption_unavailable`: no caption track was indicated or found.
- `access_restricted`: the official authorised endpoint denied access.
- `authorised_imported`: an approved local text source was imported.

No status authorises a text source by itself. Keep a rights decision in
`rights_status` and its accompanying internal documentation.
