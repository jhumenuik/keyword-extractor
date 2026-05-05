# Data Model: Python Keyword Extractor

**Date**: 2026-02-03
**Feature**: 001-keyword-extractor

## Overview

This document defines the data structures used in the Keyword Extractor tool. All entities are runtime objects (no database persistence).

---

## Entities

### 1. CredentialSet

Holds Google Ads API credentials loaded from files.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| client_id | string | Yes | OAuth2 client ID |
| client_secret | string | Yes | OAuth2 client secret |
| developer_token | string | Yes | Google Ads API developer token |
| refresh_token | string | Yes | OAuth2 refresh token |
| login_customer_id | string | No | MCC account ID (for manager accounts) |

**Source Files**:
- `secret.json`: client_id, client_secret, developer_token
- `refresh.json`: refresh_token
- CLI/env: login_customer_id

**Validation Rules**:
- All required fields must be non-empty strings
- No whitespace-only values
- Fields must not contain newlines

---

### 2. CrawlConfig

Runtime configuration from CLI arguments and environment.

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| domain | string | (required) | Seed URL or domain |
| customer_id | string | (required) | Google Ads customer ID |
| login_customer_id | string | None | MCC login customer ID |
| max_pages | int | 500 | Maximum URLs to crawl |
| max_depth | int | 3 | Maximum crawl depth |
| location_id | int | 2840 | Geo target constant ID |
| language_id | int | 1000 | Language constant ID |
| output | string | "keyword_opportunities.csv" | Output file path |
| sleep | float | 1.0 | Seconds between requests |
| requests_per_minute | int | 60 | API rate limit |
| user_agent | string | (default UA) | HTTP User-Agent |
| log_level | string | "INFO" | Logging level |
| cache_file | string | None | Resume cache file path |

**Validation Rules**:
- domain must be valid HTTP/HTTPS URL
- customer_id must be numeric string (10 digits)
- max_pages must be >= 1
- max_depth must be >= 0
- location_id and language_id must be positive integers
- sleep must be >= 0
- requests_per_minute must be >= 1

---

### 3. CrawledURL

Represents a URL discovered during crawling.

| Field | Type | Description |
|-------|------|-------------|
| original_url | string | URL as found in HTML |
| normalized_url | string | URL after normalization |
| depth | int | Crawl depth from seed (0 = seed) |
| status | enum | pending, crawled, failed, skipped |
| error_message | string | Error details if failed |

**State Transitions**:
```
pending → crawled (successful fetch)
pending → failed (HTTP error after retries)
pending → skipped (non-HTML content type)
```

**Normalization Applied**:
1. Resolve relative to absolute
2. Lowercase scheme and hostname
3. Strip query parameters
4. Strip fragment
5. Remove trailing slash (except root)

---

### 4. KeywordIdea

A keyword opportunity returned from the API.

| Field | Type | Description |
|-------|------|-------------|
| source_url | string | Normalized URL that generated this idea |
| keyword | string | Keyword text |
| avg_monthly_searches | int | Average monthly search volume (0 if null) |
| competition | string | Competition level: LOW, MEDIUM, HIGH, UNKNOWN |
| low_bid | float | Low top-of-page bid in currency units |
| high_bid | float | High top-of-page bid in currency units |

**Derived From API Response**:
- `keyword` ← `result.text`
- `avg_monthly_searches` ← `result.keyword_idea_metrics.avg_monthly_searches` or 0
- `competition` ← `result.keyword_idea_metrics.competition.name`
- `low_bid` ← `result.keyword_idea_metrics.low_top_of_page_bid_micros / 1_000_000`
- `high_bid` ← `result.keyword_idea_metrics.high_top_of_page_bid_micros / 1_000_000`

---

### 5. CrawlState

Runtime state for the crawling process.

| Field | Type | Description |
|-------|------|-------------|
| seed_hostname | string | Hostname from seed URL (for domain filtering) |
| visited_urls | set[string] | Set of normalized URLs already visited |
| pending_queue | deque[CrawledURL] | BFS queue of URLs to process |
| keywords | list[KeywordIdea] | Collected keyword ideas |
| errors | dict[string, string] | URL → error message mapping |
| crawl_count | int | Number of pages crawled |
| api_count | int | Number of API calls made |

**Invariants**:
- `len(visited_urls) <= max_pages`
- All URLs in `visited_urls` have the same hostname as `seed_hostname`
- No URL appears in both `pending_queue` and `visited_urls`

---

### 6. CacheFile

Persistent cache for resume capability.

| Field | Type | Description |
|-------|------|-------------|
| version | int | Cache format version (currently 1) |
| domain | string | Original seed domain |
| processed_urls | list[string] | URLs with completed API calls |
| keywords | list[KeywordIdea] | All collected keywords |
| errors | dict[string, string] | URL → error mapping |
| last_updated | string | ISO 8601 timestamp |

**File Format**: JSON

**Version Migration**:
- Version 1 (current): Full schema as documented
- Future versions will include migration logic

---

### 7. ExtractionResult

Final result of the extraction process.

| Field | Type | Description |
|-------|------|-------------|
| keywords | list[KeywordIdea] | All collected keywords |
| urls_crawled | int | Total URLs crawled |
| urls_processed | int | URLs successfully processed via API |
| total_keywords | int | Total keyword ideas collected |
| errors | dict[string, string] | URL → error mapping |
| partial | bool | True if run was interrupted (quota/error) |
| output_path | string | Path to output CSV file |

---

## Relationships

```
CrawlConfig
    │
    ├── CredentialSet (1:1)
    │
    └── CrawlState (1:1)
            │
            ├── CrawledURL (1:many)
            │       │
            │       └── KeywordIdea (1:many per URL)
            │
            └── CacheFile (0:1, if resume enabled)

ExtractionResult ← aggregated from CrawlState
```

---

## Output Schema (CSV)

**File**: `keyword_opportunities.csv`

| Column | Type | Description |
|--------|------|-------------|
| Source URL | string | Normalized URL that generated the keyword |
| Keyword Idea | string | Keyword text |
| Avg Monthly Searches | int | Search volume (0 if unknown) |
| Competition | string | LOW, MEDIUM, HIGH, or UNKNOWN |
| Low Top of Page Bid | float | Low bid in currency units |
| High Top of Page Bid | float | High bid in currency units |

**Sort Order**:
1. Source URL (ascending, alphabetical)
2. Avg Monthly Searches (descending)

**Encoding**: UTF-8 with BOM

**Example**:
```csv
Source URL,Keyword Idea,Avg Monthly Searches,Competition,Low Top of Page Bid,High Top of Page Bid
https://example.com,example keyword,1000,MEDIUM,0.50,1.25
https://example.com,another keyword,500,LOW,0.25,0.75
https://example.com/about,about example,200,HIGH,1.00,2.50
```
