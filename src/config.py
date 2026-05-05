"""
Configuration and environment handling for the keyword extractor.

Implements CrawlConfig dataclass and environment variable fallbacks
per the data model specification.
"""

import os
from dataclasses import dataclass, field
from typing import Any

from .url_utils import extract_hostname, is_valid_http_url


class ConfigError(Exception):
    """Raised when configuration is invalid."""

    pass


@dataclass
class CrawlConfig:
    """
    Runtime configuration from CLI arguments and environment.

    All fields have sensible defaults per the specification.
    """

    domain: str
    customer_id: str
    login_customer_id: str | None = None
    max_pages: int = 500
    max_depth: int = 3
    location_id: int = 2840  # United States
    language_id: int = 1000  # English
    include_adult_keywords: bool = False
    output: str = "keyword_opportunities.csv"
    sleep: float = 1.0
    requests_per_minute: int = 60
    user_agent: str | None = None
    log_level: str = "INFO"
    cache_file: str | None = None

    # Derived fields (computed after initialization)
    seed_hostname: str = field(init=False, default="")

    def __post_init__(self) -> None:
        """Validate configuration and compute derived fields."""
        self._validate()
        self.seed_hostname = extract_hostname(self.domain)

    def _validate(self) -> None:
        """Validate all configuration fields."""
        # Validate domain
        if not self.domain:
            raise ConfigError("Domain is required")

        if not is_valid_http_url(self.domain):
            raise ConfigError(
                f"Invalid domain URL: {self.domain}\n"
                f"  Must be a valid HTTP or HTTPS URL (e.g., https://example.com)"
            )

        # Validate hostname is extractable
        hostname = extract_hostname(self.domain)
        if not hostname:
            raise ConfigError(
                f"Invalid domain URL: could not extract hostname from {self.domain}\n"
                f"  Must be a valid URL with a hostname (e.g., https://example.com)"
            )

        # Validate customer_id
        if not self.customer_id:
            raise ConfigError(
                "Customer ID is required\n"
                "  Provide --customer-id or set GOOGLE_ADS_CUSTOMER_ID environment variable"
            )

        # Validate numeric constraints
        if self.max_pages < 1:
            raise ConfigError(
                f"Invalid --max-pages value: {self.max_pages}\n  Must be a positive integer (>= 1)"
            )

        if self.max_depth < 0:
            raise ConfigError(
                f"Invalid --max-depth value: {self.max_depth}\n"
                f"  Must be a non-negative integer (>= 0)"
            )

        if self.location_id <= 0:
            raise ConfigError(
                f"Invalid --location-id value: {self.location_id}\n  Must be a positive integer"
            )

        if self.language_id <= 0:
            raise ConfigError(
                f"Invalid --language-id value: {self.language_id}\n  Must be a positive integer"
            )

        if self.sleep < 0:
            raise ConfigError(
                f"Invalid --sleep value: {self.sleep}\n  Must be a non-negative number (>= 0)"
            )

        if self.requests_per_minute < 1:
            raise ConfigError(
                f"Invalid --requests-per-minute value: {self.requests_per_minute}\n"
                f"  Must be a positive integer (>= 1)"
            )

        # Validate log level
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR"}
        if self.log_level.upper() not in valid_levels:
            raise ConfigError(
                f"Invalid --log-level value: {self.log_level}\n"
                f"  Must be one of: {', '.join(sorted(valid_levels))}"
            )


def get_customer_id_from_env() -> str | None:
    """
    Get customer ID from environment variable.

    Returns:
        Customer ID string or None if not set
    """
    return os.environ.get("GOOGLE_ADS_CUSTOMER_ID")


def get_login_customer_id_from_env() -> str | None:
    """
    Get login customer ID from environment variable.

    Returns:
        Login customer ID string or None if not set
    """
    return os.environ.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID")


def resolve_customer_id(cli_value: str | None, env_value: str | None) -> str:
    """
    Resolve customer ID from CLI or environment variable.

    CLI takes precedence over environment variable.

    Args:
        cli_value: Value from CLI argument (may be None)
        env_value: Value from environment variable (may be None)

    Returns:
        Resolved customer ID string

    Raises:
        ConfigError: If neither source provides a value
    """
    if cli_value:
        return cli_value

    if env_value:
        return env_value

    raise ConfigError(
        "--customer-id is required (or set GOOGLE_ADS_CUSTOMER_ID)\n"
        "  Provide customer ID via --customer-id or GOOGLE_ADS_CUSTOMER_ID environment variable"
    )


def build_config_from_args(args: Any) -> CrawlConfig:
    """
    Build CrawlConfig from parsed CLI arguments.

    Args:
        args: Namespace from argparse with CLI arguments

    Returns:
        Validated CrawlConfig instance

    Raises:
        ConfigError: If configuration is invalid
    """
    # Resolve customer ID (CLI > env)
    customer_id = resolve_customer_id(
        getattr(args, "customer_id", None),
        get_customer_id_from_env(),
    )

    # Resolve login customer ID (CLI > env)
    login_customer_id = getattr(args, "login_customer_id", None)
    if not login_customer_id:
        login_customer_id = get_login_customer_id_from_env()

    return CrawlConfig(
        domain=args.domain,
        customer_id=customer_id,
        login_customer_id=login_customer_id,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        location_id=args.location_id,
        language_id=args.language_id,
        include_adult_keywords=args.include_adult_keywords,
        output=args.output,
        sleep=args.sleep,
        requests_per_minute=args.requests_per_minute,
        user_agent=args.user_agent,
        log_level=args.log_level,
        cache_file=args.cache_file,
    )
