"""
logger.py — Centralized logging configuration.

Provides a single ``get_logger`` factory used by every module, plus
custom exception classes for the pipeline's error taxonomy.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

# ---------------------------------------------------------------------------
# Log directory setup
# ---------------------------------------------------------------------------
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "pipeline.log")

# ---------------------------------------------------------------------------
# Shared formatter
# ---------------------------------------------------------------------------
_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT)


def get_logger(name: str, level: int = logging.DEBUG) -> logging.Logger:
    """
    Return a named logger with console + rotating-file handlers.

    Uses a single shared configuration so all modules log consistently.
    """
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers on repeated calls
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # Console handler — INFO and above
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(_formatter)
    logger.addHandler(console)

    # Rotating file handler — DEBUG and above, 5 MB per file, keep 3 backups
    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(_formatter)
    logger.addHandler(file_handler)

    return logger


# ---------------------------------------------------------------------------
# Custom exception taxonomy
# ---------------------------------------------------------------------------
class PipelineError(Exception):
    """Base exception for the review pipeline."""


class ScrapingError(PipelineError):
    """Raised when web scraping fails."""


class PreprocessingError(PipelineError):
    """Raised when text preprocessing fails."""


class LLMError(PipelineError):
    """Raised when the LLM API call fails."""


class StorageError(PipelineError):
    """Raised when writing output files fails."""
