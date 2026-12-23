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


def _smtp_credentials() -> tuple[str, str]:
    """Return stripped SMTP credentials; empty strings mean no AUTH (Mailpit)."""
    settings = get_settings()
    user = (settings.smtp_user or "").strip()
    password = (settings.smtp_password or "").strip()
    return user, password


class EmailChannel:
    """SMTP adapter (Mailpit in local dev, external SMTP TLS in production).

    AUTH is attempted only when both SMTP_USER and SMTP_PASSWORD are non-empty
    after strip — required for Mailpit which does not support SMTP AUTH.
    """

    def send(self, message: NotificationMessage) -> SendResult:
        settings = get_settings()
        host = (settings.smtp_host or "").strip()
        if not host:
            return SendResult(ok=False, provider="email", detail="SMTP_HOST non configuré.")

        msg = EmailMessage()
        msg["From"] = (settings.mail_from or "").strip() or "no-reply@zakati.local"
        msg["To"] = message.destination
        msg["Subject"] = message.subject
        msg.set_content(message.body)

        user, password = _smtp_credentials()
        try:
            with smtplib.SMTP(host, int(settings.smtp_port), timeout=10) as client:
                client.ehlo()
                if settings.smtp_tls:
                    client.starttls()
                    client.ehlo()
                # Mailpit / local SMTP: never call login without credentials.
                if user and password:
                    client.login(user, password)
                client.send_message(msg)
            return SendResult(ok=True, provider="email", detail="sent")
        except smtplib.SMTPException as exc:
            return SendResult(ok=False, provider="email", detail=type(exc).__name__)
        except OSError as exc:
            return SendResult(ok=False, provider="email", detail=type(exc).__name__)
        except Exception as exc:
            return SendResult(ok=False, provider="email", detail=type(exc).__name__)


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
        mode = (settings.whatsapp_mode or "simulated").strip().lower()
        if mode != "cloud":
            # Simulated: no network call; status treated as successfully queued/sent.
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


def sanitize_outbox_error(detail: str | None) -> str | None:
    """Strip secrets from outbox errors before returning them to the UI."""
    if not detail:
        return None
    lowered = detail.lower()
    if any(marker in lowered for marker in ("token", "password", "bearer", "secret", "api_key")):
        return "Delivery failed (details hidden)."
    return detail[:200]
