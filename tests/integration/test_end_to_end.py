"""End-to-end integration tests for the keyword extraction pipeline."""

import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import responses

from src.config import CrawlConfig
from src.orchestrator import run_extraction


class TestEndToEnd:
    """End-to-end integration tests."""

    @responses.activate
    def test_full_extraction_pipeline(self):
        """Should crawl domain, fetch keywords, and export CSV."""
        # Setup mock HTTP responses
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><head><title>Home</title></head><body><a href="/page1">Page 1</a></body></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page1",
            body="<html><head><title>Page 1</title></head><body>Content</body></html>",
            content_type="text/html",
        )

        # Create mock Google Ads client
        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        # Setup mock keyword response
        mock_result = Mock()
        mock_result.text = "test keyword"
        mock_result.keyword_idea_metrics.avg_monthly_searches = 1000
        mock_result.keyword_idea_metrics.competition.name = "MEDIUM"
        mock_result.keyword_idea_metrics.low_top_of_page_bid_micros = 500000
        mock_result.keyword_idea_metrics.high_top_of_page_bid_micros = 1500000
        mock_service.generate_keyword_ideas.return_value = [mock_result]

        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"

            config = CrawlConfig(
                domain="https://example.com/",
                customer_id="1234567890",
                max_pages=10,
                max_depth=1,
                sleep=0,
                output=str(output_path),
            )

            # Mock the client creation
            with patch(
                "src.orchestrator.create_google_ads_client",
                return_value=mock_client,
            ):
                result = run_extraction(config, {"mock": "config"})

            # Verify result
            assert result.urls_crawled >= 1
            assert result.urls_processed >= 1
            assert result.total_keywords >= 1
            assert not result.partial

            # Verify CSV was created
            assert output_path.exists()

            # Verify CSV content
            content = output_path.read_text(encoding="utf-8")
            assert "Source URL" in content
            assert "Keyword Idea" in content
            assert "test keyword" in content

    @responses.activate
    def test_csv_format(self):
        """Should produce CSV with correct column order."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body="<html><body>Content</body></html>",
            content_type="text/html",
        )

        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        mock_result = Mock()
        mock_result.text = "keyword"
        mock_result.keyword_idea_metrics.avg_monthly_searches = 500
        mock_result.keyword_idea_metrics.competition.name = "LOW"
        mock_result.keyword_idea_metrics.low_top_of_page_bid_micros = 250000
        mock_result.keyword_idea_metrics.high_top_of_page_bid_micros = 750000
        mock_service.generate_keyword_ideas.return_value = [mock_result]

        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"

            config = CrawlConfig(
                domain="https://example.com/",
                customer_id="1234567890",
                max_pages=1,
                max_depth=0,
                sleep=0,
                output=str(output_path),
            )

            with patch(
                "src.orchestrator.create_google_ads_client",
                return_value=mock_client,
            ):
                run_extraction(config, {"mock": "config"})

            # Verify column order
            lines = output_path.read_text(encoding="utf-8").strip().split("\n")
            header = lines[0]

            expected_columns = [
                "Source URL",
                "Keyword Idea",
                "Avg Monthly Searches",
                "Competition",
                "Low Top of Page Bid",
                "High Top of Page Bid",
            ]

            for col in expected_columns:
                assert col in header

    @responses.activate
    def test_resume_from_cache(self):
        """Should resume from cache file correctly."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/page1">Page 1</a><a href="/page2">Page 2</a></body></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page1",
            body="<html><body>Page 1</body></html>",
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/page2",
            body="<html><body>Page 2</body></html>",
            content_type="text/html",
        )

        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        mock_result = Mock()
        mock_result.text = "new keyword"
        mock_result.keyword_idea_metrics.avg_monthly_searches = 100
        mock_result.keyword_idea_metrics.competition.name = "LOW"
        mock_result.keyword_idea_metrics.low_top_of_page_bid_micros = 100000
        mock_result.keyword_idea_metrics.high_top_of_page_bid_micros = 200000
        mock_service.generate_keyword_ideas.return_value = [mock_result]

        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            cache_path = Path(tmpdir) / "cache.json"

            # Create a cache file with one URL already processed
            cache_data = {
                "version": 1,
                "domain": "https://example.com/",
                "processed_urls": {
                    "https://example.com/": {
                        "url": "https://example.com/",
                        "keywords": [
                            {
                                "source_url": "https://example.com/",
                                "keyword": "cached keyword",
                                "avg_monthly_searches": 500,
                                "competition": "MEDIUM",
                                "low_bid": 0.25,
                                "high_bid": 0.75,
                            }
                        ],
                        "error": None,
                    }
                },
            }
            cache_path.write_text(json.dumps(cache_data), encoding="utf-8")

            config = CrawlConfig(
                domain="https://example.com/",
                customer_id="1234567890",
                max_pages=10,
                max_depth=1,
                sleep=0,
                output=str(output_path),
                cache_file=str(cache_path),
            )

            with patch(
                "src.orchestrator.create_google_ads_client",
                return_value=mock_client,
            ):
                result = run_extraction(config, {"mock": "config"})

            # Should have skipped the cached URL
            assert result.urls_skipped == 1

            # Should include both cached and new keywords
            content = output_path.read_text(encoding="utf-8")
            assert "cached keyword" in content
            assert "new keyword" in content

    @responses.activate
    def test_handles_crawl_errors(self):
        """Should handle HTTP errors and continue processing."""
        responses.add(
            responses.GET,
            "https://example.com/",
            body='<html><a href="/error">Error</a><a href="/ok">OK</a></body></html>',
            content_type="text/html",
        )
        responses.add(
            responses.GET,
            "https://example.com/error",
            status=404,
        )
        responses.add(
            responses.GET,
            "https://example.com/ok",
            body="<html><body>OK</body></html>",
            content_type="text/html",
        )

        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        mock_result = Mock()
        mock_result.text = "keyword"
        mock_result.keyword_idea_metrics.avg_monthly_searches = 100
        mock_result.keyword_idea_metrics.competition.name = "LOW"
        mock_result.keyword_idea_metrics.low_top_of_page_bid_micros = 100000
        mock_result.keyword_idea_metrics.high_top_of_page_bid_micros = 200000
        mock_service.generate_keyword_ideas.return_value = [mock_result]

        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"

            config = CrawlConfig(
                domain="https://example.com/",
                customer_id="1234567890",
                max_pages=10,
                max_depth=1,
                sleep=0,
                output=str(output_path),
            )

            with patch(
                "src.orchestrator.create_google_ads_client",
                return_value=mock_client,
            ):
                result = run_extraction(config, {"mock": "config"})

            # Should have recorded errors
            assert len(result.errors) >= 1

            # Should still produce output
            assert output_path.exists()
            assert not result.partial
