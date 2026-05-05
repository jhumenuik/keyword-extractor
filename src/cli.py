"""
CLI entry point and argument parsing for the keyword extractor.

Implements all CLI arguments per FR-001 to FR-013 in the specification.
"""

import argparse
import logging
import sys

from .config import ConfigError, build_config_from_args
from .credentials import (
    CredentialError,
    build_client_config,
    load_credentials,
    validate_customer_id,
)

# Exit codes per CLI contract
EXIT_SUCCESS = 0
EXIT_CONFIG_ERROR = 1
EXIT_CREDENTIAL_ERROR = 2
EXIT_NETWORK_ERROR = 3
EXIT_API_ERROR = 4
EXIT_PARTIAL_COMPLETION = 5


def create_parser() -> argparse.ArgumentParser:
    """
    Create the argument parser with all CLI arguments.

    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        prog="keyword_extractor",
        description=(
            "Extract keyword opportunities from a domain using Google Ads API.\n\n"
            "Crawls a target domain, extracts unique URLs, queries Google Ads\n"
            "KeywordPlanIdeaService for keyword ideas, and exports results to CSV."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  %(prog)s --domain https://example.com --customer-id 1234567890\n"
            "  %(prog)s --domain https://example.com --customer-id 1234567890 --max-pages 50\n"
            "\n"
            "Environment variables:\n"
            "  GOOGLE_ADS_CUSTOMER_ID       Google Ads customer ID\n"
            "  GOOGLE_ADS_LOGIN_CUSTOMER_ID MCC login customer ID\n"
        ),
    )

    # Required arguments
    parser.add_argument(
        "--domain",
        required=True,
        help="Starting URL or domain (e.g., https://example.com)",
    )

    # Customer ID (required, but can come from env)
    parser.add_argument(
        "--customer-id",
        dest="customer_id",
        help="Google Ads customer ID (10-digit numeric). Can also use GOOGLE_ADS_CUSTOMER_ID env var.",
    )

    # Optional arguments
    parser.add_argument(
        "--login-customer-id",
        dest="login_customer_id",
        help="MCC login customer ID for manager accounts. Can also use GOOGLE_ADS_LOGIN_CUSTOMER_ID env var.",
    )

    parser.add_argument(
        "--max-pages",
        dest="max_pages",
        type=int,
        default=500,
        help="Maximum number of URLs to crawl (default: 500)",
    )

    parser.add_argument(
        "--max-depth",
        dest="max_depth",
        type=int,
        default=3,
        help="Maximum crawl depth from seed URL (default: 3)",
    )

    parser.add_argument(
        "--location-id",
        dest="location_id",
        type=int,
        default=2840,
        help="Geo target constant ID (default: 2840 for United States)",
    )

    parser.add_argument(
        "--language-id",
        dest="language_id",
        type=int,
        default=1000,
        help="Language constant ID (default: 1000 for English)",
    )

    parser.add_argument(
        "--include-adult-keywords",
        dest="include_adult_keywords",
        action="store_true",
        help="Include adult keywords in results (default: false)",
    )

    parser.add_argument(
        "--output",
        default="keyword_opportunities.csv",
        help="Output CSV file path (default: keyword_opportunities.csv)",
    )

    parser.add_argument(
        "--sleep",
        type=float,
        default=1.0,
        help="Seconds to wait between HTTP requests (default: 1.0)",
    )

    parser.add_argument(
        "--requests-per-minute",
        dest="requests_per_minute",
        type=int,
        default=60,
        help="Maximum API requests per minute (default: 60)",
    )

    parser.add_argument(
        "--user-agent",
        dest="user_agent",
        help="Custom User-Agent for HTTP requests",
    )

    parser.add_argument(
        "--log-level",
        dest="log_level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging verbosity (default: INFO)",
    )

    parser.add_argument(
        "--cache-file",
        dest="cache_file",
        help="Path to cache file for resume capability",
    )

    return parser


def setup_logging(log_level: str) -> None:
    """
    Configure structured logging with the specified level.

    Args:
        log_level: Logging level string (DEBUG, INFO, WARNING, ERROR)
    """
    level = getattr(logging, log_level.upper())

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stderr)],
    )

    # Suppress noisy loggers from dependencies
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("google.ads").setLevel(logging.WARNING)


def run_cli() -> int:
    """
    Main CLI entry point.

    Parses arguments, validates configuration, loads credentials,
    and runs the keyword extraction.

    Returns:
        Exit code (0 for success, non-zero for errors)
    """
    parser = create_parser()
    args = parser.parse_args()

    # Setup logging first
    setup_logging(args.log_level)
    logger = logging.getLogger("cli")

    try:
        # Build and validate configuration
        config = build_config_from_args(args)

        # Validate customer ID format
        config.customer_id = validate_customer_id(config.customer_id)

        logger.info(f"Starting extraction for {config.domain}")
        logger.debug(f"Config: max_pages={config.max_pages}, max_depth={config.max_depth}")

        # Load credentials (will launch browser auth if refresh token is missing/expired)
        credentials = load_credentials()
        client_config = build_client_config(credentials)

        # Add customer IDs to config for API calls
        if config.login_customer_id:
            client_config["login_customer_id"] = validate_customer_id(config.login_customer_id)

        logger.debug("Credentials loaded successfully")

        # Run the extraction (will be implemented in orchestration phase)
        from .orchestrator import run_extraction

        result = run_extraction(config, client_config)

        if result.partial:
            logger.warning(
                f"Partial completion: {result.urls_processed}/{result.urls_crawled} URLs processed"
            )
            return EXIT_PARTIAL_COMPLETION

        logger.info("Extraction complete")
        _print_summary(result)

        return EXIT_SUCCESS

    except ConfigError as e:
        logger.error(f"Configuration error: {e}")
        return EXIT_CONFIG_ERROR

    except CredentialError as e:
        logger.error(f"Credential error: {e}")
        return EXIT_CREDENTIAL_ERROR

    except ImportError as e:
        # Orchestrator not yet implemented
        logger.error(f"Import error: {e}")
        logger.info("Run implementation is not yet complete")
        return EXIT_CONFIG_ERROR

    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        return EXIT_PARTIAL_COMPLETION

    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        return EXIT_API_ERROR


def _print_summary(result) -> None:
    """Print extraction summary to stdout."""
    print("\n=== Summary ===")
    print(f"URLs crawled: {result.urls_crawled}")
    print(f"URLs processed: {result.urls_processed}")
    if hasattr(result, "urls_skipped") and result.urls_skipped > 0:
        print(f"URLs from cache: {result.urls_skipped}")
    print(f"Keywords collected: {result.total_keywords}")
    print(f"Errors: {len(result.errors)}")
    print(f"Output: {result.output_path}")
