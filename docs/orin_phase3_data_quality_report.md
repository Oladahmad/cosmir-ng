# ORIN to CoSMIR-NG Phase 3 data quality report

## Source preservation

- Source backup: `orin_cleaned_lyrics_dataset_source.xlsx`
- SHA-256: `3ebfeedc4063096224dfb46d3be526f0cfeaccad0363f51738caf384c9f19711`
- The backup was checksum-verified against the uploaded source workbook.

## Main workbook

The final workbook has exactly two sheets: `Songs` and `Search_Queries`.

- Source records: 853
- Songs rows created: 853
- Search_Queries rows created: 0; no queries or relevance labels were fabricated.
- Missing source URLs: 1
- Standardised languages_present values: 853
- Blank dominant_language values pending verification: 853
- Blank is_code_switched values pending lyric review: 853
- Blank language_sequence values pending lyric review: 853

## Mapping and retained data

- `song_title` came from ORIN `Title`.
- `artist` came from ORIN `Artist`.
- `lyrics` preserves the exact ORIN `Lyrics` value; no translation replaced it.
- `languages_present` was standardised from the original ORIN `Language` label using the committed mapping.
- `tokens` and `clean_text` are retained outside the workbook in restricted experiment sidecars.

## Review flags retained outside the main workbook

- Artist-title duplicate-candidate rows: 164
- Exact cleaned-text duplicate-candidate rows: 191
- Repeated-source candidate rows: 243

No record was deleted or merged because these are review flags, not final duplicate decisions.
