# Quickstart: Python Keyword Extractor

## Prerequisites

1. **Python 3.12+** installed
2. **Google Ads API access** with:
   - Developer token (Basic or Standard access)
   - OAuth2 credentials (client ID and secret)
   - Refresh token for your Google Ads account
3. **Google Ads customer ID** (10-digit account number)

## Setup

### 1. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Create Credential Files

Create `secret.json` in the project root:

```json
{
    "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
    "client_secret": "YOUR_CLIENT_SECRET",
    "developer_token": "YOUR_DEVELOPER_TOKEN"
}
```

Create `refresh.json` in the project root:

```json
{
    "refresh_token": "YOUR_REFRESH_TOKEN"
}
```

> **Security**: Never commit these files to version control. They are already in `.gitignore`.

### 4. Verify Setup

```bash
python keyword_extractor.py --help
```

You should see the CLI help with all available options.

## Basic Usage

### Extract Keywords from a Domain

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890
```

This will:
1. Crawl `https://example.com` up to 500 pages (default)
2. Query Google Ads for keyword ideas for each page
3. Export results to `keyword_opportunities.csv`

### Limit Crawl Scope

For large sites, limit the crawl:

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --max-pages 50 \
    --max-depth 2
```

### Custom Output Location

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --output results/my_keywords.csv
```

### Use Environment Variables

Instead of passing `--customer-id` every time:

```bash
export GOOGLE_ADS_CUSTOMER_ID=1234567890
python keyword_extractor.py --domain https://example.com
```

## Output Format

The tool produces a CSV file with these columns:

| Column | Description |
|--------|-------------|
| Source URL | The page URL that generated the keyword idea |
| Keyword Idea | The suggested keyword |
| Avg Monthly Searches | Average monthly search volume |
| Competition | LOW, MEDIUM, HIGH, or UNKNOWN |
| Low Top of Page Bid | Lower end of bid range (USD) |
| High Top of Page Bid | Upper end of bid range (USD) |

Example output:

```csv
Source URL,Keyword Idea,Avg Monthly Searches,Competition,Low Top of Page Bid,High Top of Page Bid
https://example.com,example keyword,1000,MEDIUM,0.50,1.25
https://example.com/products,product ideas,500,HIGH,1.00,3.00
```

## Advanced Usage

### Resume Interrupted Runs

For long extractions, use the cache feature:

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --cache-file my_extraction.cache.json
```

If interrupted (Ctrl+C, network issue, quota), rerun the same command to resume.

### Adjust Rate Limiting

If you're hitting rate limits:

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --requests-per-minute 30 \
    --sleep 2.0
```

### Target Different Regions

For non-US markets:

```bash
# UK market
python keyword_extractor.py \
    --domain https://example.co.uk \
    --customer-id 1234567890 \
    --location-id 2826 \
    --language-id 1000
```

Common location IDs:
- 2840: United States
- 2826: United Kingdom
- 2124: Canada
- 2036: Australia
- 2276: Germany

### Debug Mode

For troubleshooting:

```bash
python keyword_extractor.py \
    --domain https://example.com \
    --customer-id 1234567890 \
    --log-level DEBUG
```

## Troubleshooting

### "Missing credential file: secret.json"

Create `secret.json` with your OAuth2 credentials. See Setup step 3.

### "Google Ads API authentication failed"

1. Verify your credentials in `secret.json` and `refresh.json`
2. Ensure your refresh token hasn't expired
3. Check that your developer token has appropriate access level

### "Quota exhausted"

The tool will save partial results. You can:
1. Wait for quota reset (usually 24 hours)
2. Use `--cache-file` to resume later
3. Reduce `--requests-per-minute` for future runs

### "Connection timeout" for domain

1. Verify the domain is accessible in a browser
2. Check your network connection
3. Try increasing timeout (if consistently slow)

## Next Steps

- Review the output CSV in Excel or Google Sheets
- Filter by Avg Monthly Searches to find high-volume opportunities
- Filter by Competition to find low-competition keywords
- Group by Source URL to see which pages generate the most ideas
