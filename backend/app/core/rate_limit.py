"""Redis/Upstash-compatible rate limiting middleware with in-memory fallback."""

import logging
import time
from collections import defaultdict, deque

import redis.asyncio as aioredis
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

logger = logging.getLogger(__name__)


def _extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class SlidingWindowRateLimitMiddleware(BaseHTTPMiddleware):
    """Per-client rate limiter backed by Redis/Upstash when configured, else in-memory."""

    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        redis_url: str = "",
    ) -> None:
        super().__init__(app)
        self.requests_per_minute = max(1, requests_per_minute)
        self.window_seconds = 60.0
        self.redis_url = redis_url.strip()
        self._redis_client: aioredis.Redis | None = (
            aioredis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
            if self.redis_url
            else None
        )
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def _check_redis_limit(self, client_ip: str) -> tuple[bool, int]:
        """Increment current minute bucket atomically via Redis pipeline."""
        assert self._redis_client is not None
        bucket_id = int(time.time() // self.window_seconds)
        key = f"jobtrack:rl:{client_ip}:{bucket_id}"
        async with self._redis_client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, int(self.window_seconds) + 5)
            results = await pipe.execute()
        count = int(results[0])
        remaining = max(0, self.requests_per_minute - count)
        return count <= self.requests_per_minute, remaining

    def _check_memory_limit(self, client_ip: str) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self._hits[client_ip]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.requests_per_minute:
            return False, 0
        bucket.append(now)
        return True, max(0, self.requests_per_minute - len(bucket))

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in {"/health", "/api/v1/health"}:
            return await call_next(request)

        client_ip = _extract_client_ip(request)
        allowed = True
        remaining = self.requests_per_minute

        if self._redis_client is not None:
            try:
                allowed, remaining = await self._check_redis_limit(client_ip)
            except aioredis.RedisError as exc:
                logger.warning("Redis rate limiter fallback to memory: %s", type(exc).__name__)
                allowed, remaining = self._check_memory_limit(client_ip)
        else:
            allowed, remaining = self._check_memory_limit(client_ip)

        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": {
                        "code": "rate_limit_exceeded",
                        "message": "Too many requests. Please slow down and retry shortly.",
                    }
                },
                headers={
                    "Retry-After": "60",
                    "X-RateLimit-Limit": str(self.requests_per_minute),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response


async def check_redis_connectivity(redis_url: str) -> tuple[bool, str]:
    """Check Redis/Upstash readiness without raising unhandled exceptions."""
    cleaned = redis_url.strip()
    if not cleaned:
        return False, "not_configured"
    client = aioredis.from_url(cleaned, socket_connect_timeout=2.0, socket_timeout=2.0)
    try:
        pong = await client.ping()
        return bool(pong), "connected" if pong else "unreachable"
    except aioredis.RedisError as exc:  # pragma: no cover - runtime Redis guard
        return False, f"error: {type(exc).__name__}"
    finally:
        await client.aclose()
