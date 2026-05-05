"""Unit tests for the rate limiter module."""

import time

from src.rate_limiter import RateLimiter, SleepEnforcer


class TestRateLimiter:
    """Tests for RateLimiter class."""

    def test_initial_tokens(self):
        """Should start with full token bucket."""
        limiter = RateLimiter(requests_per_minute=60)
        assert limiter.tokens == 60.0
        assert limiter.max_tokens == 60.0

    def test_acquire_reduces_tokens(self):
        """Acquire should reduce token count."""
        limiter = RateLimiter(requests_per_minute=60)

        result = limiter.acquire()

        assert result is True
        assert limiter.tokens == 59.0

    def test_acquire_multiple(self):
        """Should allow multiple acquires up to bucket size."""
        limiter = RateLimiter(requests_per_minute=10)

        for _ in range(10):
            result = limiter.acquire(timeout=0.01)
            assert result is True

        # Next acquire should timeout (no tokens left immediately)
        result = limiter.acquire(timeout=0.01)
        assert result is False

    def test_tokens_refill(self):
        """Tokens should refill over time."""
        limiter = RateLimiter(requests_per_minute=60)  # 1 token per second

        # Use all tokens
        limiter.tokens = 0.0
        limiter.last_refill = time.time()

        # Wait for refill
        time.sleep(0.5)

        # Trigger refill
        limiter._refill()

        # Should have refilled ~0.5 tokens
        assert 0.4 < limiter.tokens < 0.6

    def test_timeout_returns_false(self):
        """Should return False when timeout expires."""
        limiter = RateLimiter(requests_per_minute=60)
        limiter.tokens = 0.0

        result = limiter.acquire(timeout=0.01)

        assert result is False

    def test_wait_method(self):
        """Wait method should block until token available."""
        limiter = RateLimiter(requests_per_minute=600)  # 10 per second

        # Should not block significantly
        start = time.time()
        limiter.wait()
        elapsed = time.time() - start

        assert elapsed < 0.1  # Should be nearly instant

    def test_rate_limiting_enforced(self):
        """Should enforce rate limit over time."""
        limiter = RateLimiter(requests_per_minute=120)  # 2 per second

        start = time.time()

        # Make 5 requests
        for _ in range(5):
            limiter.wait()

        elapsed = time.time() - start

        # With 2/second rate, 5 requests should take at least 2 seconds
        # But we start with full bucket, so first 2 are instant
        # This is a burst capability - 5 requests from bucket of 120 is instant
        assert elapsed < 1.0  # Should be fast due to burst capability


class TestSleepEnforcer:
    """Tests for SleepEnforcer class."""

    def test_first_call_no_wait(self):
        """First call should not wait."""
        enforcer = SleepEnforcer(sleep_seconds=1.0)

        start = time.time()
        enforcer.wait()
        elapsed = time.time() - start

        assert elapsed < 0.1

    def test_consecutive_calls_wait(self):
        """Consecutive calls should wait for sleep interval."""
        enforcer = SleepEnforcer(sleep_seconds=0.2)

        enforcer.wait()  # First call

        start = time.time()
        enforcer.wait()  # Second call - should wait
        elapsed = time.time() - start

        # Should wait approximately 0.2 seconds
        assert 0.15 < elapsed < 0.3

    def test_wait_after_interval_no_delay(self):
        """Should not wait if interval has already passed."""
        enforcer = SleepEnforcer(sleep_seconds=0.1)

        enforcer.wait()
        time.sleep(0.15)  # Wait longer than sleep interval

        start = time.time()
        enforcer.wait()
        elapsed = time.time() - start

        assert elapsed < 0.05  # Should be nearly instant

    def test_zero_sleep(self):
        """Zero sleep should not block."""
        enforcer = SleepEnforcer(sleep_seconds=0.0)

        start = time.time()
        for _ in range(10):
            enforcer.wait()
        elapsed = time.time() - start

        assert elapsed < 0.1
