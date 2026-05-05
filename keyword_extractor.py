#!/usr/bin/env python3
"""
Python Keyword Extractor - Google Ads API Integration

A CLI tool that crawls a target domain, extracts unique URLs, queries
Google Ads KeywordPlanIdeaService for keyword ideas using each URL as a seed,
and exports aggregated results to a CSV file.

Usage:
    python keyword_extractor.py --domain https://example.com --customer-id 1234567890

For full options:
    python keyword_extractor.py --help
"""

import sys


def main() -> int:
    """Main entry point for the keyword extractor."""
    # Import here to allow module-level imports to be tested
    from src.cli import run_cli

    return run_cli()


if __name__ == "__main__":
    sys.exit(main())
