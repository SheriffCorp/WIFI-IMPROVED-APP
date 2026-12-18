import re
import secrets
from html import escape
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import List

from app.core.config import settings as env_settings
from app.core.database import get_db
from app.core.rate_limit import check_rate_limit
from app.core.security import (
    verify_password, hash_password, create_access_token,
    get_current_user, require_admin, password_needs_rehash,
    MIN_PASSWORD_LENGTH,
)
from app.models.user import User, UserRole
from app.models.organization import Organization, PlanTier, OrgStatus, PLAN_LIMITS
from app.models.settings import AppSettings
from app.schemas.user import (
    LoginIn, TokenOut, UserOut, UserCreate, UserUpdate, ChangePasswordIn,
    RegisterIn, ResendVerificationIn, VerifyOtpIn, ForgotPasswordIn, ResetPasswordIn
)
from app.services.audit_service import record_audit
from app.services.notifications import send_platform_email, build_otp_email_html

router = APIRouter(prefix="/auth", tags=["auth"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "tenant"
    return base[:48]


def _base_url() -> str:
    return env_settings.APP_BASE_URL.rstrip("/")


@router.post("/register")
async def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(db, request, "register", max_attempts=6, window_seconds=300)
    if db.query(User).filter(User.username == data.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username is already taken")
    if db.query(User).filter(User.email == data.email.strip().lower()).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists")
    if len(data.password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters")

    base_slug = _slugify(data.company_name)
    slug = base_slug
    idx = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        idx += 1
        slug = f"{base_slug}-{idx}"

    limits = PLAN_LIMITS[PlanTier.TRIAL]
    org = Organization(
        name=data.company_name.strip(),
        slug=slug,
        owner_email=data.email.strip().lower(),
        owner_phone=data.phone,
        plan=PlanTier.TRIAL,
        status=OrgStatus.ACTIVE,
        max_sites=limits["max_sites"],
        max_routers=limits["max_routers"],
        expires_at=datetime.now(timezone.utc) + timedelta(days=14),
    )
    db.add(org)
    db.flush()

    db.add(AppSettings(
        organization_id=org.id,
        brand_name=org.name,
        support_email=org.owner_email,
        support_phone=org.owner_phone,
        ping_interval_seconds=env_settings.PING_INTERVAL_SECONDS,
    ))

    otp = f"{secrets.randbelow(1000000):06d}"
    user = User(
        organization_id=org.id,
        username=data.username.strip(),
        email=data.email.strip().lower(),
        phone=data.phone,
        full_name=data.company_name.strip(),
        hashed_password=hash_password(data.password),
        role=UserRole.ADMIN,
        is_active=True,
        email_verified=False,
        verification_token=otp,
        token_expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(user)
    db.commit()

    html_body = build_otp_email_html("Wi-Fi Network Manager", org.name, otp, "Verify Your Email")
    email_sent = await send_platform_email(
        user.email,
        f"{otp} is your {data.company_name} verification code",
        f"Welcome to Wi-Fi Network Manager!\n\n"
        f"Your 6-digit verification code for '{org.name}' is: {otp}\n\n"
        f"This code expires in 15 minutes.",
        html_body=html_body,
    )

    return {
        "message": "Account created! Enter the 6-digit code sent to your email." if email_sent else "Account created! Email server is not configured — contact the administrator to activate your email.",
        "email_sent": email_sent,
        "email": user.email,
    }


@router.post("/verify-otp")
def verify_otp(data: VerifyOtpIn, request: Request, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    check_rate_limit(db, request, f"otp:{email}", max_attempts=8, window_seconds=300)
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=400, detail="No account found for that email")
    if user.email_verified:
        return {"message": "Email is already verified! You can sign in."}
    if not user.verification_token or user.verification_token != data.otp.strip():
        user.verification_attempts += 1
        if user.verification_attempts >= 5:
            user.verification_token = None
            user.token_expires_at = None
            user.verification_attempts = 0
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid 6-digit verification code")
    if user.token_expires_at:
        exp = user.token_expires_at if user.token_expires_at.tzinfo else user.token_expires_at.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Verification code has expired. Click Resend OTP.")

    user.email_verified = True
    user.verification_token = None
    user.token_expires_at = None
    user.verification_attempts = 0
    db.commit()
    return {"message": "Email verified successfully! You can now sign in."}


@router.post("/resend-verification")
async def resend_verification(data: ResendVerificationIn, request: Request, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    check_rate_limit(db, request, f"resend:{email}", max_attempts=3, window_seconds=900)
    user = db.query(User).filter(User.email == email).first()
    if not user or user.email_verified:
        return {"message": "If an account exists and requires verification, a new 6-digit code has been sent."}

    otp = f"{secrets.randbelow(1000000):06d}"
    user.verification_token = otp
    user.token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    user.verification_attempts = 0
    db.commit()

    org_name = user.organization.name if user.organization else user.username
    html_body = build_otp_email_html("Wi-Fi Network Manager", org_name, otp, "Your New Verification Code")
    await send_platform_email(
        user.email,
        f"{otp} is your Wi-Fi Network Manager verification code",
        f"Your new 6-digit verification code is: {otp}\n\nThis code expires in 15 minutes.",
        html_body=html_body,
    )
    return {"message": "A new 6-digit verification code has been sent to your email."}


@router.post("/forgot-password")
async def forgot_password(data: ForgotPasswordIn, request: Request, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    check_rate_limit(db, request, f"forgot:{email}", max_attempts=5, window_seconds=300)
    user = db.query(User).filter(User.email == email).first()
    if user:
        token = secrets.token_urlsafe(32)
        user.reset_token = token
        user.token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        reset_link = f"{_base_url()}/reset-password?token={token}"
        html_body = (
            f'<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">'
            f'<div style="background:#0f172a;color:#fff;padding:20px 24px;"><strong>Wi-Fi Network Manager</strong><div style="font-size:18px;margin-top:4px;">Reset Your Password</div></div>'
            f'<div style="padding:24px;color:#334155;font-size:14px;">'
            f'<p>Hi <strong>{escape(user.username)}</strong>,</p>'
            f'<p>Click the button below to set a new password (valid for 1 hour):</p>'
            f'<p style="text-align:center;margin:24px 0;"><a href="{reset_link}" style="background:#0ea5e9;color:#fff;padding:12px 24px;border-radius:8px;text-decoration:none;font-weight:bold;">Reset Password</a></p>'
            f'<p style="font-size:12px;color:#64748b;">Or copy this link: {reset_link}</p></div></div>'
        )
        await send_platform_email(
            user.email,
            "Reset your Wi-Fi Network Manager password",
            f"Click the link below to reset your password:\n\n{reset_link}\n\nThis link expires in 1 hour.",
            html_body=html_body,
        )
    return {"message": "If an account exists for that email, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(data: ResetPasswordIn, db: Session = Depends(get_db)):
    if len(data.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    user = db.query(User).filter(User.reset_token == data.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    if user.token_expires_at:
        exp = user.token_expires_at if user.token_expires_at.tzinfo else user.token_expires_at.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Reset link has expired")

    user.hashed_password = hash_password(data.new_password)
    user.reset_token = None
    user.token_expires_at = None
    user.email_verified = True
    user.must_change_password = False
    user.token_version += 1
    db.commit()
    return {"message": "Password reset successfully. You can now sign in."}


def _to_user_out(user: User) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    ident = data.username.strip()
    check_rate_limit(db, request, f"login:{ident.lower()}", max_attempts=10, window_seconds=300)
    check_rate_limit(db, request, "login", max_attempts=30, window_seconds=300)
    user = db.query(User).filter((User.username == ident) | (User.email == ident.lower())).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username/email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    if not user.email_verified:
        raise HTTPException(status_code=403, detail="Email not verified. Please verify your email before signing in.")
    if password_needs_rehash(user.hashed_password):
        user.hashed_password = hash_password(data.password)
        db.commit()
    record_audit(db, user, "LOGIN", user.username, organization_id=user.organization_id)
    db.commit()
    token = create_access_token(user)
    return TokenOut(access_token=token, user=_to_user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return _to_user_out(user)


@router.post("/change-password")
def change_password(
    data: ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if len(data.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"New password must be at least {MIN_PASSWORD_LENGTH} characters")
    user.hashed_password = hash_password(data.new_password)
    user.must_change_password = False
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return {"message": "Password updated", "access_token": create_access_token(user), "user": _to_user_out(user)}


@router.get("/users", response_model=List[UserOut])
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(User)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(User.organization_id == admin.organization_id)
    return q.order_by(User.id.asc()).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if len(data.password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if data.role == UserRole.SUPER_ADMIN and admin.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Cannot create Super-Admin user")
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    if data.email and db.query(User).filter(User.email == data.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already exists")
    u = User(
        organization_id=admin.organization_id,
        username=data.username,
        email=data.email.lower() if data.email else None,
        phone=data.phone,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
        email_verified=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    data: UserUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.id == user_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(User.organization_id == admin.organization_id)
    u = q.first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    if data.role == UserRole.SUPER_ADMIN and admin.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Cannot promote to Super-Admin")
    if data.full_name is not None:
        u.full_name = data.full_name
    if data.email is not None:
        u.email = data.email.lower()
    if data.phone is not None:
        u.phone = data.phone
    if data.role is not None:
        u.role = data.role
    if data.is_active is not None:
        u.is_active = data.is_active
    if data.password:
        if len(data.password) < MIN_PASSWORD_LENGTH:
            raise HTTPException(status_code=400, detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
        u.hashed_password = hash_password(data.password)
        u.token_version += 1
    db.commit()
    db.refresh(u)
    return u


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    q = db.query(User).filter(User.id == user_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(User.organization_id == admin.organization_id)
    u = q.first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(u)
    db.commit()
