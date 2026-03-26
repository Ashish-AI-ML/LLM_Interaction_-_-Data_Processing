"""
selectors.py — CSS selector configuration for e-commerce review pages.

All site-specific selectors live here so HTML structure changes only
require updating this file — no code changes needed elsewhere.
"""

# ---------------------------------------------------------------------------
# Best Buy review page selectors
# ---------------------------------------------------------------------------
BESTBUY_SELECTORS: dict[str, str] = {
    # Container that wraps a single review
    "review_container": "li.review-item",

    # Individual fields within a review container
    "author":            ".review-item-author .submitter-name span",
    "date":              "time.submission-date",
    "rating":            ".c-stars-v4",
    "title":             ".review-item-title .review-title",
    "text":              ".pre-white-space",
    "verified":          ".c-badge-verified",

    # Pagination
    "next_page":         "a.sku-list-page-next",

    # CAPTCHA detection keywords in response body
    "captcha_keywords":  "captcha,robot,verify you are human,access denied",
}

# ---------------------------------------------------------------------------
# Trustpilot review page selectors
# ---------------------------------------------------------------------------
TRUSTPILOT_SELECTORS: dict[str, str] = {
    # Container that wraps a single review
    "review_container": "article[data-service-review-card-paper='true']",

    # Individual fields within a review container
    "author":            "span[data-consumer-name-typography='true']",
    "date":              "time[data-service-review-date-time-ago='true']",
    "rating":            "img[alt*='Rated']",
    "title":             "h2",
    "text":              "p[data-service-review-text-typography='true']",
    "verified":          "div[data-review-source='true']", # We'll check if text contains "Verified"

    # Pagination
    "next_page":         "a[name='pagination-button-next']",

    # CAPTCHA detection keywords in response body
    "captcha_keywords":  "cloudflare,captcha,robot,verify you are human,access denied,please verify",
}

# ---------------------------------------------------------------------------
# Active selector set — change this to swap target sites
# ---------------------------------------------------------------------------
ACTIVE_SELECTORS: dict[str, str] = TRUSTPILOT_SELECTORS
