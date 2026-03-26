"""
llm_client.py — LLM integration layer for sentiment analysis & summarization.

Handles prompt construction, OpenAI-compatible API calls with retry logic,
response parsing, token budgeting, and rate-limit self-throttling.
"""

import json
import time
from typing import Any

from openai import OpenAI, APIError, RateLimitError, APIConnectionError

from config import (
    LLM_MAX_COMPLETION_TOKENS,
    MAX_RETRIES,
    MAX_TOKENS_PER_CHUNK,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
)
from logger import LLMError, get_logger
from preprocessor import count_tokens

log = get_logger("llm_client")

# ---------------------------------------------------------------------------
# OpenAI client (lazy singleton)
# ---------------------------------------------------------------------------
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)
    return _client


# ---------------------------------------------------------------------------
# Token tracking (per-run)
# ---------------------------------------------------------------------------
_total_prompt_tokens = 0
_total_completion_tokens = 0


def get_token_usage() -> dict[str, int]:
    """Return cumulative token usage for the current run."""
    return {
        "prompt_tokens": _total_prompt_tokens,
        "completion_tokens": _total_completion_tokens,
        "total_tokens": _total_prompt_tokens + _total_completion_tokens,
    }


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = (
    "You are a product review analyst. Analyze the following customer review "
    "and respond with ONLY a valid JSON object — no markdown, no explanation, "
    "no preamble.\n\n"
    "Required JSON schema:\n"
    "{\n"
    '  "sentiment": "Positive" | "Negative" | "Neutral" | "Mixed",\n'
    '  "confidence": <float 0.0–1.0>,\n'
    '  "key_emotions": [<list of 1–3 emotion words>],\n'
    '  "summary": "<2–3 sentence summary focusing on what the reviewer '
    'liked, disliked, and their overall recommendation>"\n'
    "}"
)


def build_prompt(review_text: str) -> list[dict[str, str]]:
    """
    Build the messages list for a chat-completion call.

    Combines the system prompt with the review text as the user message.
    """
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": f"Review text:\n\n{review_text}"},
    ]


# ---------------------------------------------------------------------------
# API call with retry
# ---------------------------------------------------------------------------

def call_llm(messages: list[dict[str, str]], max_retries: int = MAX_RETRIES) -> dict[str, Any]:
    """
    Call the OpenAI-compatible API with exponential backoff retry.

    Returns the parsed response content as a Python dict.
    Raises LLMError after exhausting retries.
    """
    global _total_prompt_tokens, _total_completion_tokens
    client = _get_client()

    for attempt in range(1, max_retries + 1):
        try:
            log.debug("LLM call attempt %d/%d (model=%s)", attempt, max_retries, OPENAI_MODEL)

            response = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                max_tokens=LLM_MAX_COMPLETION_TOKENS,
                temperature=0.3,   # Low temperature for consistent output
            )

            # Track token usage
            usage = response.usage
            if usage:
                _total_prompt_tokens += usage.prompt_tokens
                _total_completion_tokens += usage.completion_tokens
                log.debug(
                    "Tokens used: prompt=%d, completion=%d",
                    usage.prompt_tokens, usage.completion_tokens,
                )

            content = response.choices[0].message.content.strip()
            return _parse_response(content)

        except RateLimitError as exc:
            wait = 2 ** attempt
            log.warning("Rate limit hit (attempt %d/%d). Waiting %ds…", attempt, max_retries, wait)
            time.sleep(wait)

        except (APIError, APIConnectionError) as exc:
            wait = 2 ** attempt
            log.warning("API error (attempt %d/%d): %s. Waiting %ds…", attempt, max_retries, exc, wait)
            time.sleep(wait)

        except Exception as exc:
            raise LLMError(f"Unexpected error during LLM call: {exc}") from exc

    raise LLMError(f"LLM call failed after {max_retries} retries")


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

_VALID_SENTIMENTS = {"Positive", "Negative", "Neutral", "Mixed"}


def _parse_response(content: str) -> dict[str, Any]:
    """
    Parse the LLM response content as JSON, with validation and fallbacks.

    Returns a dict with keys: sentiment, confidence, key_emotions, summary.
    """
    # Strip markdown code fences if present
    content = content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        # Remove first and last lines (fences)
        content = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
        content = content.strip()

    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        log.warning("Failed to parse LLM response as JSON: %s", exc)
        log.debug("Raw response: %s", content[:500])
        # Return a minimal fallback
        return {
            "sentiment": "Unknown",
            "confidence": 0.0,
            "key_emotions": [],
            "summary": content[:200],
        }

    # Validate and normalize
    sentiment = data.get("sentiment", "Unknown")
    if sentiment not in _VALID_SENTIMENTS:
        log.warning("Unexpected sentiment value: '%s'", sentiment)
        sentiment = "Unknown"

    confidence = data.get("confidence", 0.0)
    try:
        confidence = float(confidence)
        confidence = max(0.0, min(1.0, confidence))
    except (ValueError, TypeError):
        confidence = 0.0

    return {
        "sentiment": sentiment,
        "confidence": round(confidence, 2),
        "key_emotions": data.get("key_emotions", [])[:3],
        "summary": data.get("summary", "")[:500],
    }


# ---------------------------------------------------------------------------
# High-level review analysis
# ---------------------------------------------------------------------------

def analyze_review(review_text: str) -> dict[str, Any]:
    """
    Analyze a single review or chunk: build prompt → check tokens → call API.

    Returns a dict with sentiment, confidence, key_emotions, and summary.
    """
    token_count = count_tokens(review_text)

    # Truncate if over the chunk limit (shouldn't happen if chunking worked,
    # but acts as a safety net)
    if token_count > MAX_TOKENS_PER_CHUNK:
        log.warning("Review text exceeds MAX_TOKENS_PER_CHUNK (%d > %d). Truncating.",
                     token_count, MAX_TOKENS_PER_CHUNK)
        # Truncate by decoding fewer tokens
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        tokens = enc.encode(review_text)[:MAX_TOKENS_PER_CHUNK]
        review_text = enc.decode(tokens)

    messages = build_prompt(review_text)
    return call_llm(messages)


def analyze_chunks(chunks: list[str]) -> dict[str, Any]:
    """
    Analyze multiple chunks of the same review and merge results.

    Uses the first chunk's sentiment/confidence and concatenates summaries.
    """
    if not chunks:
        return {
            "sentiment": "Unknown",
            "confidence": 0.0,
            "key_emotions": [],
            "summary": "",
        }

    if len(chunks) == 1:
        return analyze_review(chunks[0])

    results = []
    for i, chunk in enumerate(chunks):
        log.debug("Analyzing chunk %d/%d", i + 1, len(chunks))
        result = analyze_review(chunk)
        results.append(result)

    # Merge: use most common sentiment, average confidence, combine summaries
    sentiments = [r["sentiment"] for r in results]
    from collections import Counter
    most_common_sentiment = Counter(sentiments).most_common(1)[0][0]

    avg_confidence = sum(r["confidence"] for r in results) / len(results)

    # Collect unique emotions
    all_emotions: list[str] = []
    for r in results:
        for e in r.get("key_emotions", []):
            if e not in all_emotions:
                all_emotions.append(e)

    merged_summary = " ".join(r["summary"] for r in results if r["summary"])

    return {
        "sentiment": most_common_sentiment,
        "confidence": round(avg_confidence, 2),
        "key_emotions": all_emotions[:3],
        "summary": merged_summary[:500],
    }
