# ORIN dataset Phase 1 audit

## Scope

This is a read-only audit of the uploaded ORIN lyrics workbook. The source
workbook, its original lyrics, its `Language` values, its tokenised text and
its `clean_text` values were not changed in this phase.

## Source overview

- Records: 853
- Worksheets: 1 (`cleaned_lyrics_dataset`)
- Source columns: `S/N`, `Artist`, `Lyrics`, `Title`, `Album`, `Year`,
  `Genre`, `subgenre`, `Source`, `Time`, `Region`, `Language`, `Group`,
  `tokens`, `clean_text`
- Distinct artists: 161
- Distinct titles: 719
- Distinct non-empty source values: 683
- Distinct non-empty `Group` values: 9

## Missing-value audit

| Source column | Missing or blank records |
| --- | ---: |
| `S/N` | 0 |
| `Artist` | 0 |
| `Lyrics` | 0 |
| `Title` | 0 |
| `Album` | 178 |
| `Year` | 26 |
| `Genre` | 0 |
| `subgenre` | 443 |
| `Source` | 1 |
| `Time` | 5 |
| `Region` | 0 |
| `Language` | 0 |
| `Group` | 43 |
| `tokens` | 0 |
| `clean_text` | 0 |

## Existing language categories

| Original `Language` value | Records | Proposed standardised `languages_present` |
| --- | ---: | --- |
| `English / Pidgin / Native` | 208 | English; Nigerian Pidgin; Other Nigerian language (unspecified) |
| `English/Pigin` | 187 | English; Nigerian Pidgin |
| `Yoruba` | 163 | Yoruba |
| `English/Yoruba/Pidgin` | 148 | English; Yoruba; Nigerian Pidgin |
| `English / Native` | 37 | English; Other Nigerian language (unspecified) |
| `English / Yoruba` | 27 | English; Yoruba |
| `English` | 23 | English |
| `Pidgin/English` | 17 | Nigerian Pidgin; English |
| `Pigin English` | 16 | Nigerian Pidgin; English |
| `English/Pigin/Igbo` | 10 | English; Nigerian Pidgin; Igbo |
| `Yoruba / English / Native` | 6 | Yoruba; English; Other Nigerian language (unspecified) |
| `English/Edo` | 3 | English; Edo |
| `English / Igbo` | 3 | English; Igbo |
| `Yoruba&Pidgin` | 1 | Yoruba; Nigerian Pidgin |
| `yoruba` | 1 | Yoruba |
| `Engish` | 1 | English |
| `English / Hausa` | 1 | English; Hausa |
| `Yoruba/English` | 1 | Yoruba; English |

The original value must remain available in the untouched source backup. The
mapping proposal is stored in `config/orin_language_mapping.json`.

Existing language labels describe languages reported for a record. They do not
prove actual within-song code switching. Therefore this phase does not populate
`is_code_switched` or `language_sequence`.

## Potential duplicates and repeated sources

The initial artist-title summary contained an aggregation defect. Phase 2
recomputed it with the reusable normalisation function and supersedes the
earlier figures: 164 rows occur in 74 artist-title duplicate-candidate groups.
They are review flags, not deletion instructions.

The duplicate groups include many small repeated artist-title combinations;
the largest individual group contains four rows. See the restricted Phase 2
duplicate review queue for complete group membership.

There are 74 repeated non-empty source values covering 243 rows, plus one
missing source value. A repeated artist or source URL does not by itself prove
that lyric text is duplicated or invalid.

## Encoding check

No replacement-character (`U+FFFD`) issues were found. Potential mojibake
markers (`Ã` or `â`) were found in 12 field occurrences across 10 record IDs:
4, 6, 7, 13, 14, 19, 21, 22, 84 and 340. They require human review before any
text repair. All inspected text was already NFC-normalised; no automatic
diacritic stripping or text replacement was performed.

## CoSMIR-NG mapping proposal

| Simplified field | ORIN source or Phase 3 action |
| --- | --- |
| `song_id` | Assign stable IDs in Phase 3, e.g. `CSMIR-NG-ORIN-0001`. |
| `song_title` | `Title` |
| `artist` | `Artist` |
| `lyrics` | Exact `Lyrics` value; do not substitute `clean_text`. |
| `languages_present` | Proposed standardised mapping of `Language`, retaining original value in the raw backup. |
| `dominant_language` | Leave blank until lyric-level verification. |
| `is_code_switched` | Leave blank until actual lyric transitions are verified. |
| `language_sequence` | Leave blank until actual order of languages is verified. |
| `source_url` | `Source`, where present. |

`tokens` and `clean_text` are useful experiment inputs. They remain in the
untouched source backup and should not become columns in the simplified main
workbook.

## Changes made in Phase 1

- Created this audit report.
- Added an explicit standardisation proposal for the 18 observed language
  labels.
- Did not modify, copy, delete or overwrite the uploaded ORIN workbook.
- Did not create the final two-sheet workbook; that occurs in Phase 3.
