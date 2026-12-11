from pydantic import BaseModel, ConfigDict
from typing import Optional


class PublicBrandOut(BaseModel):
    brand_name: str
    support_phone: Optional[str] = None
    support_email: Optional[str] = None


class AppSettingsOut(PublicBrandOut):
    model_config = ConfigDict(from_attributes=True)

    ping_interval_seconds: int
    has_telegram_configured: bool = False
    telegram_chat_id: Optional[str] = None

    # Email
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    alert_emails: Optional[str] = None
    has_email_configured: bool = False

    # SMS
    sms_provider: Optional[str] = None
    sms_username: Optional[str] = None
    sms_sender_id: Optional[str] = None
    alert_phones: Optional[str] = None
    has_sms_configured: bool = False

    # WhatsApp
    whatsapp_provider: Optional[str] = None
    whatsapp_phone_id: Optional[str] = None
    whatsapp_to: Optional[str] = None
    has_whatsapp_configured: bool = False

    # Webhook
    webhook_url: Optional[str] = None
    has_webhook_configured: bool = False

class AppSettingsUpdate(BaseModel):
    brand_name: Optional[str] = None
    support_phone: Optional[str] = None
    support_email: Optional[str] = None
    ping_interval_seconds: Optional[int] = None

    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None

    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    alert_emails: Optional[str] = None

    sms_provider: Optional[str] = None
    sms_username: Optional[str] = None
    sms_api_key: Optional[str] = None
    sms_sender_id: Optional[str] = None
    alert_phones: Optional[str] = None

    whatsapp_provider: Optional[str] = None
    whatsapp_phone_id: Optional[str] = None
    whatsapp_token: Optional[str] = None
    whatsapp_to: Optional[str] = None

    webhook_url: Optional[str] = None
