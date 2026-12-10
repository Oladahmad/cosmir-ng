"""Phase 2 review aids for the external ORIN source dataset.

These helpers never replace original lyrics or assign final code-switch labels.
They create restricted sidecars for human review and later experiments.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from preprocessing.code_switch_detector import analyse_code_switching
from preprocessing.language_detector import detect_lyrics


def load_language_mapping(path: Path) -> dict[str, dict[str, Any]]:
    """Load the audited original-label mapping without modifying the source."""
    mapping = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(mapping, dict):
        raise ValueError("Language mapping must be a JSON object.")
    return mapping


def normalise_for_match(value: object) -> str:
    """Normalise only for duplicate review; never write this over source text."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(character for character in text if not unicodedata.combining(character))
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


def clean_text_fingerprint(value: object) -> str:
    """Create a stable exact-text review fingerprint without exposing text."""
    normalised = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value or "")).casefold()).strip()
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()


def language_review_row(record: dict[str, Any], mapping: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Build a review row; final code-switch fields stay blank by design."""
    original_label = str(record.get("Language") or "").strip()
    mapped = mapping.get(original_label)
    languages = list(mapped.get("languages_present", [])) if mapped else []
    if not mapped:
        label_status = "unmapped_language_label_requires_review"
    elif len(languages) > 1:
        label_status = "multilingual_label_requires_lyric_review"
    else:
        label_status = "single_language_label_requires_lyric_review"

    detections = detect_lyrics(str(record.get("Lyrics") or ""))
    machine_analysis = analyse_code_switching(detections)
    machine_status = (
        "machine_line_transition_candidate_requires_human_review"
        if machine_analysis.is_code_switched
        else "no_machine_transition_candidate"
    )
    return {
        "source_row_id": record.get("S/N"),
        "artist": record.get("Artist"),
        "song_title": record.get("Title"),
        "source_url": record.get("Source"),
        "original_language_label": original_label,
        "languages_present_proposed": "; ".join(languages),
        "label_review_status": label_status,
        "machine_transition_review_status": machine_status,
        "machine_transition_count": machine_analysis.switch_count,
        "is_code_switched": None,
        "language_sequence": None,
    }


def build_phase2_outputs(
    frame: pd.DataFrame, mapping: dict[str, dict[str, Any]]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Create review and experiment sidecars without mutating the source frame."""
    records = frame.to_dict(orient="records")
    review = pd.DataFrame([language_review_row(record, mapping) for record in records])
    features = frame[["S/N", "tokens", "clean_text"]].copy()
    features.columns = ["source_row_id", "tokens", "clean_text"]
    features["clean_text_sha256"] = features["clean_text"].map(clean_text_fingerprint)

    duplicate_rows: list[dict[str, Any]] = []
    artist_title_key = frame["Artist"].map(normalise_for_match) + "||" + frame["Title"].map(normalise_for_match)
    for group_key, indices in artist_title_key.groupby(artist_title_key).groups.items():
        if group_key == "||" or len(indices) < 2:
            continue
        for index in indices:
            record = frame.loc[index]
            duplicate_rows.append({
                "review_type": "artist_title_duplicate_candidate",
                "review_group": f"artist_title::{group_key}",
                "source_row_id": record["S/N"],
                "artist": record["Artist"],
                "song_title": record["Title"],
                "source_url": record["Source"],
            })
    text_key = frame["clean_text"].map(clean_text_fingerprint)
    for fingerprint, indices in text_key.groupby(text_key).groups.items():
        if len(indices) < 2:
            continue
        for index in indices:
            record = frame.loc[index]
            duplicate_rows.append({
                "review_type": "exact_clean_text_duplicate_candidate",
                "review_group": f"clean_text_sha256::{fingerprint}",
                "source_row_id": record["S/N"],
                "artist": record["Artist"],
                "song_title": record["Title"],
                "source_url": record["Source"],
            })
    source_key = frame["Source"].fillna("").astype(str).str.strip()
    for source, indices in source_key[source_key.ne("")].groupby(source_key[source_key.ne("")]).groups.items():
        if len(indices) < 2:
            continue
        for index in indices:
            record = frame.loc[index]
            duplicate_rows.append({
                "review_type": "repeated_source_candidate",
                "review_group": f"source::{source}",
                "source_row_id": record["S/N"],
                "artist": record["Artist"],
                "song_title": record["Title"],
                "source_url": record["Source"],
            })
    duplicates = pd.DataFrame(duplicate_rows)

    summary = {
        "records": len(frame),
        "multilingual_label_rows": int(review["label_review_status"].eq("multilingual_label_requires_lyric_review").sum()),
        "single_language_label_rows": int(review["label_review_status"].eq("single_language_label_requires_lyric_review").sum()),
        "unmapped_language_label_rows": int(review["label_review_status"].eq("unmapped_language_label_requires_review").sum()),
        "machine_transition_candidate_rows": int(review["machine_transition_review_status"].eq("machine_line_transition_candidate_requires_human_review").sum()),
        "artist_title_duplicate_rows": int((duplicates["review_type"] == "artist_title_duplicate_candidate").sum()),
        "exact_clean_text_duplicate_rows": int((duplicates["review_type"] == "exact_clean_text_duplicate_candidate").sum()),
        "repeated_source_rows": int((duplicates["review_type"] == "repeated_source_candidate").sum()),
    }
    return review, features, duplicates, summary


def write_phase2_sidecars(
    source_path: Path,
    mapping_path: Path,
    processed_dir: Path,
    annotations_dir: Path,
) -> dict[str, Any]:
    """Write local-only phase 2 sidecars and return their audit summary."""
    frame = pd.read_excel(source_path)
    review, features, duplicates, summary = build_phase2_outputs(frame, load_language_mapping(mapping_path))
    processed_dir.mkdir(parents=True, exist_ok=True)
    annotations_dir.mkdir(parents=True, exist_ok=True)
    feature_path = processed_dir / "orin_experiment_features.csv"
    review_path = annotations_dir / "orin_phase2_language_review_queue.csv"
    duplicate_path = annotations_dir / "orin_phase2_duplicate_review_queue.csv"
    features.to_csv(feature_path, index=False, encoding="utf-8")
    review.to_csv(review_path, index=False, encoding="utf-8")
    duplicates.to_csv(duplicate_path, index=False, encoding="utf-8")
    return {**summary, "feature_path": str(feature_path), "review_path": str(review_path), "duplicate_path": str(duplicate_path)}
