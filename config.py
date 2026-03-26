"""
config.py — Configuration loader and validator.

Loads all runtime configuration from environment variables (.env file)
and validates that required values are present. Fails fast with clear
error messages if anything is missing.
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load .env file
# ---------------------------------------------------------------------------
load_dotenv()

# ---------------------------------------------------------------------------
# Required configuration
# ---------------------------------------------------------------------------
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

# ---------------------------------------------------------------------------
# Processing settings
# ---------------------------------------------------------------------------
MAX_TOKENS_PER_CHUNK: int = int(os.getenv("MAX_TOKENS_PER_CHUNK", "500"))
OUTPUT_FORMAT: str = os.getenv("OUTPUT_FORMAT", "both")  # csv, json, or both
REQUEST_DELAY_SECONDS: float = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))

# ---------------------------------------------------------------------------
# Internal constants
# ---------------------------------------------------------------------------
MIN_REVIEW_WORDS: int = 3          # Reviews shorter than this are flagged "too_short"
MAX_RETRIES: int = 3               # Retry count for network / API calls
LLM_MAX_COMPLETION_TOKENS: int = 250  # Cap output tokens per API call
TOKEN_ENCODING: str = "cl100k_base"   # tiktoken encoding for GPT-3.5 / GPT-4

# Supported e-commerce domains (extendable)
SUPPORTED_DOMAINS: list[str] = [
    "www.bestbuy.com",
    "bestbuy.com",
    "www.trustpilot.com",
    "trustpilot.com",
]

# User-Agent pool for request rotation
USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
]


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def validate_api_key() -> None:
    """Fail fast if the API key is not configured."""
    if not OPENAI_API_KEY or OPENAI_API_KEY == "your_api_key_here":
        print("ERROR: OPENAI_API_KEY is not set. Create a .env file from .env.example.")
        sys.exit(1)


def validate_url(url: str) -> str:
    """
    Validate and normalize a product URL.

    Returns the validated URL or exits with a clear error.
    """
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        print(f"ERROR: Invalid URL scheme '{parsed.scheme}'. Use http or https.")
        sys.exit(1)

    if parsed.netloc not in SUPPORTED_DOMAINS:
        print(
            f"WARNING: Domain '{parsed.netloc}' is not in the supported list "
            f"{SUPPORTED_DOMAINS}. Proceeding anyway — selectors may not match."
        )

    return url


def validate_output_format() -> None:
    """Validate the OUTPUT_FORMAT setting."""
    valid = {"csv", "json", "both"}
    if OUTPUT_FORMAT not in valid:
        print(f"ERROR: OUTPUT_FORMAT must be one of {valid}, got '{OUTPUT_FORMAT}'.")
        sys.exit(1)
