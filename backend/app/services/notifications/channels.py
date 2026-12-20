"""Common NotificationChannel interface and Email / Telegram / WhatsApp adapters."""

from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol
import smtplib

import httpx

from app.core.config import get_settings


@dataclass(frozen=True)
class NotificationMessage:
    destination: str
    subject: str
    body: str
    lang: str = "fr"
    reminder_type: str = "monthly_savings"


@dataclass(frozen=True)
class SendResult:
    ok: bool
    provider: str
    detail: str = ""


class NotificationChannel(Protocol):
    def send(self, message: NotificationMessage) -> SendResult: ...


class EmailChannel:
    """SMTP adapter (Mailpit in local dev, external SMTP TLS in production)."""

    def send(self, message: NotificationMessage) -> SendResult:
        settings = get_settings()
        if not settings.smtp_host:
            return SendResult(ok=False, provider="email", detail="SMTP_HOST non configuré.")

        msg = EmailMessage()
        msg["From"] = settings.mail_from or "no-reply@zakati.local"
        msg["To"] = message.destination
        msg["Subject"] = message.subject
        msg.set_content(message.body)

        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
                if settings.smtp_tls:
                    client.starttls()
                if settings.smtp_user and settings.smtp_password:
                    client.login(settings.smtp_user, settings.smtp_password)
                client.send_message(msg)
            return SendResult(ok=True, provider="email", detail="sent")
        except Exception as exc:
            return SendResult(ok=False, provider="email", detail=str(exc))


class TelegramChannel:
    """Telegram Bot API adapter (never logs bot token)."""

    def send(self, message: NotificationMessage) -> SendResult:
        settings = get_settings()
        if not settings.telegram_bot_token:
            return SendResult(ok=False, provider="telegram", detail="TELEGRAM_BOT_TOKEN non configuré.")

        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        try:
            resp = httpx.post(
                url,
                json={"chat_id": message.destination, "text": f"{message.subject}\n\n{message.body}"},
                timeout=8.0,
            )
            if resp.is_success:
                return SendResult(ok=True, provider="telegram", detail="sent")
            return SendResult(ok=False, provider="telegram", detail=f"HTTP {resp.status_code}")
        except Exception as exc:
            return SendResult(ok=False, provider="telegram", detail=type(exc).__name__)


class WhatsAppChannel:
    """WhatsApp adapter supporting simulated (default) and Meta Cloud API modes."""

    def send(self, message: NotificationMessage) -> SendResult:
        settings = get_settings()
        if settings.whatsapp_mode != "cloud":
            return SendResult(ok=True, provider="whatsapp_simulated", detail="simulated_ok")

        if not settings.whatsapp_token or not settings.whatsapp_phone_id:
            return SendResult(ok=False, provider="whatsapp_cloud", detail="Identifiants WhatsApp Cloud manquants.")

        url = f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_id}/messages"
        headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}
        payload = {
            "messaging_product": "whatsapp",
            "to": message.destination,
            "type": "template",
            "template": {
                "name": settings.whatsapp_template_name or "zakati_reminder",
                "language": {"code": message.lang},
            },
        }
        try:
            resp = httpx.post(url, headers=headers, json=payload, timeout=8.0)
            if resp.is_success:
                return SendResult(ok=True, provider="whatsapp_cloud", detail="sent")
            return SendResult(ok=False, provider="whatsapp_cloud", detail=f"HTTP {resp.status_code}")
        except Exception as exc:
            return SendResult(ok=False, provider="whatsapp_cloud", detail=type(exc).__name__)


def build_default_channels() -> dict[str, NotificationChannel]:
    return {
        "email": EmailChannel(),
        "telegram": TelegramChannel(),
        "whatsapp": WhatsAppChannel(),
    }
