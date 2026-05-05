"""Unit tests for configuration validation."""

import pytest

from src.config import ConfigError, CrawlConfig


class TestCrawlConfigValidation:
    """Tests for CrawlConfig validation in _validate."""

    def test_valid_config_accepted(self):
        """Should accept a well-formed config without raising."""
        config = CrawlConfig(
            domain="https://example.com",
            customer_id="1234567890",
        )
        assert config.seed_hostname == "example.com"

    def test_invalid_hostname_rejected(self):
        """Should reject domain URLs with no extractable hostname."""
        with pytest.raises(ConfigError, match="could not extract hostname"):
            CrawlConfig(
                domain="https://",
                customer_id="1234567890",
            )

    def test_missing_domain_rejected(self):
        """Should reject empty domain."""
        with pytest.raises(ConfigError, match="Domain is required"):
            CrawlConfig(
                domain="",
                customer_id="1234567890",
            )

    def test_non_http_domain_rejected(self):
        """Should reject non-HTTP/HTTPS URLs."""
        with pytest.raises(ConfigError, match="Must be a valid HTTP or HTTPS URL"):
            CrawlConfig(
                domain="ftp://example.com",
                customer_id="1234567890",
            )

    def test_missing_customer_id_rejected(self):
        """Should reject empty customer ID."""
        with pytest.raises(ConfigError, match="Customer ID is required"):
            CrawlConfig(
                domain="https://example.com",
                customer_id="",
            )

    def test_seed_hostname_derived_correctly(self):
        """seed_hostname should be derived from domain after validation."""
        config = CrawlConfig(
            domain="https://www.example.com/path/",
            customer_id="1234567890",
        )
        assert config.seed_hostname == "www.example.com"
