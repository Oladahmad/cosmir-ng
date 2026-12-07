# Reproducibility and research limits

## Version and provenance practice

For every collection batch, retain the discovery run ID, raw public-API JSON,
candidate export, screening copy, text import manifests, processed records,
language annotations and database export timestamp. Keep the raw/restricted
materials outside Git and back them up under the approved research policy.

Use a fresh export timestamp for every analysis snapshot. Record the commit ID
of the code, Python version, package versions, date, query configuration and
manual annotation protocol alongside each experiment.

## Claims the current pipeline supports

The pipeline supports traceable candidate discovery, authorised text import,
conservative preprocessing, review-required language annotations, incremental
SQLite storage and privacy-aware exports.

It does not yet provide a validated language-identification benchmark, a
production multilingual embedding model, semantic search, relevance labels, or
retrieval evaluation metrics. Do not present baseline annotation outputs,
caption flags, search-result counts, or automated summaries as research
findings without the relevant human validation and evaluation protocol.

## Recommended study split policy

Before model development, group exact and near-duplicate versions of a song
together. Assign the group—not individual duplicate videos—to one split only.
Keep the test split untouched while selecting language-ID thresholds, embedding
models, or retrieval settings.
