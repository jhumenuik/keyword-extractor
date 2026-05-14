# Python Keyword Extractor

A CLI tool that crawls a target domain, extracts unique URLs, queries Google Ads KeywordPlanIdeaService for keyword ideas using each URL as a seed, and exports aggregated results to a CSV file.

## Features

- **Domain Crawling**: BFS-based crawler with configurable depth and page limits
- **Google Ads Integration**: Fetches keyword ideas using URL seeds via KeywordPlanIdeaService
- **CSV Export**: Structured output with keyword metrics (search volume, competition, bid estimates)
- **Rate Limiting**: Token bucket rate limiter to respect API quotas
- **Resume Capability**: JSON-based caching allows resuming interrupted runs
- **Error Resilience**: Exponential backoff with jitter, graceful error handling

## Requirements

- Python 3.12+
- Google Ads API access with valid credentials
- Dependencies listed in `requirements.txt`

## Installation

```bash
# Clone the repository
git clone https://github.com/jhumenuik/keyword-extractor.git
cd keyword-extractor

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Configuration

### Credential Files

The tool requires two credential files in the project root:

**secret.json** - OAuth2 client credentials and developer token:
```json
{
  "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
  "client_secret": "YOUR_CLIENT_SECRET",
  "developer_token": "YOUR_DEVELOPER_TOKEN"
}
```

**refresh.json** - OAuth2 refresh token:
```json
{
  "refresh_token": "YOUR_REFRESH_TOKEN"
}
```

### Environment Variables

Alternatively, you can set the customer ID via environment variables:

```bash
export GOOGLE_ADS_CUSTOMER_ID=1234567890
export GOOGLE_ADS_LOGIN_CUSTOMER_ID=0987654321  # Optional, for MCC accounts
```

## Usage

### Basic Usage

```bash
python keyword_extractor.py --domain https://example.com --customer-id 1234567890
```

### Full Options

```bash
python keyword_extractor.py \
  --domain https://example.com \
  --customer-id 1234567890 \
  --max-pages 100 \
  --max-depth 3 \
  --output keywords.csv \
  --location-id 2840 \
  --language-id 1000 \
  --sleep 1.0 \
  --requests-per-minute 60 \
  --log-level INFO \
  --cache-file cache.json
```

### CLI Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--domain` | Starting URL or domain (required) | - |
| `--customer-id` | Google Ads customer ID (10 digits) | From env |
| `--login-customer-id` | MCC login customer ID | From env |
| `--max-pages` | Maximum URLs to crawl | 500 |
| `--max-depth` | Maximum crawl depth from seed | 3 |
| `--output` | Output CSV file path | keyword_opportunities.csv |
| `--location-id` | Geo target constant ID | 2840 (US) |
| `--language-id` | Language constant ID | 1000 (English) |
| `--sleep` | Seconds between HTTP requests | 1.0 |
| `--requests-per-minute` | Max API requests per minute | 60 |
| `--user-agent` | Custom User-Agent string | Default bot UA |
| `--log-level` | Logging verbosity | INFO |
| `--cache-file` | Cache file for resume capability | None |

## Output Format

The tool generates a CSV file with the following columns:

| Column | Description |
|--------|-------------|
| Source URL | The page URL that generated the keyword |
| Keyword Idea | The suggested keyword |
| Avg Monthly Searches | Average monthly search volume |
| Competition | Competition level (LOW, MEDIUM, HIGH, UNKNOWN) |
| Low Top of Page Bid | Low estimate for top-of-page bid (USD) |
| High Top of Page Bid | High estimate for top-of-page bid (USD) |

Results are sorted by Source URL (ascending), then by Avg Monthly Searches (descending).

## Examples

### Crawl a Small Site

```bash
python keyword_extractor.py \
  --domain https://myblog.com \
  --customer-id 1234567890 \
  --max-pages 20 \
  --max-depth 2
```

### Resume an Interrupted Run

```bash
# First run (interrupted)
python keyword_extractor.py \
  --domain https://example.com \
  --customer-id 1234567890 \
  --cache-file extraction_cache.json

# Resume from where it stopped
python keyword_extractor.py \
  --domain https://example.com \
  --customer-id 1234567890 \
  --cache-file extraction_cache.json
```

### Target Different Regions

```bash
# Target United Kingdom
python keyword_extractor.py \
  --domain https://example.co.uk \
  --customer-id 1234567890 \
  --location-id 2826 \
  --language-id 1000
```

### Debug Mode

```bash
python keyword_extractor.py \
  --domain https://example.com \
  --customer-id 1234567890 \
  --log-level DEBUG
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Configuration error |
| 2 | Credential error |
| 3 | Network error |
| 4 | API error |
| 5 | Partial completion (quota exhausted or interrupted) |

## Project Structure

```
keyword_extractor/
├── keyword_extractor.py    # Main entry point
├── requirements.txt        # Python dependencies
├── secret.json            # OAuth2 credentials (not in git)
├── refresh.json           # Refresh token (not in git)
├── src/
│   ├── __init__.py
│   ├── cache.py           # Resume/caching functionality
│   ├── cli.py             # CLI argument parsing
│   ├── config.py          # Configuration management
│   ├── crawler.py         # Web crawler
│   ├── credentials.py     # Credential loading
│   ├── exporter.py        # CSV export
│   ├── keyword_fetcher.py # Google Ads API integration
│   ├── orchestrator.py    # Pipeline orchestration
│   ├── rate_limiter.py    # API rate limiting
│   └── url_utils.py       # URL normalization utilities
├── tests/
│   ├── unit/              # Unit tests
│   ├── integration/       # Integration tests
│   └── fixtures/          # Test fixtures
└── specs/                 # Specification documents
```

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run unit tests only
python -m pytest tests/unit/ -v

# Run integration tests only
python -m pytest tests/integration/ -v

# Run with coverage
python -m pytest tests/ --cov=src --cov-report=html
```

## Common Issues

### "Missing credential file"

Ensure `secret.json` and `refresh.json` exist in the project root with valid credentials.

### "Invalid customer ID"

Customer ID must be 10 digits. Remove any dashes or spaces:
- Correct: `1234567890`
- Incorrect: `123-456-7890`

### "Quota exhausted"

The Google Ads API has daily quotas. If exhausted:
1. Wait for quota reset (usually 24 hours)
2. Use `--cache-file` to resume without re-processing completed URLs
3. Reduce `--requests-per-minute` for future runs

### "No URLs found"

Check that:
- The domain URL is correct and accessible
- The site returns HTML content
- The site isn't blocking the crawler (try custom `--user-agent`)

## License

MIT License. See LICENSE file for details.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and contribution guidelines.
