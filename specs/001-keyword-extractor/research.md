# Research: Python Keyword Extractor (Google Ads API)

**Date**: 2026-02-03
**Feature**: 001-keyword-extractor

## Research Summary

This document captures technology decisions and best practices research for the Keyword Extractor implementation.

---

## 1. Google Ads API Client Configuration

### Decision
Use `google-ads` Python library v25+ with `load_from_dict()` method.

### Rationale
- Constitution Principle I mandates no `google-ads.yaml`
- `load_from_dict()` allows programmatic credential injection
- Version 25+ has stable proto-plus support and improved error handling

### Configuration Dict Structure
```python
{
    "developer_token": "<from secret.json>",
    "client_id": "<from secret.json>",
    "client_secret": "<from secret.json>",
    "refresh_token": "<from refresh.json>",
    "use_proto_plus": True,
    "login_customer_id": "<optional, from CLI>"
}
```

### Alternatives Considered
- `load_from_storage()`: Rejected - requires google-ads.yaml file
- `load_from_env()`: Rejected - requires environment variables for all fields
- Direct gRPC client: Rejected - unnecessary complexity

---

## 2. KeywordPlanIdeaService API Usage

### Decision
Use `generate_keyword_ideas` with `url_seed` parameter.

### API Request Structure
```python
request = client.get_type("GenerateKeywordIdeasRequest")
request.customer_id = customer_id
request.language = f"languageConstants/{language_id}"
request.geo_target_constants.append(f"geoTargetConstants/{location_id}")
request.keyword_plan_network = client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH
request.url_seed.url = page_url
```

### Response Parsing
Key fields from `GenerateKeywordIdeaResult`:
- `text`: Keyword string
- `keyword_idea_metrics.avg_monthly_searches`: Long integer or None
- `keyword_idea_metrics.competition`: Enum (UNSPECIFIED, UNKNOWN, LOW, MEDIUM, HIGH)
- `keyword_idea_metrics.low_top_of_page_bid_micros`: Long integer (divide by 1,000,000)
- `keyword_idea_metrics.high_top_of_page_bid_micros`: Long integer (divide by 1,000,000)

### Rationale
- `url_seed` is the appropriate seed type for page-based keyword discovery
- GOOGLE_SEARCH network provides search-specific metrics
- Micros conversion is standard Google Ads pattern (1 currency unit = 1,000,000 micros)

---

## 3. Web Crawling with requests + BeautifulSoup

### Decision
Use `requests` for HTTP with `BeautifulSoup` (lxml parser) for HTML parsing.

### Rationale
- Simple, well-documented libraries
- No JavaScript rendering needed (per assumptions)
- lxml parser is fastest for BeautifulSoup
- Constitution Principle V requires sequential crawling (no async needed)

### Implementation Pattern
```python
session = requests.Session()
session.headers["User-Agent"] = user_agent

response = session.get(url, timeout=30, allow_redirects=True)
if "text/html" not in response.headers.get("Content-Type", ""):
    return []  # Skip non-HTML

soup = BeautifulSoup(response.text, "lxml")
links = [a.get("href") for a in soup.find_all("a", href=True)]
```

### Alternatives Considered
- Scrapy: Rejected - overkill for sequential crawling; async complexity
- httpx: Considered - no significant advantage for sync use case
- html.parser: Rejected - slower than lxml

---

## 4. URL Normalization

### Decision
Use `urllib.parse` for URL manipulation with custom normalization logic.

### Normalization Rules (per Constitution Principle II)
1. Parse URL with `urlparse()`
2. Lowercase scheme and netloc (hostname)
3. Remove query string (`?...`)
4. Remove fragment (`#...`)
5. Remove trailing slash (unless root path `/`)
6. Reconstruct with `urlunparse()`

### Implementation
```python
from urllib.parse import urlparse, urlunparse, urljoin

def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    normalized = urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        "",  # params
        "",  # query (stripped)
        ""   # fragment (stripped)
    ))
    return normalized
```

### Domain Matching
Exact hostname comparison:
```python
def is_same_domain(url: str, seed_hostname: str) -> bool:
    return urlparse(url).netloc.lower() == seed_hostname.lower()
```

---

## 5. Rate Limiting Strategy

### Decision
Implement token bucket rate limiter with configurable RPM.

### Rationale
- Google Ads API has per-account rate limits
- Token bucket allows burst within limits while enforcing average rate
- Simpler than leaky bucket for this use case

### Implementation Pattern
```python
import time
from threading import Lock

class RateLimiter:
    def __init__(self, requests_per_minute: int):
        self.interval = 60.0 / requests_per_minute
        self.last_request = 0.0
        self.lock = Lock()

    def wait(self):
        with self.lock:
            elapsed = time.monotonic() - self.last_request
            if elapsed < self.interval:
                time.sleep(self.interval - elapsed)
            self.last_request = time.monotonic()
```

---

## 6. Retry Logic with Exponential Backoff

### Decision
Use `tenacity` library for retry logic with jittered exponential backoff.

### Rationale
- `tenacity` is battle-tested and declarative
- Supports custom retry conditions and callbacks
- Cleaner than manual retry loops

### Implementation Pattern
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type
)
from google.ads.googleads.errors import GoogleAdsException

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=60),
    retry=retry_if_exception_type(GoogleAdsException),
    before_sleep=log_retry_attempt
)
def fetch_keywords(client, customer_id, url):
    ...
```

### Error Classification
- **Retry**: 429 (rate limit), 5xx (server error), UNAVAILABLE, RESOURCE_EXHAUSTED
- **Skip**: 400 (bad request), 403 (forbidden), 404 (not found)
- **Abort**: Authentication errors, quota exhausted

---

## 7. CSV Export with Pandas

### Decision
Use Pandas DataFrame for aggregation and CSV export.

### Column Specification (exact order per Constitution Principle IV)
```python
COLUMNS = [
    "Source URL",
    "Keyword Idea",
    "Avg Monthly Searches",
    "Competition",
    "Low Top of Page Bid",
    "High Top of Page Bid"
]
```

### Implementation Pattern
```python
import pandas as pd

df = pd.DataFrame(records, columns=COLUMNS)
df = df.sort_values(
    by=["Source URL", "Avg Monthly Searches"],
    ascending=[True, False]
)
df.to_csv(output_path, index=False, encoding="utf-8")
```

### Missing Value Handling
- Text columns: Empty string `""`
- Numeric columns: `0` (not NaN for spreadsheet compatibility)

---

## 8. Cache File Format for Resume

### Decision
JSON file with processed URLs and collected keywords.

### Format
```json
{
    "version": 1,
    "domain": "https://example.com",
    "processed_urls": ["https://example.com/page1", "https://example.com/page2"],
    "keywords": [
        {
            "source_url": "https://example.com/page1",
            "keyword": "example keyword",
            "avg_monthly_searches": 1000,
            "competition": "MEDIUM",
            "low_bid": 0.50,
            "high_bid": 1.25
        }
    ],
    "errors": {
        "https://example.com/error-page": "HTTP 404"
    },
    "last_updated": "2026-02-03T10:30:00Z"
}
```

### Rationale
- JSON is human-readable and debuggable
- Includes version for future format changes
- Stores both processed URLs and keywords for full resume
- Error tracking enables reporting

---

## 9. Logging Strategy

### Decision
Use Python `logging` module with structured format.

### Format
```
2026-02-03 10:30:00 INFO [crawler] Crawled 10/50 URLs, queue: 25, keywords: 150
2026-02-03 10:30:05 WARNING [api] Rate limited, backing off 5s
2026-02-03 10:30:10 ERROR [api] Failed URL https://example.com/page: UNAVAILABLE
```

### Log Levels
- DEBUG: Individual URL processing, response details
- INFO: Progress updates, start/end messages
- WARNING: Retries, rate limits, skipped URLs
- ERROR: Failed URLs, API errors

### Progress Logging
Log every 10 URLs or 30 seconds (whichever comes first).

---

## 10. Error Summary Report

### Decision
Collect errors during run and report at end.

### Report Format (stdout at end of run)
```
=== Extraction Complete ===
URLs crawled: 45
URLs processed (API): 42
Keywords collected: 1,250
Errors: 3
  - HTTP 404: 2 URLs
  - API UNAVAILABLE: 1 URL

Output: keyword_opportunities.csv (1,250 rows)
```

### Rationale
- Provides actionable summary without scrolling logs
- Separates crawl errors from API errors
- Confirms output file location and size
