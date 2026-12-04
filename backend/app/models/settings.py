from sqlalchemy import Column, Integer, String
from app.core.database import Base


class AppSettings(Base):
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True, default=1)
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
    alert_emails = Column(String(500), nullable=True)  # comma-separated

    # SMS (Africa's Talking / Twilio)
    sms_provider = Column(String(32), nullable=True)  # "africastalking" | "twilio"
    sms_username = Column(String(120), nullable=True)  # AT username or Twilio SID
    sms_api_key = Column(String(200), nullable=True)   # AT API key or Twilio Auth Token
    sms_sender_id = Column(String(40), nullable=True)  # AT sender ID or Twilio From number
    alert_phones = Column(String(500), nullable=True)  # comma-separated +2547...

    # WhatsApp (Meta Cloud API or Twilio)
    whatsapp_provider = Column(String(32), nullable=True)  # "meta" | "twilio"
    whatsapp_phone_id = Column(String(120), nullable=True) # Meta Phone Number ID or Twilio From
    whatsapp_token = Column(String(300), nullable=True)    # Meta Bearer token or Twilio SID:Token
    whatsapp_to = Column(String(500), nullable=True)       # comma-separated numbers

    # Generic / Slack / Discord Webhook
    webhook_url = Column(String(500), nullable=True)
