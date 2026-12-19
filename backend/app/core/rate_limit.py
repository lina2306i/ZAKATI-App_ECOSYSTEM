"""Lightweight sliding-window in-memory rate limiter for auth and assistant routes (US-032)."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Trop de requêtes. Veuillez réessayer dans quelques instants.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


auth_rate_limiter = RateLimiter(max_requests=20, window_seconds=60)
assistant_rate_limiter = RateLimiter(max_requests=30, window_seconds=60)


async def limit_auth_requests(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(f"auth:{ip}")


async def limit_assistant_requests(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    assistant_rate_limiter.check(f"assistant:{ip}")
