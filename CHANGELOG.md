# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-02-03

### Added

#### Core Features
- BFS-based web crawler with configurable depth and page limits
- Google Ads KeywordPlanIdeaService integration using URL seeds
- CSV export with structured columns (Source URL, Keyword Idea, metrics)
- CLI with comprehensive argument support

#### Crawl Controls
- `--max-pages` limit enforcement
- `--max-depth` limit enforcement
- `--sleep` delay between HTTP requests
- Custom `--user-agent` support

#### Resilience
- Token bucket rate limiter (`--requests-per-minute`)
- Exponential backoff with jitter for retryable errors
- Graceful handling of 404 errors
- Redirect loop detection (max 5 redirects)
- Quota exhaustion detection with partial save
- Error summary report at end of run

#### Resume Capability
- JSON-based cache file (`--cache-file`)
- Automatic cache saving after each URL processed
- Resume interrupted runs without re-processing
- Skip count reporting on resume

#### Configuration
- Credential loading from `secret.json` and `refresh.json`
- Environment variable support for customer IDs
- Configuration validation with helpful error messages
- Structured logging with configurable levels

### Technical Details

#### Dependencies
- google-ads >= 25.0.0
- requests >= 2.31.0
- beautifulsoup4 >= 4.12.0
- pandas >= 2.0.0
- tenacity >= 8.2.0
- lxml >= 5.0.0

#### Testing
- 91 tests (unit and integration)
- Mocked HTTP responses using `responses` library
- Mocked Google Ads API for integration tests
- End-to-end pipeline tests

#### Documentation
- README with usage examples
- Quickstart guide
- API reference
- Contributing guidelines

### Security
- Credentials never logged or exposed in error messages
- Separate credential files (not in YAML)
- `.gitignore` excludes credential files and output CSVs

---

## [Unreleased]

### Planned
- Sitemap.xml support for URL discovery
- Concurrent crawling option
- Multiple output formats (JSON, Excel)
- Keyword filtering options
- Progress bar display
