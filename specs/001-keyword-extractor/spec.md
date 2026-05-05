# Feature Specification: Python Keyword Extractor (Google Ads API)

**Feature Branch**: `001-keyword-extractor`
**Created**: 2026-02-03
**Status**: Draft
**Input**: CLI tool that crawls a domain, extracts URLs, queries Google Ads KeywordPlanIdeaService per URL, and exports keyword opportunities to CSV

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Basic Keyword Extraction Run (Priority: P1)

As an SEO specialist, I want to provide a domain URL and receive a CSV file containing keyword opportunities discovered from each crawled page, so that I can identify new content opportunities and optimize my site's search visibility.

**Why this priority**: This is the core value proposition. Without successful domain crawling and keyword extraction, the tool provides no value.

**Independent Test**: Can be fully tested by running the tool against a small test domain (5-10 pages) and verifying the output CSV contains valid keyword data with all required columns.

**Acceptance Scenarios**:

1. **Given** valid Google Ads credentials exist in `secret.json` and `refresh.json`, **When** user runs the tool with `--domain https://example.com --customer-id 1234567890`, **Then** the tool crawls the domain, queries keywords for each page, and produces `keyword_opportunities.csv` with all required columns populated.

2. **Given** a domain with 20 unique pages, **When** the tool completes execution, **Then** the output CSV contains keyword ideas from all 20 pages, with each row indicating its source URL.

3. **Given** the same page URL appears with different query parameters (e.g., `/page?a=1` and `/page?b=2`), **When** URLs are processed, **Then** only one normalized URL (`/page`) is queried for keywords.

---

### User Story 2 - Controlled Crawl Scope (Priority: P2)

As an SEO specialist working with large sites, I want to limit the crawl scope by page count and depth, so that I can run targeted extractions without exhausting API quotas or time.

**Why this priority**: Large sites can have thousands of pages. Without scope controls, the tool would be impractical for enterprise sites and could exhaust API quotas.

**Independent Test**: Can be tested by running against a site with 100+ pages using `--max-pages 10 --max-depth 2` and verifying exactly 10 or fewer pages are processed.

**Acceptance Scenarios**:

1. **Given** a domain with 500+ pages, **When** user specifies `--max-pages 50`, **Then** the tool stops crawling after discovering 50 unique URLs and processes only those pages.

2. **Given** a deep site hierarchy, **When** user specifies `--max-depth 2`, **Then** the tool only crawls the seed URL (depth 0), pages linked from it (depth 1), and pages linked from those (depth 2).

3. **Given** `--max-pages 100 --max-depth 1`, **When** the depth limit is reached before the page limit, **Then** crawling stops at the depth limit even if fewer than 100 pages were found.

---

### User Story 3 - Resilient Operation (Priority: P3)

As an SEO specialist, I want the tool to handle errors gracefully and continue processing when individual pages or API calls fail, so that I get maximum results even when some URLs are problematic.

**Why this priority**: Real-world sites have broken links, rate limits occur, and APIs return errors. The tool must be robust to provide practical value.

**Independent Test**: Can be tested by including known 404 URLs in a test crawl and verifying the tool logs errors but continues processing other URLs and produces partial results.

**Acceptance Scenarios**:

1. **Given** a crawled URL returns HTTP 404, **When** the tool encounters this error, **Then** it logs the failure, skips the URL, and continues processing remaining URLs.

2. **Given** the Google Ads API returns a rate limit error (429), **When** the tool receives this response, **Then** it waits with exponential backoff and retries the request up to 3 times.

3. **Given** API quota is exhausted mid-run, **When** this occurs, **Then** the tool saves all results collected so far to the output CSV and exits with a clear message indicating partial completion.

---

### User Story 4 - Resume Interrupted Runs (Priority: P4)

As an SEO specialist, I want to resume an interrupted extraction run, so that I don't lose progress or re-process URLs that already succeeded.

**Why this priority**: Long-running extractions may be interrupted. The ability to resume saves time and API quota.

**Independent Test**: Can be tested by interrupting a run mid-execution, restarting with `--cache-file`, and verifying previously processed URLs are skipped.

**Acceptance Scenarios**:

1. **Given** a previous run was interrupted after processing 30 of 100 URLs, **When** user reruns with `--cache-file processed_urls.json`, **Then** the tool skips the 30 already-processed URLs and continues with the remaining 70.

2. **Given** a cache file exists from a prior run, **When** the tool starts, **Then** it loads the cache and reports how many URLs will be skipped.

---

### Edge Cases

- **Empty domain**: If the seed URL returns no extractable links, the tool produces a CSV with only keyword data for the seed URL itself.
- **Non-HTML responses**: Pages returning non-HTML content (images, PDFs, JSON) are logged and skipped.
- **Redirect loops**: The crawler detects and breaks redirect loops after 5 redirects for any single URL.
- **Invalid credentials**: If credential files are missing or malformed, the tool exits immediately with an actionable error message before any crawling begins.
- **Zero keywords returned**: If the API returns zero keyword ideas for a URL, no rows are added for that URL (but the URL is marked as processed).
- **Duplicate keywords across URLs**: The same keyword may appear multiple times in the output if discovered from different source URLs (this is intentional for source attribution).

## Requirements *(mandatory)*

### Functional Requirements

#### Input & Configuration

- **FR-001**: System MUST accept `--domain` as a required CLI argument specifying the starting URL or domain.
- **FR-002**: System MUST accept `--customer-id` via CLI argument or `GOOGLE_ADS_CUSTOMER_ID` environment variable (CLI takes precedence).
- **FR-003**: System MUST accept optional `--login-customer-id` via CLI argument or `GOOGLE_ADS_LOGIN_CUSTOMER_ID` environment variable for MCC accounts.
- **FR-004**: System MUST accept `--max-pages` (default: 500) to limit total URLs crawled.
- **FR-005**: System MUST accept `--max-depth` (default: 3) to limit crawl depth from seed URL.
- **FR-006**: System MUST accept `--location-id` (default: 2840 for United States).
- **FR-007**: System MUST accept `--language-id` (default: 1000 for English).
- **FR-008**: System MUST accept `--output` (default: `keyword_opportunities.csv`) for output file path.
- **FR-009**: System MUST accept `--sleep` (default: 1.0 seconds) for base delay between API calls.
- **FR-010**: System MUST accept `--user-agent` (default: standard Python requests UA) for HTTP requests.
- **FR-011**: System MUST accept `--log-level` (default: INFO) with values DEBUG, INFO, WARNING, ERROR.
- **FR-012**: System MUST accept `--cache-file` (optional) for resume capability.
- **FR-013**: System MUST accept `--requests-per-minute` (default: 60) for API rate limiting.

#### Authentication

- **FR-014**: System MUST load credentials from `secret.json` containing `client_id`, `client_secret`, and `developer_token`.
- **FR-015**: System MUST load `refresh_token` from `refresh.json`.
- **FR-016**: System MUST NOT use `google-ads.yaml` for configuration.
- **FR-017**: System MUST construct GoogleAdsClient using `load_from_dict()` method exclusively.
- **FR-018**: System MUST validate all required credential fields are present before proceeding.
- **FR-019**: System MUST fail with actionable error messages if credentials are missing or invalid.
- **FR-020**: System MUST NOT log credential values at any log level.

#### Web Crawling

- **FR-021**: System MUST crawl using HTTP GET requests starting from the seed URL.
- **FR-022**: System MUST extract all `<a href>` links from HTML responses.
- **FR-023**: System MUST convert relative URLs to absolute URLs using the page's base URL.
- **FR-024**: System MUST strip URL fragments (everything after `#`).
- **FR-025**: System MUST strip URL query parameters (everything after `?`).
- **FR-026**: System MUST normalize URLs by lowercasing scheme and hostname.
- **FR-027**: System MUST enforce same-hostname constraint (exact hostname match required).
- **FR-028**: System MUST reject URLs with non-HTTP/HTTPS schemes.
- **FR-029**: System MUST deduplicate URLs after normalization.
- **FR-030**: System MUST use BFS (breadth-first search) crawl order.
- **FR-031**: System MUST follow HTTP redirects but enforce domain constraint on final URL.
- **FR-032**: System MUST log and skip URLs returning HTTP 404.
- **FR-033**: System MUST retry timed-out requests up to 3 times with 5-second delays.
- **FR-034**: System MUST skip non-HTML responses (detect via Content-Type header).
- **FR-035**: System MUST respect `--max-pages` limit on total unique URLs processed.
- **FR-036**: System MUST respect `--max-depth` limit on crawl depth from seed.

#### Google Ads API

- **FR-037**: System MUST call `KeywordPlanIdeaService.generate_keyword_ideas` for each unique URL.
- **FR-038**: System MUST use `url_seed` parameter set to the normalized page URL.
- **FR-039**: System MUST include `geo_target_constants` with the configured `location_id`.
- **FR-040**: System MUST include `language` parameter with the configured `language_id`.
- **FR-041**: System MUST use `GOOGLE_SEARCH` as the default keyword plan network.
- **FR-042**: System MUST use `use_proto_plus=True` as the default client configuration.
- **FR-043**: System MUST convert monetary values from micros to standard currency (divide by 1,000,000).
- **FR-044**: System MUST extract: keyword text, average monthly searches, competition level, low top-of-page bid, high top-of-page bid.

#### Rate Limiting & Error Handling

- **FR-045**: System MUST enforce `--requests-per-minute` limit for API calls.
- **FR-046**: System MUST implement exponential backoff with jitter for rate limit errors (HTTP 429).
- **FR-047**: System MUST retry API errors with 5xx status up to 3 times.
- **FR-048**: System MUST skip URLs with API errors after max retries (log and continue).
- **FR-049**: System MUST save partial results if quota is exhausted.
- **FR-050**: System MUST collect and report error summary at end of run.

#### Output

- **FR-051**: System MUST produce a CSV file with UTF-8 encoding and header row.
- **FR-052**: System MUST include exactly these columns in order: Source URL, Keyword Idea, Avg Monthly Searches, Competition, Low Top of Page Bid, High Top of Page Bid.
- **FR-053**: System MUST sort output by Source URL ascending, then Avg Monthly Searches descending.
- **FR-054**: System MUST use empty string for missing text values and 0 for missing numeric values.

#### Logging & Progress

- **FR-055**: System MUST log progress including: pages crawled, URLs in queue, URLs processed, keywords collected, API errors.
- **FR-056**: System MUST log at intervals (every 10 URLs or configurable) to show progress.

### Key Entities

- **Credential Set**: Contains client_id, client_secret, developer_token, refresh_token. Used to authenticate with Google Ads API.
- **Crawled URL**: A normalized URL discovered during crawling. Attributes: original_url, normalized_url, depth, status (pending/processed/failed).
- **Keyword Idea**: A keyword opportunity from the API. Attributes: source_url, keyword_text, avg_monthly_searches, competition, low_bid, high_bid.
- **Crawl State**: Runtime state including: visited URLs set, pending queue, processed count, error count. Optionally persisted for resume.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Given a site with fewer than 50 pages, the tool completes extraction and produces a valid CSV within 15 minutes (excluding API rate limit delays).
- **SC-002**: 100% of URLs in the output CSV are within the specified domain and have no query parameters or fragments.
- **SC-003**: The tool successfully resumes from a cache file, skipping previously processed URLs with zero duplicate API calls.
- **SC-004**: When rate limited, the tool automatically recovers and continues processing without user intervention.
- **SC-005**: The tool installs and runs successfully in a fresh Python virtual environment using only `requirements.txt`.
- **SC-006**: All credential validation errors produce actionable messages that tell the user exactly which file and field is problematic.
- **SC-007**: Progress logging shows status updates at least every 30 seconds during active processing.
- **SC-008**: The output CSV can be opened and analyzed in standard spreadsheet software without encoding issues.

## Assumptions

- User has already obtained a valid Google Ads API refresh token through the OAuth2 flow (tool does not handle initial authentication).
- User has a Google Ads developer token with appropriate access level.
- The target domain serves HTML content accessible via HTTP/HTTPS without JavaScript rendering requirements.
- The Google Ads API endpoint uses default production settings unless explicitly configured.
