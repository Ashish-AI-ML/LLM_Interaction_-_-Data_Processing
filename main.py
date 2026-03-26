"""
main.py — Pipeline orchestration entry point.

Runs the full sequential pipeline:
  1. Validate config & input
  2. Scrape reviews
  3. Preprocess review text
  4. Analyze with LLM
  5. Store results

Each review is processed individually with per-review error handling
so one failure never crashes the entire run.
"""

import argparse
import os
import sys
from datetime import datetime, timezone
from typing import Any

from config import (
    OPENAI_MODEL,
    OUTPUT_FORMAT,
    validate_api_key,
    validate_output_format,
    validate_url,
)
from llm_client import analyze_chunks, get_token_usage
from logger import get_logger
from preprocessor import preprocess_review
from scraper import scrape_all_reviews
from storage import save_results

log = get_logger("main")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="LLM-Powered E-Commerce Review Scraper & Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            '  python main.py --url "https://www.bestbuy.com/site/reviews/..."\n'
            '  python main.py --url "https://www.bestbuy.com/site/reviews/..." --output-dir ./results\n'
        ),
    )
    parser.add_argument(
        "--url",
        default="https://www.bestbuy.com/site/reviews/demo-product/0000000",
        help="Product review page URL to scrape",
    )
    parser.add_argument(
        "--output-dir",
        default="./output",
        help="Directory to save output files (default: ./output)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with sample review data (skips live scraping)",
    )
    return parser.parse_args()


def run_pipeline(url: str, output_dir: str, demo: bool = False) -> None:
    """Execute the full review analysis pipeline."""

    log.info("=" * 60)
    log.info("LLM-Powered E-Commerce Review Scraper & Analyzer")
    log.info("=" * 60)
    log.info("URL:         %s", url)
    log.info("Model:       %s", OPENAI_MODEL)
    log.info("Output dir:  %s", os.path.abspath(output_dir))
    log.info("Format:      %s", OUTPUT_FORMAT)
    log.info("=" * 60)

    # ------------------------------------------------------------------
    # Step 1: Validate
    # ------------------------------------------------------------------
    log.info("[1/5] Validating configuration…")
    validate_api_key()
    validate_output_format()
    url = validate_url(url)

    # ------------------------------------------------------------------
    # Step 2: Scrape (or load demo data)
    # ------------------------------------------------------------------
    if demo:
        log.info("[2/5] Loading demo review data (--demo flag active)…")
        from demo_data import SAMPLE_REVIEWS
        raw_reviews = [dict(r) for r in SAMPLE_REVIEWS]  # deep copy
        log.info("Loaded %d demo reviews", len(raw_reviews))
    else:
        log.info("[2/5] Scraping reviews…")
        raw_reviews = scrape_all_reviews(url)

        if not raw_reviews:
            log.warning("No reviews found. The page may not have reviews or the selectors need updating.")
            log.warning("TIP: Use --demo flag to run with sample data instead.")
            log.info("Exiting — no data to process.")
            return

    log.info("Total reviews to process: %d", len(raw_reviews))

    # ------------------------------------------------------------------
    # Step 3: Preprocess
    # ------------------------------------------------------------------
    log.info("[3/5] Preprocessing review text…")
    preprocessed: list[dict[str, Any]] = []

    for i, review in enumerate(raw_reviews, 1):
        try:
            processed = preprocess_review(review)
            preprocessed.append(processed)
            log.debug("Preprocessed %d/%d", i, len(raw_reviews))
        except Exception as exc:
            log.error("Preprocessing failed for review %d (%s): %s",
                      i, review.get("review_id"), exc)
            # Keep the review with raw data; skip LLM later
            review["review_text_clean"] = ""
            review["chunks"] = []
            review["is_too_short"] = True
            review["token_count"] = 0
            preprocessed.append(review)

    log.info("Preprocessing complete: %d reviews ready", len(preprocessed))

    # ------------------------------------------------------------------
    # Step 4: LLM Analysis
    # ------------------------------------------------------------------
    log.info("[4/5] Analyzing reviews with LLM (%s)…", OPENAI_MODEL)
    results: list[dict[str, Any]] = []
    success_count = 0
    fail_count = 0
    skip_count = 0

    for i, review in enumerate(preprocessed, 1):
        review_id = review.get("review_id", f"review_{i}")

        # Skip reviews that are too short
        if review.get("is_too_short"):
            log.info("  [%d/%d] Skipping '%s' (too short)", i, len(preprocessed), review_id)
            review.update({
                "sentiment": "too_short",
                "confidence": None,
                "key_emotions": [],
                "summary": "Review too short for analysis.",
                "chunks_used": 0,
                "llm_model": OPENAI_MODEL,
                "processed_at": datetime.now(timezone.utc).isoformat(),
            })
            results.append(review)
            skip_count += 1
            continue

        # Analyze chunks via LLM
        try:
            log.info("  [%d/%d] Analyzing '%s' (%d chunk(s))…",
                     i, len(preprocessed), review_id, len(review.get("chunks", [])))

            llm_result = analyze_chunks(review.get("chunks", []))

            review.update({
                "sentiment": llm_result["sentiment"],
                "confidence": llm_result["confidence"],
                "key_emotions": llm_result.get("key_emotions", []),
                "summary": llm_result["summary"],
                "chunks_used": len(review.get("chunks", [])),
                "llm_model": OPENAI_MODEL,
                "processed_at": datetime.now(timezone.utc).isoformat(),
            })
            results.append(review)
            success_count += 1

        except Exception as exc:
            log.error("  [%d/%d] LLM analysis failed for '%s': %s",
                      i, len(preprocessed), review_id, exc)
            review.update({
                "sentiment": "error",
                "confidence": None,
                "key_emotions": [],
                "summary": f"LLM analysis failed: {exc}",
                "chunks_used": 0,
                "llm_model": OPENAI_MODEL,
                "processed_at": datetime.now(timezone.utc).isoformat(),
            })
            results.append(review)
            fail_count += 1

    # ------------------------------------------------------------------
    # Step 5: Store
    # ------------------------------------------------------------------
    log.info("[5/5] Saving results…")
    token_usage = get_token_usage()

    # Remove internal-only fields before storage
    for r in results:
        r.pop("chunks", None)
        r.pop("is_too_short", None)
        # Convert key_emotions list to string for CSV compatibility
        if isinstance(r.get("key_emotions"), list):
            r["key_emotions"] = ", ".join(r["key_emotions"])

    save_results(results, output_dir, url, token_usage)

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    log.info("=" * 60)
    log.info("PIPELINE COMPLETE")
    log.info("-" * 60)
    log.info("Total reviews scraped:   %d", len(raw_reviews))
    log.info("Successfully analyzed:   %d", success_count)
    log.info("Failed:                  %d", fail_count)
    log.info("Skipped (too short):     %d", skip_count)
    log.info("Total prompt tokens:     %d", token_usage["prompt_tokens"])
    log.info("Total completion tokens: %d", token_usage["completion_tokens"])
    log.info("Estimated cost:          $%.4f", _estimate_cost(token_usage))
    log.info("Output directory:        %s", os.path.abspath(output_dir))
    log.info("=" * 60)


def _estimate_cost(token_usage: dict[str, int]) -> float:
    """Rough cost estimate for GPT-3.5-turbo."""
    prompt_cost = (token_usage.get("prompt_tokens", 0) / 1000) * 0.0005
    completion_cost = (token_usage.get("completion_tokens", 0) / 1000) * 0.0015
    return prompt_cost + completion_cost


def main() -> None:
    """CLI entry point."""
    args = parse_args()
    try:
        run_pipeline(args.url, args.output_dir, demo=args.demo)
    except KeyboardInterrupt:
        log.info("Pipeline interrupted by user.")
        sys.exit(1)
    except Exception as exc:
        log.critical("Fatal error: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
