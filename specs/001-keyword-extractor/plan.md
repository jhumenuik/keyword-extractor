# Implementation Plan: Python Keyword Extractor (Google Ads API)

**Branch**: `001-keyword-extractor` | **Date**: 2026-02-03 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-keyword-extractor/spec.md`

## Summary

Build a CLI tool that crawls a target domain to discover URLs, queries the Google Ads KeywordPlanIdeaService for keyword ideas using each URL as a seed, and exports aggregated results to a CSV file. The tool enforces domain boundaries, normalizes URLs, implements rate limiting with exponential backoff, and supports resume capability for interrupted runs.

## Technical Context

**Language/Version**: Python 3.12+
**Primary Dependencies**: google-ads (v25+), requests, beautifulsoup4, pandas, tenacity (retry logic)
**Storage**: File-based only (CSV output, JSON cache for resume)
**Testing**: pytest with pytest-mock for mocking
**Target Platform**: Cross-platform CLI (Windows, Linux, macOS)
**Project Type**: Single project (CLI tool)
**Performance Goals**: Process 500 URLs within 30 minutes (excluding rate limit delays)
**Constraints**: Sequential API calls only, 1-second minimum delay between requests
**Scale/Scope**: Single domain per run, up to 500 URLs default, max depth 3

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Compliance Notes |
|-----------|--------|------------------|
| I. Credentials-From-Files-Only | ✅ PASS | Load from secret.json + refresh.json; use load_from_dict() |
| II. Domain-Bound Crawling | ✅ PASS | Exact hostname match; strip query/fragments; normalize; dedupe |
| III. Resilient API Integration | ✅ PASS | Exponential backoff with jitter; 3 retries; partial save on quota exhaustion |
| IV. Structured Output | ✅ PASS | Pandas DataFrame → CSV with exact column order; UTF-8 encoding |
| V. Bounded Crawl Scope | ✅ PASS | --max-pages (500), --max-depth (3), --sleep (1s), sequential only |
| VI. Secrets Isolation | ✅ PASS | Never log credentials; .gitignore; actionable error messages |
| VII. Testability | ✅ PASS | Injectable dependencies; pure URL functions; mocked tests |

**Gate Status**: PASS - All principles satisfied

## Project Structure

### Documentation (this feature)

```text
specs/001-keyword-extractor/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (CLI contract)
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
src/
├── __init__.py
├── cli.py               # CLI entry point and argument parsing
├── config.py            # Configuration and environment handling
├── credentials.py       # Credential loading and validation
├── crawler.py           # Web crawler with BFS, URL normalization
├── url_utils.py         # Pure URL normalization functions
├── keyword_fetcher.py   # Google Ads API integration
├── rate_limiter.py      # Rate limiting and backoff logic
├── exporter.py          # DataFrame aggregation and CSV export
└── cache.py             # Resume cache management

tests/
├── __init__.py
├── unit/
│   ├── __init__.py
│   ├── test_url_utils.py        # URL normalization tests
│   ├── test_credentials.py      # Credential loading tests
│   ├── test_rate_limiter.py     # Rate limiter tests
│   └── test_exporter.py         # Export logic tests
├── integration/
│   ├── __init__.py
│   ├── test_crawler.py          # Crawler with mocked HTTP
│   ├── test_keyword_fetcher.py  # API with mocked client
│   └── test_end_to_end.py       # Full pipeline test
└── fixtures/
    ├── html/                    # Sample HTML pages
    ├── api_responses/           # Mocked API responses
    └── credentials/             # Test credential files

keyword_extractor.py     # Main entry script
requirements.txt         # Dependencies
.gitignore              # Exclude credentials
```

**Structure Decision**: Single project structure selected. CLI tool with modular components for testability per Constitution Principle VII.

## Complexity Tracking

No violations requiring justification. Design adheres to all constitution principles.

---

## Implementation Phases

### Phase 1: Foundation (Epic: Project Setup)

**Goal**: Establish project structure, dependencies, and core utilities

#### Story 1.1: Project Scaffolding
- **T1.1.1**: Create directory structure (src/, tests/, fixtures/)
- **T1.1.2**: Create requirements.txt with pinned dependencies
- **T1.1.3**: Create .gitignore (exclude *.json credentials, __pycache__, *.csv)
- **T1.1.4**: Create keyword_extractor.py entry script skeleton

#### Story 1.2: URL Utilities (Pure Functions)
- **T1.2.1**: Implement `normalize_url()` - lowercase scheme/host, strip query/fragment/trailing slash
- **T1.2.2**: Implement `is_same_domain()` - exact hostname comparison
- **T1.2.3**: Implement `resolve_relative_url()` - convert relative to absolute
- **T1.2.4**: Write unit tests for URL utilities (test_url_utils.py)

**Checkpoint 1**: URL normalization verified with 100% test coverage

---

### Phase 2: Configuration & Credentials (Epic: Authentication)

**Goal**: Secure credential handling and CLI configuration

#### Story 2.1: Credential Loader
- **T2.1.1**: Implement `load_credentials()` - read secret.json + refresh.json
- **T2.1.2**: Implement credential validation (required fields check)
- **T2.1.3**: Build dict compatible with GoogleAdsClient.load_from_dict()
- **T2.1.4**: Implement secure error messages (no credential values leaked)
- **T2.1.5**: Write unit tests for credential loading (test_credentials.py)

#### Story 2.2: CLI and Configuration
- **T2.2.1**: Implement argparse CLI with all arguments per FR-001 to FR-013
- **T2.2.2**: Implement environment variable fallback for customer_id
- **T2.2.3**: Implement structured logging with --log-level support
- **T2.2.4**: Write configuration validation (fail fast on invalid args)

**Checkpoint 2**: CLI accepts all arguments; credentials load without logging secrets

---

### Phase 3: Web Crawler (Epic: URL Discovery)

**Goal**: BFS crawler with domain enforcement and deduplication

#### Story 3.1: HTTP Session
- **T3.1.1**: Create requests Session with configurable User-Agent
- **T3.1.2**: Implement timeout and retry logic (3 retries, 5s delay)
- **T3.1.3**: Implement Content-Type checking (skip non-HTML)

#### Story 3.2: Link Extraction
- **T3.2.1**: Implement BeautifulSoup link extraction from `<a href>`
- **T3.2.2**: Implement relative-to-absolute URL conversion
- **T3.2.3**: Implement domain filtering (same hostname only)

#### Story 3.3: BFS Crawl Queue
- **T3.3.1**: Implement BFS queue with depth tracking
- **T3.3.2**: Implement --max-pages limit enforcement
- **T3.3.3**: Implement --max-depth limit enforcement
- **T3.3.4**: Implement URL deduplication (set of normalized URLs)
- **T3.3.5**: Implement crawl delay (--sleep between requests)

#### Story 3.4: Crawler Integration Tests
- **T3.4.1**: Create HTML fixtures for test pages
- **T3.4.2**: Write integration tests with mocked HTTP (test_crawler.py)

**Checkpoint 3**: Crawler discovers and deduplicates URLs within domain bounds

---

### Phase 4: Google Ads Integration (Epic: Keyword Fetching)

**Goal**: Query KeywordPlanIdeaService and parse responses

#### Story 4.1: API Client Setup
- **T4.1.1**: Initialize GoogleAdsClient with load_from_dict()
- **T4.1.2**: Configure use_proto_plus=True

#### Story 4.2: Keyword Request Builder
- **T4.2.1**: Build generate_keyword_ideas request with url_seed
- **T4.2.2**: Configure geo_target_constants from --location-id
- **T4.2.3**: Configure language from --language-id
- **T4.2.4**: Set keyword_plan_network to GOOGLE_SEARCH

#### Story 4.3: Response Parser
- **T4.3.1**: Extract keyword text from response
- **T4.3.2**: Extract avg_monthly_searches (handle nulls)
- **T4.3.3**: Extract competition level (enum to string)
- **T4.3.4**: Extract bid values and convert from micros (÷1,000,000)
- **T4.3.5**: Build normalized KeywordIdea records

#### Story 4.4: API Integration Tests
- **T4.4.1**: Create mocked API response fixtures
- **T4.4.2**: Write integration tests with mocked client (test_keyword_fetcher.py)

**Checkpoint 4**: Keyword ideas extracted and normalized for any URL

---

### Phase 5: Rate Limiting & Resilience (Epic: Error Handling)

**Goal**: Implement rate limiting and retry logic

#### Story 5.1: Rate Limiter
- **T5.1.1**: Implement token bucket rate limiter (--requests-per-minute)
- **T5.1.2**: Implement sleep enforcement between API calls
- **T5.1.3**: Write unit tests for rate limiter (test_rate_limiter.py)

#### Story 5.2: Retry Logic
- **T5.2.1**: Implement exponential backoff with jitter for 429 errors
- **T5.2.2**: Implement retry for 5xx errors (max 3 attempts)
- **T5.2.3**: Implement skip-and-continue for non-retryable errors
- **T5.2.4**: Implement error collection for summary report

#### Story 5.3: Quota Exhaustion Handling
- **T5.3.1**: Detect quota exhaustion from API response
- **T5.3.2**: Trigger partial save on quota exhaustion
- **T5.3.3**: Exit gracefully with clear message

**Checkpoint 5**: Rate limiting works; errors handled with retries; partial save on quota

---

### Phase 6: Output & Export (Epic: CSV Generation)

**Goal**: Aggregate results and export to CSV

#### Story 6.1: DataFrame Aggregation
- **T6.1.1**: Collect keyword ideas into list of dicts
- **T6.1.2**: Build Pandas DataFrame with exact column order
- **T6.1.3**: Handle missing values (empty string for text, 0 for numeric)

#### Story 6.2: Sorting and Export
- **T6.2.1**: Sort by Source URL ascending, then Avg Monthly Searches descending
- **T6.2.2**: Export to CSV with UTF-8 encoding and header
- **T6.2.3**: Write unit tests for export logic (test_exporter.py)

**Checkpoint 6**: CSV output matches specification exactly

---

### Phase 7: Resume Capability (Epic: State Persistence)

**Goal**: Support interrupted run resumption

#### Story 7.1: Cache Management
- **T7.1.1**: Implement cache file format (JSON with processed URLs + keywords)
- **T7.1.2**: Implement cache loading on startup (--cache-file)
- **T7.1.3**: Implement cache saving after each URL processed
- **T7.1.4**: Report skipped URLs count on resume

**Checkpoint 7**: Resume skips already-processed URLs

---

### Phase 8: Integration & Polish (Epic: End-to-End)

**Goal**: Full pipeline integration and documentation

#### Story 8.1: Main Orchestration
- **T8.1.1**: Wire all components in keyword_extractor.py main()
- **T8.1.2**: Implement progress logging (every 10 URLs)
- **T8.1.3**: Implement error summary at end of run

#### Story 8.2: End-to-End Testing
- **T8.2.1**: Create end-to-end test with mocked HTTP and API
- **T8.2.2**: Verify CSV output matches expected format
- **T8.2.3**: Verify resume works correctly

#### Story 8.3: Documentation
- **T8.3.1**: Add usage docstring to keyword_extractor.py
- **T8.3.2**: Verify requirements.txt installs cleanly

**Checkpoint 8**: Full tool works end-to-end; tests pass; documentation complete

---

## Critical Path

```
Phase 1 (Foundation)
    ↓
Phase 2 (Config/Credentials)
    ↓
Phase 3 (Crawler) ←──────────┐
    ↓                        │
Phase 4 (Google Ads API)     │ Parallel possible
    ↓                        │
Phase 5 (Rate Limiting) ←────┘
    ↓
Phase 6 (Export)
    ↓
Phase 7 (Resume)
    ↓
Phase 8 (Integration)
```

**Critical Path**: Phases 1→2→3→4→5→6→8 (Resume is P4, can be deferred)

---

## Test Strategy

### Unit Tests (tests/unit/)
- **test_url_utils.py**: URL normalization, domain matching, relative resolution
- **test_credentials.py**: Credential loading, validation, error messages
- **test_rate_limiter.py**: Token bucket, backoff calculation
- **test_exporter.py**: DataFrame building, sorting, CSV format

### Integration Tests (tests/integration/)
- **test_crawler.py**: HTTP mocking with responses library; HTML fixtures
- **test_keyword_fetcher.py**: Mocked GoogleAdsClient; recorded API responses
- **test_end_to_end.py**: Full pipeline with all external deps mocked

### Test Fixtures (tests/fixtures/)
- **html/**: Sample HTML pages with various link patterns
- **api_responses/**: JSON files with sample API responses
- **credentials/**: Test credential files (fake values)

---

## Dependencies (requirements.txt)

```text
google-ads>=25.0.0,<26.0.0
requests>=2.31.0,<3.0.0
beautifulsoup4>=4.12.0,<5.0.0
pandas>=2.0.0,<3.0.0
tenacity>=8.2.0,<9.0.0
lxml>=5.0.0,<6.0.0

# Testing
pytest>=8.0.0,<9.0.0
pytest-mock>=3.12.0,<4.0.0
responses>=0.25.0,<1.0.0
```

---

## Milestones

| Milestone | Phases | Deliverable | Success Criteria |
|-----------|--------|-------------|------------------|
| M1: Core Utils | 1-2 | URL utils, credentials | Unit tests pass |
| M2: Crawler | 3 | Working crawler | Discovers URLs within domain |
| M3: API Integration | 4-5 | Keyword fetching | Extracts keywords with retry |
| M4: MVP | 6-8 | Complete tool | End-to-end test passes |
| M5: Resume | 7 | Resume capability | Interrupted runs resume correctly |
