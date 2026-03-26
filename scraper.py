"""
scraper.py — Web scraping module for e-commerce product reviews.

Fetches HTML from product review pages, parses individual review blocks,
and handles pagination, retries, bot detection, and polite crawl delays.
"""

import hashlib
import random
import re
import time
from typing import Any

from bs4 import BeautifulSoup
from curl_cffi import requests

from config import MAX_RETRIES, REQUEST_DELAY_SECONDS, USER_AGENTS
from logger import ScrapingError, get_logger
from selectors import ACTIVE_SELECTORS

log = get_logger("scraper")

# ---------------------------------------------------------------------------
# CAPTCHA / bot detection check
# ---------------------------------------------------------------------------

def _check_for_captcha(html: str) -> bool:
    """Return True if the response HTML looks like a CAPTCHA page."""
    
    # If the page actually contains reviews, it's NOT a captcha block, 
    # even if keywords exist in injected headers (like archive.org scripts).
    try:
        if BeautifulSoup(html, "lxml").select(ACTIVE_SELECTORS["review_container"]):
            return False
    except Exception:
        pass

    keywords = ACTIVE_SELECTORS.get("captcha_keywords", "").split(",")
    html_lower = html.lower()
    return any(kw.strip() and kw.strip() in html_lower for kw in keywords)


# ---------------------------------------------------------------------------
# Page fetching (curl_cffi)
# ---------------------------------------------------------------------------

def fetch_page(url: str, session: requests.Session | None = None, is_retry: bool = False) -> str:
    """
    Fetch a single page using curl_cffi to bypass TLS fingerprinting.
    Automatically falls back to Wayback Machine if blocked.

    Raises ScrapingError on failure.
    """
    
    # We use a session with Chrome 110 impersonation
    sess = session or requests.Session(impersonate="chrome110")
    
    try:
        log.info("Fetching %s via curl_cffi...", url)
        # Add random delay and realistic rotation if needed
        resp = sess.get(url, timeout=30)
        
        # Raise for status but safely
        if resp.status_code != 200:
            raise ScrapingError(f"HTTP Error {resp.status_code} for {url}")
            
        html = resp.text
        
        if _check_for_captcha(html):
            if not is_retry and "trustpilot.com" in url:
                archive_url = f"https://web.archive.org/web/2/{url}"
                log.warning("CAPTCHA triggered for %s. Retrying via Wayback Machine at %s", url, archive_url)
                return fetch_page(archive_url, sess, is_retry=True)
            else:
                raise ScrapingError(
                    "CAPTCHA / bot detection triggered. "
                    "The site might require an even more advanced bypass."
                )
            
        log.info("Fetched %s (%d chars)", url, len(html))
        return html
        
    except Exception as exc:
        raise ScrapingError(f"Failed to fetch {url}: {exc}") from exc


# ---------------------------------------------------------------------------
# Review parsing
# ---------------------------------------------------------------------------

def _extract_rating(element) -> float | None:
    """Extract a numeric rating from a review element."""
    if element is None:
        return None

    # Try aria-label like "Rating 4.5 out of 5 stars"
    aria = element.get("aria-label", "") or ""
    match = re.search(r"(\d+\.?\d*)\s*out\s*of\s*5", aria, re.IGNORECASE)
    if match:
        return float(match.group(1))

    # Try class-based rating (e.g. "c-stars-v4-4-5" → 4.5)
    classes = " ".join(element.get("class", []))
    match = re.search(r"(\d)-(\d)", classes)
    if match:
        return float(f"{match.group(1)}.{match.group(2)}")

    # Try text content
    text = element.get_text(strip=True)
    match = re.search(r"(\d+\.?\d*)", text)
    if match:
        val = float(match.group(1))
        if 1.0 <= val <= 5.0:
            return val

    return None


def _extract_text(container, selector: str) -> str | None:
    """Safely extract text from a CSS-selected child element."""
    el = container.select_one(selector)
    return el.get_text(strip=True) if el else None


def _generate_review_id(author: str | None, date: str | None) -> str:
    """Create a deterministic review ID from author + date."""
    raw = f"{author or 'unknown'}|{date or 'unknown'}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def parse_reviews(html: str) -> list[dict[str, Any]]:
    """
    Parse all review blocks from a page's HTML.

    Returns a list of dicts, one per review, with keys:
      author, date, rating, review_title, review_text_raw,
      verified_purchase, review_id
    """
    soup = BeautifulSoup(html, "lxml")
    sel = ACTIVE_SELECTORS
    containers = soup.select(sel["review_container"])

    if not containers:
        log.warning(
            "No review containers found with selector '%s'. "
            "The page structure may have changed.",
            sel["review_container"],
        )
        return []

    reviews: list[dict[str, Any]] = []
    for container in containers:
        author = _extract_text(container, sel["author"])
        date_raw = _extract_text(container, sel["date"])

        # Try datetime attribute first
        date_el = container.select_one(sel["date"])
        date_str = None
        if date_el:
            date_str = date_el.get("datetime") or date_el.get("title") or date_raw

        rating_el = container.select_one(sel["rating"])
        rating = _extract_rating(rating_el)

        title = _extract_text(container, sel["title"])
        text = _extract_text(container, sel["text"])
        
        verified_el = container.select_one(sel["verified"])
        verified = False
        if verified_el:
            v_text = verified_el.get_text(strip=True).lower()
            if "verified" in v_text:
                verified = True
        
        review = {
            "review_id": _generate_review_id(author, date_str),
            "author": author,
            "date": date_str,
            "rating": rating,
            "review_title": title,
            "review_text_raw": text,
            "verified_purchase": verified,
        }
        reviews.append(review)
        log.debug("Parsed review by '%s' (rating=%.1f)", author, rating or 0)

    log.info("Extracted %d reviews from page", len(reviews))
    return reviews


# ---------------------------------------------------------------------------
# Pagination & main entry point
# ---------------------------------------------------------------------------

def _get_next_page_url(html: str, base_url: str) -> str | None:
    """Find the next-page link, if any."""
    soup = BeautifulSoup(html, "lxml")
    next_link = soup.select_one(ACTIVE_SELECTORS["next_page"])
    if next_link and next_link.get("href"):
        href = next_link["href"]
        if href.startswith("http"):
            return href
        # Relative URL
        from urllib.parse import urljoin
        return urljoin(base_url, href)
    return None


def scrape_all_reviews(url: str) -> list[dict[str, Any]]:
    """
    Scrape all reviews from the given product URL, following pagination.

    Returns the full list of review dicts.
    """
    session = requests.Session(impersonate="chrome110")
    all_reviews: list[dict[str, Any]] = []
    current_url: str | None = url
    page_num = 1

    while current_url:
        log.info("Scraping page %d: %s", page_num, current_url)

        try:
            html = fetch_page(current_url, session)
        except ScrapingError as exc:
            log.error("Scraping stopped at page %d: %s", page_num, exc)
            break

        page_reviews = parse_reviews(html)
        if not page_reviews:
            log.info("No reviews found on page %d — stopping pagination.", page_num)
            break

        all_reviews.extend(page_reviews)
        log.info(
            "Collected %d reviews so far (page %d had %d)",
            len(all_reviews), page_num, len(page_reviews),
        )

        current_url = _get_next_page_url(html, current_url)
        if current_url:
            delay = REQUEST_DELAY_SECONDS + random.uniform(0, 1)
            log.debug("Waiting %.1fs before next page…", delay)
            time.sleep(delay)

        page_num += 1

    log.info("Scraping complete. Total reviews: %d", len(all_reviews))
    return all_reviews
