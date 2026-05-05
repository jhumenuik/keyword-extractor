"""
Cache management for resume capability.

Implements JSON-based caching of processed URLs and keywords
to allow resuming interrupted extraction runs.
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Entry for a processed URL in the cache."""

    url: str
    keywords: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


@dataclass
class CacheData:
    """Full cache data structure."""

    version: int = 1
    domain: str = ""
    processed_urls: dict[str, CacheEntry] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to serializable dict."""
        return {
            "version": self.version,
            "domain": self.domain,
            "processed_urls": {
                url: {
                    "url": entry.url,
                    "keywords": entry.keywords,
                    "error": entry.error,
                }
                for url, entry in self.processed_urls.items()
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CacheData":
        """Create from dict."""
        cache = cls(
            version=data.get("version", 1),
            domain=data.get("domain", ""),
        )

        for url, entry_data in data.get("processed_urls", {}).items():
            cache.processed_urls[url] = CacheEntry(
                url=entry_data["url"],
                keywords=entry_data.get("keywords", []),
                error=entry_data.get("error"),
            )

        return cache


class CacheManager:
    """
    Manages cache file for resume capability.

    Tracks processed URLs and their keyword results to allow
    resuming interrupted runs without re-processing.
    """

    def __init__(self, cache_path: str | None, domain: str) -> None:
        """
        Initialize cache manager.

        Args:
            cache_path: Path to cache file (None to disable caching)
            domain: Domain being processed (for validation)
        """
        self.cache_path = Path(cache_path) if cache_path else None
        self.domain = domain
        self.data = CacheData(domain=domain)
        self._dirty = False

        if self.cache_path:
            self._load()

    def _load(self) -> None:
        """Load cache from file if it exists."""
        if not self.cache_path or not self.cache_path.exists():
            logger.debug("No existing cache file found")
            return

        try:
            content = self.cache_path.read_text(encoding="utf-8")
            raw_data = json.loads(content)
            self.data = CacheData.from_dict(raw_data)

            # Validate domain matches
            if self.data.domain and self.data.domain != self.domain:
                logger.warning(
                    f"Cache domain mismatch: {self.data.domain} != {self.domain}. Starting fresh."
                )
                self.data = CacheData(domain=self.domain)
                return

            logger.info(f"Loaded cache with {len(self.data.processed_urls)} processed URLs")

        except json.JSONDecodeError as e:
            logger.warning(f"Invalid cache file, starting fresh: {e}")
            self.data = CacheData(domain=self.domain)

        except Exception as e:
            logger.warning(f"Error loading cache, starting fresh: {e}")
            self.data = CacheData(domain=self.domain)

    def save(self) -> None:
        """Save cache to file."""
        if not self.cache_path:
            return

        if not self._dirty:
            return

        try:
            # Ensure parent directory exists
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)

            # Write atomically using temp file
            temp_path = self.cache_path.with_suffix(".tmp")
            temp_path.write_text(
                json.dumps(self.data.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            temp_path.replace(self.cache_path)

            self._dirty = False
            logger.debug(f"Saved cache with {len(self.data.processed_urls)} URLs")

        except Exception as e:
            logger.error(f"Failed to save cache: {e}")

    def is_processed(self, url: str) -> bool:
        """
        Check if a URL has already been processed.

        Args:
            url: URL to check

        Returns:
            True if URL has been processed (with or without error)
        """
        return url in self.data.processed_urls

    def get_processed_count(self) -> int:
        """Get count of previously processed URLs."""
        return len(self.data.processed_urls)

    def get_successful_urls(self) -> list[str]:
        """Get list of URLs that were processed successfully."""
        return [url for url, entry in self.data.processed_urls.items() if entry.error is None]

    def get_cached_keywords(self) -> list[dict[str, Any]]:
        """
        Get all cached keywords from previous run.

        Returns:
            List of keyword dicts from cache
        """
        all_keywords = []
        for entry in self.data.processed_urls.values():
            if entry.error is None:
                all_keywords.extend(entry.keywords)
        return all_keywords

    def add_result(
        self,
        url: str,
        keywords: list[dict[str, Any]] | None = None,
        error: str | None = None,
    ) -> None:
        """
        Add a processing result to the cache.

        Args:
            url: URL that was processed
            keywords: List of keyword dicts (None if error)
            error: Error message (None if successful)
        """
        self.data.processed_urls[url] = CacheEntry(
            url=url,
            keywords=keywords or [],
            error=error,
        )
        self._dirty = True

        # Auto-save after each URL
        self.save()

    def clear(self) -> None:
        """Clear all cached data."""
        self.data = CacheData(domain=self.domain)
        self._dirty = True
        self.save()
