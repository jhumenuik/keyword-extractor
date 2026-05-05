"""Integration tests for the crawler module."""

from pathlib import Path

import requests
import responses

from src.config import CrawlConfig
from src.crawler import Crawler

# Path to HTML fixtures
FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "html"


def load_fixture(name: str) -> str:
    """Load HTML fixture content."""
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


class TestCrawler:
    """Integration tests for Crawler class."""

    @responses.activate
    def test_crawl_single_page(self):
        """Should crawl a single page and extract links."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body=load_fixture("index.html"),
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=1,
            max_depth=0,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        assert len(result.urls) >= 1
        assert "https://example.com/" in result.urls or "https://example.com" in result.urls

    @responses.activate
    def test_crawl_extracts_links(self):
        """Should extract and queue discovered links."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body=load_fixture("index.html"),
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page1",
            body=load_fixture("page1.html"),
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page2",
            body=load_fixture("page2.html"),
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/about",
            body="<html><body>About</body></html>",
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=1,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should have found multiple pages
        assert len(result.urls) > 1

    @responses.activate
    def test_respects_max_pages(self):
        """Should stop at max_pages limit."""
        # Setup responses for many pages
        for i in range(20):
            responses.add(
                responses.GET,
                f"https://example.com/page{i}",
                body=f'<html><a href="/page{i + 1}">Next</a></html>',
                content_type="text/html",
            )

        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/page0">Start</a></html>',
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=5,
            max_depth=10,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        assert len(result.urls) <= 5

    @responses.activate
    def test_respects_max_depth(self):
        """Should stop at max_depth limit."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/level1">L1</a></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/level1",
            body='<html><a href="/level2">L2</a></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/level2",
            body='<html><a href="/level3">L3</a></html>',
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=100,
            max_depth=1,  # Only seed (0) and level1 (1)
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should not include level2 (depth 2)
        urls_normalized = [url.lower() for url in result.urls]
        assert "https://example.com/level2" not in urls_normalized

    @responses.activate
    def test_filters_external_domains(self):
        """Should not crawl external domains."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="https://external.com/page">External</a><a href="/internal">Internal</a></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/internal",
            body="<html><body>Internal</body></html>",
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=2,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should not include external domain
        for url in result.urls:
            assert "external.com" not in url

    @responses.activate
    def test_deduplicates_urls(self):
        """Should deduplicate URLs (same URL with different params/fragments)."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body=load_fixture("index.html"),  # Has /page1 with params and fragments
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page1",
            body="<html><body>Page 1</body></html>",
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=1,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # /page1 should appear only once despite multiple link variants
        page1_count = sum(
            1 for url in result.urls if "/page1" in url and "?" not in url and "#" not in url
        )
        assert page1_count <= 1

    @responses.activate
    def test_skips_non_html(self):
        """Should skip non-HTML responses."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/image.png">Image</a><a href="/page">Page</a></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/image.png",
            body=b"\x89PNG\r\n\x1a\n",
            content_type="image/png",
        )
        responses.add(
            responses.GET,
            "https://example.com/page",
            body="<html><body>Page</body></html>",
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=2,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should not include image
        for url in result.urls:
            assert ".png" not in url

    @responses.activate
    def test_handles_404(self):
        """Should log and skip 404 errors."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/missing">Missing</a><a href="/exists">Exists</a></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/missing",
            status=404,
        )
        responses.add(
            responses.GET,
            "https://example.com/exists",
            body="<html><body>Exists</body></html>",
            content_type="text/html",
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=1,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should have errors for missing page
        assert len(result.errors) >= 1 or "missing" not in str(result.urls)

    @responses.activate
    def test_retries_on_timeout(self):
        """Should retry on timeout errors and record them as errors."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body=requests.exceptions.Timeout("Connection timed out"),
        )
        responses.add(
            responses.GET,
            "https://example.com/",
            body=requests.exceptions.Timeout("Connection timed out"),
        )
        responses.add(
            responses.GET,
            "https://example.com/",
            body=requests.exceptions.Timeout("Connection timed out"),
        )

        config = CrawlConfig(
            domain="https://example.com/",
            customer_id="1234567890",
            max_pages=10,
            max_depth=0,
            sleep=0,
        )

        crawler = Crawler(config)
        result = crawler.crawl()

        # Should have retried 3 times (3 registered timeout responses consumed)
        assert len(responses.calls) == 3
        assert len(result.errors) >= 1
        assert len(result.urls) == 0
