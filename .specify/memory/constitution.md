<!--
SYNC IMPACT REPORT
==================
Version change: 0.0.0 → 1.0.0
Bump rationale: Initial constitution ratification (MAJOR - new project)

Modified principles: N/A (new document)
Added sections:
  - Core Principles (7 principles)
  - Non-Goals
  - Governance
Removed sections: N/A

Templates requiring updates:
  - .specify/templates/plan-template.md: ✅ No changes needed (Constitution Check section
    is generic and will reference this constitution dynamically)
  - .specify/templates/spec-template.md: ✅ No changes needed (template is generic)
  - .specify/templates/tasks-template.md: ✅ No changes needed (template is generic)

Follow-up TODOs: None
-->

# Python Keyword Extractor (Google Ads API) Constitution

## Core Principles

### I. Credentials-From-Files-Only

All Google Ads API credentials MUST be loaded from local JSON files:
- `secret.json`: Contains `client_id`, `client_secret`, `developer_token`
- `refresh.json`: Contains `refresh_token`

GoogleAdsClient MUST be constructed via `load_from_dict()`. The use of `google-ads.yaml`
is explicitly prohibited. This ensures credential sources are explicit and auditable.

### II. Domain-Bound Crawling

The crawler MUST enforce strict domain boundaries:
- URLs outside the seed domain MUST be rejected
- Query parameters MUST be stripped before deduplication
- Fragment identifiers MUST be stripped
- URL normalization MUST lowercase the scheme and hostname
- Trailing slashes MUST be normalized consistently (prefer without)
- Duplicate URLs (post-normalization) MUST be discarded

### III. Resilient API Integration

All Google Ads API calls MUST implement resilience patterns:
- HTTP 429 (rate limit) responses trigger exponential backoff with jitter
- HTTP 5xx errors trigger retry with backoff (max 3 attempts)
- HTTP 404 responses for crawled URLs are logged and skipped (no retry)
- API quota exhaustion MUST halt processing gracefully with partial results saved
- All API errors MUST be logged with request context for debugging

### IV. Structured Output

Output MUST be a Pandas DataFrame exported to `keyword_opportunities.csv` with exactly
these columns in order:
- Source URL
- Keyword Idea
- Avg Monthly Searches
- Competition
- Low Top of Page Bid
- High Top of Page Bid

Empty or null values MUST be represented consistently (empty string for text, 0 for
numeric, or pandas NA). The CSV MUST be UTF-8 encoded with header row.

### V. Bounded Crawl Scope

Crawling MUST be bounded to prevent runaway resource consumption:
- Default maximum URLs to crawl: 100 (configurable via CLI argument)
- Crawl depth MUST be limited (default: 3 levels from seed URL)
- Requests MUST include a minimum delay between fetches (default: 1 second)
- Concurrent requests are NOT permitted (sequential crawling only)
- Robots.txt SHOULD be respected when present

### VI. Secrets Isolation

Credential files MUST NOT be:
- Committed to version control (enforce via .gitignore)
- Logged at any verbosity level
- Included in error messages or stack traces
- Passed via command-line arguments (file paths only)

Credential loading failures MUST produce actionable error messages without revealing
partial credential values.

### VII. Testability

Code MUST be structured for testability:
- External dependencies (HTTP client, Google Ads API client) MUST be injectable
- URL normalization and deduplication logic MUST be pure functions
- Integration tests MAY use mocked API responses
- Unit tests MUST NOT require network access or valid credentials

## Non-Goals

The following are explicitly out of scope for this project:

- **Multi-domain crawling**: The tool processes one domain per invocation
- **Concurrent API requests**: Sequential processing only to respect rate limits
- **Persistent storage**: No database; results written to CSV only
- **Web UI or REST API**: CLI-only interface
- **Historical tracking**: Each run produces independent output; no delta tracking
- **Authentication flows**: Refresh token must be pre-obtained externally
- **Keyword filtering or ranking**: Raw API results only; post-processing is external
- **Proxy or rotation support**: Direct connections only

## Governance

This constitution supersedes all other development guidance for this project. Amendments
require:

1. Documentation of the proposed change and rationale
2. Impact assessment on existing code and tests
3. Version increment per semantic versioning rules:
   - MAJOR: Principle removal or backward-incompatible redefinition
   - MINOR: New principle or material expansion of existing guidance
   - PATCH: Clarifications, wording fixes, non-semantic refinements
4. Update to dependent templates if principle-driven sections change

All code reviews MUST verify compliance with these principles. Violations require
explicit justification documented in the PR description.

**Default API Parameters** (unless overridden by user):
- `location_id`: 2840 (United States)
- `language_id`: 1000 (English)

**Version**: 1.0.0 | **Ratified**: 2026-02-03 | **Last Amended**: 2026-02-03
