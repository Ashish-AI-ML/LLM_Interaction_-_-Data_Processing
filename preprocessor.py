"""
preprocessor.py — Text cleaning, normalization, and chunking.

Prepares raw review text for LLM consumption by removing noise,
fixing encoding, and splitting long reviews into token-safe chunks.
"""

import re
from typing import Any

import ftfy
import tiktoken
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

from config import MAX_TOKENS_PER_CHUNK, MIN_REVIEW_WORDS, TOKEN_ENCODING
from logger import PreprocessingError, get_logger

log = get_logger("preprocessor")

# ---------------------------------------------------------------------------
# Tokenizer (lazy-loaded singleton)
# ---------------------------------------------------------------------------
_encoder: tiktoken.Encoding | None = None


def _get_encoder() -> tiktoken.Encoding:
    global _encoder
    if _encoder is None:
        _encoder = tiktoken.get_encoding(TOKEN_ENCODING)
    return _encoder


# ---------------------------------------------------------------------------
# Text cleaning
# ---------------------------------------------------------------------------

# Boilerplate phrases commonly scraped from review pages
_BOILERPLATE = [
    "verified purchase",
    "helpful?",
    "report abuse",
    "read more",
    "see less",
    "was this review helpful",
]

_BOILERPLATE_RE = re.compile(
    "|".join(re.escape(bp) for bp in _BOILERPLATE), re.IGNORECASE
)


def clean_text(text: str | None) -> str:
    """
    Clean raw review text:
      1. Strip residual HTML tags
      2. Fix encoding issues (mojibake, etc.)
      3. Normalize Unicode → ASCII equivalents
      4. Remove boilerplate phrases
      5. Collapse whitespace
    """
    if not text:
        return ""

    # 1. Strip HTML tags
    text = BeautifulSoup(text, "html.parser").get_text(separator=" ")

    # 2. Fix encoding
    text = ftfy.fix_text(text)

    # 3. Normalize common Unicode characters
    replacements = {
        "\u2018": "'", "\u2019": "'",  # Smart single quotes
        "\u201c": '"', "\u201d": '"',  # Smart double quotes
        "\u2014": " - ",               # Em-dash
        "\u2013": " - ",               # En-dash
        "\u2026": "...",               # Ellipsis
        "\u00a0": " ",                 # Non-breaking space
    }
    for orig, repl in replacements.items():
        text = text.replace(orig, repl)

    # 4. Remove boilerplate
    text = _BOILERPLATE_RE.sub("", text)

    # 5. Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text


# ---------------------------------------------------------------------------
# Token counting
# ---------------------------------------------------------------------------

def count_tokens(text: str) -> int:
    """Count the number of tokens in *text* using the configured encoding."""
    return len(_get_encoder().encode(text))


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _sentence_tokenize(text: str) -> list[str]:
    """
    Split text into sentences.

    Uses NLTK's sent_tokenize if available; falls back to a regex splitter.
    """
    try:
        import nltk
        # Ensure punkt data is available
        try:
            nltk.data.find("tokenizers/punkt_tab")
        except LookupError:
            nltk.download("punkt_tab", quiet=True)
        return nltk.sent_tokenize(text)
    except Exception:
        # Regex fallback: split on period/exclamation/question followed by space
        return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def chunk_text(text: str, max_tokens: int | None = None) -> list[str]:
    """
    Split *text* into token-safe chunks, respecting sentence boundaries.

    Each chunk has at most *max_tokens* tokens.  Consecutive chunks share
    a 1–2 sentence overlap for context continuity.

    Returns a list of chunk strings.  If the text fits in one chunk, a
    single-element list is returned.
    """
    max_tokens = max_tokens or MAX_TOKENS_PER_CHUNK

    if count_tokens(text) <= max_tokens:
        return [text]

    sentences = _sentence_tokenize(text)
    if not sentences:
        return [text]

    chunks: list[str] = []
    current_sentences: list[str] = []
    current_tokens = 0

    for sentence in sentences:
        sent_tokens = count_tokens(sentence)

        if current_tokens + sent_tokens > max_tokens and current_sentences:
            # Flush current chunk
            chunks.append(" ".join(current_sentences))

            # Overlap: keep last 1–2 sentences for context
            overlap = current_sentences[-2:] if len(current_sentences) >= 2 else current_sentences[-1:]
            current_sentences = list(overlap)
            current_tokens = sum(count_tokens(s) for s in current_sentences)

        current_sentences.append(sentence)
        current_tokens += sent_tokens

    # Final chunk
    if current_sentences:
        chunks.append(" ".join(current_sentences))

    log.debug("Split text (%d tokens) into %d chunks", count_tokens(text), len(chunks))
    return chunks


# ---------------------------------------------------------------------------
# Date normalization
# ---------------------------------------------------------------------------

def normalize_date(date_str: str | None) -> str | None:
    """Parse a date string and return ISO 8601 format, or None on failure."""
    if not date_str:
        return None
    try:
        dt = dateutil_parser.parse(date_str, fuzzy=True)
        return dt.strftime("%Y-%m-%d")
    except (ValueError, OverflowError) as exc:
        log.warning("Could not parse date '%s': %s", date_str, exc)
        return None


# ---------------------------------------------------------------------------
# Rating normalization
# ---------------------------------------------------------------------------

def normalize_rating(rating: Any) -> float | None:
    """Ensure rating is a float in [1.0, 5.0], or None."""
    if rating is None:
        return None
    try:
        val = float(rating)
        if 1.0 <= val <= 5.0:
            return round(val, 1)
        log.warning("Rating %.2f out of range [1,5]", val)
        return None
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Full preprocessing entry point
# ---------------------------------------------------------------------------

def preprocess_review(review: dict[str, Any]) -> dict[str, Any]:
    """
    Preprocess a single review dict in-place and return it with added fields:
      - review_text_clean
      - chunks  (list of strings)
      - token_count
      - is_too_short (bool)
      - date (normalized ISO 8601)
      - rating (normalized float)
    """
    raw_text = review.get("review_text_raw") or ""
    clean = clean_text(raw_text)

    review["review_text_clean"] = clean
    review["date"] = normalize_date(review.get("date"))
    review["rating"] = normalize_rating(review.get("rating"))

    # Check minimum length
    word_count = len(clean.split())
    if word_count < MIN_REVIEW_WORDS:
        review["is_too_short"] = True
        review["chunks"] = []
        review["token_count"] = count_tokens(clean) if clean else 0
        log.debug("Review '%s' too short (%d words) — skipping LLM.", review.get("review_id"), word_count)
        return review

    review["is_too_short"] = False
    review["token_count"] = count_tokens(clean)
    review["chunks"] = chunk_text(clean)

    log.debug(
        "Preprocessed review '%s': %d tokens, %d chunk(s)",
        review.get("review_id"), review["token_count"], len(review["chunks"]),
    )
    return review
