import time
from collections import defaultdict
from fastapi import HTTPException, Request

_BUCKETS: dict[str, list[float]] = defaultdict(list)


def check_rate_limit(request: Request, key_suffix: str, max_attempts: int = 8, window_seconds: int = 300):
    """Simple sliding-window rate limiter per client IP + key_suffix."""
    ip = request.client.host if request.client else "unknown"
    key = f"{ip}:{key_suffix}"
    now = time.monotonic()
    cutoff = now - window_seconds
    attempts = [t for t in _BUCKETS[key] if t > cutoff]
    if len(attempts) >= max_attempts:
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Please wait {window_seconds // 60} minutes and try again.",
        )
    attempts.append(now)
    _BUCKETS[key] = attempts
