"""Lightweight in-memory sliding-window per-IP rate limiter for /api/ai/*."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from backend.config import get_settings

_lock = threading.Lock()
_buckets: dict[str, deque[float]] = defaultdict(deque)
_WINDOW_SECONDS = 60.0


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def check_rate_limit(request: Request) -> None:
    """Enforce per-IP requests-per-minute limit on AI endpoints."""
    cfg = get_settings()
    limit = max(1, int(cfg.ai_rate_limit_per_min))
    now = time.monotonic()
    cutoff = now - _WINDOW_SECONDS
    ip = _client_ip(request)

    with _lock:
        bucket = _buckets[ip]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(_WINDOW_SECONDS - (now - bucket[0])) + 1)
            raise HTTPException(
                status_code=429,
                detail=f"AI rate limit exceeded ({limit} requests/min). Please wait {retry_after}s and try again.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)


def reset_rate_limits() -> None:
    """Clear all in-memory buckets (used in automated tests)."""
    with _lock:
        _buckets.clear()
