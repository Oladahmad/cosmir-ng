# CoSMIR-NG collection runbook: start to finish

This runbook is the recommended workflow for a controlled pilot and then an
incremental 500-song research dataset. It separates automated steps from the
human/legal decisions that software cannot make.

## Before the first run

1. Clone the repository and enter the `CoSMIR-NG` directory.
2. Create and activate a Python 3.10+ virtual environment.

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Create `.env` from the safe template. Keep `.env` private and never commit it.

   ```powershell
   Copy-Item .env.example .env
   ```

4. In `.env`, set only your restricted YouTube Data API v3 key.

   ```text
   YOUTUBE_API_KEY=your_actual_key
   YOUTUBE_REGION_CODE=NG
   COSMIR_LOG_LEVEL=INFO
   ```

5. Verify local configuration. This does not call YouTube.

   ```powershell
   python main.py --check-config
   ```

6. Preview configured discovery groups without using quota.

   ```powershell
   python collection/youtube_discovery.py --dry-run
   ```

## Pilot discovery: begin with 30 candidates

Start small so search quality, quota use and manual screening are understood.

```powershell
python collection/youtube_discovery.py --target 30 --max-pages 1 --captions-only
```

The collector reserves an initial share of the target across the selected
discovery groups. These groups improve discovery coverage only; they do not
verify the language of returned songs.

Use `--captions-only` for a captions-first pilot. Omitting it is also valid if
you want to record caption-unavailable candidates for coverage analysis. The
command writes:

- a candidate CSV and Excel workbook in `data/exports/`;
- a raw public-API response JSON file in `data/raw/` (unless `--no-save-raw`);
- an operational log in `data/logs/`.

No caption text is downloaded by discovery.

## Screen candidates before any text import

Make a working copy of the candidate CSV for manual screening. For every row:

1. Confirm it is a Nigerian song rather than an interview, playlist, repost,
   unrelated short, or non-Nigerian item.
2. Confirm or correct only facts you can verify. Do not infer artist, genre,
   language, or release year from the search label.
3. Set `verification_status` to a documented local value such as
   `accepted_manual_screening`, `rejected_not_song`, or
   `needs_more_review`.
4. Record a defensible `rights_status`. A public video is not automatically
   permission to store or distribute lyrics.
5. Preserve `video_id`, `collection_date`, `search_query`, and
   `discovery_provenance`; they are needed for traceability.

Do not replace the raw API response or original candidate export. Import the
screened CSV into SQLite only after this review:

```powershell
python database/sync_database.py --candidate-csv data\exports\PILOT_screened.csv
```

This assigns stable `song_id` values, prevents duplicate video IDs, preserves
the incoming row as a raw collection record, and records errors in the local
collection log.

## Obtain text only through authorised routes

Choose exactly one provenance type for each imported text record:

- `creator_provided_caption`
- `automatically_generated_caption`
- `human_provided_transcript`
- `machine_translated_caption`
- `ocr_extracted_text`
- `speech_recognition_transcript`

Preferred route: obtain a creator-provided or otherwise authorised UTF-8 TXT,
SRT, VTT, or CSV file. Import it without printing the text:

```powershell
python collection/transcript_importer.py --file C:\authorised\song.vtt --video-id VIDEO_ID --source-type creator_provided_caption --rights-status permission_confirmed --caption-language yo --source-url https://www.youtube.com/watch?v=VIDEO_ID
```

The importer copies the exact source file into restricted raw storage, creates
a SHA-256 fingerprint and manifest, and preserves timestamps from SRT/VTT/CSV.

For videos you own or have suitable permission for, the official OAuth caption
helpers can list/download caption tracks. An API key alone cannot authorise
this. If access is denied, record `access_restricted`; do not scrape, bypass
access controls, substitute text, or invent lyrics.

## Process and annotate each authorised import

Run these commands in order for every authorised manifest:

```powershell
python preprocessing/process_transcript.py --manifest data\raw\transcript_imports\IMPORT_ID\manifest.json
python annotation/annotate_language.py --processed data\processed\IMPORT_ID_processed.json
```

Processing uses Unicode NFC and protects Yoruba diacritics, local spellings,
repeated chorus lines and raw source files. The annotation baseline is a
review aid; it produces `machine_generated_requires_human_review` records.

For human review, prepare a JSON file like this:

```json
{
  "reviewer_id": "annotator-01",
  "line_overrides": [
    {"line_number": 2, "language": "yor", "note": "Verified Yoruba phrase"},
    {"line_number": 5, "language": "pcm", "note": "Verified Nigerian Pidgin"}
  ]
}
```

Then create an immutable reviewed annotation:

```powershell
python annotation/apply_language_review.py --annotation data\annotations\PROCESSED_ID_language.json --review review.json
```

The current language baseline is intentionally conservative. Record human
corrections rather than treating its labels or confidence scores as findings.

## Sync all linked records to SQLite

The dependency order is important:

```powershell
python database/sync_database.py --transcript-manifest data\raw\transcript_imports\IMPORT_ID\manifest.json
python database/sync_database.py --processed-record data\processed\IMPORT_ID_processed.json
python database/sync_database.py --language-annotation data\annotations\PROCESSED_ID_language_reviewed.json
```

If no human review exists yet, sync the machine annotation but keep its
`review_status` visible. Re-running the same input is safe; records are not
silently overwritten. Corrected/changed records should receive a new immutable
file/identifier instead of replacing an earlier provenance record.

## Quality control and export

At every batch (for example, 30 then 100 songs):

1. Check logs for API failures, malformed files, and skipped candidate rows.
2. Review database quality counts in the export's **Data Quality Report**.
3. Investigate duplicate-review flags; do not auto-delete songs with similar
   titles or choruses.
4. Check that caption source, rights status and review status are present for
   all records that have text.
5. Keep raw/processed/annotation folders backed up according to your research
   data policy.

Create a metadata-first export:

```powershell
python database/export_manager.py
```

This writes CSV, JSON and an Excel workbook. Lyrics and detailed line
annotations are redacted by default. Only use the following when your rights
assessment permits a restricted local text export:

```powershell
python database/export_manager.py --include-text
```

## Scale from the pilot to 500 validated songs

1. Evaluate the 30-song pilot: relevance rate, caption availability, authorised
   text yield, annotation workload, and API quota use.
2. Adjust search seeds only with a written rationale; retain earlier query
   provenance unchanged.
3. Run incremental discovery batches, screen before importing text, and sync
   each completed batch to SQLite.
4. Define “validated” before counting toward 500: recommended minimum is a
   manually accepted Nigerian song plus documented text-access status; add
   authorised original-language text when research analysis requires it.
5. Freeze versioned dataset snapshots for annotation/model experiments so later
   corrections do not leak into held-out evaluation data.

## What is deliberately not automated

- Legal permission, copyright assessment and creator consent.
- Determining whether a song is genuinely Nigerian or the intended work.
- Treating YouTube caption availability as a licence to download text.
- Definitive language identity or code-switch labels without review.
- Semantic retrieval evaluation claims without human relevance judgements.

These are research decisions. Preserve the associated rationale in your study
records rather than encoding assumptions as data.
