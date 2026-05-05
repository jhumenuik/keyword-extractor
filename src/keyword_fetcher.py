"""
Google Ads API keyword fetcher.

Implements keyword idea fetching using the KeywordPlanIdeaService
with URL seed per Constitution Principle III.
"""

import logging
from dataclasses import dataclass
from typing import Any

from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

logger = logging.getLogger(__name__)


# Micros conversion factor (1,000,000 micros = 1 currency unit)
MICROS_PER_UNIT = 1_000_000

# Retry configuration
MAX_RETRY_ATTEMPTS = 3
MIN_RETRY_WAIT = 1  # seconds
MAX_RETRY_WAIT = 60  # seconds


def _is_retryable_error(exception: BaseException) -> bool:
    """
    Check if an exception is retryable.

    Retryable errors include:
    - 429 Too Many Requests (rate limiting)
    - 5xx Server errors (transient failures)

    Args:
        exception: The exception to check

    Returns:
        True if the error should be retried
    """
    if isinstance(exception, GoogleAdsException):
        for error in exception.failure.errors:
            error_code = error.error_code
            # Check for rate limiting
            if hasattr(error_code, "quota_error"):
                return True
            # Check for internal errors (5xx equivalent)
            if hasattr(error_code, "internal_error"):
                return True
        return False

    # Retry on connection errors
    error_str = str(exception).lower()
    return any(
        indicator in error_str
        for indicator in ["connection", "timeout", "unavailable", "503", "502", "500"]
    )


@dataclass
class KeywordIdea:
    """
    Normalized keyword idea from Google Ads API.

    Stores keyword data with metrics in standard units.
    """

    source_url: str
    keyword: str
    avg_monthly_searches: int
    competition: str
    low_bid: float
    high_bid: float


def create_google_ads_client(config: dict[str, Any]) -> GoogleAdsClient:
    """
    Create GoogleAdsClient from configuration dict.

    Uses load_from_dict() per Constitution Principle I.

    Args:
        config: Configuration dict with credentials

    Returns:
        Initialized GoogleAdsClient instance
    """
    return GoogleAdsClient.load_from_dict(config)


class KeywordFetcher:
    """
    Fetches keyword ideas from Google Ads API.

    Uses the KeywordPlanIdeaService with URL seed to get
    keyword suggestions for a given URL.
    """

    def __init__(
        self,
        client: GoogleAdsClient,
        customer_id: str,
        location_id: int = 2840,
        language_id: int = 1000,
        include_adult_keywords: bool = False,
    ) -> None:
        """
        Initialize fetcher with client and settings.

        Args:
            client: Initialized GoogleAdsClient
            customer_id: Google Ads customer ID (10 digits, no dashes)
            location_id: Geo target constant ID (default: 2840 = United States)
            language_id: Language constant ID (default: 1000 = English)
        """
        self.client = client
        self.customer_id = customer_id
        self.location_id = location_id
        self.language_id = language_id
        self.include_adult_keywords = include_adult_keywords

        # Get service
        self.keyword_plan_idea_service = client.get_service("KeywordPlanIdeaService")
        self.googleads_service = client.get_service("GoogleAdsService")

    def fetch_keywords(self, url: str) -> list[KeywordIdea]:
        """
        Fetch keyword ideas for a URL.

        Uses generate_keyword_ideas with url_seed.
        Implements exponential backoff with jitter for retryable errors.

        Args:
            url: URL to get keyword ideas for

        Returns:
            List of KeywordIdea instances

        Raises:
            GoogleAdsException: For non-retryable API errors
        """
        return self._fetch_keywords_with_retry(url)

    @retry(
        stop=stop_after_attempt(MAX_RETRY_ATTEMPTS),
        wait=wait_exponential_jitter(initial=MIN_RETRY_WAIT, max=MAX_RETRY_WAIT),
        retry=retry_if_exception(_is_retryable_error),
        reraise=True,
    )
    def _fetch_keywords_with_retry(self, url: str) -> list[KeywordIdea]:
        """
        Internal method with retry logic.

        Args:
            url: URL to get keyword ideas for

        Returns:
            List of KeywordIdea instances
        """
        # Build request
        request = self._build_request(url)

        # Execute request
        response = self.keyword_plan_idea_service.generate_keyword_ideas(request=request)

        # Parse response
        keywords = []
        for result in response:
            keyword = self._parse_keyword_result(result, url)
            keywords.append(keyword)

        logger.debug(f"Fetched {len(keywords)} keywords for {url}")
        return keywords

    def _build_request(self, url: str) -> Any:
        """
        Build generate_keyword_ideas request.

        Args:
            url: URL for url_seed

        Returns:
            Request object
        """
        request = self.client.get_type("GenerateKeywordIdeasRequest")

        request.customer_id = self.customer_id

        # Set location targeting
        request.geo_target_constants.append(
            self.googleads_service.geo_target_constant_path(self.location_id)
        )

        # Set language targeting
        request.language = self.googleads_service.language_constant_path(self.language_id)

        # Set network to Google Search only
        request.keyword_plan_network = self.client.enums.KeywordPlanNetworkEnum.GOOGLE_SEARCH

        # Set adult keywords flag
        request.include_adult_keywords = self.include_adult_keywords

        # Set URL seed
        request.url_seed.url = url

        return request

    def _parse_keyword_result(self, result: Any, source_url: str) -> KeywordIdea:
        """
        Parse a keyword idea result into KeywordIdea.

        Args:
            result: Raw result from API response
            source_url: URL that generated this keyword

        Returns:
            KeywordIdea instance
        """
        metrics = result.keyword_idea_metrics

        # Extract keyword text
        keyword = result.text

        # Extract avg monthly searches (default to 0 if None)
        avg_monthly_searches = metrics.avg_monthly_searches
        if avg_monthly_searches is None:
            avg_monthly_searches = 0

        # Extract competition level (enum name)
        competition = metrics.competition.name
        if competition is None:
            competition = "UNKNOWN"

        # Extract and convert bid values from micros
        low_bid_micros = metrics.low_top_of_page_bid_micros
        high_bid_micros = metrics.high_top_of_page_bid_micros

        low_bid = self._micros_to_currency(low_bid_micros)
        high_bid = self._micros_to_currency(high_bid_micros)

        return KeywordIdea(
            source_url=source_url,
            keyword=keyword,
            avg_monthly_searches=avg_monthly_searches,
            competition=competition,
            low_bid=low_bid,
            high_bid=high_bid,
        )

    def _micros_to_currency(self, micros: int | None) -> float:
        """
        Convert micros to currency units.

        Args:
            micros: Value in micros (1,000,000 micros = 1 unit)

        Returns:
            Value in currency units, or 0.0 if None
        """
        if micros is None:
            return 0.0
        return micros / MICROS_PER_UNIT
