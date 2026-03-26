"""
storage.py — Structured output and run-metadata persistence.

Writes review results to CSV and/or JSON formats, and saves a
run-metadata summary alongside the output files.
"""

import csv
import json
import os
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from config import OPENAI_MODEL, OUTPUT_FORMAT
from logger import StorageError, get_logger

log = get_logger("storage")

# ---------------------------------------------------------------------------
# Output schema — column order for CSV / JSON keys
# ---------------------------------------------------------------------------
OUTPUT_COLUMNS = [
    "review_id",
    "author",
    "date",
    "rating",
    "review_title",
    "review_text_raw",
    "review_text_clean",
    "verified_purchase",
    "sentiment",
    "confidence",
    "key_emotions",
    "summary",
    "token_count",
    "chunks_used",
    "llm_model",
    "processed_at",
]


# ---------------------------------------------------------------------------
# CSV output
# ---------------------------------------------------------------------------

def save_to_csv(df: pd.DataFrame, filepath: str) -> None:
    """
    Write the DataFrame to a CSV file using QUOTE_ALL to handle
    special characters in review text safely.
    """
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        df.to_csv(filepath, index=False, quoting=csv.QUOTE_ALL, encoding="utf-8-sig")
        log.info("Saved CSV: %s (%d rows)", filepath, len(df))
    except Exception as exc:
        raise StorageError(f"Failed to write CSV to {filepath}: {exc}") from exc


# ---------------------------------------------------------------------------
# JSON output
# ---------------------------------------------------------------------------

def save_to_json(df: pd.DataFrame, filepath: str) -> None:
    """
    Write the DataFrame to a JSON file (records-oriented).
    """
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        records = df.to_dict(orient="records")

        # Convert any non-serializable types
        for record in records:
            for key, val in record.items():
                if isinstance(val, float) and pd.isna(val):
                    record[key] = None

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False, default=str)

        log.info("Saved JSON: %s (%d records)", filepath, len(records))
    except Exception as exc:
        raise StorageError(f"Failed to write JSON to {filepath}: {exc}") from exc


# ---------------------------------------------------------------------------
# Run metadata
# ---------------------------------------------------------------------------

def save_run_metadata(
    url: str,
    total_reviews: int,
    successful: int,
    failed: int,
    token_usage: dict[str, int],
    output_dir: str,
) -> None:
    """
    Persist a metadata file capturing run-level information.
    """
    metadata = {
        "run_timestamp": datetime.now(timezone.utc).isoformat(),
        "source_url": url,
        "total_reviews_scraped": total_reviews,
        "successfully_analyzed": successful,
        "failed_reviews": failed,
        "llm_model": OPENAI_MODEL,
        "token_usage": token_usage,
        "estimated_cost_usd": _estimate_cost(token_usage),
    }

    filepath = os.path.join(output_dir, "run_metadata.json")
    try:
        os.makedirs(output_dir, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        log.info("Saved run metadata: %s", filepath)
    except Exception as exc:
        log.error("Failed to save run metadata: %s", exc)


def _estimate_cost(token_usage: dict[str, int]) -> float:
    """
    Rough cost estimate based on GPT-3.5-turbo pricing.
    Prompt: $0.0005 / 1K tokens, Completion: $0.0015 / 1K tokens.
    """
    prompt_cost = (token_usage.get("prompt_tokens", 0) / 1000) * 0.0005
    completion_cost = (token_usage.get("completion_tokens", 0) / 1000) * 0.0015
    return round(prompt_cost + completion_cost, 6)


# ---------------------------------------------------------------------------
# Main save entry point
# ---------------------------------------------------------------------------

def save_results(
    results: list[dict[str, Any]],
    output_dir: str,
    url: str,
    token_usage: dict[str, int],
) -> None:
    """
    Save the full results list to the configured output format(s).

    Creates a Pandas DataFrame from the results, then writes to CSV
    and/or JSON based on the OUTPUT_FORMAT setting.
    """
    if not results:
        log.warning("No results to save.")
        return

    df = pd.DataFrame(results)

    # Ensure all expected columns exist (fill missing with None)
    for col in OUTPUT_COLUMNS:
        if col not in df.columns:
            df[col] = None

    df = df[OUTPUT_COLUMNS]

    os.makedirs(output_dir, exist_ok=True)

    if OUTPUT_FORMAT in ("csv", "both"):
        save_to_csv(df, os.path.join(output_dir, "reviews.csv"))

    if OUTPUT_FORMAT in ("json", "both"):
        save_to_json(df, os.path.join(output_dir, "reviews.json"))

    # Count successes vs failures
    successful = sum(1 for r in results if r.get("sentiment") and r["sentiment"] != "Unknown")
    failed = len(results) - successful

    save_run_metadata(url, len(results), successful, failed, token_usage, output_dir)

    log.info(
        "Storage complete: %d results saved to %s (format=%s)",
        len(results), output_dir, OUTPUT_FORMAT,
    )
