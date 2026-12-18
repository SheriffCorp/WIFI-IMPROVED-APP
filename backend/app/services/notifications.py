"""
Multi-channel alert dispatcher: Telegram, Email (SMTP), SMS (Africa's Talking / Twilio),
WhatsApp (Meta Cloud API / Twilio), and Slack/Discord/Generic Webhooks.
"""
import asyncio
from html import escape
import logging
import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone
import httpx

from app.core.config import settings as env_settings
from app.core.crypto import decrypt_secret
from app.core.database import SessionLocal
from app.models.settings import AppSettings

logger = logging.getLogger(__name__)
TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def _load_settings(organization_id: int | None = None) -> AppSettings | None:
    db = SessionLocal()
    try:
        if organization_id is not None:
            return db.query(AppSettings).filter(AppSettings.organization_id == organization_id).first()
        return db.query(AppSettings).filter(AppSettings.organization_id == None).first()
    finally:
        db.close()


async def send_telegram(
    message: str,
    token: str | None = None,
    chat_id: str | None = None,
    s: AppSettings | None = None,
    allow_env_fallback: bool = True,
) -> bool:
    if s is None and (not token or not chat_id):
        s = _load_settings()
    raw_token = token or (s.telegram_bot_token if s else None)
    resolved_token = decrypt_secret(raw_token) if raw_token else None
    resolved_chat = chat_id or (s.telegram_chat_id if s else None)
    if allow_env_fallback:
        resolved_token = resolved_token or env_settings.TELEGRAM_BOT_TOKEN
        resolved_chat = resolved_chat or env_settings.TELEGRAM_CHAT_ID
    if not resolved_token or not resolved_chat:
        return False
    url = TELEGRAM_API.format(token=resolved_token)
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json={"chat_id": resolved_chat, "text": message, "parse_mode": "HTML"}, timeout=6)
            return resp.status_code == 200
        except Exception as e:
            logger.warning(f"Telegram failed: {e}")
            return False


def _send_email_sync(s: AppSettings, subject: str, body: str) -> bool:
    smtp_pw = decrypt_secret(s.smtp_password) if s else None
    if not (s and s.smtp_host and s.smtp_user and smtp_pw and s.alert_emails):
        return False
    recipients = [e.strip() for e in s.alert_emails.split(",") if e.strip()]
    if not recipients:
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = s.smtp_user
    msg["To"] = ", ".join(recipients)
    msg.set_content(body)

    port = s.smtp_port or 587
    try:
        if port == 465:
            with smtplib.SMTP_SSL(s.smtp_host, port, timeout=10) as srv:
                srv.login(s.smtp_user, smtp_pw)
                srv.send_message(msg)
        else:
            with smtplib.SMTP(s.smtp_host, port, timeout=10) as srv:
                srv.starttls()
                srv.login(s.smtp_user, smtp_pw)
                srv.send_message(msg)
        return True
    except Exception as e:
        logger.warning(f"Email failed: {e}")
        return False


async def send_email(subject: str, body: str, s: AppSettings | None = None) -> bool:
    s = s or _load_settings()
    if not s:
        return False
    return await asyncio.to_thread(_send_email_sync, s, subject, body)


def build_otp_email_html(brand_name: str, recipient_name: str, otp_code: str, purpose: str = "Verify Your Email") -> str:
    brand_name = escape(brand_name)
    recipient_name = escape(recipient_name)
    purpose = escape(purpose)
    otp_code = escape(otp_code)
    return f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:32px 16px;">
    <tr><td align="center">
      <table width="100%" style="max-width:520px;background:#ffffff;border-radius:14px;overflow:hidden;border:1px solid #e2e8f0;">
        <tr>
          <td style="background:#0f172a;padding:24px 28px;color:#ffffff;">
            <div style="font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#38bdf8;font-weight:bold;">{brand_name}</div>
            <div style="font-size:20px;font-weight:bold;margin-top:4px;">{purpose}</div>
          </td>
        </tr>
        <tr>
          <td style="padding:28px;">
            <p style="margin:0 0 14px;font-size:15px;">Hi <strong>{recipient_name}</strong>,</p>
            <p style="margin:0 0 20px;font-size:14px;line-height:1.5;color:#475569;">
              Use the 6-digit verification code below to activate your account and start your 14-day free trial:
            </p>
            <div style="background:#f0f9ff;border:2px dashed #0ea5e9;border-radius:10px;padding:18px;text-align:center;margin:0 0 20px;">
              <span style="font-size:32px;font-weight:bold;letter-spacing:8px;color:#0369a1;font-family:monospace;">{otp_code}</span>
            </div>
            <p style="margin:0 0 8px;font-size:12px;color:#64748b;">
              This code expires in <strong>15 minutes</strong>. If you did not create an account, you can safely ignore this email.
            </p>
          </td>
        </tr>
        <tr>
          <td style="background:#f8fafc;padding:16px 28px;font-size:11px;color:#94a3b8;border-top:1px solid #e2e8f0;">
            Sent by {brand_name} · Multi-Site Wi-Fi Network Operations
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


async def send_platform_email(to_email: str, subject: str, body: str, html_body: str | None = None) -> bool:
    """Send transactional email via Resend HTTPS API (if RESEND_API_KEY set) or SMTP fallback."""
    if env_settings.RESEND_API_KEY and to_email:
        sender = env_settings.FROM_EMAIL or "Wi-Fi Manager <onboarding@resend.dev>"
        payload = {"from": sender, "to": [to_email], "subject": subject, "text": body}
        if html_body:
            payload["html"] = html_body
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    json=payload,
                    headers={"Authorization": f"Bearer {env_settings.RESEND_API_KEY}"},
                )
                if resp.status_code in (200, 201):
                    return True
                logger.warning("Resend API error %s: %s", resp.status_code, resp.text)
            except Exception as e:
                logger.warning("Resend email failed: %s", e)

    host = env_settings.SMTP_HOST
    port = env_settings.SMTP_PORT or 587
    user = env_settings.SMTP_USER
    password = env_settings.SMTP_PASSWORD

    if not (host and user and password):
        s = _load_settings()
        if s and s.smtp_host and s.smtp_user and s.smtp_password:
            host, port, user = s.smtp_host, s.smtp_port or 587, s.smtp_user
            password = decrypt_secret(s.smtp_password)

    if not (host and user and password and to_email):
        logger.warning("Platform email not configured; skipping email to %s", to_email)
        return False

    def _send():
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = user
        msg["To"] = to_email
        msg.set_content(body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
        try:
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=10) as srv:
                    srv.login(user, password)
                    srv.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=10) as srv:
                    srv.starttls()
                    srv.login(user, password)
                    srv.send_message(msg)
            return True
        except Exception as e:
            logger.warning("Platform email failed: %s", e)
            return False

    return await asyncio.to_thread(_send)


async def send_sms(text: str, s: AppSettings | None = None) -> bool:
    s = s or _load_settings()
    sms_key = decrypt_secret(s.sms_api_key) if s else None
    if not (s and s.sms_provider and s.sms_username and sms_key and s.alert_phones):
        return False
    phones = [p.strip() for p in s.alert_phones.split(",") if p.strip()]
    if not phones:
        return False

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            if s.sms_provider == "africastalking":
                url = "https://api.africastalking.com/version1/messaging"
                if s.sms_username.lower() == "sandbox":
                    url = "https://api.sandbox.africastalking.com/version1/messaging"
                data = {"username": s.sms_username, "to": ",".join(phones), "message": text}
                if s.sms_sender_id:
                    data["from"] = s.sms_sender_id
                resp = await client.post(
                    url,
                    data=data,
                    headers={"apiKey": sms_key, "Accept": "application/json"},
                )
                return resp.status_code in (200, 201)

            if s.sms_provider == "twilio":
                url = f"https://api.twilio.com/2010-04-01/Accounts/{s.sms_username}/Messages.json"
                ok = True
                for phone in phones:
                    resp = await client.post(
                        url,
                        data={"To": phone, "From": s.sms_sender_id or "", "Body": text},
                        auth=(s.sms_username, sms_key),
                    )
                    if resp.status_code not in (200, 201):
                        ok = False
                return ok
        except Exception as e:
            logger.warning(f"SMS failed: {e}")
            return False
    return False


async def send_whatsapp(text: str, s: AppSettings | None = None) -> bool:
    s = s or _load_settings()
    wa_tok = decrypt_secret(s.whatsapp_token) if s else None
    if not (s and s.whatsapp_provider and s.whatsapp_phone_id and wa_tok and s.whatsapp_to):
        return False
    recipients = [p.strip() for p in s.whatsapp_to.split(",") if p.strip()]
    if not recipients:
        return False

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            if s.whatsapp_provider == "meta":
                url = f"https://graph.facebook.com/v19.0/{s.whatsapp_phone_id}/messages"
                ok = True
                for to in recipients:
                    clean_to = to.lstrip("+")
                    resp = await client.post(
                        url,
                        json={
                            "messaging_product": "whatsapp",
                            "to": clean_to,
                            "type": "text",
                            "text": {"body": text},
                        },
                        headers={"Authorization": f"Bearer {wa_tok}"},
                    )
                    if resp.status_code not in (200, 201):
                        ok = False
                return ok

            if s.whatsapp_provider == "twilio":
                # whatsapp_token format: ACCOUNT_SID:AUTH_TOKEN
                if ":" not in wa_tok:
                    return False
                sid, auth_tok = wa_tok.split(":", 1)
                url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
                from_wa = s.whatsapp_phone_id if s.whatsapp_phone_id.startswith("whatsapp:") else f"whatsapp:{s.whatsapp_phone_id}"
                ok = True
                for to in recipients:
                    to_wa = to if to.startswith("whatsapp:") else f"whatsapp:{to}"
                    resp = await client.post(
                        url,
                        data={"To": to_wa, "From": from_wa, "Body": text},
                        auth=(sid, auth_tok),
                    )
                    if resp.status_code not in (200, 201):
                        ok = False
                return ok
        except Exception as e:
            logger.warning(f"WhatsApp failed: {e}")
            return False
    return False


async def send_webhook(subject: str, text: str, s: AppSettings | None = None) -> bool:
    s = s or _load_settings()
    if not (s and s.webhook_url):
        return False
    payload = {
        "title": subject,
        "text": f"*{subject}*\n{text}",      # Slack compatible
        "content": f"**{subject}**\n{text}", # Discord compatible
        "message": text,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    async with httpx.AsyncClient(timeout=8) as client:
        try:
            resp = await client.post(s.webhook_url, json=payload)
            return resp.status_code in (200, 201, 204)
        except Exception as e:
            logger.warning(f"Webhook failed: {e}")
            return False


async def dispatch_alert(subject: str, plain_text: str, html_text: str | None = None, organization_id: int | None = None):
    """Fire all configured notification channels in parallel for the target organization."""
    s = _load_settings(organization_id)
    if organization_id is not None and s is None:
        return
    tg_token = s.telegram_bot_token if s else None
    tg_chat = s.telegram_chat_id if s else None
    await asyncio.gather(
        send_telegram(
            html_text or plain_text,
            token=tg_token,
            chat_id=tg_chat,
            s=s,
            allow_env_fallback=(organization_id is None),
        ),
        send_email(subject, plain_text, s=s),
        send_sms(f"{subject}: {plain_text}"[:300], s=s),
        send_whatsapp(f"{subject}\n{plain_text}", s=s),
        send_webhook(subject, plain_text, s=s),
        return_exceptions=True,
    )
