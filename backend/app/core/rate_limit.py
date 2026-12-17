from collections import defaultdict, deque
import threading
import time
from typing import Deque, Dict

from app.core.exceptions import AppError


class RateLimitError(AppError):
    """Raised when an endpoint exceeds its sliding-window rate threshold."""

    def __init__(self, message: str = "Too many attempts. Please wait a moment and try again.") -> None:
        super().__init__(message=message, status_code=429, error_code="rate_limit_exceeded")


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by endpoint + client key."""

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_attempts: int, window_seconds: int) -> None:
        if max_attempts <= 0 or window_seconds <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_attempts:
                raise RateLimitError()
            bucket.append(now)

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()


_GLOBAL_LIMITER = SlidingWindowRateLimiter()


def enforce_rate_limit(
    scope: str,
    identifier: str,
    max_attempts: int,
    window_seconds: int,
    enabled: bool = True,
    limiter: SlidingWindowRateLimiter | None = None,
) -> None:
    if not enabled:
        return
    target = limiter or _GLOBAL_LIMITER
    key = f"{scope}:{identifier}"
    target.check(key, max_attempts=max_attempts, window_seconds=window_seconds)


def reset_rate_limits() -> None:
    _GLOBAL_LIMITER.clear()
