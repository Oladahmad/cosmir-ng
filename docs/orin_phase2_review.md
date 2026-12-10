# ORIN dataset Phase 2 review

## Scope

Phase 2 prepared review sidecars from the uploaded 853-record ORIN source
workbook. It did not alter the source workbook, original lyrics, `Language`
labels, `tokens`, or `clean_text`. It did not delete or merge any record.

## Code-switching policy

The existing `Language` column is treated as a record-level language label,
not evidence of within-song switching.

- 665 records have an existing label with more than one proposed language.
- 188 records have a single-language label.
- Every record has `is_code_switched` and `language_sequence` deliberately
  unassigned in the Phase 2 review queue.
- A transparent line-level heuristic found 566 records with a possible
  language-transition pattern and 287 without one. These are *review
  candidates only*, not code-switch classifications or research results.

Human review must inspect the lyric text before setting either final field. A
multilingual label can describe a song with no observed transition, and a
transition candidate can be caused by lexical ambiguity, names, spelling or
insufficient language-ID coverage.

## Restricted sidecars

The following files are local, git-ignored research materials and are not part
of the simplified final workbook.

| File | Contents | Purpose |
| --- | --- | --- |
| `data/annotations/orin_phase2_language_review_queue.csv` | Original label, proposed language list, review status and blank final code-switch fields. | Human language/code-switch review. |
| `data/annotations/orin_phase2_duplicate_review_queue.csv` | Duplicate-review references only. | Manual duplicate/source assessment. |
| `data/processed/orin_experiment_features.csv` | `tokens`, `clean_text` and a text fingerprint. | Later experiments without adding these fields to the main workbook. |

## Duplicate and source review

The review queue contains 598 flag rows. They can overlap: one source record
can appear in more than one review category.

| Review category | Flag rows | Distinct review groups |
| --- | ---: | ---: |
| Normalised artist-title duplicate candidate | 164 | 74 |
| Exact `clean_text` duplicate candidate | 191 | 71 |
| Repeated non-empty source candidate | 243 | 74 |

These flags are not grounds for deletion. They can represent valid versions,
reissues, collaborations, album/source pages, duplicated catalogue entries, or
the same lyric text intentionally repeated across sources. A reviewer must
compare the linked record/source before deciding whether a record is a true
duplicate or should be retained.

## Retained experiment text

The source `Lyrics` remains the future main-workbook lyric field. The original
source `tokens` and `clean_text` remain available in the external source file
and in the restricted experiment sidecar. They are intentionally excluded from
the simplified `Songs` sheet to keep the research training/evaluation dataset
manageable.

## Phase 2 changes

- Created a reusable, transparent language/code-switch review aid.
- Created review queues and the experiment feature sidecar locally.
- Corrected the Phase 1 artist-title duplicate summary after a reproducible
  recomputation.
- Did not assign final code-switch labels, language order, dominant language,
  query labels or relevance scores.
