from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings as env_settings
from app.core.security import require_admin
from app.models.settings import AppSettings
from app.models.user import User
from app.schemas.settings import PublicBrandOut, AppSettingsOut, AppSettingsUpdate
from app.services.notifications import (
    send_telegram, send_email, send_sms, send_whatsapp, send_webhook
)

router = APIRouter(prefix="/settings", tags=["settings"])

SECRET_FIELDS = ("telegram_bot_token", "smtp_password", "sms_api_key", "whatsapp_token")


def _get_or_create_settings(db: Session) -> AppSettings:
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not s:
        s = AppSettings(id=1, brand_name="Wi-Fi Network Manager", ping_interval_seconds=env_settings.PING_INTERVAL_SECONDS)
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
    s = _get_or_create_settings(db)
    return PublicBrandOut(brand_name=s.brand_name, support_phone=s.support_phone, support_email=s.support_email)


@router.get("/", response_model=AppSettingsOut)
def get_settings(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _to_out(_get_or_create_settings(db))


@router.patch("/", response_model=AppSettingsOut)
def update_settings(
    data: AppSettingsUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    s = _get_or_create_settings(db)
    payload = data.model_dump(exclude_unset=True)
    for sf in SECRET_FIELDS:
        if payload.get(sf) == "":
            payload.pop(sf)
    for k, v in payload.items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return _to_out(s)


@router.post("/test-telegram")
async def test_telegram(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return await test_channel("telegram", _, db)


@router.post("/test-channel/{channel}")
async def test_channel(channel: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = _get_or_create_settings(db)
    subject = f"✅ {s.brand_name} — Test Alert"
    text = f"This is a test notification from {s.brand_name}."

    if channel == "telegram":
        ok = await send_telegram(f"✅ <b>{s.brand_name}</b> — Telegram alert test successful!")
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
