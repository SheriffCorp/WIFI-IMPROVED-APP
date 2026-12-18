from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings as env_settings
from app.core.crypto import encrypt_secret
from app.core.scheduler import reschedule_poller
from app.core.security import get_current_user, require_admin
from app.models.settings import AppSettings
from app.models.user import User, UserRole
from app.schemas.settings import PublicBrandOut, AppSettingsOut, AppSettingsUpdate
from app.services.audit_service import record_audit
from app.services.notifications import (
    send_telegram, send_email, send_sms, send_whatsapp, send_webhook
)

router = APIRouter(prefix="/settings", tags=["settings"])

SECRET_FIELDS = ("telegram_bot_token", "smtp_password", "sms_api_key", "whatsapp_token")


def _get_or_create_settings(db: Session, organization_id: int | None = None) -> AppSettings:
    if organization_id is not None:
        s = db.query(AppSettings).filter(AppSettings.organization_id == organization_id).first()
        if not s:
            s = AppSettings(
                organization_id=organization_id,
                brand_name="Wi-Fi Network Manager",
                ping_interval_seconds=env_settings.PING_INTERVAL_SECONDS,
            )
            db.add(s)
            db.commit()
            db.refresh(s)
        return s

    s = db.query(AppSettings).filter(AppSettings.organization_id == None).first() or db.query(AppSettings).first()
    if not s:
        s = AppSettings(brand_name="Wi-Fi Network Manager", ping_interval_seconds=env_settings.PING_INTERVAL_SECONDS)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def _to_out(s: AppSettings) -> AppSettingsOut:
    tg_token = s.telegram_bot_token or env_settings.TELEGRAM_BOT_TOKEN
    tg_chat = s.telegram_chat_id or env_settings.TELEGRAM_CHAT_ID
    return AppSettingsOut(
        brand_name=s.brand_name,
        support_phone=s.support_phone,
        support_email=s.support_email,
        ping_interval_seconds=s.ping_interval_seconds,
        has_telegram_configured=bool(tg_token and tg_chat),
        telegram_chat_id=tg_chat or None,
        smtp_host=s.smtp_host,
        smtp_port=s.smtp_port or 587,
        smtp_user=s.smtp_user,
        alert_emails=s.alert_emails,
        has_email_configured=bool(s.smtp_host and s.smtp_user and s.smtp_password and s.alert_emails),
        sms_provider=s.sms_provider,
        sms_username=s.sms_username,
        sms_sender_id=s.sms_sender_id,
        alert_phones=s.alert_phones,
        has_sms_configured=bool(s.sms_provider and s.sms_username and s.sms_api_key and s.alert_phones),
        whatsapp_provider=s.whatsapp_provider,
        whatsapp_phone_id=s.whatsapp_phone_id,
        whatsapp_to=s.whatsapp_to,
        has_whatsapp_configured=bool(s.whatsapp_provider and s.whatsapp_phone_id and s.whatsapp_token and s.whatsapp_to),
        webhook_url=s.webhook_url,
        has_webhook_configured=bool(s.webhook_url),
    )


@router.get("/public", response_model=PublicBrandOut)
def get_public_brand(db: Session = Depends(get_db)):
    s = _get_or_create_settings(db, organization_id=None)
    return PublicBrandOut(brand_name=s.brand_name, support_phone=s.support_phone, support_email=s.support_email)


@router.get("/my-brand", response_model=PublicBrandOut)
def get_my_brand(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org_id = None if user.role == UserRole.SUPER_ADMIN else user.organization_id
    s = _get_or_create_settings(db, organization_id=org_id)
    return PublicBrandOut(brand_name=s.brand_name, support_phone=s.support_phone, support_email=s.support_email)


@router.get("/", response_model=AppSettingsOut)
def get_settings(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    org_id = None if admin.role == UserRole.SUPER_ADMIN else admin.organization_id
    return _to_out(_get_or_create_settings(db, organization_id=org_id))


@router.patch("/", response_model=AppSettingsOut)
def update_settings(
    data: AppSettingsUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    org_id = None if admin.role == UserRole.SUPER_ADMIN else admin.organization_id
    s = _get_or_create_settings(db, organization_id=org_id)
    payload = data.model_dump(exclude_unset=True)
    for sf in SECRET_FIELDS:
        if payload.get(sf) == "":
            payload.pop(sf)
        elif payload.get(sf):
            payload[sf] = encrypt_secret(payload[sf])
    for k, v in payload.items():
        setattr(s, k, v)
    if "ping_interval_seconds" in payload and payload["ping_interval_seconds"]:
        reschedule_poller(payload["ping_interval_seconds"])
    record_audit(db, admin, "UPDATE_SETTINGS", s.brand_name, organization_id=org_id)
    db.commit()
    db.refresh(s)
    return _to_out(s)


@router.post("/test-telegram")
async def test_telegram(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return await test_channel("telegram", admin, db)


@router.post("/test-channel/{channel}")
async def test_channel(channel: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    org_id = None if admin.role == UserRole.SUPER_ADMIN else admin.organization_id
    s = _get_or_create_settings(db, organization_id=org_id)
    subject = f"✅ {s.brand_name} — Test Alert"
    text = f"This is a test notification from {s.brand_name}."

    if channel == "telegram":
        ok = await send_telegram(
            f"✅ <b>{s.brand_name}</b> — Telegram alert test successful!",
            token=s.telegram_bot_token,
            chat_id=s.telegram_chat_id,
            s=s,
            allow_env_fallback=(org_id is None),
        )
    elif channel == "email":
        ok = await send_email(subject, text, s=s)
    elif channel == "sms":
        ok = await send_sms(f"{s.brand_name}: SMS alert test successful!", s=s)
    elif channel == "whatsapp":
        ok = await send_whatsapp(f"✅ *{s.brand_name}* — WhatsApp alert test successful!", s=s)
    elif channel == "webhook":
        ok = await send_webhook(subject, text, s=s)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown channel: {channel}")

    if not ok:
        raise HTTPException(status_code=400, detail=f"Failed to send {channel} test. Check your credentials and save first.")
    return {"message": f"Test {channel} alert sent successfully!"}
