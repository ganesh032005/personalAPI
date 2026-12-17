"""A small in-memory sliding-window rate limiter.

Good enough for a single-instance personal site. If you run several replicas,
swap this for a shared store (Redis) - the dependency interface stays the same.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from math import ceil

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def hit(self, key: str, limit: int, window: float) -> float | None:
        """Record a hit. Returns None if allowed, else seconds until the next slot."""
        now = time.monotonic()
        with self._lock:
            self._sweep(now, window)
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= window:
                q.popleft()
            if len(q) >= limit:
                return window - (now - q[0])
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _sweep(self, now: float, window: float) -> None:
        # Drop idle keys now and then so memory stays bounded.
        if now - self._last_sweep < 300:
            return
        self._last_sweep = now
        for k in [k for k, q in self._hits.items() if not q or now - q[-1] >= max(window, 3600)]:
            del self._hits[k]


def client_ip(request: Request) -> str:
    # Behind a proxy, run uvicorn with --proxy-headers so request.client is the real IP.
    return request.client.host if request.client else "unknown"


def rate_limit(name: str, setting: str, window: float):
    """Dependency factory: `Depends(rate_limit("contact", "contact_limit_per_hour", 3600))`."""

    def dependency(request: Request) -> None:
        limit = getattr(request.app.state.settings, setting)
        limiter: RateLimiter = request.app.state.limiter
        retry = limiter.hit(f"{name}:{client_ip(request)}", limit, window)
        if retry is not None:
            raise HTTPException(
                429,
                "Too many requests, please slow down.",
                headers={"Retry-After": str(ceil(retry))},
            )

    return dependency
