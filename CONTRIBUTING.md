# Contributing to Python Keyword Extractor

Thank you for your interest in contributing to this project! This document provides guidelines and information for contributors.

## Table of Contents

- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Code Style](#code-style)
- [Testing](#testing)
- [Pull Request Process](#pull-request-process)
- [Architecture Overview](#architecture-overview)

## Development Setup

### Prerequisites

- Python 3.12 or higher
- Git

### Setting Up the Development Environment

1. **Clone the repository**

```bash
git clone https://github.com/jhumenuik/keyword-extractor.git
cd keyword-extractor
```

2. **Create a virtual environment**

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Verify the setup**

```bash
# Run tests
python -m pytest tests/ -v

# Check CLI
python keyword_extractor.py --help
```

## Project Structure

```
keyword_extractor/
├── keyword_extractor.py    # CLI entry point
├── requirements.txt        # Dependencies
├── README.md              # User documentation
├── CONTRIBUTING.md        # This file
│
├── src/                   # Source code
│   ├── __init__.py       # Package metadata
│   ├── cache.py          # Resume/caching functionality
│   ├── cli.py            # CLI argument parsing
│   ├── config.py         # Configuration management
│   ├── crawler.py        # Web crawler
│   ├── credentials.py    # Credential loading
│   ├── exporter.py       # CSV export
│   ├── keyword_fetcher.py # Google Ads API integration
│   ├── orchestrator.py   # Pipeline orchestration
│   ├── rate_limiter.py   # API rate limiting
│   └── url_utils.py      # URL normalization utilities
│
├── tests/                 # Test suite
│   ├── unit/             # Unit tests
│   ├── integration/      # Integration tests
│   └── fixtures/         # Test data
│
├── docs/                  # Documentation
│   └── API_REFERENCE.md  # API documentation
│
└── specs/                 # Specifications
    └── 001-keyword-extractor/
        ├── spec.md       # Feature specification
        ├── plan.md       # Implementation plan
        ├── tasks.md      # Task breakdown
        └── quickstart.md # Quick start guide
```

## Code Style

### General Guidelines

- Follow PEP 8 style guidelines
- Use type hints for all function signatures
- Write docstrings for all public functions and classes
- Keep functions focused and single-purpose
- Prefer explicit over implicit code

### Type Hints

All public functions must have type hints:

```python
def normalize_url(url: str) -> str:
    """Normalize a URL by lowercasing scheme and host."""
    ...
```

### Docstrings

Use Google-style docstrings:

```python
def fetch_keywords(self, url: str) -> list[KeywordIdea]:
    """
    Fetch keyword ideas for a URL.

    Uses generate_keyword_ideas with url_seed.

    Args:
        url: URL to get keyword ideas for

    Returns:
        List of KeywordIdea instances

    Raises:
        GoogleAdsException: For non-retryable API errors
    """
```

### Imports

Order imports as follows:

1. Standard library imports
2. Third-party imports
3. Local imports

```python
import logging
from dataclasses import dataclass
from typing import Any

import requests
from bs4 import BeautifulSoup

from .config import CrawlConfig
from .url_utils import normalize_url
```

### Error Handling

- Create specific exception classes for different error types
- Never expose sensitive information (credentials) in error messages
- Log errors with appropriate severity levels

```python
class CredentialError(Exception):
    """Raised when credentials are invalid or missing."""
    pass

# Good: Generic error message
raise CredentialError("Missing required field: developer_token")

# Bad: Exposes credential value
raise CredentialError(f"Invalid token: {actual_token}")
```

## Testing

### Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=src --cov-report=html

# Run specific test file
python -m pytest tests/unit/test_url_utils.py -v

# Run specific test
python -m pytest tests/unit/test_url_utils.py::TestNormalizeUrl::test_lowercase_scheme -v
```

### Writing Tests

#### Unit Tests

Unit tests should:
- Test a single function or method
- Use mocks for external dependencies
- Be fast (no network calls, no file I/O)
- Cover edge cases

```python
class TestNormalizeUrl:
    """Tests for normalize_url function."""

    def test_lowercase_scheme(self):
        """Should lowercase the URL scheme."""
        result = normalize_url("HTTPS://example.com")
        assert result == "https://example.com/"

    def test_strip_query_parameters(self):
        """Should strip query parameters."""
        result = normalize_url("https://example.com/page?a=1&b=2")
        assert result == "https://example.com/page"
```

#### Integration Tests

Integration tests should:
- Test component interactions
- Use mocked HTTP responses (via `responses` library)
- Use mocked Google Ads API
- Test realistic workflows

```python
class TestCrawler:
    """Integration tests for Crawler class."""

    @responses.activate
    def test_crawl_single_page(self):
        """Should crawl a single page and extract links."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body="<html>...</html>",
            content_type="text/html",
        )

        config = CrawlConfig(...)
        crawler = Crawler(config)
        result = crawler.crawl()

        assert len(result.urls) >= 1
```

### Test Fixtures

Place test fixtures in `tests/fixtures/`:

- `html/` - HTML page fixtures
- `api_responses/` - Google Ads API response fixtures
- `credentials/` - Test credential files

## Pull Request Process

### Before Submitting

1. **Create a feature branch**

```bash
git checkout -b feature/your-feature-name
```

2. **Make your changes**
   - Write code following the style guidelines
   - Add tests for new functionality
   - Update documentation if needed

3. **Run the test suite**

```bash
python -m pytest tests/ -v
```

4. **Check for linting issues** (if using a linter)

```bash
flake8 src/ tests/
```

### Submitting a PR

1. Push your branch to the remote repository
2. Create a pull request with a clear description
3. Reference any related issues
4. Wait for code review

### PR Description Template

```markdown
## Summary

Brief description of the changes.

## Changes

- Change 1
- Change 2

## Testing

How the changes were tested.

## Related Issues

Fixes #123
```

## Architecture Overview

### Design Principles

The project follows these principles from the Constitution:

1. **Credential Isolation**: Credentials loaded from separate JSON files, never from YAML
2. **Domain-Bound Crawling**: Only crawl URLs on the same hostname
3. **Resilient API Integration**: Rate limiting, retries, graceful error handling
4. **Structured Output**: CSV with exact column format
5. **Testability**: Injectable dependencies, pure functions, mocked external services

### Component Flow

```
CLI (cli.py)
    │
    ▼
Configuration (config.py)
    │
    ▼
Orchestrator (orchestrator.py)
    │
    ├──► Crawler (crawler.py)
    │        │
    │        └── URL Utils (url_utils.py)
    │
    ├──► Keyword Fetcher (keyword_fetcher.py)
    │        │
    │        ├── Rate Limiter (rate_limiter.py)
    │        └── Credentials (credentials.py)
    │
    ├──► Cache (cache.py)
    │
    └──► Exporter (exporter.py)
             │
             ▼
         CSV Output
```

### Key Decisions

1. **BFS Crawling**: Breadth-first search ensures shallow pages are processed first
2. **URL Normalization**: Strip query params and fragments to deduplicate URLs
3. **Token Bucket Rate Limiting**: Allows bursts while maintaining average rate
4. **JSON Cache**: Simple, human-readable format for resume capability
5. **Exponential Backoff**: With jitter to avoid thundering herd on retries

## Questions?

If you have questions about contributing, please open an issue for discussion.
