"""
Token bucket rate limiter for API request throttling.

Implements rate limiting for Google Ads API calls per Constitution Principle III.
"""

import asyncio
import logging
import time
from threading import Lock

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter.

    Allows bursts up to the bucket size while maintaining
    the specified average rate over time.
    """

    def __init__(self, requests_per_minute: int = 60) -> None:
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute (default: 60)
        """
        self.requests_per_minute = requests_per_minute
        self.tokens = float(requests_per_minute)
        self.max_tokens = float(requests_per_minute)
        self.refill_rate = requests_per_minute / 60.0  # Tokens per second
        self.last_refill = time.time()
        self._lock = Lock()

    def acquire(self, timeout: float | None = None) -> bool:
        """
        Acquire a token, blocking if necessary.

        Args:
            timeout: Maximum time to wait in seconds (None = wait forever)

        Returns:
            True if token acquired, False if timeout
        """
        start_time = time.time()

        while True:
            with self._lock:
                self._refill()

                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return True

                # Calculate wait time
                tokens_needed = 1.0 - self.tokens
                wait_time = tokens_needed / self.refill_rate

            # Check timeout
            if timeout is not None:
                elapsed = time.time() - start_time
                if elapsed + wait_time > timeout:
                    return False

            # Wait for tokens to refill
            time.sleep(min(wait_time, 0.1))  # Check every 100ms max

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

    def wait(self) -> None:
        """
        Wait until a request can be made.

        Convenience method that blocks until a token is available.
        """
        self.acquire()
        logger.debug(f"Rate limiter: {self.tokens:.1f}/{self.max_tokens:.0f} tokens remaining")


class AsyncRateLimiter:
    """
    Async token bucket rate limiter.

    Allows bursts up to the bucket size while maintaining
    the specified average rate over time.
    """

    def __init__(self, requests_per_minute: int = 60) -> None:
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute (default: 60)
        """
        self.requests_per_minute = requests_per_minute
        self.tokens = float(requests_per_minute)
        self.max_tokens = float(requests_per_minute)
        self.refill_rate = requests_per_minute / 60.0  # Tokens per second
        self.last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, timeout: float | None = None) -> bool:
        """
        Acquire a token, awaiting if necessary.

        Args:
            timeout: Maximum time to wait in seconds (None = wait forever)

        Returns:
            True if token acquired, False if timeout
        """
        start_time = time.monotonic()

        while True:
            async with self._lock:
                self._refill()

                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return True

                tokens_needed = 1.0 - self.tokens
                wait_time = tokens_needed / self.refill_rate

            if timeout is not None:
                elapsed = time.monotonic() - start_time
                if elapsed + wait_time > timeout:
                    return False

            await asyncio.sleep(min(wait_time, 0.1))

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

    async def wait(self) -> None:
        """
        Wait until a request can be made.

        Convenience method that awaits until a token is available.
        """
        await self.acquire()
        logger.debug(
            f"Async rate limiter: {self.tokens:.1f}/{self.max_tokens:.0f} tokens remaining"
        )


class SleepEnforcer:
    """
    Simple sleep enforcer between requests.

    Ensures a minimum delay between consecutive requests.
    """

    def __init__(self, sleep_seconds: float = 1.0) -> None:
        """
        Initialize sleep enforcer.

        Args:
            sleep_seconds: Minimum seconds between requests
        """
        self.sleep_seconds = sleep_seconds
        self.last_request_time: float | None = None
        self._lock = Lock()

    def wait(self) -> None:
        """
        Wait for the required sleep interval.

        If called before the sleep interval has elapsed since the last
        request, sleeps for the remaining time.
        """
        with self._lock:
            if self.last_request_time is not None:
                elapsed = time.time() - self.last_request_time
                remaining = self.sleep_seconds - elapsed

                if remaining > 0:
                    logger.debug(f"Sleep enforcer: waiting {remaining:.2f}s")
                    time.sleep(remaining)

            self.last_request_time = time.time()
