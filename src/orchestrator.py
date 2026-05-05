"""
Main orchestration for the keyword extraction pipeline.

Wires together crawler, keyword fetcher, and exporter to implement
the end-to-end extraction workflow with caching and rate limiting.
"""

import asyncio
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from threading import local
from typing import Any
from urllib.parse import urlparse

from .cache import CacheManager
from .config import CrawlConfig
from .crawler import Crawler
from .exporter import KeywordRecord, export_records
from .keyword_fetcher import KeywordFetcher, KeywordIdea, create_google_ads_client
from .rate_limiter import AsyncRateLimiter

logger = logging.getLogger(__name__)


# Progress logging interval
PROGRESS_LOG_INTERVAL = 10  # Log every N URLs
PROGRESS_TIME_INTERVAL = 30  # Log every N seconds
MAX_IN_FLIGHT_CAP = 20
_DEFAULT_OUTPUT = "keyword_opportunities.csv"

_thread_local = local()


@dataclass
class _UrlProcessResult:
    url: str
    keywords: list[KeywordIdea] | None = None
    error: str | None = None


@dataclass
class ExtractionResult:
    """Result of the keyword extraction process."""

    urls_crawled: int = 0
    urls_processed: int = 0
    urls_skipped: int = 0
    total_keywords: int = 0
    errors: list[str] = field(default_factory=list)
    output_path: str = ""
    partial: bool = False


def run_extraction(config: CrawlConfig, client_config: dict[str, Any]) -> ExtractionResult:
    """
    Run the full keyword extraction pipeline.

    1. Load cache if resuming
    2. Crawl domain to discover URLs
    3. For each URL (not in cache), fetch keyword ideas from Google Ads API
    4. Export results to CSV

    Args:
        config: Crawl configuration
        client_config: Google Ads client configuration dict

    Returns:
        ExtractionResult with statistics and output path
    """
    return asyncio.run(run_extraction_async(config, client_config))


async def run_extraction_async(
    config: CrawlConfig, client_config: dict[str, Any]
) -> ExtractionResult:
    """
    Async version of the extraction pipeline.

    Executes Google Ads API calls concurrently while respecting QPS.
    """
    # Initialize output paths and cache location without mutating config
    output_path, cache_path = _resolve_output_paths(config)
    result = ExtractionResult(output_path=str(output_path))

    # Initialize cache manager
    cache = CacheManager(str(cache_path), config.domain)

    if cache.get_processed_count() > 0:
        logger.info(f"Resuming with {cache.get_processed_count()} cached URLs")
        result.urls_skipped = cache.get_processed_count()

    # Phase 1: Crawl domain
    logger.info(f"Phase 1: Crawling {config.domain}")
    crawler = Crawler(config)
    crawl_result = crawler.crawl()

    result.urls_crawled = len(crawl_result.urls)
    result.errors.extend(crawl_result.errors)

    logger.info(f"Discovered {result.urls_crawled} URLs")

    if not crawl_result.urls:
        logger.warning("No URLs found to process")
        # Still export empty CSV (or cached data)
        cached_keywords = cache.get_cached_keywords()
        records = [
            KeywordRecord(
                source_url=kw["source_url"],
                keyword=kw["keyword"],
                avg_monthly_searches=kw["avg_monthly_searches"],
                competition=kw["competition"],
                low_bid=kw["low_bid"],
                high_bid=kw["high_bid"],
            )
            for kw in cached_keywords
        ]
        export_records(records, str(output_path))
        result.total_keywords = len(records)
        return result

    # Phase 2: Fetch keywords for each URL
    logger.info("Phase 2: Fetching keyword ideas from Google Ads API")

    try:
        _ = create_google_ads_client(client_config)
    except Exception as e:
        logger.error(f"Failed to initialize Google Ads client: {e}")
        result.errors.append(f"Google Ads client initialization failed: {e}")
        result.partial = True
        return result

    # Initialize async rate limiter (cap at 1 QPS per CID)
    effective_rpm = min(config.requests_per_minute, 60)
    if effective_rpm < config.requests_per_minute:
        logger.warning(
            "Requested requests-per-minute exceeds 60; capping to 60 "
            "to respect 1 QPS per customer ID."
        )
    rate_limiter = AsyncRateLimiter(requests_per_minute=effective_rpm)
    # Default to single in-flight request until access is verified.
    # This avoids extra 429s and makes permission issues obvious.
    max_in_flight = 1
    semaphore = asyncio.Semaphore(max_in_flight)
    cache_lock = asyncio.Lock()

    all_keywords: list[KeywordIdea] = []
    last_progress_time = time.time()

    # Load cached keywords first
    for cached_kw in cache.get_cached_keywords():
        all_keywords.append(
            KeywordIdea(
                source_url=cached_kw["source_url"],
                keyword=cached_kw["keyword"],
                avg_monthly_searches=cached_kw["avg_monthly_searches"],
                competition=cached_kw["competition"],
                low_bid=cached_kw["low_bid"],
                high_bid=cached_kw["high_bid"],
            )
        )

    urls_to_process = []
    for url in crawl_result.urls:
        if cache.is_processed(url):
            logger.debug(f"Skipping cached URL: {url}")
            continue
        urls_to_process.append(url)

    def _get_thread_fetcher() -> KeywordFetcher:
        fetcher = getattr(_thread_local, "fetcher", None)
        if fetcher is None:
            google_client = create_google_ads_client(client_config)
            fetcher = KeywordFetcher(
                client=google_client,
                customer_id=config.customer_id,
                location_id=config.location_id,
                language_id=config.language_id,
                include_adult_keywords=config.include_adult_keywords,
            )
            _thread_local.fetcher = fetcher
        return fetcher

    def _fetch_keywords_sync(url: str) -> list[KeywordIdea]:
        fetcher = _get_thread_fetcher()
        return fetcher.fetch_keywords(url)

    async def _process_url(url: str, executor: ThreadPoolExecutor) -> _UrlProcessResult:
        await rate_limiter.wait()
        async with semaphore:
            try:
                loop = asyncio.get_running_loop()
                keywords = await loop.run_in_executor(executor, _fetch_keywords_sync, url)
                return _UrlProcessResult(url=url, keywords=keywords)
            except Exception as e:
                return _UrlProcessResult(url=url, error=str(e))

    with ThreadPoolExecutor(max_workers=max_in_flight) as executor:
        tasks = [asyncio.create_task(_process_url(url, executor)) for url in urls_to_process]

        for idx, task in enumerate(asyncio.as_completed(tasks), 1):
            task_result = await task
            url = task_result.url

            if task_result.error is None and task_result.keywords is not None:
                keywords = task_result.keywords
                all_keywords.extend(keywords)
                result.urls_processed += 1

                async with cache_lock:
                    cache.add_result(
                        url=url,
                        keywords=[
                            {
                                "source_url": kw.source_url,
                                "keyword": kw.keyword,
                                "avg_monthly_searches": kw.avg_monthly_searches,
                                "competition": kw.competition,
                                "low_bid": kw.low_bid,
                                "high_bid": kw.high_bid,
                            }
                            for kw in keywords
                        ],
                    )
            else:
                error_msg = f"Error fetching keywords for {url}: {task_result.error}"
                logger.warning(error_msg)
                result.errors.append(error_msg)

                async with cache_lock:
                    cache.add_result(url=url, error=task_result.error)

                if _is_permission_error(Exception(task_result.error)):
                    logger.error(
                        "Permission error - stopping. Verify customer-id/login-customer-id access."
                    )
                    result.partial = True
                    for pending in tasks:
                        if not pending.done():
                            pending.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                    break

                if _is_developer_token_test_error(Exception(task_result.error)):
                    logger.error(
                        "Developer token restricted to test accounts - stopping. "
                        "Use a test account or upgrade the token."
                    )
                    result.partial = True
                    for pending in tasks:
                        if not pending.done():
                            pending.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                    break

                if _is_quota_error(Exception(task_result.error)):
                    logger.error("Quota exhausted - performing partial save")
                    result.partial = True
                    for pending in tasks:
                        if not pending.done():
                            pending.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                    break

            total_processed = result.urls_processed + result.urls_skipped
            should_log = (
                idx % PROGRESS_LOG_INTERVAL == 0
                or (time.time() - last_progress_time) >= PROGRESS_TIME_INTERVAL
            )

            if should_log:
                logger.info(
                    f"Progress: {total_processed}/{result.urls_crawled} URLs, "
                    f"{len(all_keywords)} keywords collected"
                )
                last_progress_time = time.time()

    result.total_keywords = len(all_keywords)
    total_processed = result.urls_processed + result.urls_skipped
    logger.info(
        f"Collected {result.total_keywords} keyword ideas from {total_processed} URLs "
        f"({result.urls_skipped} from cache)"
    )

    # Phase 3: Export to CSV
    logger.info(f"Phase 3: Exporting to {output_path}")

    records = [
        KeywordRecord(
            source_url=kw.source_url,
            keyword=kw.keyword,
            avg_monthly_searches=kw.avg_monthly_searches,
            competition=kw.competition,
            low_bid=kw.low_bid,
            high_bid=kw.high_bid,
        )
        for kw in all_keywords
    ]

    export_records(records, str(output_path))

    # Print error summary
    if result.errors:
        logger.warning(f"\n=== Error Summary ({len(result.errors)} errors) ===")
        for error in result.errors[:10]:  # Show first 10
            logger.warning(f"  - {error}")
        if len(result.errors) > 10:
            logger.warning(f"  ... and {len(result.errors) - 10} more errors")

    return result


def _resolve_output_paths(config: CrawlConfig) -> tuple[Path, Path]:
    """
    Resolve output and cache file paths without mutating config.

    If ``config.output`` is an absolute path it is used directly, so callers
    that pass an explicit destination (e.g. integration tests using a tmpdir)
    always get their requested path.

    The ``output/<domain>/<timestamp>/`` directory structure is only applied
    when ``config.output`` is the default relative value
    (``keyword_opportunities.csv``).

    Args:
        config: CrawlConfig instance (treated as read-only).

    Returns:
        Tuple of (output_path, cache_path).
    """
    output_cfg = Path(config.output) if config.output else Path(_DEFAULT_OUTPUT)

    if output_cfg.is_absolute():
        # Caller supplied an explicit destination – honour it directly.
        output_path = output_cfg
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if config.cache_file:
            cache_path = Path(config.cache_file)
            if not cache_path.is_absolute():
                cache_path = output_path.parent / cache_path
        else:
            cache_path = output_path.parent / "cache.json"
    else:
        # Relative (or default) path – apply the output/<domain>/<timestamp>/ pattern.
        parsed = urlparse(config.domain)
        hostname = parsed.hostname or "unknown_domain"
        safe_host = re.sub(r"[^a-zA-Z0-9._-]", "_", hostname)
        timestamp = time.strftime("%Y%m%d_%H%M%S")

        base_dir = Path("output") / safe_host / timestamp
        base_dir.mkdir(parents=True, exist_ok=True)

        output_name = output_cfg.name if output_cfg.name else _DEFAULT_OUTPUT
        output_path = base_dir / output_name
        if output_path.suffix == "":
            output_path = output_path.with_suffix(".csv")

        if config.cache_file:
            cache_path = Path(config.cache_file)
            if not cache_path.is_absolute():
                cache_path = base_dir / cache_path
        else:
            cache_path = base_dir / "cache.json"

    return output_path, cache_path


def _is_quota_error(error: Exception) -> bool:
    """
    Check if an exception indicates quota exhaustion.

    Args:
        error: Exception to check

    Returns:
        True if this is a quota error
    """
    error_str = str(error).lower()
    quota_indicators = [
        "quota",
        "rate limit",
        "too many requests",
        "resource exhausted",
    ]
    return any(indicator in error_str for indicator in quota_indicators)


def _is_permission_error(error: Exception) -> bool:
    """
    Check if an exception indicates missing customer access.
    """
    error_str = str(error).lower()
    indicators = [
        "doesn't have permission to access customer",
        "user doesn't have permission",
        "login-customer-id",
        "customer not enabled",
    ]
    return any(indicator in error_str for indicator in indicators)


def _is_developer_token_test_error(error: Exception) -> bool:
    """
    Check if developer token is restricted to test accounts.
    """
    error_str = str(error).lower()
    indicators = [
        "developer token is only approved for use with test accounts",
        "only approved for use with test accounts",
    ]
    return any(indicator in error_str for indicator in indicators)
