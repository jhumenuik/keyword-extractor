"""Unit tests for URL utility functions."""

from src.url_utils import (
    extract_hostname,
    is_same_domain,
    is_valid_http_url,
    normalize_url,
    resolve_relative_url,
)


class TestNormalizeUrl:
    """Tests for normalize_url function."""

    def test_lowercase_scheme(self):
        """Scheme should be lowercased."""
        assert normalize_url("HTTPS://example.com/page") == "https://example.com/page"
        assert normalize_url("HTTP://example.com/page") == "http://example.com/page"

    def test_lowercase_hostname(self):
        """Hostname should be lowercased."""
        assert normalize_url("https://EXAMPLE.COM/page") == "https://example.com/page"
        assert normalize_url("https://Example.Com/Page") == "https://example.com/Page"

    def test_preserve_path_case(self):
        """Path case should be preserved."""
        assert normalize_url("https://example.com/Page") == "https://example.com/Page"
        assert normalize_url("https://example.com/PAGE") == "https://example.com/PAGE"

    def test_strip_query_parameters(self):
        """Query parameters should be stripped."""
        assert normalize_url("https://example.com/page?a=1") == "https://example.com/page"
        assert normalize_url("https://example.com/page?a=1&b=2") == "https://example.com/page"
        assert normalize_url("https://example.com/?query=test") == "https://example.com/"

    def test_strip_fragment(self):
        """Fragment identifiers should be stripped."""
        assert normalize_url("https://example.com/page#section") == "https://example.com/page"
        assert normalize_url("https://example.com/#top") == "https://example.com/"

    def test_strip_query_and_fragment(self):
        """Both query and fragment should be stripped."""
        assert normalize_url("https://example.com/page?a=1#section") == "https://example.com/page"

    def test_strip_trailing_slash(self):
        """Trailing slash should be stripped (except for root)."""
        assert normalize_url("https://example.com/page/") == "https://example.com/page"
        assert normalize_url("https://example.com/a/b/c/") == "https://example.com/a/b/c"

    def test_preserve_root_trailing_slash(self):
        """Root path trailing slash should be preserved."""
        assert normalize_url("https://example.com/") == "https://example.com/"

    def test_complex_url(self):
        """Complex URL with all components."""
        url = "HTTPS://Example.COM/Path/To/Page/?query=value#section"
        expected = "https://example.com/Path/To/Page"
        assert normalize_url(url) == expected


class TestIsSameDomain:
    """Tests for is_same_domain function."""

    def test_same_domain(self):
        """Should return True for matching hostnames."""
        assert is_same_domain("https://example.com/page", "example.com") is True
        assert is_same_domain("http://example.com/", "example.com") is True

    def test_different_domain(self):
        """Should return False for different hostnames."""
        assert is_same_domain("https://other.com/page", "example.com") is False

    def test_subdomain_not_same(self):
        """Subdomains should not match (exact hostname required)."""
        assert is_same_domain("https://sub.example.com/page", "example.com") is False
        assert is_same_domain("https://www.example.com/page", "example.com") is False

    def test_case_insensitive(self):
        """Hostname comparison should be case-insensitive."""
        assert is_same_domain("https://EXAMPLE.COM/page", "example.com") is True
        assert is_same_domain("https://example.com/page", "EXAMPLE.COM") is True

    def test_with_port(self):
        """Port should be ignored in comparison."""
        assert is_same_domain("https://example.com:8080/page", "example.com") is True
        assert is_same_domain("https://example.com/page", "example.com:8080") is True


class TestResolveRelativeUrl:
    """Tests for resolve_relative_url function."""

    def test_absolute_path(self):
        """Absolute paths should resolve correctly."""
        base = "https://example.com/page/"
        assert resolve_relative_url(base, "/about") == "https://example.com/about"
        assert resolve_relative_url(base, "/a/b/c") == "https://example.com/a/b/c"

    def test_relative_path(self):
        """Relative paths should resolve correctly."""
        base = "https://example.com/page/"
        assert resolve_relative_url(base, "sub") == "https://example.com/page/sub"
        assert resolve_relative_url(base, "a/b") == "https://example.com/page/a/b"

    def test_parent_path(self):
        """Parent path references should resolve correctly."""
        base = "https://example.com/a/b/c/"
        assert resolve_relative_url(base, "../d") == "https://example.com/a/b/d"
        assert resolve_relative_url(base, "../../d") == "https://example.com/a/d"

    def test_full_url(self):
        """Full URLs should be returned as-is."""
        base = "https://example.com/page/"
        assert resolve_relative_url(base, "https://other.com/page") == "https://other.com/page"

    def test_protocol_relative(self):
        """Protocol-relative URLs should resolve correctly."""
        base = "https://example.com/page/"
        assert resolve_relative_url(base, "//other.com/page") == "https://other.com/page"


class TestIsValidHttpUrl:
    """Tests for is_valid_http_url function."""

    def test_https_valid(self):
        """HTTPS URLs should be valid."""
        assert is_valid_http_url("https://example.com") is True
        assert is_valid_http_url("HTTPS://example.com") is True

    def test_http_valid(self):
        """HTTP URLs should be valid."""
        assert is_valid_http_url("http://example.com") is True
        assert is_valid_http_url("HTTP://example.com") is True

    def test_other_schemes_invalid(self):
        """Other schemes should be invalid."""
        assert is_valid_http_url("ftp://example.com") is False
        assert is_valid_http_url("mailto:test@example.com") is False
        assert is_valid_http_url("javascript:void(0)") is False
        assert is_valid_http_url("file:///path/to/file") is False


class TestExtractHostname:
    """Tests for extract_hostname function."""

    def test_simple_url(self):
        """Extract hostname from simple URL."""
        assert extract_hostname("https://example.com/page") == "example.com"

    def test_with_port(self):
        """Port should be stripped."""
        assert extract_hostname("https://example.com:8080/page") == "example.com"

    def test_lowercase(self):
        """Hostname should be lowercased."""
        assert extract_hostname("https://EXAMPLE.COM/page") == "example.com"
