# CLI Contract: keyword_extractor.py

**Version**: 1.0.0
**Date**: 2026-02-03

## Command Signature

```bash
python keyword_extractor.py --domain <URL> --customer-id <ID> [OPTIONS]
```

## Arguments

### Required Arguments

| Argument | Type | Description |
|----------|------|-------------|
| `--domain` | URL | Starting URL or domain (e.g., `https://example.com`) |
| `--customer-id` | String | Google Ads customer ID (10-digit numeric string). Can also be set via `GOOGLE_ADS_CUSTOMER_ID` environment variable. CLI takes precedence. |

### Optional Arguments

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--login-customer-id` | String | None | MCC login customer ID for manager accounts. Can also be set via `GOOGLE_ADS_LOGIN_CUSTOMER_ID` env var. |
| `--max-pages` | Integer | 500 | Maximum number of URLs to crawl |
| `--max-depth` | Integer | 3 | Maximum crawl depth from seed URL |
| `--location-id` | Integer | 2840 | Geo target constant ID (2840 = United States) |
| `--language-id` | Integer | 1000 | Language constant ID (1000 = English) |
| `--output` | Path | `keyword_opportunities.csv` | Output CSV file path |
| `--sleep` | Float | 1.0 | Seconds to wait between HTTP requests |
| `--requests-per-minute` | Integer | 60 | Maximum API requests per minute |
| `--user-agent` | String | (Python requests default) | Custom User-Agent for HTTP requests |
| `--log-level` | Choice | INFO | Logging verbosity: DEBUG, INFO, WARNING, ERROR |
| `--cache-file` | Path | None | Path to cache file for resume capability |

### Environment Variables

| Variable | Maps To | Description |
|----------|---------|-------------|
| `GOOGLE_ADS_CUSTOMER_ID` | `--customer-id` | Google Ads customer ID |
| `GOOGLE_ADS_LOGIN_CUSTOMER_ID` | `--login-customer-id` | MCC login customer ID |

CLI arguments take precedence over environment variables.

---

## Credential Files

### secret.json (Required)

```json
{
    "client_id": "123456789.apps.googleusercontent.com",
    "client_secret": "your-client-secret",
    "developer_token": "your-developer-token"
}
```

**Location**: Current working directory
**Required Fields**: `client_id`, `client_secret`, `developer_token`

### refresh.json (Required)

```json
{
    "refresh_token": "your-refresh-token"
}
```

**Location**: Current working directory
**Required Fields**: `refresh_token`

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success - extraction completed |
| 1 | Configuration error (missing arguments, invalid values) |
| 2 | Credential error (missing files, invalid format, missing fields) |
| 3 | Network error (unable to reach domain or API) |
| 4 | API error (authentication failed, quota exhausted) |
| 5 | Partial completion (some results saved, but run interrupted) |

---

## Output

### Standard Output

Progress messages and summary:

```
2026-02-03 10:30:00 INFO Starting extraction for https://example.com
2026-02-03 10:30:01 INFO Crawled 1/50 URLs, queue: 15
2026-02-03 10:30:05 INFO Crawled 10/50 URLs, queue: 42, keywords: 120
...
2026-02-03 10:35:00 INFO Extraction complete

=== Summary ===
URLs crawled: 50
URLs processed: 48
Keywords collected: 1,250
Errors: 2
Output: keyword_opportunities.csv
```

### Standard Error

Error messages and warnings:

```
2026-02-03 10:30:02 WARNING Skipping non-HTML: https://example.com/image.png
2026-02-03 10:30:10 ERROR Failed URL https://example.com/broken: HTTP 404
2026-02-03 10:30:15 WARNING Rate limited, backing off 5.2s
```

### CSV Output

File: `keyword_opportunities.csv` (or `--output` path)

```csv
Source URL,Keyword Idea,Avg Monthly Searches,Competition,Low Top of Page Bid,High Top of Page Bid
https://example.com,example keyword,1000,MEDIUM,0.50,1.25
```

---

## Examples

### Basic Usage

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890
```

### Full Options

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --login-customer-id 9876543210 \
    --max-pages 100 \
    --max-depth 2 \
    --location-id 2840 \
    --language-id 1000 \
    --output results.csv \
    --sleep 2.0 \
    --requests-per-minute 30 \
    --log-level DEBUG \
    --cache-file cache.json
```

### Using Environment Variables

```bash
export GOOGLE_ADS_CUSTOMER_ID=1234567890
python keyword_extractor.py --domain https://example.com
```

### Resume Interrupted Run

```bash
# First run (interrupted)
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --cache-file extraction_cache.json

# Resume
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --cache-file extraction_cache.json
```

---

## Validation Rules

### Domain
- Must be valid HTTP or HTTPS URL
- Must have valid hostname
- Invalid: `ftp://...`, `file://...`, bare hostnames without scheme

### Customer ID
- Must be 10-digit numeric string
- No dashes or spaces
- Valid: `1234567890`
- Invalid: `123-456-7890`, `12345`

### Numeric Arguments
- `--max-pages`: >= 1
- `--max-depth`: >= 0
- `--location-id`: > 0
- `--language-id`: > 0
- `--sleep`: >= 0
- `--requests-per-minute`: >= 1

### Paths
- `--output`: Must be writable location
- `--cache-file`: Must be readable/writable location

---

## Error Messages

### Credential Errors

```
ERROR: Missing credential file: secret.json
  Create secret.json with: client_id, client_secret, developer_token

ERROR: Missing required field in secret.json: developer_token
  Ensure secret.json contains all required fields: client_id, client_secret, developer_token

ERROR: Missing credential file: refresh.json
  Create refresh.json with: refresh_token
```

### Configuration Errors

```
ERROR: --domain is required
  Usage: python keyword_extractor.py --domain <URL> --customer-id <ID>

ERROR: --customer-id is required (or set GOOGLE_ADS_CUSTOMER_ID)
  Provide customer ID via --customer-id or GOOGLE_ADS_CUSTOMER_ID environment variable

ERROR: Invalid --max-pages value: -1
  --max-pages must be a positive integer (>= 1)
```

### Runtime Errors

```
ERROR: Unable to connect to https://example.com: Connection timeout
  Check that the domain is accessible and try again

ERROR: Google Ads API authentication failed
  Verify your credentials in secret.json and refresh.json

WARNING: Quota exhausted - saving partial results
  Output: keyword_opportunities.csv (750 keywords from 30 URLs)
```
