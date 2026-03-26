# LLM-Powered E-Commerce Review Scraper & Analyzer

A modular Python CLI tool that scrapes product reviews from e-commerce sites, preprocesses the text, and uses an OpenAI-compatible LLM to perform sentiment analysis and summarization on each review.

## Architecture

```text
[User Input: URL]
        │
        ▼
[config.py] ─── Validate URL, load env vars, initialize settings
        │
        ▼
[scraper.py] ─── Bypass Bots (Playwright/curl_cffi) → Fetch HTML → Parse reviews → Paginate
        │
        ▼
[preprocessor.py] ─── Clean text → Fix encoding → Chunk into Token Windows
        │
        ▼
[llm_client.py] ─── Build prompt → Count tokens → Call LLM API (GPT-3.5-turbo)
        │
        ▼
[storage.py] ─── Write CSV / JSON + Generate Run Metadata
        │
        ▼
[logger.py] ─── Console + Rotating File Logs
```

### Module Responsibility

| Module | Role |
|---|---|
| `config.py` | Loads environment variables, validates URLs, and exposes constants. |
| `selectors.py` | CSS selector dictionary for Trustpilot. Swap or edit this file to target another site. |
| `scraper.py` | Fetches HTML, applies advanced bot evasion (Playwright stealth, curl_cffi), parses reviews, and handles retries/Wayback Machine fallbacks. |
| `preprocessor.py` | Cleans text, fixes artifact encoding, chunks long text by token logic, normalizes dates and ratings. |
| `llm_client.py` | Constructs combined sentiment/summary prompts, handles API backoff, tracks tokens, and parses structured JSON responses. |
| `storage.py` | Writes to CSV/JSON schemas and outputs estimated cost/token usage run metadata. |
| `demo_data.py`| Provides offline mock Trustpilot reviews for testing LLM processing without getting rate-limited. |
| `main.py` | CLI entry point integrating the entire pipeline with per-review error boundaries. |

## Chosen Product URL

**Trustpilot Amazon Reviews** (`https://www.trustpilot.com/review/www.amazon.com`) was selected as the target.
- Showcases challenges of modern web scraping, specifically bypassing advanced enterprise security (Cloudflare Turnstile).
- Provides rich, unstructured human sentiment data ideal for LLM processing.
- Supports both a static HTML review structure and JavaScript rendering variations.

## Prerequisites

- Python 3.10+
- Playwright system dependencies (`playwright install chromium`)
- An OpenAI API key (or Groq/compatible provider key)

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd LLM_Interaction_&_Data_Processing

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright Chromium binaries (Required for advanced scraping bypass)
playwright install chromium
```

## Environment Setup

Copy the template and fill in your API key:

```bash
cp .env.example .env
```

Edit `.env`:
```env
OPENAI_API_KEY=sk-your-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-3.5-turbo
MAX_TOKENS_PER_CHUNK=500
OUTPUT_FORMAT=both
REQUEST_DELAY_SECONDS=2
```

> **Using Groq (free alternative):** Change `OPENAI_BASE_URL` to `https://api.groq.com/openai/v1` and use your Groq API key with a Groq model (e.g. `llama3-8b-8192`).

## Usage

### Live Scraping
```bash
python main.py --url "https://www.trustpilot.com/review/www.amazon.com"
```

### Demo Mode (Bypassing Datacenter IP Blocks)
Because datacenter/cloud IPs are often hard-blocked by Trustpilot's Cloudflare network, use the `--demo` flag to bypass the initial network fetch layer and test the core LLM chunking, sentiment analysis, and storage logic using cached data:
```bash
python main.py --url "https://www.trustpilot.com/review/www.amazon.com" --demo
```

## Output Structure

The tool outputs to `./output/` by default.

### CSV (`output/reviews.csv`)
```csv
"review_id","author","date","rating","sentiment","confidence","summary"
"e4f8b9...","John Doe","2023-10-14",5.0,"Positive",0.98,"Customer praises quick shipping..."
```

### JSON (`output/reviews.json`)
```json
[
  {
    "review_id": "a1b2c3d4e5f6",
    "author": "TechEnthusiast99",
    "date": "2024-07-12",
    "rating": 5.0,
    "sentiment": "Positive",
    "confidence": 0.95,
    "key_emotions": "satisfaction, joy, excitement",
    "summary": "Reviewer highly recommends the product for performance."
  }
]
```

### Run Metadata (`output/run_metadata.json`)
```json
{
  "run_timestamp": "2024-07-20T12:00:00+00:00",
  "source_url": "https://www.trustpilot.com/review/www.amazon.com",
  "total_reviews_scraped": 8,
  "successfully_analyzed": 8,
  "failed_reviews": 0,
  "llm_model": "gpt-3.5-turbo",
  "token_usage": { "prompt_tokens": 1727, "completion_tokens": 851 },
  "estimated_cost_usd": 0.00214
}
```

## Running Tests

```bash
python -m pytest tests/ -v
```

The test suite achieves perfect coverage over components using HTML fixtures and `unittest.mock` (preventing actual API calls and network blocking during unit tests).

## Design Choices

| Decision | Rationale |
|---|---|
| **`curl_cffi` & Playwright Stealth** | Replaced standard `requests` to spoof Chrome 110 TLS signatures and injected Javascript stealth modifications to evade generic bot checks. |
| **Config-driven DOM Selectors** | Trustpilot's layout selectors (`article.review`, etc.) are centralized in `selectors.py`. This isolates scraping changes from the app logic. |
| **`tiktoken` chunking** | Exact model-level token counting prevents the LLM API from throwing limit exceptions. |
| **Sentence-boundary Overlap** | Natural language chunking via NLTK prevents chopping contextual sentiment mid-sentence. |
| **Unified LLM Prompting** | Evaluates both sentiment categorizations and summarization constraints simultaneously, halving the API overhead. |
| **Per-review isolating execution** | An error on review \#15 won't interrupt or lose the data processed for the first 14 reviews. |
| **Wayback Machine Fallback** | Deployed a recursive fetch heuristic that queries `archive.org` if real-time Cloudflare CAPTCHAs intercept the crawler explicitly. |

## Known Limitations

1. **Datacenter IP Blocking:** Modern enterprise CDNs (e.g., Cloudflare Turnstile on Trustpilot) evaluate IP reputation alongside TLS framing. Without routing requests out via residential proxies (like ScrapingBee or BrightData), cloud VM executions natively trigger hard 403s/CAPTCHA loops even with stealth headless browsers. 
2. **Infinite Pagination with JS Rendering:** While static pagination is supported, heavy infinite scroll pages strictly require persistent Playwright context manipulation (which is available but heavier to load).
3. **API Rate Limiting:** Although exponential backoff is integrated, processing 100+ reviews concurrently on a free-tier OpenAI/Groq account can trigger aggressive `429 Too Many Requests`. Future implementations should queue these or interface natively with OpenAI's Batch API.

## Scalability & Future Work
- Deploying the architecture within an `asyncio` loop with concurrent workers for the LLM processing phase.
- Porting persistence layers from local flat `.csv` generation into a PostgreSQL/SQLite ORM schema for production API consumption.
- Adding a native integration to BrightData's unblocking Web Scraper API for seamless IP rotation.

---
**License:** MIT
