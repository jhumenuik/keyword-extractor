"""
Web crawler for extracting URLs from a domain.

Implements BFS crawling with configurable depth and page limits,
domain filtering, and URL normalization per Constitution Principle II.
"""

import logging
import time
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, field

import requests
from bs4 import BeautifulSoup
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from .config import CrawlConfig
from .url_utils import (
    is_same_domain,
    is_valid_http_url,
    normalize_url,
    resolve_relative_url,
)

logger = logging.getLogger(__name__)


# Default User-Agent when not specified
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (compatible; KeywordExtractor/1.0; +https://github.com/example/keyword-extractor)"
)

# Request timeout in seconds
REQUEST_TIMEOUT = 30

# Maximum redirects to follow
MAX_REDIRECTS = 5


@dataclass
class CrawlResult:
    """Result of a crawl operation."""

    urls: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Crawler:
    """
    BFS web crawler with configurable limits.

    Crawls a domain starting from the seed URL, extracting links
    and respecting page count and depth limits.
    """

    def __init__(self, config: CrawlConfig) -> None:
        """
        Initialize crawler with configuration.

        Args:
            config: Crawl configuration with domain, limits, etc.
        """
        self.config = config
        self.session = self._create_session()
        self.visited: set[str] = set()
        self.errors: list[str] = []

    def _create_session(self) -> requests.Session:
        """
        Create requests Session with configured User-Agent.

        Returns:
            Configured requests.Session instance
        """
        session = requests.Session()

        # Set User-Agent
        user_agent = self.config.user_agent or DEFAULT_USER_AGENT
        session.headers["User-Agent"] = user_agent

        # Disable automatic redirects to handle manually
        session.max_redirects = MAX_REDIRECTS

        return session

    def crawl(self) -> CrawlResult:
        """
        Crawl the domain and return discovered URLs.

        Uses BFS to traverse the site, respecting max_pages and max_depth.

        Returns:
            CrawlResult with discovered URLs and any errors
        """
        result = CrawlResult()

        # Queue entries are (url, depth)
        queue: deque[tuple[str, int]] = deque()

        # Normalize seed URL and add to queue
        seed_url = normalize_url(self.config.domain)
        queue.append((seed_url, 0))
        self.visited.add(seed_url)

        pages_crawled = 0

        while queue and pages_crawled < self.config.max_pages:
            url, depth = queue.popleft()

            # Fetch and parse the page
            try:
                html_content = self._fetch_page(url)
                if html_content is None:
                    continue

                # Successfully crawled this page
                result.urls.append(url)
                pages_crawled += 1

                logger.debug(
                    f"Crawled {url} (depth={depth}, pages={pages_crawled}/{self.config.max_pages})"
                )

                # Extract links if we haven't reached max depth
                if depth < self.config.max_depth:
                    for link_url in self._extract_links(html_content, url):
                        normalized = normalize_url(link_url)

                        # Skip if already visited
                        if normalized in self.visited:
                            continue

                        # Skip external domains
                        if not is_same_domain(normalized, self.config.seed_hostname):
                            continue

                        # Add to queue
                        self.visited.add(normalized)
                        queue.append((normalized, depth + 1))

                # Sleep between requests
                if self.config.sleep > 0 and queue:
                    time.sleep(self.config.sleep)

            except Exception as e:
                error_msg = f"Error crawling {url}: {e}"
                logger.warning(error_msg)
                self.errors.append(error_msg)
                result.errors.append(error_msg)

        result.errors = self.errors
        return result

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(5),
        retry=retry_if_exception_type(
            (requests.exceptions.ConnectionError, requests.exceptions.Timeout)
        ),
    )
    def _fetch_page(self, url: str) -> str | None:
        """
        Fetch a page and return HTML content.

        Args:
            url: URL to fetch

        Returns:
            HTML content string, or None if not HTML or error
        """
        try:
            response = self.session.get(
                url,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )

            # Check for HTTP errors
            if response.status_code == 404:
                error_msg = f"404 Not Found: {url}"
                logger.warning(error_msg)
                self.errors.append(error_msg)
                return None

            response.raise_for_status()

            # Check Content-Type
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type.lower():
                logger.debug(f"Skipping non-HTML content: {url} ({content_type})")
                return None

            return response.text

        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP error for {url}: {e}"
            logger.warning(error_msg)
            self.errors.append(error_msg)
            return None

        except requests.exceptions.TooManyRedirects:
            error_msg = f"Too many redirects for {url}"
            logger.warning(error_msg)
            self.errors.append(error_msg)
            return None

    def _extract_links(self, html: str, base_url: str) -> Iterator[str]:
        """
        Extract links from HTML content.

        Args:
            html: HTML content string
            base_url: Base URL for resolving relative links

        Yields:
            Absolute URLs found in the page
        """
        soup = BeautifulSoup(html, "lxml")

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]

            # Skip empty or fragment-only links
            if not href or href.startswith("#"):
                continue

            # Skip javascript: and mailto: links
            if href.startswith(("javascript:", "mailto:", "tel:")):
                continue

            # Resolve relative URLs
            absolute_url = resolve_relative_url(base_url, href)

            # Only yield valid HTTP URLs
            if is_valid_http_url(absolute_url):
                yield absolute_url
