import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserRole
from app.models.organization import OrgStatus

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24 * 7

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected_hex = stored.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role.value,
        "org_id": user.organization_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, settings.SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def get_active_user(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    if user.role == UserRole.SUPER_ADMIN:
        return user
    org = user.organization
    if org:
        if org.status == OrgStatus.SUSPENDED:
            raise HTTPException(status_code=402, detail="Organization account is suspended. Contact support.")
        if org.expires_at:
            exp = org.expires_at if org.expires_at.tzinfo else org.expires_at.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                org.status = OrgStatus.EXPIRED
                db.commit()
                raise HTTPException(status_code=402, detail="Subscription expired. Please renew to continue.")
        if org.status == OrgStatus.EXPIRED:
            raise HTTPException(status_code=402, detail="Subscription expired. Please renew to continue.")
    return user


def require_tech_or_admin(user: User = Depends(get_active_user)) -> User:
    if user.role not in (UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.TECHNICIAN):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Technician or Admin role required")
    return user


def require_admin(user: User = Depends(get_active_user)) -> User:
    if user.role not in (UserRole.SUPER_ADMIN, UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user


def require_super_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super-Admin role required")
    return user
