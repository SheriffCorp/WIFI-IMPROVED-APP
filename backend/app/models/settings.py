from sqlalchemy import Column, Integer, String, ForeignKey
from app.core.database import Base


class AppSettings(Base):
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, unique=True, index=True)
    brand_name = Column(String(120), nullable=False, default="Wi-Fi Network Manager")
    support_phone = Column(String(40), nullable=True)
    support_email = Column(String(120), nullable=True)
    ping_interval_seconds = Column(Integer, nullable=False, default=60)

    # Telegram
    telegram_bot_token = Column(String(200), nullable=True)
    telegram_chat_id = Column(String(64), nullable=True)

    # Email (SMTP)
    smtp_host = Column(String(120), nullable=True)
    smtp_port = Column(Integer, nullable=True, default=587)
    smtp_user = Column(String(120), nullable=True)
    smtp_password = Column(String(200), nullable=True)
    alert_emails = Column(String(500), nullable=True)

    # SMS (Africa's Talking / Twilio)
    sms_provider = Column(String(32), nullable=True)
    sms_username = Column(String(120), nullable=True)
    sms_api_key = Column(String(200), nullable=True)
    sms_sender_id = Column(String(40), nullable=True)
    alert_phones = Column(String(500), nullable=True)

    # WhatsApp (Meta Cloud API or Twilio)
    whatsapp_provider = Column(String(32), nullable=True)
    whatsapp_phone_id = Column(String(120), nullable=True)
    whatsapp_token = Column(String(300), nullable=True)
    whatsapp_to = Column(String(500), nullable=True)

    # Generic / Slack / Discord Webhook
    webhook_url = Column(String(500), nullable=True)
