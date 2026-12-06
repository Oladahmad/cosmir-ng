# CoSMIR-NG

**Code-Switching-Aware Music Information Retrieval for Nigerian Multilingual Lyrics**

## Current phase: foundation and YouTube discovery

Phase 1 establishes environment-backed configuration, project-owned data
directories, operational logging and a test foundation. The existing discovery
script remains available while the collection workflow is modularised in Phase
2.

This is the starter project for building a Nigerian multilingual song discovery and lyrics research dataset. The initial collection target is 500 songs across Yoruba, English, Nigerian Pidgin, Igbo, Hausa and other Nigerian languages.

## Stage 1: YouTube discovery

The first script searches YouTube for Nigerian music videos and collects public metadata. It filters discovery results to videos that YouTube marks as having captions, then records metadata and a caption-availability field in CSV and Excel files.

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

The script saves timestamped CSV and Excel files inside `data/exports/`.

Run the Phase 1 tests:

```powershell
pytest
```

## Phase 1 layout

- `config/settings.py` loads local configuration and creates only project-owned data directories.
- `config/logging_config.py` configures an operational log at `data/logs/cosmir_ng.log`.
- `config/search_queries.py` centralises discovery seeds. These labels are discovery aids, never verified language labels.
- `tests/` covers configuration and seed-query invariants.

## 5. What the first script collects

- Internal song ID
- YouTube video ID and URL
- Video title and channel name
- Publication date and description
- Duration and view count, where returned
- Thumbnail URL
- Search query and discovery language group
- Caption availability flag
- Empty fields reserved for lyrics, caption language, language labels, code-switching annotations, verification and rights status

The discovery language group is only the search category used to find the video. It is **not** a verified language label for the song. Each candidate must be screened.

## 6. Suggested collection practice

- Run a 30-video pilot before attempting the full 500.
- Review the returned candidates and remove non-Nigerian or irrelevant videos.
- Check that captions are in the original language or clearly record when they are translations.
- Keep original caption text separate from translated captions.
- Record caption source, language, permission/rights status and verification status.
- Do not publish or redistribute full copyrighted lyrics unless you have permission or another valid legal basis.
- Keep a copy of the raw API output and a log of collection dates for reproducibility.

## 7. Next development stages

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
