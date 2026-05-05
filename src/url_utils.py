"""
URL utility functions for normalization, domain matching, and resolution.

These are pure functions with no side effects, designed for testability
per Constitution Principle VII.
"""

from urllib.parse import urljoin, urlparse, urlunparse


def normalize_url(url: str) -> str:
    """
    Normalize a URL by lowercasing scheme and host, stripping query
    parameters, fragments, and trailing slashes.

    Args:
        url: The URL to normalize

    Returns:
        Normalized URL string

    Examples:
        >>> normalize_url("HTTPS://Example.COM/Page?a=1#section")
        'https://example.com/Page'
        >>> normalize_url("https://example.com/path/")
        'https://example.com/path'
        >>> normalize_url("https://example.com/")
        'https://example.com/'
    """
    parsed = urlparse(url)

    # Lowercase scheme and netloc (hostname)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()

    # Keep path as-is but remove trailing slash (except for root)
    path = parsed.path
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    # Reconstruct URL without query, params, or fragment
    normalized = urlunparse(
        (
            scheme,
            netloc,
            path,
            "",  # params (stripped)
            "",  # query (stripped)
            "",  # fragment (stripped)
        )
    )

    return normalized


def is_same_domain(url: str, seed_hostname: str) -> bool:
    """
    Check if a URL belongs to the same domain as the seed hostname.

    Uses exact hostname matching per Constitution Principle II.

    Args:
        url: The URL to check
        seed_hostname: The hostname to match against (lowercase)

    Returns:
        True if the URL's hostname matches the seed hostname

    Examples:
        >>> is_same_domain("https://example.com/page", "example.com")
        True
        >>> is_same_domain("https://sub.example.com/page", "example.com")
        False
        >>> is_same_domain("https://other.com/page", "example.com")
        False
    """
    parsed = urlparse(url)
    url_hostname = parsed.netloc.lower()

    # Remove port if present for comparison
    if ":" in url_hostname:
        url_hostname = url_hostname.split(":")[0]

    seed_hostname_clean = seed_hostname.lower()
    if ":" in seed_hostname_clean:
        seed_hostname_clean = seed_hostname_clean.split(":")[0]

    return url_hostname == seed_hostname_clean


def resolve_relative_url(base_url: str, relative_url: str) -> str:
    """
    Convert a relative URL to an absolute URL using the base URL.

    Args:
        base_url: The base URL of the current page
        relative_url: The relative URL found in the page

    Returns:
        Absolute URL string

    Examples:
        >>> resolve_relative_url("https://example.com/page/", "/about")
        'https://example.com/about'
        >>> resolve_relative_url("https://example.com/page/", "sub")
        'https://example.com/page/sub'
        >>> resolve_relative_url("https://example.com/page/", "../other")
        'https://example.com/other'
    """
    return urljoin(base_url, relative_url)


def is_valid_http_url(url: str) -> bool:
    """
    Check if a URL uses HTTP or HTTPS scheme.

    Args:
        url: The URL to check

    Returns:
        True if the URL uses http or https scheme

    Examples:
        >>> is_valid_http_url("https://example.com")
        True
        >>> is_valid_http_url("http://example.com")
        True
        >>> is_valid_http_url("ftp://example.com")
        False
        >>> is_valid_http_url("javascript:void(0)")
        False
    """
    parsed = urlparse(url)
    return parsed.scheme.lower() in ("http", "https")


def extract_hostname(url: str) -> str:
    """
    Extract the hostname from a URL.

    Args:
        url: The URL to extract hostname from

    Returns:
        Lowercase hostname string

    Examples:
        >>> extract_hostname("https://Example.COM/page")
        'example.com'
        >>> extract_hostname("https://example.com:8080/page")
        'example.com'
    """
    parsed = urlparse(url)
    hostname = parsed.netloc.lower()

    # Remove port if present
    if ":" in hostname:
        hostname = hostname.split(":")[0]

    return hostname
