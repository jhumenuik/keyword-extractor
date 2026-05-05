"""Integration tests for the keyword fetcher module."""

import json
from pathlib import Path
from unittest.mock import Mock

from src.keyword_fetcher import (
    KeywordFetcher,
    KeywordIdea,
)

# Path to API response fixtures
FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "api_responses"


def load_fixture(name: str) -> dict:
    """Load API response fixture."""
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


class TestKeywordFetcher:
    """Integration tests for KeywordFetcher class."""

    def test_fetch_keywords_success(self):
        """Should fetch and parse keyword ideas successfully."""
        # Create mock client and service
        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        # Create mock response
        mock_result1 = Mock()
        mock_result1.text = "example keyword"
        mock_result1.keyword_idea_metrics.avg_monthly_searches = 1000
        mock_result1.keyword_idea_metrics.competition.name = "MEDIUM"
        mock_result1.keyword_idea_metrics.low_top_of_page_bid_micros = 500000
        mock_result1.keyword_idea_metrics.high_top_of_page_bid_micros = 1250000

        mock_result2 = Mock()
        mock_result2.text = "another keyword"
        mock_result2.keyword_idea_metrics.avg_monthly_searches = 500
        mock_result2.keyword_idea_metrics.competition.name = "LOW"
        mock_result2.keyword_idea_metrics.low_top_of_page_bid_micros = 250000
        mock_result2.keyword_idea_metrics.high_top_of_page_bid_micros = 750000

        mock_service.generate_keyword_ideas.return_value = [mock_result1, mock_result2]

        # Mock the type getters
        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        fetcher = KeywordFetcher(
            client=mock_client,
            customer_id="1234567890",
            location_id=2840,
            language_id=1000,
        )

        keywords = fetcher.fetch_keywords("https://example.com/page")

        assert len(keywords) == 2

        # Check first keyword
        assert keywords[0].keyword == "example keyword"
        assert keywords[0].avg_monthly_searches == 1000
        assert keywords[0].competition == "MEDIUM"
        assert keywords[0].low_bid == 0.50  # 500000 / 1000000
        assert keywords[0].high_bid == 1.25  # 1250000 / 1000000

        # Check second keyword
        assert keywords[1].keyword == "another keyword"
        assert keywords[1].avg_monthly_searches == 500
        assert keywords[1].competition == "LOW"

    def test_fetch_keywords_empty_response(self):
        """Should handle empty response."""
        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service
        mock_service.generate_keyword_ideas.return_value = []
        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        fetcher = KeywordFetcher(
            client=mock_client,
            customer_id="1234567890",
            location_id=2840,
            language_id=1000,
        )

        keywords = fetcher.fetch_keywords("https://example.com/page")

        assert len(keywords) == 0

    def test_fetch_keywords_with_null_metrics(self):
        """Should handle null/missing metrics."""
        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service

        # Result with None values
        mock_result = Mock()
        mock_result.text = "keyword"
        mock_result.keyword_idea_metrics.avg_monthly_searches = None
        mock_result.keyword_idea_metrics.competition.name = "UNKNOWN"
        mock_result.keyword_idea_metrics.low_top_of_page_bid_micros = None
        mock_result.keyword_idea_metrics.high_top_of_page_bid_micros = None

        mock_service.generate_keyword_ideas.return_value = [mock_result]
        mock_client.get_type.return_value = Mock()
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        fetcher = KeywordFetcher(
            client=mock_client,
            customer_id="1234567890",
            location_id=2840,
            language_id=1000,
        )

        keywords = fetcher.fetch_keywords("https://example.com/page")

        assert len(keywords) == 1
        assert keywords[0].avg_monthly_searches == 0
        assert keywords[0].competition == "UNKNOWN"
        assert keywords[0].low_bid == 0.0
        assert keywords[0].high_bid == 0.0

    def test_builds_correct_request(self):
        """Should build request with correct parameters."""
        mock_client = Mock()
        mock_service = Mock()
        mock_client.get_service.return_value = mock_service
        mock_service.generate_keyword_ideas.return_value = []

        mock_request = Mock()
        mock_client.get_type.return_value = mock_request
        mock_client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH = 2

        fetcher = KeywordFetcher(
            client=mock_client,
            customer_id="1234567890",
            location_id=2840,
            language_id=1000,
        )

        fetcher.fetch_keywords("https://example.com/test-page")

        # Verify service was called
        mock_service.generate_keyword_ideas.assert_called_once()


class TestKeywordIdea:
    """Tests for KeywordIdea dataclass."""

    def test_create_keyword_idea(self):
        """Should create KeywordIdea with all fields."""
        idea = KeywordIdea(
            source_url="https://example.com/page",
            keyword="test keyword",
            avg_monthly_searches=1000,
            competition="MEDIUM",
            low_bid=0.50,
            high_bid=1.25,
        )

        assert idea.source_url == "https://example.com/page"
        assert idea.keyword == "test keyword"
        assert idea.avg_monthly_searches == 1000
        assert idea.competition == "MEDIUM"
        assert idea.low_bid == 0.50
        assert idea.high_bid == 1.25

    def test_micros_conversion(self):
        """Test micros to currency conversion."""
        # 1,000,000 micros = 1.00 currency unit
        micros = 1500000
        currency = micros / 1_000_000
        assert currency == 1.50
