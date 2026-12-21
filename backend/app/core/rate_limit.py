"""Sliding-window rate limiting.

State is kept in memory, so limits apply per API process. That is adequate for
a single-instance deployment; for several instances swap ``RateLimiter`` for a
shared-store implementation (for example Redis) behind the same interface.
"""

import math
import threading
import time
from collections import deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitedError

WINDOW_SECONDS = 60.0


class RateLimiter:
    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window: float = WINDOW_SECONDS) -> None:
        """Record a hit for ``key``; raise ``RateLimitedError`` when over ``limit``."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - window:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, math.ceil(hits[0] + window - now))
                raise RateLimitedError(headers={"Retry-After": str(retry_after)})
            hits.append(now)
            self._prune(now, window)

    def _prune(self, now: float, window: float) -> None:
        # Opportunistic cleanup so abandoned keys cannot grow memory forever.
        if len(self._hits) > 10_000:
            for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - window]:
                del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()


def client_ip(request: Request) -> str:
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce(key: str, limit_setting: str) -> None:
    """Apply the limit named by a ``Settings`` attribute to ``key``."""
    settings = get_settings()
    if settings.rate_limit_enabled:
        rate_limiter.check(key, getattr(settings, limit_setting))


def limit_by_ip(scope: str, limit_setting: str):
    """FastAPI dependency factory limiting requests per client IP."""

    def dependency(request: Request) -> None:
        enforce(f"{scope}:ip:{client_ip(request)}", limit_setting)

    return dependency
