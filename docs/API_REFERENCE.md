# API Reference

This document describes the public API of the keyword extractor modules.

## Table of Contents

- [Configuration](#configuration)
- [Crawler](#crawler)
- [Keyword Fetcher](#keyword-fetcher)
- [Exporter](#exporter)
- [Cache](#cache)
- [Rate Limiter](#rate-limiter)
- [URL Utilities](#url-utilities)
- [Credentials](#credentials)

---

## Configuration

### `src.config.CrawlConfig`

Main configuration dataclass for the extraction pipeline.

```python
from src.config import CrawlConfig

config = CrawlConfig(
    domain="https://example.com",
    customer_id="1234567890",
    max_pages=500,
    max_depth=3,
    location_id=2840,
    language_id=1000,
    output="keyword_opportunities.csv",
    sleep=1.0,
    requests_per_minute=60,
    user_agent=None,
    log_level="INFO",
    cache_file=None,
)
```

#### Attributes

| Attribute | Type | Default | Description |
|-----------|------|---------|-------------|
| `domain` | `str` | (required) | Starting URL for crawl |
| `customer_id` | `str` | (required) | Google Ads customer ID |
| `login_customer_id` | `str \| None` | `None` | MCC login customer ID |
| `max_pages` | `int` | `500` | Maximum URLs to crawl |
| `max_depth` | `int` | `3` | Maximum crawl depth |
| `location_id` | `int` | `2840` | Geo target constant ID |
| `language_id` | `int` | `1000` | Language constant ID |
| `output` | `str` | `"keyword_opportunities.csv"` | Output file path |
| `sleep` | `float` | `1.0` | Delay between HTTP requests |
| `requests_per_minute` | `int` | `60` | API rate limit |
| `user_agent` | `str \| None` | `None` | Custom User-Agent |
| `log_level` | `str` | `"INFO"` | Logging verbosity |
| `cache_file` | `str \| None` | `None` | Cache file for resume |
| `seed_hostname` | `str` | (computed) | Extracted hostname from domain |

### `src.config.ConfigError`

Exception raised when configuration is invalid.

```python
from src.config import ConfigError

try:
    config = CrawlConfig(domain="invalid", customer_id="123")
except ConfigError as e:
    print(f"Configuration error: {e}")
```

---

## Crawler

### `src.crawler.Crawler`

BFS web crawler with configurable limits.

```python
from src.crawler import Crawler
from src.config import CrawlConfig

config = CrawlConfig(domain="https://example.com", customer_id="1234567890")
crawler = Crawler(config)
result = crawler.crawl()

print(f"Found {len(result.urls)} URLs")
print(f"Errors: {result.errors}")
```

#### Methods

##### `crawl() -> CrawlResult`

Crawls the domain and returns discovered URLs.

**Returns:** `CrawlResult` with `urls` list and `errors` list.

### `src.crawler.CrawlResult`

Result of a crawl operation.

```python
@dataclass
class CrawlResult:
    urls: list[str]      # Discovered URLs
    errors: list[str]    # Error messages
```

---

## Keyword Fetcher

### `src.keyword_fetcher.KeywordFetcher`

Fetches keyword ideas from Google Ads API.

```python
from src.keyword_fetcher import KeywordFetcher, create_google_ads_client

client = create_google_ads_client(client_config)
fetcher = KeywordFetcher(
    client=client,
    customer_id="1234567890",
    location_id=2840,
    language_id=1000,
)

keywords = fetcher.fetch_keywords("https://example.com/page")
for kw in keywords:
    print(f"{kw.keyword}: {kw.avg_monthly_searches} searches/month")
```

#### Constructor Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `client` | `GoogleAdsClient` | (required) | Initialized API client |
| `customer_id` | `str` | (required) | 10-digit customer ID |
| `location_id` | `int` | `2840` | Geo target constant |
| `language_id` | `int` | `1000` | Language constant |

#### Methods

##### `fetch_keywords(url: str) -> list[KeywordIdea]`

Fetches keyword ideas for a URL using URL seed.

**Parameters:**
- `url`: URL to get keyword ideas for

**Returns:** List of `KeywordIdea` instances

**Raises:** `GoogleAdsException` for non-retryable API errors

### `src.keyword_fetcher.KeywordIdea`

Normalized keyword data.

```python
@dataclass
class KeywordIdea:
    source_url: str            # URL that generated this keyword
    keyword: str               # The keyword text
    avg_monthly_searches: int  # Average monthly search volume
    competition: str           # LOW, MEDIUM, HIGH, or UNKNOWN
    low_bid: float            # Low top-of-page bid estimate (USD)
    high_bid: float           # High top-of-page bid estimate (USD)
```

### `src.keyword_fetcher.create_google_ads_client`

Creates a GoogleAdsClient from configuration dict.

```python
from src.keyword_fetcher import create_google_ads_client

client_config = {
    "client_id": "...",
    "client_secret": "...",
    "developer_token": "...",
    "refresh_token": "...",
    "use_proto_plus": True,
}
client = create_google_ads_client(client_config)
```

---

## Exporter

### `src.exporter.KeywordRecord`

Record for CSV export.

```python
from src.exporter import KeywordRecord

record = KeywordRecord(
    source_url="https://example.com",
    keyword="test keyword",
    avg_monthly_searches=1000,
    competition="MEDIUM",
    low_bid=0.50,
    high_bid=1.25,
)

# Convert to dict for DataFrame
d = record.to_dict()
```

### `src.exporter.build_dataframe`

Builds a pandas DataFrame from keyword records.

```python
from src.exporter import build_dataframe, KeywordRecord

records = [
    KeywordRecord("https://example.com", "keyword1", 1000, "MEDIUM", 0.5, 1.0),
    KeywordRecord("https://example.com", "keyword2", 500, "LOW", 0.3, 0.8),
]
df = build_dataframe(records)
```

### `src.exporter.sort_dataframe`

Sorts DataFrame by Source URL (ascending), then Avg Monthly Searches (descending).

```python
from src.exporter import sort_dataframe

sorted_df = sort_dataframe(df)
```

### `src.exporter.export_to_csv`

Exports DataFrame to CSV with UTF-8 encoding.

```python
from src.exporter import export_to_csv

export_to_csv(df, "output.csv")
```

### `src.exporter.COLUMNS`

List of column names in required order:

```python
COLUMNS = [
    "Source URL",
    "Keyword Idea",
    "Avg Monthly Searches",
    "Competition",
    "Low Top of Page Bid",
    "High Top of Page Bid",
]
```

---

## Cache

### `src.cache.CacheManager`

Manages cache file for resume capability.

```python
from src.cache import CacheManager

cache = CacheManager(
    cache_path="extraction.cache.json",
    domain="https://example.com"
)

# Check if URL was already processed
if not cache.is_processed(url):
    keywords = fetch_keywords(url)
    cache.add_result(url, keywords=[...])

# Get cached keywords
cached = cache.get_cached_keywords()
```

#### Constructor Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `cache_path` | `str \| None` | Path to cache file (None disables caching) |
| `domain` | `str` | Domain being processed (for validation) |

#### Methods

##### `is_processed(url: str) -> bool`

Returns `True` if URL has been processed.

##### `get_processed_count() -> int`

Returns count of previously processed URLs.

##### `get_cached_keywords() -> list[dict]`

Returns all cached keywords from previous runs.

##### `add_result(url, keywords=None, error=None)`

Adds a processing result to the cache. Automatically saves after each call.

##### `save()`

Manually saves cache to file.

##### `clear()`

Clears all cached data.

---

## Rate Limiter

### `src.rate_limiter.RateLimiter`

Token bucket rate limiter.

```python
from src.rate_limiter import RateLimiter

limiter = RateLimiter(requests_per_minute=60)

# Block until a request can be made
limiter.wait()
make_api_call()
```

#### Constructor Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `requests_per_minute` | `int` | `60` | Maximum requests per minute |

#### Methods

##### `acquire(timeout: float | None = None) -> bool`

Acquires a token, blocking if necessary.

**Parameters:**
- `timeout`: Maximum wait time in seconds (None = wait forever)

**Returns:** `True` if token acquired, `False` if timeout

##### `wait()`

Convenience method that blocks until a token is available.

### `src.rate_limiter.SleepEnforcer`

Ensures minimum delay between requests.

```python
from src.rate_limiter import SleepEnforcer

enforcer = SleepEnforcer(sleep_seconds=1.0)

for url in urls:
    enforcer.wait()  # Ensures 1 second between requests
    fetch(url)
```

---

## URL Utilities

### `src.url_utils.normalize_url`

Normalizes a URL by lowercasing scheme/host and stripping query/fragment.

```python
from src.url_utils import normalize_url

url = normalize_url("HTTPS://Example.COM/Page?a=1#section")
# Returns: "https://example.com/Page"
```

### `src.url_utils.is_same_domain`

Checks if URL belongs to the same domain (exact hostname match).

```python
from src.url_utils import is_same_domain

is_same_domain("https://example.com/page", "example.com")  # True
is_same_domain("https://sub.example.com/page", "example.com")  # False
```

### `src.url_utils.resolve_relative_url`

Converts relative URL to absolute using base URL.

```python
from src.url_utils import resolve_relative_url

url = resolve_relative_url("https://example.com/page/", "../other")
# Returns: "https://example.com/other"
```

### `src.url_utils.is_valid_http_url`

Checks if URL uses HTTP or HTTPS scheme.

```python
from src.url_utils import is_valid_http_url

is_valid_http_url("https://example.com")  # True
is_valid_http_url("javascript:void(0)")   # False
```

### `src.url_utils.extract_hostname`

Extracts hostname from URL.

```python
from src.url_utils import extract_hostname

hostname = extract_hostname("https://Example.COM:8080/page")
# Returns: "example.com"
```

---

## Credentials

### `src.credentials.load_credentials`

Loads credentials from JSON files.

```python
from src.credentials import load_credentials

credentials = load_credentials(
    secret_path="secret.json",
    refresh_path="refresh.json",
    login_customer_id="0987654321",  # Optional
)
```

**Raises:** `CredentialError` if files are missing or invalid

### `src.credentials.build_client_config`

Builds configuration dict for GoogleAdsClient.load_from_dict().

```python
from src.credentials import build_client_config

config = build_client_config(credentials, use_proto_plus=True)
client = GoogleAdsClient.load_from_dict(config)
```

### `src.credentials.validate_customer_id`

Validates and normalizes customer ID format.

```python
from src.credentials import validate_customer_id

customer_id = validate_customer_id("123-456-7890")
# Returns: "1234567890"
```

**Raises:** `CredentialError` if format is invalid

### `src.credentials.CredentialSet`

Dataclass holding credential values.

```python
@dataclass
class CredentialSet:
    client_id: str
    client_secret: str
    developer_token: str
    refresh_token: str
    login_customer_id: str | None = None
```

### `src.credentials.CredentialError`

Exception raised for credential-related errors.

---

## Orchestrator

### `src.orchestrator.run_extraction`

Runs the full keyword extraction pipeline.

```python
from src.orchestrator import run_extraction
from src.config import CrawlConfig

config = CrawlConfig(
    domain="https://example.com",
    customer_id="1234567890",
)
client_config = {...}  # Google Ads client config

result = run_extraction(config, client_config)

print(f"Crawled: {result.urls_crawled}")
print(f"Processed: {result.urls_processed}")
print(f"Keywords: {result.total_keywords}")
```

### `src.orchestrator.ExtractionResult`

Result of the extraction pipeline.

```python
@dataclass
class ExtractionResult:
    urls_crawled: int      # Total URLs discovered
    urls_processed: int    # URLs processed in this run
    urls_skipped: int      # URLs skipped (from cache)
    total_keywords: int    # Total keywords collected
    errors: list[str]      # Error messages
    output_path: str       # Path to output CSV
    partial: bool          # True if run was incomplete
```
