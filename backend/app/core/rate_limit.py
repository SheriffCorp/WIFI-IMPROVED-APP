from fastapi import HTTPException, Request
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from app.models.auth_attempt import AuthAttempt


def check_rate_limit(
    db: Session,
    request: Request,
    key_suffix: str,
    max_attempts: int = 8,
    window_seconds: int = 300,
):
    """Persisted sliding-window rate limiter shared by all application workers."""
    forwarded_for = request.headers.get("x-forwarded-for", "")
    ip = forwarded_for.split(",")[0].strip() if forwarded_for else (request.client.host if request.client else "unknown")
    key = f"{ip}:{key_suffix}"
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=window_seconds)
    db.query(AuthAttempt).filter(AuthAttempt.attempted_at < cutoff).delete(synchronize_session=False)
    db.commit()
    attempts = db.query(AuthAttempt).filter(
        AuthAttempt.key == key,
        AuthAttempt.attempted_at >= cutoff,
    ).count()
    if attempts >= max_attempts:
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Please wait {window_seconds // 60} minutes and try again.",
        )
    db.add(AuthAttempt(key=key))
    db.commit()
